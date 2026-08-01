"""Task 3 executable-review contracts (written before the implementation)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from code_review_agent.domain import ReviewMode
from code_review_agent.settings import Settings


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def review_repository(tmp_path: Path) -> Path:
    """A real repository proves the service never needs to execute reviewed code."""
    repo = tmp_path / "allowed" / "demo"
    repo.mkdir(parents=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir()
    (repo / "tests").mkdir()
    (repo / "src" / "app.py").write_text("value = 1\n", encoding="utf-8")
    (repo / "tests" / "test_app.py").write_text("def test_value():\n    assert True\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")
    (repo / "src" / "app.py").write_text("value = eval(user_input)\n", encoding="utf-8")
    return repo


def _service(tmp_path: Path, allowed_root: Path):
    from code_review_agent.service import ReviewService

    return ReviewService(Settings(allowed_roots=(allowed_root,)), runtime_root=tmp_path / "runtime")


def test_service_runs_visible_graph_persists_artifacts_and_uses_complete_test_index(
    review_repository: Path, tmp_path: Path
):
    """Removing a graph stage, safe hydration, or artifacts would lose a review audit trail."""
    service = _service(tmp_path, review_repository.parent)

    result = service.create_review(
        {"kind": "local", "path": str(review_repository)}, mode=ReviewMode.CHANGESET
    )

    assert result["status"] == "completed"
    assert {event["node"] for event in result["trace"]} >= {
        "scope_planner", "context_collector", "correctness", "security",
        "maintainability", "testing", "verifier", "reporter", "run",
    }
    assert any(finding["rule_id"] == "PY001" for finding in result["findings"])
    assert result["available_test_paths"] == ["tests/test_app.py"]
    artifact_dir = Path(result["artifact_dir"])
    assert {path.name for path in artifact_dir.iterdir()} >= {
        "scope.json", "diff.patch", "findings.jsonl", "verifier.json", "draft_review.md",
        "metrics.json", "trace.jsonl", "result.json",
    }
    assert "eval(user_input)" in (artifact_dir / "diff.patch").read_text(encoding="utf-8")


def test_api_exposes_review_sse_lookup_and_422_404_contracts(review_repository: Path, tmp_path: Path):
    """Changing the declared API shape would break a client or hide stream progress."""
    from code_review_agent.api import create_app

    client = TestClient(create_app(_service(tmp_path, review_repository.parent)))
    payload = {"source": {"kind": "local", "path": str(review_repository)}, "mode": "changeset"}

    response = client.post("/reviews", json=payload)
    assert response.status_code == 200
    review_id = response.json()["id"]
    assert client.get(f"/reviews/{review_id}").status_code == 200
    assert client.get(f"/reviews/{review_id}/draft-comments").status_code == 200
    assert client.get(f"/reviews/{review_id}/trace").json()["events"]
    stream = client.post("/reviews/stream", json=payload)
    assert stream.status_code == 200
    assert "event: progress" in stream.text and '"node":"verifier"' in stream.text
    assert client.get("/reviews/99999").status_code == 404
    assert client.post("/reviews", json={"source": {"kind": "local"}}).status_code == 422
    assert client.post("/reviews", json={"source": {"kind": "local", "path": str(review_repository), "token": "nope"}, "mode": "changeset"}).status_code == 422


def test_service_records_a_sanitized_failure_for_unsafe_local_path(tmp_path: Path):
    """Accepting traversal or echoing a token in a failure would expose the host or secret."""
    service = _service(tmp_path, tmp_path / "allowed")

    result = service.create_review(
        {"kind": "local", "path": "../outside?token=super-secret-token-value"},
        mode=ReviewMode.CHANGESET,
    )

    assert result["status"] == "failed"
    assert "super-secret-token-value" not in json.dumps(result)


def test_evaluation_runs_labeled_cases_and_writes_actual_json(tmp_path: Path):
    """Replacing the suite with fabricated metrics would make quality reporting meaningless."""
    from code_review_agent.evaluation import run_evaluation

    output = tmp_path / "evaluation.json"
    report = run_evaluation(output_path=output)

    assert report["case_count"] >= 20
    assert {"python-security", "typescript-security", "prompt-injection", "path-traversal", "github-failure"} <= set(report["labels"])
    assert output.exists()
    assert json.loads(output.read_text(encoding="utf-8"))["metrics"] == report["metrics"]
