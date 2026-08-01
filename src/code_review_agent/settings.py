"""Server-side configuration for safe source access."""

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    allowed_roots: tuple[Path, ...] = ()
    github_token: str | None = None

    @classmethod
    def from_environment(cls) -> "Settings":
        roots = tuple(
            Path(value).expanduser()
            for value in os.environ.get("CODE_REVIEW_ALLOWED_ROOTS", "").split(os.pathsep)
            if value
        )
        return cls(
            allowed_roots=roots,
            github_token=os.environ.get("GITHUB_TOKEN") or None,
        )
