from pathlib import Path

from code_review_agent.settings import Settings


def test_environment_runtime_root_is_available_to_default_application(monkeypatch):
    """Ignoring the configured runtime root would place persistent review data unexpectedly."""
    monkeypatch.setenv("CODE_REVIEW_RUNTIME_ROOT", "custom-runtime")

    settings = Settings.from_environment()

    assert settings.runtime_root == Path("custom-runtime")
