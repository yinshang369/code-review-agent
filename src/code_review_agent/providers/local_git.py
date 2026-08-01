"""Safe, read-only collection of local Git repository snapshots."""

from __future__ import annotations

import difflib
from pathlib import Path
import re
import subprocess

from ..diff_parser import parse_unified_diff
from ..domain import LocalSource, RepositoryFile, RepositorySnapshot, ReviewMode
from ..settings import Settings


MAX_FILES = 80
MAX_DIFF_LINES = 6_000
MAX_FILE_BYTES = 1_000_000
_GIT_EXECUTABLE = "git"
_SAFE_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@^-]*$")
_COMPRESSED_SUFFIXES = (".zip", ".gz", ".bz2", ".xz", ".7z", ".rar", ".tar", ".tgz")


class LocalRepositoryError(ValueError):
    """A local source is invalid or cannot be read with the safe Git subset."""


class LocalGitProvider:
    """Creates snapshots using a fixed Git executable and allowlisted arguments only."""

    def __init__(self, settings: Settings) -> None:
        self._allowed_roots = tuple(root.expanduser().resolve() for root in settings.allowed_roots)

    def snapshot(
        self,
        repository: Path | str,
        *,
        mode: ReviewMode,
        base_ref: str | None = None,
        head_ref: str | None = None,
    ) -> RepositorySnapshot:
        repo = self._resolve_repository(repository)
        if (base_ref is None) != (head_ref is None):
            raise LocalRepositoryError("base_ref and head_ref must be supplied together")
        if base_ref and head_ref:
            base_ref = self._resolve_ref(repo, base_ref)
            head_ref = self._resolve_ref(repo, head_ref)

        changed: tuple[RepositoryFile, ...] = ()
        skipped: list[str] = []
        if mode in (ReviewMode.CHANGESET, ReviewMode.COMBINED):
            # Status is intentionally collected through Git, never a shell, so a caller cannot
            # influence the command line and future progress reporting has a safe source.
            self._run(repo, "status", "--short")
            if base_ref and head_ref:
                diff_args = ("--no-ext-diff", "--no-textconv", "--unified=3", base_ref, head_ref, "--")
                candidates = parse_unified_diff(self._run(repo, "diff", *diff_args))
            else:
                candidates, untracked_skipped = self._working_tree_candidates(repo)
                skipped.extend(untracked_skipped)
            changed, diff_skipped = self._limited_diff_files(
                repo, candidates, head_ref
            )
            skipped.extend(diff_skipped)

        files = list(changed)
        if mode in (ReviewMode.MAINTENANCE, ReviewMode.COMBINED):
            existing = {file.path for file in files}
            maintenance, maintenance_skipped = self._maintenance_files(
                repo, MAX_FILES - len(files), existing, head_ref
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

    def _resolve_repository(self, repository: Path | str) -> Path:
        candidate = Path(repository).expanduser().resolve()
        if not self._allowed_roots or not any(_is_within(candidate, root) for root in self._allowed_roots):
            raise LocalRepositoryError("repository path is outside configured allowed roots")
        if not candidate.is_dir() or not (candidate / ".git").exists():
            raise LocalRepositoryError("repository path must exist and contain .git")
        return candidate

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
    ) -> str | bytes:
        if not _git_arguments_are_allowlisted(command, tuple(arguments)):
            raise LocalRepositoryError("Git arguments are not allowlisted")
        completed = subprocess.run(
            [_GIT_EXECUTABLE, command, *arguments],
            cwd=repo,
            shell=False,
            capture_output=True,
            check=False,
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

    def list_paths_at_ref(self, repository: Path | str, ref: str) -> tuple[str, ...]:
        repo = self._resolve_repository(repository)
        if not _SAFE_REF.fullmatch(ref):
            raise LocalRepositoryError("invalid Git revision")
        return tuple(filter(None, self._run(repo, "ls-tree", "-r", "-z", "--name-only", ref, text=True).split("\0")))

    def _working_tree_candidates(self, repo: Path) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        untracked, skipped = self._new_file_patches(repo, self._list_untracked_files(repo))
        if not self._has_head(repo):
            tracked, tracked_skipped = self._new_file_patches(repo, self._list_tracked_files(repo))
            return tracked + untracked, tracked_skipped + skipped
        diff_args = ("--no-ext-diff", "--no-textconv", "--unified=3", "HEAD", "--")
        tracked = parse_unified_diff(self._run(repo, "diff", *diff_args))
        return tracked + untracked, skipped

    def _has_head(self, repo: Path) -> bool:
        result = self._run(
            repo, "rev-parse", "--verify", "HEAD^{commit}", text=True, allow_failure=True
        )
        return bool(result.strip())

    def _list_tracked_files(self, repo: Path) -> tuple[str, ...]:
        return tuple(filter(None, self._run(repo, "ls-files", "-z", text=True).split("\0")))

    def _list_untracked_files(self, repo: Path) -> tuple[str, ...]:
        return tuple(
            filter(
                None,
                self._run(repo, "ls-files", "--others", "--exclude-standard", "-z", text=True).split("\0"),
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

    def _limited_diff_files(
        self, repo: Path, candidates: tuple[RepositoryFile, ...], head_ref: str | None
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        files: list[RepositoryFile] = []
        skipped: list[str] = []
        diff_lines = 0
        for file in candidates:
            if file.is_binary or _should_skip_path(file.path):
                skipped.append(file.path)
                continue
            size, target_is_binary = self._metadata_for_changed_file(repo, file.path, head_ref)
            if target_is_binary or (size is not None and size > MAX_FILE_BYTES):
                skipped.append(file.path)
                continue
            patch_lines = file.patch.count("\n")
            if len(files) >= MAX_FILES or diff_lines + patch_lines > MAX_DIFF_LINES:
                skipped.append(file.path)
                continue
            files.append(
                RepositoryFile(
                    path=file.path,
                    patch=file.patch,
                    hunks=file.hunks,
                    size_bytes=size,
                    is_binary=file.is_binary,
                )
            )
            diff_lines += patch_lines
        return tuple(files), skipped

    def _metadata_for_changed_file(
        self, repo: Path, relative_path: str, head_ref: str | None
    ) -> tuple[int | None, bool]:
        if head_ref:
            size = self._blob_size_at_ref(repo, head_ref, relative_path)
            if size is None or size > MAX_FILE_BYTES:
                return size, False
            raw = self._read_qualified_blob(repo, head_ref, relative_path, size)
            return size, raw is None
        candidate = (repo / relative_path).resolve()
        if _is_within(candidate, repo) and candidate.is_file():
            return candidate.stat().st_size, _is_binary_file(candidate)
        return None, False

    def _maintenance_files(
        self, repo: Path, remaining: int, existing: set[str], head_ref: str | None = None
    ) -> tuple[tuple[RepositoryFile, ...], list[str]]:
        if remaining <= 0:
            return (), []
        names = (
            self._run(repo, "ls-tree", "-r", "-z", "--name-only", head_ref, text=True).split("\0")
            if head_ref
            else self._run(repo, "ls-files", "-z", text=True).split("\0")
        )
        files: list[RepositoryFile] = []
        skipped: list[str] = []
        for name in filter(None, names):
            candidate = (repo / name).resolve()
            if name in existing or _should_skip_path(name) or not _is_within(candidate, repo):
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
            if len(files) >= remaining:
                skipped.append(name)
                continue
            files.append(RepositoryFile(path=name, size_bytes=size))
        return tuple(files), skipped


def _is_within(candidate: Path, root: Path) -> bool:
    try:
        candidate.relative_to(root)
        return True
    except ValueError:
        return False


def _git_arguments_are_allowlisted(command: str, arguments: tuple[str, ...]) -> bool:
    if command == "status":
        return arguments == ("--short",)
    if command == "ls-files":
        return arguments in (("-z",), ("--others", "--exclude-standard", "-z"))
    if command == "diff":
        return (
            len(arguments) in (5, 6)
            and arguments[:3] == ("--no-ext-diff", "--no-textconv", "--unified=3")
            and arguments[-1] == "--"
            and all(_is_safe_ref(ref) for ref in arguments[3:-1])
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
