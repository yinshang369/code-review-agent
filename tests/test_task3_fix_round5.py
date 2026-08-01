from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from code_review_agent.domain import ReviewMode
from code_review_agent.providers.local_git import LocalGitProvider, MAX_FILE_BYTES
from code_review_agent.settings import Settings


def _git(repository: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=repository, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "round5@example.invalid")
    _git(repo, "config", "user.name", "Round Five")
    (repo / "src").mkdir()
    return repo


def test_oversized_historical_blob_is_rejected_from_metadata_without_git_show(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Removing the metadata gate must make Git show attempt to load the large blob."""
    path = repository / "src" / "large.py"
    path.write_bytes(b"x" * (MAX_FILE_BYTES + 1))
    _git(repository, "add", "src/large.py")
    _git(repository, "commit", "-m", "large blob")
    revision = _git(repository, "rev-parse", "HEAD")
    provider = LocalGitProvider(Settings(allowed_roots=(repository.parent,)))
    real_run = subprocess.run
    commands: list[tuple[str, ...]] = []

    def recording_run(arguments, **kwargs):
        command = tuple(str(item) for item in arguments)
        commands.append(command)
        if len(command) > 1 and command[1] == "show":
            raise AssertionError("oversized historical blobs must never reach git show")
        return real_run(arguments, **kwargs)

    monkeypatch.setattr(subprocess, "run", recording_run)

    assert provider.read_file_at_ref(repository, revision, "src/large.py") is None
    assert ("git", "cat-file", "-t", f"{revision}:src/large.py") in commands
    assert ("git", "cat-file", "-s", f"{revision}:src/large.py") in commands
    assert not any(command[1:2] == ("show",) for command in commands)


def test_historical_git_reads_reject_non_allowlisted_show_arguments(repository: Path) -> None:
    """Leaving historical content reads on a broad show allowlist must fail this test."""
    provider = LocalGitProvider(Settings(allowed_roots=(repository.parent,)))

    with pytest.raises(ValueError, match="allowlisted"):
        provider._run(repository, "show", "--stat", allow_failure=True)


def test_evaluation_records_real_boundary_predictions_and_sse_lifecycle(tmp_path: Path) -> None:
    """Empty boundary predictions or a buffered/non-terminal SSE audit must fail."""
    from code_review_agent.evaluation import run_evaluation

    report = run_evaluation(output_path=tmp_path / "evaluation.json")
    cases = {case["name"]: case for case in report["cases"]}

    for name in ("unsafe-path", "github-read-error", "sse-review-stream"):
        assert cases[name]["predicted"]
        assert cases[name]["passed"] is True
    assert cases["sse-review-stream"]["predicted"] == [{
        "outcome": "completed",
        "status": "completed",
        "status_code": 200,
        "event_order": "progress_before_result",
        "terminal_event": "result",
    }]
    assert len(report["cases"]) >= 20
    assert report["metrics"]["boundary_success_rate"] == 1.0
    assert report["metrics"]["case_pass_rate"] == 1.0
    assert report["task_success"] is True


def test_failed_boundary_prediction_reduces_pass_rate_and_task_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A mismatched hostile-boundary outcome must fail both its case and the task."""
    from code_review_agent import evaluation

    real_boundaries = evaluation._run_boundary_cases

    def failed_boundary(parent: Path):
        results = real_boundaries(parent)
        results["unsafe-path"]["execution"]["status"] = "unexpected"
        return results

    monkeypatch.setattr(evaluation, "_run_boundary_cases", failed_boundary)
    report = evaluation.run_evaluation(output_path=tmp_path / "failed-evaluation.json")
    cases = {case["name"]: case for case in report["cases"]}

    assert cases["unsafe-path"]["passed"] is False
    assert report["metrics"]["boundary_success_rate"] < 1.0
    assert report["metrics"]["case_pass_rate"] < 1.0
    assert report["task_success"] is False
