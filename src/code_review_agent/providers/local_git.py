"""Safe, read-only collection of local Git repository snapshots."""

from __future__ import annotations

import difflib
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic, sleep

from ..diff_parser import parse_unified_diff
from ..domain import LocalSource, RepositoryFile, RepositorySnapshot, ReviewMode
from ..settings import Settings


MAX_FILES = 80
MAX_DIFF_LINES = 6_000
MAX_FILE_BYTES = 1_000_000
MAX_DIFF_BYTES = 1_000_000
_GIT_TIMEOUT_SECONDS = 20.0
_GIT_OUTPUT_BYTES = 2_000_000
_GIT_READ_CHUNK_BYTES = 64 * 1024
_PREFLIGHT_RECORDS = MAX_FILES + 1
_SAFE_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@^-]*$")
_COMPRESSED_SUFFIXES = (".zip", ".gz", ".bz2", ".xz", ".7z", ".rar", ".tar", ".tgz")
_ACTIVE_INDEX: ContextVar[Path | None] = ContextVar(
    "code_review_agent_active_index", default=None
)


class LocalRepositoryError(ValueError):
    """A local source is invalid or cannot be read with the safe Git subset."""


class LocalGitProvider:
    """Creates snapshots using a fixed Git executable and allowlisted arguments only."""

    def __init__(self, settings: Settings) -> None:
        self._allowed_roots = tuple(root.expanduser().resolve() for root in settings.allowed_roots)
        executable = shutil.which("git")
        if not executable:
            raise LocalRepositoryError("trusted Git executable is unavailable")
        try:
            self._git_executable = Path(executable).resolve(strict=True)
        except OSError as error:
            raise LocalRepositoryError("trusted Git executable is unavailable") from error
        if not self._git_executable.is_file() or not self._git_executable.is_absolute():
            raise LocalRepositoryError("trusted Git executable is unavailable")
        self._hooks_owner = TemporaryDirectory(prefix="code-review-agent-empty-hooks-")
        self._empty_hooks_directory = Path(self._hooks_owner.name).resolve(strict=True)

    def snapshot(
        self,
        repository: Path | str,
        *,
        mode: ReviewMode,
        base_ref: str | None = None,
        head_ref: str | None = None,
    ) -> RepositorySnapshot:
        repo = self._resolve_repository(repository)
        with self._snapshot_index(repo):
            return self._snapshot_repository(
                repo, mode=mode, base_ref=base_ref, head_ref=head_ref
            )

    def _snapshot_repository(
        self,
        repo: Path,
        *,
        mode: ReviewMode,
        base_ref: str | None,
        head_ref: str | None,
    ) -> RepositorySnapshot:
        if (base_ref is None) != (head_ref is None):
            raise LocalRepositoryError("base_ref and head_ref must be supplied together")
        if base_ref and head_ref:
            base_ref = self._resolve_ref(repo, base_ref)
            head_ref = self._resolve_ref(repo, head_ref)

        changed: tuple[RepositoryFile, ...] = ()
        changeset_capacity = 0
        changed_candidates: set[str] = set()
        skipped: list[str] = []
        if mode in (ReviewMode.CHANGESET, ReviewMode.COMBINED):
            changed, diff_skipped, changeset_capacity, admitted_paths = self._collect_changeset(
                repo, base_ref=base_ref, head_ref=head_ref
            )
            changed_candidates.update(admitted_paths)
            skipped.extend(diff_skipped)

        files = list(changed)
        if mode in (ReviewMode.MAINTENANCE, ReviewMode.COMBINED):
            existing = changed_candidates | {file.path for file in files}
            maintenance, maintenance_skipped = self._maintenance_files(
                repo, MAX_FILES - changeset_capacity, existing, head_ref
            )
            files.extend(maintenance)
            skipped.extend(maintenance_skipped)

        return RepositorySnapshot(
            source=LocalSource(repo),
            mode=mode,
            files=tuple(files),
            repository=repo.name,
            base_ref=base_ref,
            head_ref=head_ref,
            skipped_files=tuple(skipped),
        )

    @contextmanager
    def _snapshot_index(self, repo: Path):
        """Reuse one isolated index for a snapshot and refresh its stat cache."""
        repository_index = repo / ".git" / "index"
        if not repository_index.is_file():
            yield
            return
        with TemporaryDirectory(prefix="code-review-agent-index-") as index_directory:
            isolated_index = Path(index_directory) / "index"
            shutil.copyfile(repository_index, isolated_index)
            token = _ACTIVE_INDEX.set(isolated_index)
            try:
                # A copied index carries worktree stat data. Git may otherwise trust
                # stale stat data for a same-size edit made within timestamp
                # granularity. Refresh once, before any diff or status command.
                # Exit code 1 means entries need updating (the expected state for a
                # dirty worktree); the refresh still updates the copied index.
                self._run(
                    repo, "update-index", "--really-refresh", allow_failure=True
                )
                yield
            finally:
                _ACTIVE_INDEX.reset(token)

    def _resolve_repository(self, repository: Path | str) -> Path:
        candidate = Path(repository).expanduser().resolve()
        if not self._allowed_roots or not any(_is_within(candidate, root) for root in self._allowed_roots):
            raise LocalRepositoryError("repository path is outside configured allowed roots")
        git_directory = candidate / ".git"
        if not candidate.is_dir() or not git_directory.is_dir():
            raise LocalRepositoryError("repository path must contain a physical Git metadata directory")
        self._validate_git_metadata(candidate, git_directory)
        return candidate

    @staticmethod
    def _validate_git_metadata(repo: Path, git_directory: Path) -> None:
        if _is_link_or_reparse_point(git_directory) or not _is_within(git_directory.resolve(), repo):
            raise LocalRepositoryError("Git metadata must remain inside the repository")
        inspected = 0
        for root, directories, files in os.walk(git_directory, followlinks=False):
            for name in (*directories, *files):
                inspected += 1
                if inspected > 100_000:
                    raise LocalRepositoryError("Git metadata exceeds the validation limit")
                path = Path(root) / name
                if _is_link_or_reparse_point(path):
                    raise LocalRepositoryError("Git metadata links are not supported")
        alternates = git_directory / "objects" / "info" / "alternates"
        if alternates.exists():
            raise LocalRepositoryError("Git object alternates are not supported")
        if (git_directory / "commondir").exists():
            raise LocalRepositoryError("Git commondir redirection is not supported")
        if (git_directory / "config.worktree").exists():
            raise LocalRepositoryError("Git worktree configuration is not supported")
        config = git_directory / "config"
        if config.is_file():
            if config.stat().st_size > 1_000_000:
                raise LocalRepositoryError("Git configuration exceeds the validation limit")
            text = config.read_text(encoding="utf-8", errors="replace")
            if re.search(r"(?im)^\s*\[\s*include(?:if\b[^]]*)?\s*\]", text):
                raise LocalRepositoryError("Git configuration include directives are not supported")
            unsafe_sections = r"(?:filter)(?:\.|\s|\"|\])"
            unsafe_keys = r"(?:worktree|attributesfile|excludesfile|editor|pager|sshcommand)"
            unsafe_remote = re.search(
                r"(?ims)^\s*\[\s*remote\b[^]]*\](?:(?!^\s*\[).)*^\s*(?:promisor|uploadpack)\s*=",
                text,
            )
            unsafe_partial_clone = re.search(
                r"(?ims)^\s*\[\s*extensions\s*\](?:(?!^\s*\[).)*^\s*partialclone\s*=",
                text,
            )
            unsafe_ext_protocol = re.search(r'(?im)^\s*\[\s*protocol\s+"?ext"?\s*\]', text)
            if (
                re.search(rf"(?im)^\s*\[\s*{unsafe_sections}", text)
                or re.search(
                rf"(?im)^\s*{unsafe_keys}\s*=", text
                )
                or unsafe_remote or unsafe_partial_clone or unsafe_ext_protocol
            ):
                raise LocalRepositoryError("unsafe Git configuration is not supported")

    def _resolve_ref(self, repo: Path, ref: str) -> str:
        if not _SAFE_REF.fullmatch(ref) or ".." in ref or ref.startswith("-"):
            raise LocalRepositoryError("invalid Git revision")
        return self._run(repo, "rev-parse", "--verify", f"{ref}^{{commit}}", text=True).strip()

    def _run(
        self,
        repo: Path,
        command: str,
        *arguments: str,
        text: bool = False,
        allow_failure: bool = False,
        max_output_bytes: int = _GIT_OUTPUT_BYTES,
        timeout_seconds: float = _GIT_TIMEOUT_SECONDS,
        max_stdout_nuls: int | None = None,
    ) -> str | bytes:
        if not _git_arguments_are_allowlisted(command, tuple(arguments)):
            raise LocalRepositoryError("Git arguments are not allowlisted")
        if max_output_bytes <= 0 or timeout_seconds < 0:
            raise LocalRepositoryError("invalid Git execution limit")
        active_index = _ACTIVE_INDEX.get()
        if active_index is not None:
            return self._execute_git(
                repo,
                command,
                tuple(arguments),
                active_index,
                text=text,
                allow_failure=allow_failure,
                max_output_bytes=max_output_bytes,
                timeout_seconds=timeout_seconds,
                max_stdout_nuls=max_stdout_nuls,
            )
        with TemporaryDirectory(prefix="code-review-agent-index-") as index_directory:
            isolated_index = Path(index_directory) / "index"
            repository_index = repo / ".git" / "index"
            if repository_index.is_file():
                shutil.copyfile(repository_index, isolated_index)
            return self._execute_git(
                repo,
                command,
                tuple(arguments),
                isolated_index,
                text=text,
                allow_failure=allow_failure,
                max_output_bytes=max_output_bytes,
                timeout_seconds=timeout_seconds,
                max_stdout_nuls=max_stdout_nuls,
            )

    def _execute_git(
        self,
        repo: Path,
        command: str,
        arguments: tuple[str, ...],
        isolated_index: Path,
        *,
        text: bool,
        allow_failure: bool,
        max_output_bytes: int,
        timeout_seconds: float,
        max_stdout_nuls: int | None,
    ) -> str | bytes:
        invocation = [
            str(self._git_executable),
            "-c",
            "core.fsmonitor=false",
            "-c",
            f"core.hooksPath={self._empty_hooks_directory}",
            "-c",
            "diff.external=",
            "-c",
            "core.autocrlf=true" if os.name == "nt" else "core.autocrlf=input",
            command,
            *arguments,
        ]
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith("GIT_")
        }
        environment.update(
            {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": "NUL" if os.name == "nt" else "/dev/null",
                "GIT_INDEX_FILE": str(isolated_index),
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_NO_LAZY_FETCH": "1",
            }
        )
        completed = _run_bounded_process(
            invocation,
            cwd=repo,
            environment=environment,
            max_output_bytes=max_output_bytes,
            timeout_seconds=timeout_seconds,
            max_stdout_nuls=max_stdout_nuls,
        )
        if completed.returncode != 0 and not allow_failure:
            raise LocalRepositoryError(f"Git {command} failed")
        return completed.stdout.decode("utf-8", errors="replace") if text or command != "show" else completed.stdout

    def read_file_at_ref(self, repository: Path | str, ref: str, path: str) -> str | None:
        repo = self._resolve_repository(repository)
        if not _is_safe_ref(ref) or not _is_safe_historical_path(path):
            raise LocalRepositoryError("invalid historical file reference")
        size = self._blob_size_at_ref(repo, ref, path)
        if size is None or size > MAX_FILE_BYTES:
            return None
        raw = self._read_qualified_blob(repo, ref, path, size)
        if raw is None:
            return None
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return None

    def _blob_size_at_ref(self, repo: Path, ref: str, path: str) -> int | None:
        selector = f"{ref}:{path}"
        object_type = self._run(
            repo, "cat-file", "-t", selector, text=True, allow_failure=True
        ).strip()
        if object_type != "blob":
            return None
        size_text = self._run(
            repo, "cat-file", "-s", selector, text=True, allow_failure=True
        ).strip()
        return int(size_text) if size_text.isdecimal() else None

    def _read_qualified_blob(self, repo: Path, ref: str, path: str, size: int) -> bytes | None:
        """Read only a metadata-qualified blob that is already within the byte limit."""
        if size > MAX_FILE_BYTES:
            return None
        data = self._run(repo, "show", f"{ref}:{path}", allow_failure=True)
        raw = data if isinstance(data, bytes) else data.encode("utf-8")
        if len(raw) > MAX_FILE_BYTES or _is_binary_bytes(raw):
            return None
        return raw

    def list_paths_at_ref(
        self, repository: Path | str, ref: str, *, limit: int = _PREFLIGHT_RECORDS
    ) -> tuple[str, ...]:
        repo = self._resolve_repository(repository)
        if not _SAFE_REF.fullmatch(ref):
            raise LocalRepositoryError("invalid Git revision")
        return tuple(filter(None, self._run(
            repo, "ls-tree", "-r", "-z", "--name-only", ref, text=True,
            max_stdout_nuls=limit,
        ).split("\0")))

    def list_worktree_paths(
        self, repository: Path | str, *, limit: int = _PREFLIGHT_RECORDS
    ) -> tuple[str, ...]:
        repo = self._resolve_repository(repository)
        tracked = self._list_tracked_files(repo, limit=limit)
        if len(tracked) >= limit:
            return tracked
        untracked = self._list_untracked_files(repo, limit=limit - len(tracked))
        tracked_set = set(tracked)
        return tracked + tuple(path for path in untracked if path not in tracked_set)

    def _collect_changeset(
        self, repo: Path, *, base_ref: str | None, head_ref: str | None
    ) -> tuple[tuple[RepositoryFile, ...], list[str], int, tuple[str, ...]]:
        if base_ref and head_ref:
            entries = self._changed_entries(repo, base_ref, head_ref)
            files, skipped = self._collect_tracked_paths(repo, entries, base_ref, head_ref)
            admitted = entries[:MAX_FILES]
            return files, skipped, len(admitted), tuple(path for _, path in admitted)
        if not self._has_head(repo):
            tracked = self._list_tracked_files(repo, limit=_PREFLIGHT_RECORDS)
            names = tracked
            if len(tracked) < _PREFLIGHT_RECORDS:
                names += self._list_untracked_files(
                    repo, limit=_PREFLIGHT_RECORDS - len(tracked)
                )
            files, skipped = self._collect_new_paths(repo, names)
            admitted = names[:MAX_FILES]
            return files, skipped, len(admitted), admitted
        tracked = self._changed_entries(repo, "HEAD", None)
        files, skipped = self._collect_tracked_paths(repo, tracked, "HEAD", None)
        admitted = min(len(tracked), MAX_FILES)
        remaining = MAX_FILES - admitted
        if remaining <= 0:
            skipped.extend(self._list_untracked_files(repo, limit=1))
            return files, skipped, MAX_FILES, tuple(path for _, path in tracked[:MAX_FILES])
        untracked_names = self._list_untracked_files(repo, limit=remaining + 1)
        untracked, untracked_skipped = self._collect_new_paths(
            repo, untracked_names, remaining=remaining,
            diff_lines=sum(file.patch.count("\n") for file in files),
            diff_bytes=sum(len(file.patch.encode("utf-8")) for file in files),
        )
        capacity = admitted + min(len(untracked_names), remaining)
        admitted_paths = tuple(path for _, path in tracked[:MAX_FILES]) + untracked_names[:remaining]
        return files + untracked, skipped + untracked_skipped, capacity, admitted_paths

    def _changed_entries(
        self, repo: Path, base_ref: str, head_ref: str | None
    ) -> tuple[tuple[str, str], ...]:
        revisions = (base_ref, head_ref) if head_ref else (base_ref,)
        arguments = ("--name-status", "--no-renames", "-z", *revisions, "--")
        raw = self._run(
            repo, "diff", *arguments, text=True, max_output_bytes=256_000,
            max_stdout_nuls=_PREFLIGHT_RECORDS * 2,
        )
        parts = raw.split("\0")
        entries: list[tuple[str, str]] = []
        for index in range(0, len(parts) - 1, 2):
            status, path = parts[index], parts[index + 1]
            if status and _is_safe_historical_path(path):
                entries.append((status[:1], path))
        return tuple(entries)

    def _collect_tracked_paths(
        self, repo: Path, entries: tuple[tuple[str, str], ...],
        base_ref: str, head_ref: str | None,
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        files: list[RepositoryFile] = []
        admitted_entries = entries[:MAX_FILES]
        skipped: list[str] = [path for _, path in entries[MAX_FILES:]]
        diff_lines = 0
        diff_bytes = 0
        for status, path in admitted_entries:
            if _should_skip_path(path):
                skipped.append(path)
                continue
            content_ref = base_ref if status == "D" else head_ref
            if content_ref:
                size = self._blob_size_at_ref(repo, content_ref, path)
                if size is None or size > MAX_FILE_BYTES:
                    skipped.append(path)
                    continue
            else:
                candidate = (repo / path).resolve()
                size = candidate.stat().st_size if _is_within(candidate, repo) and candidate.is_file() else None
                if size is not None and (size > MAX_FILE_BYTES or _is_binary_file(candidate)):
                    skipped.append(path)
                    continue
            revisions = (base_ref, head_ref) if head_ref else (base_ref,)
            arguments = ("--no-ext-diff", "--no-textconv", "--unified=3", *revisions, "--", path)
            remaining = MAX_DIFF_BYTES - diff_bytes
            if remaining <= 0:
                skipped.append(path)
                continue
            try:
                patch = self._run(repo, "diff", *arguments, text=True, max_output_bytes=remaining)
            except LocalRepositoryError as error:
                if "output limit" in str(error):
                    skipped.append(path)
                    continue
                raise
            patch_lines = patch.count("\n")
            patch_bytes = len(patch.encode("utf-8"))
            if not patch or diff_lines + patch_lines > MAX_DIFF_LINES or diff_bytes + patch_bytes > MAX_DIFF_BYTES:
                skipped.append(path)
                continue
            parsed = parse_unified_diff(patch)
            if not parsed or parsed[0].is_binary:
                skipped.append(path)
                continue
            item = parsed[0]
            files.append(RepositoryFile(path=item.path, patch=item.patch, hunks=item.hunks, size_bytes=size))
            diff_lines += patch_lines
            diff_bytes += patch_bytes
        return tuple(files), skipped

    def _collect_new_paths(
        self, repo: Path, names: tuple[str, ...], *, remaining: int = MAX_FILES,
        diff_lines: int = 0, diff_bytes: int = 0,
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        admitted = names[:remaining]
        skipped = list(names[remaining:])
        candidates, rejected = self._new_file_patches(repo, admitted)
        skipped.extend(rejected)
        files: list[RepositoryFile] = []
        for item in candidates:
            lines = item.patch.count("\n")
            size = len(item.patch.encode("utf-8"))
            if diff_lines + lines > MAX_DIFF_LINES or diff_bytes + size > MAX_DIFF_BYTES:
                skipped.append(item.path)
                continue
            files.append(item)
            diff_lines += lines
            diff_bytes += size
        return tuple(files), skipped

    def _has_head(self, repo: Path) -> bool:
        result = self._run(
            repo, "rev-parse", "--verify", "HEAD^{commit}", text=True, allow_failure=True
        )
        return bool(result.strip())

    def _list_tracked_files(
        self, repo: Path, *, limit: int = _PREFLIGHT_RECORDS
    ) -> tuple[str, ...]:
        return tuple(filter(None, self._run(
            repo, "ls-files", "-z", text=True, max_stdout_nuls=limit
        ).split("\0")))

    def _list_untracked_files(
        self, repo: Path, *, limit: int = _PREFLIGHT_RECORDS
    ) -> tuple[str, ...]:
        return tuple(
            filter(
                None,
                self._run(
                    repo, "ls-files", "--others", "--exclude-standard", "-z",
                    text=True, max_stdout_nuls=limit,
                ).split("\0"),
            )
        )

    def _new_file_patches(
        self, repo: Path, names: tuple[str, ...]
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        files: list[RepositoryFile] = []
        skipped: list[str] = []
        for name in names:
            candidate = (repo / name).resolve()
            if (
                _should_skip_path(name)
                or not _is_within(candidate, repo)
                or not candidate.is_file()
                or candidate.stat().st_size > MAX_FILE_BYTES
                or _is_binary_file(candidate)
            ):
                skipped.append(name)
                continue
            try:
                contents = candidate.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                skipped.append(name)
                continue
            patch = (
                f"diff --git a/{name} b/{name}\nnew file mode 100644\n"
                + "".join(
                    difflib.unified_diff(
                        [], contents.splitlines(keepends=True), fromfile="/dev/null", tofile=f"b/{name}"
                    )
                )
            )
            files.extend(parse_unified_diff(patch))
        return tuple(files), skipped

    def _maintenance_files(
        self, repo: Path, remaining: int, existing: set[str], head_ref: str | None = None
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        if remaining <= 0:
            return (), []
        listing_limit = min(_PREFLIGHT_RECORDS, remaining + len(existing) + 1)
        names = (
            self._run(
                repo, "ls-tree", "-r", "-z", "--name-only", head_ref, text=True,
                max_stdout_nuls=listing_limit,
            ).split("\0")
            if head_ref
            else self._run(
                repo, "ls-files", "-z", text=True, max_stdout_nuls=listing_limit
            ).split("\0")
        )
        files: list[RepositoryFile] = []
        skipped: list[str] = []
        candidates = tuple(name for name in names if name and name not in existing)
        for name in candidates[:remaining]:
            candidate = (repo / name).resolve()
            if _should_skip_path(name) or not _is_within(candidate, repo):
                skipped.append(name)
                continue
            if head_ref:
                size = self._blob_size_at_ref(repo, head_ref, name)
                unavailable = size is None or size > MAX_FILE_BYTES
                if not unavailable:
                    unavailable = self._read_qualified_blob(repo, head_ref, name, size) is None
            else:
                unavailable = not candidate.is_file()
                size = candidate.stat().st_size if not unavailable else 0
                unavailable = unavailable or size > MAX_FILE_BYTES or _is_binary_file(candidate)
            if unavailable:
                skipped.append(name)
                continue
            files.append(RepositoryFile(path=name, size_bytes=size))
        skipped.extend(candidates[remaining:])
        return tuple(files), skipped


def _is_within(candidate: Path, root: Path) -> bool:
    try:
        candidate.relative_to(root)
        return True
    except ValueError:
        return False


def _is_link_or_reparse_point(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return True
    if stat.S_ISLNK(metadata.st_mode):
        return True
    return bool(getattr(metadata, "st_file_attributes", 0) & 0x400)


def _run_bounded_process(
    invocation: list[str],
    *,
    cwd: Path,
    environment: dict[str, str],
    max_output_bytes: int,
    timeout_seconds: float,
    max_stdout_nuls: int | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run one trusted Git process without ever buffering unbounded pipe output."""
    windows_job: int | None = None
    try:
        popen_options = (
            {
                "creationflags": (
                    subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000004
                )
            }
            if os.name == "nt"
            else {"start_new_session": True}
        )
        process = subprocess.Popen(
            invocation,
            cwd=cwd,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
            bufsize=0,
            **popen_options,
        )
        if os.name == "nt":
            windows_job = _create_windows_kill_job(process)
            _resume_windows_process(process)
    except OSError as error:
        raise LocalRepositoryError("Git process could not be started") from error
    except LocalRepositoryError:
        if windows_job is not None:
            _close_windows_handle(windows_job)
            windows_job = None
        if process.poll() is None:
            process.kill()
        process.wait()
        raise
    if process.stdout is None or process.stderr is None:
        _kill_and_reap(process, windows_job=windows_job)
        raise LocalRepositoryError("Git process pipes are unavailable")

    stdout = bytearray()
    stderr = bytearray()
    output_limit_reached = Event()
    record_limit_reached = Event()
    readers_finished = Event()
    output_lock = Lock()
    output_size = 0
    active_readers = 2

    def drain(source, destination: bytearray, *, count_nuls: bool = False) -> None:
        nonlocal output_size, active_readers
        try:
            while chunk := source.read(_GIT_READ_CHUNK_BYTES):
                with output_lock:
                    remaining = max_output_bytes - output_size
                    if len(chunk) > remaining:
                        if remaining > 0:
                            destination.extend(chunk[:remaining])
                            output_size += remaining
                        output_limit_reached.set()
                        return
                    if count_nuls and max_stdout_nuls is not None:
                        already = destination.count(0)
                        remaining_nuls = max_stdout_nuls - already
                        if remaining_nuls <= 0:
                            record_limit_reached.set()
                            return
                        cursor = -1
                        for _ in range(remaining_nuls):
                            cursor = chunk.find(b"\0", cursor + 1)
                            if cursor < 0:
                                break
                        if cursor >= 0:
                            kept = chunk[: cursor + 1]
                            destination.extend(kept)
                            output_size += len(kept)
                            record_limit_reached.set()
                            return
                    destination.extend(chunk)
                    output_size += len(chunk)
        finally:
            source.close()
            with output_lock:
                active_readers -= 1
                if active_readers == 0:
                    readers_finished.set()

    readers = (
        Thread(target=drain, args=(process.stdout, stdout), kwargs={"count_nuls": True}, daemon=True),
        Thread(target=drain, args=(process.stderr, stderr), daemon=True),
    )
    for reader in readers:
        reader.start()

    deadline = monotonic() + timeout_seconds
    timed_out = timeout_seconds == 0
    while (
        not (process.poll() is not None and readers_finished.is_set())
        and not timed_out and not output_limit_reached.is_set()
        and not record_limit_reached.is_set()
    ):
        timed_out = monotonic() >= deadline
        if not timed_out and not output_limit_reached.is_set() and not record_limit_reached.is_set():
            sleep(0.005)
    if timed_out or output_limit_reached.is_set() or record_limit_reached.is_set():
        _kill_and_reap(process, windows_job=windows_job)
        windows_job = None
    elif os.name == "nt":
        if process.poll() is None:
            process.wait()
        if windows_job is not None:
            _close_windows_handle(windows_job)
            windows_job = None
    else:
        process.wait()
    for reader in readers:
        reader.join(timeout=1.0)

    if timed_out:
        raise LocalRepositoryError("Git command timed out")
    if output_limit_reached.is_set():
        raise LocalRepositoryError("Git command exceeded the output limit")
    if record_limit_reached.is_set():
        return subprocess.CompletedProcess(
            invocation, 0, stdout=bytes(stdout), stderr=bytes(stderr)
        )
    return subprocess.CompletedProcess(
        invocation,
        process.returncode,
        stdout=bytes(stdout),
        stderr=bytes(stderr),
    )


def _kill_and_reap(
    process: subprocess.Popen[bytes], *, windows_job: int | None = None
) -> None:
    try:
        if os.name == "nt" and windows_job is not None:
            _close_windows_handle(windows_job)
            windows_job = None
        elif os.name == "nt" and process.poll() is None:
            process.kill()
        elif os.name != "nt":
            os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        if process.poll() is None:
            process.kill()
    except subprocess.SubprocessError:
        if process.poll() is None:
            process.kill()
    try:
        process.wait(timeout=2.0)
    except subprocess.TimeoutExpired as error:
        raise LocalRepositoryError("Git process could not be terminated") from error
    finally:
        if windows_job is not None:
            _close_windows_handle(windows_job)


def _create_windows_kill_job(process: subprocess.Popen[bytes]) -> int:
    """Assign a process to a Job Object whose closure terminates its whole tree."""
    import ctypes
    from ctypes import wintypes

    class _IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class _BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BasicLimitInformation),
            ("IoInfo", _IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = (
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    )
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise LocalRepositoryError("Git process isolation could not be created")
    information = _ExtendedLimitInformation()
    information.BasicLimitInformation.LimitFlags = 0x00002000
    configured = kernel32.SetInformationJobObject(
        job, 9, ctypes.byref(information), ctypes.sizeof(information)
    )
    assigned = configured and kernel32.AssignProcessToJobObject(job, process._handle)
    if not assigned:
        _close_windows_handle(int(job))
        raise LocalRepositoryError("Git process isolation could not be applied")
    return int(job)


def _resume_windows_process(process: subprocess.Popen[bytes]) -> None:
    import ctypes
    from ctypes import wintypes

    ntdll = ctypes.WinDLL("ntdll")
    ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
    ntdll.NtResumeProcess.restype = wintypes.LONG
    if ntdll.NtResumeProcess(process._handle) != 0:
        raise LocalRepositoryError("Git process could not be resumed safely")


def _close_windows_handle(handle: int) -> None:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle(handle)


def _git_arguments_are_allowlisted(command: str, arguments: tuple[str, ...]) -> bool:
    if command == "status":
        return arguments == ("--short",)
    if command == "ls-files":
        return arguments in (("-z",), ("--others", "--exclude-standard", "-z"))
    if command == "diff":
        if arguments[:3] == ("--name-status", "--no-renames", "-z"):
            return (
                len(arguments) in (5, 6)
                and arguments[-1] == "--"
                and all(_is_safe_ref(ref) for ref in arguments[3:-1])
            )
        if arguments[:3] != ("--no-ext-diff", "--no-textconv", "--unified=3"):
            return False
        if len(arguments) in (5, 6) and arguments[-1] == "--":
            return all(_is_safe_ref(ref) for ref in arguments[3:-1])
        return (
            len(arguments) in (6, 7)
            and arguments[-2] == "--"
            and all(_is_safe_ref(ref) for ref in arguments[3:-2])
            and _is_safe_historical_path(arguments[-1])
        )
    if command == "show":
        return len(arguments) == 1 and _is_safe_object_selector(arguments[0])
    if command == "cat-file":
        return (
            len(arguments) == 2
            and arguments[0] in ("-t", "-s")
            and _is_safe_object_selector(arguments[1])
        )
    if command == "ls-tree":
        return (
            len(arguments) == 4
            and arguments[:3] == ("-r", "-z", "--name-only")
            and _is_safe_ref(arguments[3])
        )
    if command == "update-index":
        return arguments == ("--really-refresh",)
    if command == "rev-parse":
        return (
            len(arguments) == 2
            and arguments[0] == "--verify"
            and arguments[1].endswith("^{commit}")
            and _is_safe_ref(arguments[1][:-9])
        )
    return False


def _is_safe_ref(ref: str) -> bool:
    return bool(_SAFE_REF.fullmatch(ref)) and ".." not in ref and not ref.startswith("-")


def _is_safe_historical_path(path: str) -> bool:
    if not path or path.startswith(("/", "\\")) or "\\" in path:
        return False
    parts = path.split("/")
    return all(part not in ("", ".", "..") and not any(ord(char) < 32 for char in part) for part in parts)


def _is_safe_object_selector(selector: str) -> bool:
    if ":" not in selector:
        return False
    ref, path = selector.split(":", 1)
    return _is_safe_ref(ref) and _is_safe_historical_path(path)


def _should_skip_path(path: str) -> bool:
    normalized = path.replace("\\", "/").casefold()
    parts = normalized.split("/")
    name = parts[-1]
    return (
        any(part in {"vendor", "node_modules", "dist", "build", "generated"} for part in parts)
        or name.endswith(_COMPRESSED_SUFFIXES)
        or name.endswith((".min.js", ".min.css", ".map", ".generated.py"))
    )


def _is_binary_file(path: Path) -> bool:
    """Detect binary content without loading a review-sized file into memory."""
    with path.open("rb") as source:
        return b"\0" in source.read(8_192)


def _is_binary_bytes(data: bytes) -> bool:
    return b"\0" in data[:8_192]
