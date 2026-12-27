"""Server-side configuration for safe source access."""

from dataclasses import dataclass
import os
from pathlib import Path


_REVIEWER_MODES = ("auto", "offline", "online")


@dataclass(frozen=True, slots=True)
class Settings:
    allowed_roots: tuple[Path, ...] = ()
    runtime_root: Path = Path("runtime")
    instance_id: str = "unconfigured"
    github_token: str | None = None
    reviewer_base_url: str | None = None
    reviewer_api_key: str | None = None
    reviewer_model: str = "reviewer"
    reviewer_timeout_seconds: float = 90.0
    reviewer_mode: str = "auto"

    def __post_init__(self) -> None:
        object.__setattr__(self, "reviewer_mode", _normalize_reviewer_mode(self.reviewer_mode))

    @classmethod
    def from_environment(cls) -> "Settings":
        roots = tuple(
            Path(value).expanduser()
            for value in os.environ.get("CODE_REVIEW_ALLOWED_ROOTS", "").split(os.pathsep)
            if value
        )
        return cls(
            allowed_roots=roots,
            runtime_root=Path(os.environ.get("CODE_REVIEW_RUNTIME_ROOT") or "runtime"),
            instance_id=os.environ.get("CODE_REVIEW_INSTANCE_ID") or "unconfigured",
            github_token=os.environ.get("GITHUB_TOKEN") or None,
            reviewer_base_url=os.environ.get("CODE_REVIEW_REVIEWER_BASE_URL") or None,
            reviewer_api_key=os.environ.get("CODE_REVIEW_REVIEWER_API_KEY") or None,
            reviewer_model=os.environ.get("CODE_REVIEW_REVIEWER_MODEL") or "reviewer",
            reviewer_timeout_seconds=_positive_timeout(
                os.environ.get("CODE_REVIEW_REVIEWER_TIMEOUT_SECONDS")
            ),
            reviewer_mode=_normalize_reviewer_mode(
                os.environ.get("CODE_REVIEW_REVIEWER_MODE")
            ),
        )


def _normalize_reviewer_mode(value: str | None) -> str:
    """Validate the explicit reviewer mode while keeping legacy 'auto' the default."""
    mode = (value or "auto").strip().lower()
    if mode not in _REVIEWER_MODES:
        raise ValueError(
            f"Invalid CODE_REVIEW_REVIEWER_MODE {value!r}; "
            f"expected one of: {', '.join(_REVIEWER_MODES)}."
        )
    return mode


def _positive_timeout(value: str | None) -> float:
    """Return a bounded provider timeout without making bad env input fatal."""
    try:
        timeout = float(value) if value else 90.0
    except ValueError:
        return 90.0
    return timeout if 1.0 <= timeout <= 300.0 else 90.0
