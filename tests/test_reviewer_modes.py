"""Reviewer mode selection, injection, and online-failure isolation contracts."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import httpx
import pytest

from code_review_agent.reviewer import SupplementalReviewResult
from code_review_agent.service import ReviewService, ReviewerConfigurationError
from code_review_agent.settings import Settings


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repository, check=True, capture_output=True)


@pytest.fixture
def review_repository(tmp_path: Path) -> Path:
    repository = tmp_path / "allowed" / "demo"
    repository.mkdir(parents=True)
    _git(repository, "init")
    _git(repository, "config", "user.email", "test@example.invalid")
    _git(repository, "config", "user.name", "Test User")
    (repository / "src").mkdir()
    (repository / "src" / "app.py").write_text("value = 1\n", encoding="utf-8")
    _git(repository, "add", ".")
    _git(repository, "commit", "-m", "initial")
    (repository / "src" / "app.py").write_text("value = eval(user_input)\n", encoding="utf-8")
    return repository


class _FakeReviewer:
    def __init__(self, result: object | None = None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.calls: list[tuple[object, ...]] = []

    def review(self, files):
        self.calls.append(tuple(files))
        if self.error is not None:
            raise self.error
        return self.result


class _FakeSupplement:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs


def _successful_result() -> SupplementalReviewResult:
    return SupplementalReviewResult(
        findings=(),
        succeeded=True,
        latency_ms=12.5,
        model="test-model",
        prompt_tokens=10,
        completion_tokens=5,
        response_findings=0,
    )


def test_offline_mode_never_constructs_or_calls_a_reviewer(monkeypatch, review_repository, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline mode must not perform network calls")

    monkeypatch.setattr(httpx, "post", forbidden)
    settings = Settings(
        allowed_roots=(review_repository.parent,),
        reviewer_mode="offline",
        reviewer_base_url="https://example.invalid/v1",
        reviewer_api_key="server-test-key",
        reviewer_model="test-model",
    )
    service = ReviewService(settings, runtime_root=tmp_path / "runtime")

    assert service.reviewer is None
    result = service.create_review(
        {"kind": "local", "path": str(review_repository)}, mode="changeset"
    )

    assert result["status"] == "completed"
    assert any(item["rule_id"] == "PY001" for item in result["findings"])
    context_event = next(event for event in result["trace"] if event["node"] == "context_collector")
    assert context_event["metadata"]["online_review"] is None


@pytest.mark.parametrize(
    ("base_url", "api_key"),
    [
        (None, None),
        ("https://example.invalid/v1", None),
        (None, "server-test-key"),
    ],
)
def test_online_mode_fails_fast_without_credentials(
    monkeypatch, tmp_path, base_url, api_key
):
    calls: list[object] = []

    def forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("online configuration failure must not call a provider")

    monkeypatch.setattr(httpx, "post", forbidden)
    settings = Settings(
        reviewer_mode="online",
        reviewer_base_url=base_url,
        reviewer_api_key=api_key,
    )

    with pytest.raises(ReviewerConfigurationError, match="CODE_REVIEW_REVIEWER_BASE_URL") as error:
        ReviewService(settings, runtime_root=tmp_path / "runtime")

    assert "CODE_REVIEW_REVIEWER_API_KEY" in str(error.value)
    assert calls == []
    assert not (tmp_path / "runtime").exists()


def test_auto_mode_keeps_legacy_construction_rules(monkeypatch, tmp_path):
    monkeypatch.delenv("CODE_REVIEW_REVIEWER_MODE", raising=False)
    assert Settings.from_environment().reviewer_mode == "auto"

    monkeypatch.setattr("code_review_agent.service.OpenAICompatibleSupplement", _FakeSupplement)
    configured = ReviewService(
        Settings(
            reviewer_base_url="https://example.invalid/v1",
            reviewer_api_key="server-test-key",
            reviewer_model="test-model",
            reviewer_timeout_seconds=42.0,
        ),
        runtime_root=tmp_path / "configured",
    )
    assert isinstance(configured.reviewer, _FakeSupplement)
    assert configured.reviewer.kwargs == {
        "base_url": "https://example.invalid/v1",
        "api_key": "server-test-key",
        "model": "test-model",
        "timeout_seconds": 42.0,
    }

    missing = ReviewService(Settings(), runtime_root=tmp_path / "missing")
    partial = ReviewService(
        Settings(reviewer_base_url="https://example.invalid/v1"),
        runtime_root=tmp_path / "partial",
    )
    assert missing.reviewer is None
    assert partial.reviewer is None


@pytest.mark.parametrize("mode", ["auto", "online"])
def test_configured_modes_construct_the_online_reviewer(monkeypatch, tmp_path, mode):
    monkeypatch.setattr("code_review_agent.service.OpenAICompatibleSupplement", _FakeSupplement)
    service = ReviewService(
        Settings(
            reviewer_mode=mode,
            reviewer_base_url="https://example.invalid/v1",
            reviewer_api_key="server-test-key",
        ),
        runtime_root=tmp_path / f"runtime-{mode}",
    )
    assert isinstance(service.reviewer, _FakeSupplement)


def test_injected_reviewer_is_called_even_in_offline_mode(review_repository, tmp_path):
    reviewer = _FakeReviewer(result=_successful_result())
    service = ReviewService(
        Settings(allowed_roots=(review_repository.parent,), reviewer_mode="offline"),
        runtime_root=tmp_path / "runtime",
        reviewer=reviewer,
    )

    result = service.create_review(
        {"kind": "local", "path": str(review_repository)}, mode="changeset"
    )

    assert service.reviewer is reviewer
    assert len(reviewer.calls) == 1
    assert result["status"] == "completed"
    assert any(item["rule_id"] == "PY001" for item in result["findings"])
    context_event = next(event for event in result["trace"] if event["node"] == "context_collector")
    online = context_event["metadata"]["online_review"]
    assert online["status"] == "succeeded"
    assert online["model"] == "test-model"
    assert online["prompt_tokens"] == 10
    assert online["completion_tokens"] == 5
    assert online["response_findings"] == 0


def test_unexpected_reviewer_exception_is_isolated_and_sanitized(review_repository, tmp_path):
    secret = "super-secret-exception-text"
    reviewer = _FakeReviewer(error=RuntimeError(secret))
    service = ReviewService(
        Settings(allowed_roots=(review_repository.parent,), reviewer_mode="offline"),
        runtime_root=tmp_path / "runtime",
        reviewer=reviewer,
    )

    result = service.create_review(
        {"kind": "local", "path": str(review_repository)}, mode="changeset"
    )

    assert len(reviewer.calls) == 1
    assert result["status"] == "completed"
    assert any(item["rule_id"] == "PY001" for item in result["findings"])
    context_event = next(event for event in result["trace"] if event["node"] == "context_collector")
    assert context_event["metadata"]["online_review"] == {
        "status": "failed",
        "error_type": "unexpected_exception",
        "response_findings": 0,
        "accepted_candidates": 0,
    }
    assert secret not in json.dumps(result)
    for path in Path(result["artifact_dir"]).iterdir():
        if path.is_file():
            assert secret not in path.read_text(encoding="utf-8")


def test_invalid_reviewer_mode_is_rejected_clearly(monkeypatch):
    with pytest.raises(ValueError, match="CODE_REVIEW_REVIEWER_MODE"):
        Settings(reviewer_mode="sometimes")

    monkeypatch.setenv("CODE_REVIEW_REVIEWER_MODE", "sometimes")
    with pytest.raises(ValueError, match="CODE_REVIEW_REVIEWER_MODE"):
        Settings.from_environment()

    monkeypatch.setenv("CODE_REVIEW_REVIEWER_MODE", "OFFLINE")
    assert Settings.from_environment().reviewer_mode == "offline"
