from pathlib import Path
import subprocess
import sys

from code_review_agent.settings import Settings


def test_environment_runtime_root_is_available_to_default_application(monkeypatch):
    """Ignoring the configured runtime root would place persistent review data unexpectedly."""
    monkeypatch.setenv("CODE_REVIEW_RUNTIME_ROOT", "custom-runtime")

    settings = Settings.from_environment()

    assert settings.runtime_root == Path("custom-runtime")


def test_environment_configures_online_reviewer_timeout(monkeypatch):
    """A fixed short timeout would silently discard slower structured model responses."""
    monkeypatch.setenv("CODE_REVIEW_REVIEWER_TIMEOUT_SECONDS", "90")

    settings = Settings.from_environment()

    assert settings.reviewer_timeout_seconds == 90.0


def test_health_reports_configured_instance_id(monkeypatch, tmp_path: Path):
    """A health response without this process's ID could let an old server impersonate a fresh start."""
    from fastapi.testclient import TestClient

    from code_review_agent.api import create_app

    monkeypatch.setenv("CODE_REVIEW_INSTANCE_ID", "fresh-instance-123")
    monkeypatch.setenv("CODE_REVIEW_RUNTIME_ROOT", str(tmp_path / "runtime"))

    response = TestClient(create_app()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "instance_id": "fresh-instance-123"}


def test_cli_review_uses_configured_runtime_root(monkeypatch, tmp_path: Path):
    """Dropping runtime_root from the CLI service would split CLI and API review records."""
    from code_review_agent.__main__ import main

    allowed = tmp_path / "allowed"
    repository = allowed / "demo"
    repository.mkdir(parents=True)
    subprocess.run(["git", "init"], cwd=repository, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=repository, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repository, check=True)
    (repository / "app.py").write_text("value = eval(user_input)\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repository, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repository, check=True, capture_output=True)
    (repository / "app.py").write_text("value = eval(user_input)\n# changed\n", encoding="utf-8")
    runtime = tmp_path / "cli-runtime"
    monkeypatch.setenv("CODE_REVIEW_ALLOWED_ROOTS", str(allowed))
    monkeypatch.setenv("CODE_REVIEW_RUNTIME_ROOT", str(runtime))
    monkeypatch.setattr(sys, "argv", ["code-review-agent", "review", "local", str(repository)])

    assert main() == 0
    assert (runtime / "reviews.sqlite").is_file()
    assert any((runtime / "artifacts").iterdir())
