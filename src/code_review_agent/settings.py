"""Server-side configuration for safe source access."""

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    allowed_roots: tuple[Path, ...] = ()
    runtime_root: Path = Path("runtime")
    instance_id: str = "unconfigured"
    github_token: str | None = None
    reviewer_base_url: str | None = None
    reviewer_api_key: str | None = None
    reviewer_model: str = "reviewer"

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
        )
