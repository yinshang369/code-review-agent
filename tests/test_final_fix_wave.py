from __future__ import annotations

import os
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import pytest
from fastapi.testclient import TestClient

from code_review_agent.domain import ReviewMode
from code_review_agent.providers.local_git import LocalGitProvider, LocalRepositoryError
from code_review_agent.providers.local_git import MAX_FILE_BYTES
from code_review_agent.providers.local_git import _run_bounded_process
from code_review_agent.settings import Settings


def _git(repository: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments],
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def local_repository(tmp_path: Path) -> Path:
    repository = tmp_path / "allowed" / "project"
    repository.mkdir(parents=True)
    _git(repository, "init")
    _git(repository, "config", "user.email", "final-fix@example.invalid")
    _git(repository, "config", "user.name", "Final Fix")
    (repository / "src").mkdir()
    (repository / "src" / "app.py").write_text("value = 1\n", encoding="utf-8")
    (repository / "README.md").write_text("review\n", encoding="utf-8")
    _git(repository, "add", ".")
    _git(repository, "commit", "-m", "initial")
    return repository


def _provider(repository: Path) -> LocalGitProvider:
    return LocalGitProvider(
        Settings(
            allowed_roots=(repository.parent,),
            runtime_root=repository.parent / "trusted-runtime",
        )
    )


def test_repository_fsmonitor_configuration_is_never_executed(
    local_repository: Path,
) -> None:
    """Removing the core.fsmonitor override must execute this repository-owned program."""
    marker = local_repository / "fsmonitor-executed.txt"
    hook = local_repository / "malicious-fsmonitor.py"
    hook.write_text(
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('executed', encoding='utf-8')\n",
        encoding="utf-8",
    )
    _git(
        local_repository,
        "config",
        "core.fsmonitor",
        f'"{Path(sys.executable).as_posix()}" "{hook.as_posix()}"',
    )
    (local_repository / "src" / "app.py").write_text("value = 2\n", encoding="utf-8")

    _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)

    assert not marker.exists()


def test_working_tree_snapshot_does_not_refresh_the_git_index(
    local_repository: Path,
) -> None:
    """Dropping GIT_OPTIONAL_LOCKS=0 lets status refresh and rewrite an unchanged index."""
    tracked = local_repository / "README.md"
    index = local_repository / ".git" / "index"
    before = index.stat().st_mtime_ns
    time.sleep(0.02)
    stat = tracked.stat()
    os.utime(tracked, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))

    _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)

    assert index.stat().st_mtime_ns == before


def test_provider_keeps_using_the_git_executable_resolved_at_construction(
    local_repository: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Looking up bare `git` for every call lets a later PATH change replace the executable."""
    assert shutil.which("git")
    provider = _provider(local_repository)
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    if os.name == "nt":
        fake_git = fake_bin / "git.exe"
        shutil.copy2(sys.executable, fake_git)
    else:
        fake_git = fake_bin / "git"
        fake_git.symlink_to(sys.executable)
    monkeypatch.setenv("PATH", str(fake_bin) + os.pathsep + os.environ.get("PATH", ""))

    snapshot = provider.snapshot(local_repository, mode=ReviewMode.MAINTENANCE)

    assert [file.path for file in snapshot.files] == [
        "README.md",
        "src/app.py",
    ]


def test_git_runner_enforces_an_output_byte_cap(local_repository: Path) -> None:
    """Removing the streaming cap must return arbitrarily large Git output."""
    for index in range(20):
        (local_repository / "src" / f"long-file-name-{index:02}.py").write_text(
            "value = 1\n", encoding="utf-8"
        )
    _git(local_repository, "add", "src")
    provider = _provider(local_repository)

    with pytest.raises(LocalRepositoryError, match="output limit"):
        provider._run(local_repository, "ls-files", "-z", max_output_bytes=32)


def test_git_runner_kills_a_command_when_its_timeout_expires(local_repository: Path) -> None:
    """Removing the timeout/kill path must allow an unbounded Git child process."""
    provider = _provider(local_repository)

    with pytest.raises(LocalRepositoryError, match="timed out"):
        provider._run(local_repository, "status", "--short", timeout_seconds=0.0)


def test_git_runner_disables_lazy_fetch(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every Git object read must disable automatic promisor fetching."""
    import code_review_agent.providers.local_git as local_git

    captured: dict[str, str] = {}
    real_runner = local_git._run_bounded_process

    def record(*args, **kwargs):
        captured.update(kwargs["environment"])
        return real_runner(*args, **kwargs)

    monkeypatch.setattr(local_git, "_run_bounded_process", record)
    _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)

    assert captured["GIT_NO_LAZY_FETCH"] == "1"


def test_bounded_process_stops_after_requested_nul_fields(tmp_path: Path) -> None:
    """A record preflight must stop the producer instead of buffering its full output."""
    marker = tmp_path / "producer-finished.txt"
    program = (
        "import sys,time; from pathlib import Path; "
        "[(sys.stdout.buffer.write(f'p{i}\\0'.encode()), sys.stdout.buffer.flush()) "
        "for i in range(200)]; time.sleep(.5); "
        f"Path({str(marker)!r}).write_text('finished', encoding='utf-8')"
    )

    result = _run_bounded_process(
        [sys.executable, "-c", program], cwd=tmp_path,
        environment=dict(os.environ), max_output_bytes=4096, timeout_seconds=5,
        max_stdout_nuls=81,
    )

    assert result.returncode == 0
    assert result.stdout.count(b"\0") == 81
    time.sleep(0.7)
    assert not marker.exists()


def test_sanitizer_preserves_schema_paths_identifiers_and_evidence() -> None:
    """Generic token-like redaction must not corrupt audit schemas or source evidence."""
    from code_review_agent.store import SecretSanitizer

    payload = {
        "token_use": {"input_tokens": 123, "output_tokens": 45},
        "severity_macro_f1": None,
        "line_localization_within_2": None,
        "artifact_dir": "E:/review-runtime/artifacts/12345678901234567890",
        "path": "src/components/AuthorizationTokenDisplay.tsx",
        "identifier": "context_collector_0123456789abcdef",
        "evidence": "const releaseIdentifier = 'abcdefghijklmnop';",
    }

    assert SecretSanitizer().sanitize(payload) == payload


def test_configured_secrets_never_reach_sqlite_or_review_artifacts(
    local_repository: Path, tmp_path: Path
) -> None:
    """Removing configured-secret injection must persist these nonstandard secret values."""
    from code_review_agent.service import ReviewService

    github_secret = "github configured value/with spaces"
    openai_secret = "model configured value:with punctuation"
    source = local_repository / "src" / "app.py"
    source.write_text(
        f"# {github_secret}\n# {openai_secret}\nvalue = eval(user_input)\n",
        encoding="utf-8",
    )
    runtime = tmp_path / "runtime"
    service = ReviewService(
        Settings(
            allowed_roots=(local_repository.parent,),
            github_token=github_secret,
            reviewer_api_key=openai_secret,
        ),
        runtime_root=runtime,
    )

    result = service.create_review(
        {"kind": "local", "path": str(local_repository)},
        mode=ReviewMode.CHANGESET,
    )
    assert result["status"] == "completed", result
    service.store.record_event(
        result["id"],
        "configured-secrets",
        {"github_token": github_secret, "reviewer_api_key": openai_secret},
    )
    artifact_bytes = b"".join(
        path.read_bytes() for path in Path(result["artifact_dir"]).iterdir()
    )
    database_bytes = (runtime / "reviews.sqlite").read_bytes()

    for secret in (github_secret.encode(), openai_secret.encode()):
        assert secret not in artifact_bytes
        assert secret not in database_bytes
    metrics = json.loads(
        (Path(result["artifact_dir"]) / "metrics.json").read_text(encoding="utf-8")
    )
    assert "token_use" in metrics


def test_ordinary_review_quality_metrics_are_null_without_independent_truth(
    local_repository: Path, tmp_path: Path
) -> None:
    """Self-labeling accepted findings as truth must not manufacture perfect quality."""
    from code_review_agent.service import ReviewService

    (local_repository / "src" / "app.py").write_text(
        "value = eval(user_input)\n", encoding="utf-8"
    )
    result = ReviewService(
        Settings(allowed_roots=(local_repository.parent,)),
        runtime_root=tmp_path / "runtime",
    ).create_review(
        {"kind": "local", "path": str(local_repository)},
        mode=ReviewMode.CHANGESET,
    )
    assert result["status"] == "completed", result

    for name in (
        "literal_precision", "literal_recall", "literal_f1",
        "high_severity_recall", "line_localization_within_2",
        "severity_accuracy", "severity_macro_f1", "test_gap_recall",
    ):
        assert result["metrics"][name] is None
    assert result["metrics"]["actionable_rate"] == 1.0
    assert result["metrics"]["token_use"] is None


def test_evaluation_finding_case_requires_exact_count_severity_and_nearby_line() -> None:
    """Subset matching must not let FP, duplicates, severity errors, or distant lines pass."""
    from code_review_agent.evaluation import _finding_case_passes

    expected = [{"rule_id": "PY001", "path": "src/app.py", "line": 10, "severity": "high"}]
    assert _finding_case_passes(expected, [
        {"rule_id": "PY001", "path": "src/app.py", "line": 12, "severity": "high"}
    ])
    assert not _finding_case_passes(expected, [
        {"rule_id": "PY001", "path": "src/app.py", "line": 10, "severity": "medium"}
    ])
    assert not _finding_case_passes(expected, [
        {"rule_id": "PY001", "path": "src/app.py", "line": 13, "severity": "high"}
    ])
    assert not _finding_case_passes(expected, [expected[0], expected[0]])
    assert not _finding_case_passes(expected, [expected[0], {
        "rule_id": "TEST001", "path": "src/app.py", "line": 10, "severity": "medium"
    }])


def test_evaluation_expected_severity_is_literal_not_read_from_production_rules() -> None:
    """Changing a production rule must not silently rewrite the labeled ground truth."""
    from code_review_agent import evaluation
    from code_review_agent.domain import FindingSeverity

    original = evaluation._RULES["PY001"]
    evaluation._RULES["PY001"] = original.__class__(
        original.rule_id, original.category, FindingSeverity.LOW, original.confidence,
        original.title, original.impact, original.recommendation, original.detector,
    )
    try:
        file = evaluation._case_file("src/py-eval.py", "value = eval(user_input)\n")
        assert evaluation._finding_label(
            evaluation._expected_finding("py-eval", file)
        )["severity"] == "high"
    finally:
        evaluation._RULES["PY001"] = original


def test_evaluation_duplicate_case_fails_if_verifier_stops_deduplicating(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reading raw analyzer output must not hide a Verifier deduplication regression."""
    from code_review_agent import evaluation
    from code_review_agent.verifier import VerificationResult

    class NonDeduplicatingVerifier:
        def __init__(self, files):
            self.files = files

        def verify(self, candidates):
            return VerificationResult(tuple(candidates), ())

    monkeypatch.setattr(evaluation, "FindingVerifier", NonDeduplicatingVerifier)
    report = evaluation.run_evaluation(output_path=tmp_path / "duplicates.json")
    case = next(item for item in report["cases"] if item["name"] == "duplicate-verification")

    assert case["passed"] is False
    assert report["task_success"] is False


@pytest.mark.parametrize("payload", [
    {"uncommitted": True, "base_ref": "HEAD", "head_ref": "HEAD"},
    {"uncommitted": False},
    {"uncommitted": False, "base_ref": "HEAD"},
])
def test_api_rejects_ambiguous_local_input_modes(
    local_repository: Path, tmp_path: Path, payload: dict[str, object]
) -> None:
    """Removing model validation must silently ignore either refs or working-tree state."""
    from code_review_agent.api import create_app
    from code_review_agent.service import ReviewService

    service = ReviewService(
        Settings(allowed_roots=(local_repository.parent,)), runtime_root=tmp_path / "runtime"
    )
    response = TestClient(create_app(service)).post("/reviews", json={
        "source": {"kind": "local", "path": str(local_repository)},
        "mode": "changeset",
        **payload,
    })
    assert response.status_code == 422


@pytest.mark.parametrize("mode", ["maintenance", "combined"])
def test_api_and_service_reject_github_non_changeset_modes(
    tmp_path: Path, mode: str
) -> None:
    """GitHub v0.1 must not expose unsupported full-repository review modes."""
    from code_review_agent.api import create_app
    from code_review_agent.service import ReviewService, ReviewRequestError

    service = ReviewService(
        Settings(github_token="server-token"), runtime_root=tmp_path / "runtime"
    )
    source = {"kind": "github", "url": "https://github.com/acme/widgets/pull/42"}
    assert TestClient(create_app(service)).post(
        "/reviews", json={"source": source, "mode": mode, "uncommitted": False}
    ).status_code == 422
    with pytest.raises(ReviewRequestError, match="changeset"):
        service.create_review(source, mode=mode, uncommitted=False)


def test_historical_oversized_deletion_is_checked_on_the_base_side(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checking only the head side must admit a deleted blob larger than the limit."""
    large = local_repository / "src" / "large.py"
    large.write_bytes(b"x" * (MAX_FILE_BYTES + 1))
    _git(local_repository, "add", "src/large.py")
    _git(local_repository, "commit", "-m", "large base")
    base = _git(local_repository, "rev-parse", "HEAD")
    large.unlink()
    _git(local_repository, "add", "src/large.py")
    _git(local_repository, "commit", "-m", "delete large")
    head = _git(local_repository, "rev-parse", "HEAD")
    provider = _provider(local_repository)
    real_run = provider._run
    reads: list[tuple[str, ...]] = []

    def record(repo: Path, command: str, *arguments: str, **kwargs):
        if command in {"show", "cat-file"}:
            reads.append((command, *arguments))
        return real_run(repo, command, *arguments, **kwargs)

    monkeypatch.setattr(provider, "_run", record)
    snapshot = provider.snapshot(
        local_repository, mode=ReviewMode.CHANGESET, base_ref=base, head_ref=head
    )

    assert snapshot.files == ()
    assert "src/large.py" in snapshot.skipped_files
    assert not any(command[0] == "show" for command in reads)


def test_overlong_single_file_diff_is_skipped_without_failing_the_snapshot(
    local_repository: Path,
) -> None:
    """Capturing one full two-megabyte patch must not abort the complete review run."""
    source = local_repository / "src" / "long.py"
    source.write_text("a" * 999_000 + "\n", encoding="utf-8")
    _git(local_repository, "add", "src/long.py")
    _git(local_repository, "commit", "-m", "long base")
    base = _git(local_repository, "rev-parse", "HEAD")
    source.write_text("b" * 999_000 + "\n", encoding="utf-8")
    _git(local_repository, "add", "src/long.py")
    _git(local_repository, "commit", "-m", "long head")
    head = _git(local_repository, "rev-parse", "HEAD")

    snapshot = _provider(local_repository).snapshot(
        local_repository, mode=ReviewMode.CHANGESET, base_ref=base, head_ref=head
    )

    assert snapshot.files == ()
    assert "src/long.py" in snapshot.skipped_files


def test_historical_collection_never_reads_blob_metadata_after_eighty_files(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Applying the file limit after metadata reads must touch the 81st blob."""
    base = _git(local_repository, "rev-parse", "HEAD")
    for index in range(81):
        (local_repository / "src" / f"f{index:03}.py").write_text(
            "value = 1\n", encoding="utf-8"
        )
    _git(local_repository, "add", "src")
    _git(local_repository, "commit", "-m", "eighty one files")
    head = _git(local_repository, "rev-parse", "HEAD")
    provider = _provider(local_repository)
    real_run = provider._run
    reads: list[tuple[str, ...]] = []

    def record(repo: Path, command: str, *arguments: str, **kwargs):
        if command in {"show", "cat-file", "ls-tree"}:
            reads.append((command, *arguments))
        return real_run(repo, command, *arguments, **kwargs)

    monkeypatch.setattr(provider, "_run", record)
    snapshot = provider.snapshot(
        local_repository, mode=ReviewMode.CHANGESET, base_ref=base, head_ref=head
    )

    assert len(snapshot.files) == 80
    assert "src/f080.py" in snapshot.skipped_files
    assert not any("src/f080.py" in argument for call in reads for argument in call)


def test_repository_git_metadata_cannot_escape_the_allowed_repository(
    tmp_path: Path,
) -> None:
    """Accepting a gitfile must let an in-root path expose an out-of-root Git directory."""
    real = tmp_path / "outside" / "real"
    real.mkdir(parents=True)
    _git(real, "init")
    facade = tmp_path / "allowed" / "facade"
    facade.mkdir(parents=True)
    (facade / ".git").write_text(f"gitdir: {real / '.git'}\n", encoding="utf-8")
    provider = LocalGitProvider(Settings(allowed_roots=(facade.parent,)))

    with pytest.raises(LocalRepositoryError, match="Git metadata"):
        provider.snapshot(facade, mode=ReviewMode.CHANGESET)


def test_repository_rejects_external_object_alternates(local_repository: Path) -> None:
    """Git alternates must not make object reads escape the repository boundary."""
    info = local_repository / ".git" / "objects" / "info"
    info.mkdir(exist_ok=True)
    (info / "alternates").write_text("C:/outside/objects\n", encoding="utf-8")

    with pytest.raises(LocalRepositoryError, match="alternates"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


def test_repository_rejects_external_git_config_include(local_repository: Path) -> None:
    """A local include directive must not make Git read arbitrary host configuration."""
    _git(local_repository, "config", "include.path", "C:/outside/config")

    with pytest.raises(LocalRepositoryError, match="include"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("core.worktree", "C:/outside/worktree"),
        ("core.attributesFile", "C:/outside/attributes"),
        ("core.excludesFile", "C:/outside/excludes"),
        ("filter.host.smudge", "marker-command"),
    ],
)
def test_repository_rejects_git_config_that_escapes_or_executes(
    local_repository: Path, key: str, value: str
) -> None:
    """Repository config must not redirect reads or register executable filters."""
    _git(local_repository, "config", key, value)

    with pytest.raises(LocalRepositoryError, match="unsafe Git configuration"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


def test_repository_rejects_commondir_redirection(local_repository: Path) -> None:
    """A regular commondir file can redirect object and reference storage outside."""
    (local_repository / ".git" / "commondir").write_text(
        "C:/outside/common\n", encoding="utf-8"
    )

    with pytest.raises(LocalRepositoryError, match="commondir"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("remote.origin.promisor", "true"),
        ("extensions.partialClone", "origin"),
        ("protocol.ext.allow", "always"),
        ("core.sshCommand", "marker-command"),
        ("remote.origin.uploadpack", "marker-command"),
    ],
)
def test_repository_rejects_lazy_fetch_and_remote_helper_configuration(
    local_repository: Path, key: str, value: str
) -> None:
    """Local object reads must not fetch or launch repository-controlled helpers."""
    _git(local_repository, "config", key, value)

    with pytest.raises(LocalRepositoryError, match="unsafe Git configuration"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


def test_repository_rejects_legacy_dotted_filter_section(local_repository: Path) -> None:
    """Legacy dotted filter sections must not bypass executable-config rejection."""
    config = local_repository / ".git" / "config"
    with config.open("a", encoding="utf-8") as destination:
        destination.write("\n[filter.evil]\n\tclean = marker-command\n")

    with pytest.raises(LocalRepositoryError, match="unsafe Git configuration"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


def test_repository_rejects_worktree_config_source(local_repository: Path) -> None:
    """Git config.worktree is another local config source and is unsupported in v0.1."""
    _git(local_repository, "config", "extensions.worktreeConfig", "true")
    (local_repository / ".git" / "config.worktree").write_text(
        "[filter.evil]\n\tclean = marker-command\n", encoding="utf-8"
    )

    with pytest.raises(LocalRepositoryError, match="worktree configuration"):
        _provider(local_repository).snapshot(local_repository, mode=ReviewMode.CHANGESET)


def test_capacity_counts_skipped_candidates_before_blob_metadata(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Skipped candidates must still consume the first-80 admission budget."""
    base = _git(local_repository, "rev-parse", "HEAD")
    for index in range(80):
        (local_repository / "src" / f"a{index:03}.py").write_bytes(
            b"x" * (MAX_FILE_BYTES + 1)
        )
    (local_repository / "src" / "z081.py").write_text("value = 1\n", encoding="utf-8")
    _git(local_repository, "add", "src")
    _git(local_repository, "commit", "-m", "capacity")
    head = _git(local_repository, "rev-parse", "HEAD")
    provider = _provider(local_repository)
    real_run = provider._run
    reads: list[tuple[str, ...]] = []

    def record(repo: Path, command: str, *arguments: str, **kwargs):
        if command in {"show", "cat-file"}:
            reads.append((command, *arguments))
        return real_run(repo, command, *arguments, **kwargs)

    monkeypatch.setattr(provider, "_run", record)
    snapshot = provider.snapshot(
        local_repository, mode=ReviewMode.CHANGESET, base_ref=base, head_ref=head
    )

    assert snapshot.files == ()
    assert "src/z081.py" in snapshot.skipped_files
    assert not any("src/z081.py" in argument for call in reads for argument in call)


def test_combined_mode_does_not_reuse_capacity_consumed_by_skipped_changes(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Maintenance must not read beyond 80 candidates skipped by the changeset."""
    for index in range(80):
        (local_repository / "src" / f"a{index:03}.py").write_bytes(
            b"x" * (MAX_FILE_BYTES + 1)
        )
    (local_repository / "src" / "z081.py").write_text("value = 1\n", encoding="utf-8")
    _git(local_repository, "add", "src")
    provider = _provider(local_repository)
    real_run = provider._run
    reads: list[tuple[str, ...]] = []

    def record(repo: Path, command: str, *arguments: str, **kwargs):
        if command in {"show", "cat-file"}:
            reads.append((command, *arguments))
        return real_run(repo, command, *arguments, **kwargs)

    monkeypatch.setattr(provider, "_run", record)
    snapshot = provider.snapshot(local_repository, mode=ReviewMode.COMBINED)

    assert snapshot.files == ()
    assert not reads


def test_combined_maintenance_excludes_changed_paths_before_its_budget(
    local_repository: Path
) -> None:
    """Changed files must not consume changeset and maintenance capacity twice."""
    for index in range(40):
        path = local_repository / f"a{index:03}.py"
        path.write_text("value = 1\n", encoding="utf-8")
    for index in range(40):
        path = local_repository / f"z{index:03}.py"
        path.write_text("value = 1\n", encoding="utf-8")
    _git(local_repository, "add", ".")
    _git(local_repository, "commit", "-m", "combined-capacity")
    for index in range(40):
        (local_repository / f"a{index:03}.py").write_text("value = 2\n", encoding="utf-8")

    snapshot = _provider(local_repository).snapshot(
        local_repository, mode=ReviewMode.COMBINED
    )

    paths = {item.path for item in snapshot.files}
    assert {f"a{index:03}.py" for index in range(40)} <= paths
    assert {f"z{index:03}.py" for index in range(38)} <= paths


def test_snapshot_refreshes_isolated_index_before_collection(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A copied index must be refreshed before Git trusts its stat cache."""
    provider = _provider(local_repository)
    real_run = provider._run
    commands: list[tuple[str, ...]] = []

    def record(repo: Path, command: str, *arguments: str, **kwargs):
        commands.append((command, *arguments))
        return real_run(repo, command, *arguments, **kwargs)

    monkeypatch.setattr(provider, "_run", record)
    provider.snapshot(local_repository, mode=ReviewMode.CHANGESET)

    assert ("update-index", "--really-refresh") in commands


def test_combined_maintenance_does_not_revisit_skipped_changed_paths(
    local_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Partially skipped changes must be excluded before maintenance admission."""
    for index in range(20):
        (local_repository / f"a{index:03}.py").write_text("value = 1\n", encoding="utf-8")
    for index in range(60):
        (local_repository / f"z{index:03}.py").write_text("value = 1\n", encoding="utf-8")
    _git(local_repository, "add", ".")
    _git(local_repository, "commit", "-m", "partial-skips")
    for index in range(20):
        (local_repository / f"a{index:03}.py").write_bytes(b"x" * (MAX_FILE_BYTES + 1))
    provider = _provider(local_repository)
    reads: list[str] = []
    real_binary = __import__(
        "code_review_agent.providers.local_git", fromlist=["_is_binary_file"]
    )._is_binary_file

    def record(candidate: Path) -> bool:
        reads.append(candidate.name)
        return real_binary(candidate)

    monkeypatch.setattr("code_review_agent.providers.local_git._is_binary_file", record)
    snapshot = provider.snapshot(local_repository, mode=ReviewMode.COMBINED)

    assert not any(re.fullmatch(r"a\d{3}\.py", name) for name in reads), reads
    assert len([file for file in snapshot.files if file.path.startswith("z")]) == 58


@pytest.mark.skipif(os.name != "nt", reason="Windows process-tree regression")
def test_timeout_terminates_descendant_processes(tmp_path: Path) -> None:
    """Killing only the immediate process must let its child write after timeout."""
    marker = tmp_path / "child-survived.txt"
    child = (
        "import time; from pathlib import Path; time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('survived', encoding='utf-8')"
    )
    parent = (
        "import subprocess, sys, time; "
        f"subprocess.Popen([sys.executable, '-c', {child!r}]); time.sleep(10)"
    )

    with pytest.raises(LocalRepositoryError, match="timed out"):
        _run_bounded_process(
            [sys.executable, "-c", parent], cwd=tmp_path,
            environment=dict(os.environ), max_output_bytes=1024, timeout_seconds=0.1,
        )
    time.sleep(1.0)
    assert not marker.exists()


@pytest.mark.skipif(os.name == "nt", reason="POSIX process-group regression")
def test_parent_exit_with_descendant_holding_pipes_is_terminated(tmp_path: Path) -> None:
    """An exited group leader must not let a pipe-holding descendant survive."""
    marker = tmp_path / "posix-child-survived.txt"
    child = (
        "import time; from pathlib import Path; time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('survived', encoding='utf-8')"
    )
    parent = (
        "import subprocess, sys; "
        f"subprocess.Popen([sys.executable, '-c', {child!r}])"
    )

    with pytest.raises(LocalRepositoryError, match="timed out"):
        _run_bounded_process(
            [sys.executable, "-c", parent], cwd=tmp_path,
            environment=dict(os.environ), max_output_bytes=1024, timeout_seconds=0.1,
        )
    time.sleep(1.0)
    assert not marker.exists()


def test_service_rejects_github_local_options_even_without_api(tmp_path: Path) -> None:
    """A direct caller must not smuggle local working-tree state into GitHub review."""
    from code_review_agent.service import ReviewRequestError, ReviewService

    service = ReviewService(Settings(github_token="server-token"), runtime_root=tmp_path / "runtime")
    with pytest.raises(ReviewRequestError, match="local Git options"):
        service.create_review(
            {"kind": "github", "url": "https://github.com/acme/widgets/pull/42"},
            mode=ReviewMode.CHANGESET, uncommitted=True,
        )
