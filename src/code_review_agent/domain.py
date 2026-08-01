"""Stable domain contracts shared by source providers and later review stages."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class SourceKind(str, Enum):
    LOCAL = "local"
    GITHUB = "github"


class ReviewMode(str, Enum):
    CHANGESET = "changeset"
    MAINTENANCE = "maintenance"
    COMBINED = "combined"


class ReviewFocus(str, Enum):
    CORRECTNESS = "correctness"
    SECURITY = "security"
    MAINTAINABILITY = "maintainability"
    TESTING = "testing"


class ReviewStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class FindingSeverity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class LocalSource:
    path: Path
    kind: SourceKind = SourceKind.LOCAL


@dataclass(frozen=True, slots=True)
class GitHubPullRequestSource:
    owner: str
    repository: str
    number: int
    url: str
    kind: SourceKind = SourceKind.GITHUB


@dataclass(frozen=True, slots=True)
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    header: str
    added_lines: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class RepositoryFile:
    path: str
    patch: str = ""
    hunks: tuple[Hunk, ...] = ()
    size_bytes: int | None = None
    is_binary: bool = False
    content: str | None = None


@dataclass(frozen=True, slots=True)
class RepositorySnapshot:
    source: LocalSource | GitHubPullRequestSource
    mode: ReviewMode
    files: tuple[RepositoryFile, ...]
    repository: str
    base_ref: str | None = None
    head_ref: str | None = None
    skipped_files: tuple[str, ...] = ()
    available_paths: tuple[str, ...] = ()
    available_paths_complete: bool = True


@dataclass(frozen=True, slots=True)
class Evidence:
    path: str
    line_start: int
    line_end: int
    excerpt: str


@dataclass(frozen=True, slots=True)
class Finding:
    title: str
    message: str
    severity: FindingSeverity
    evidence: tuple[Evidence, ...]
    status: ReviewStatus = ReviewStatus.PENDING
    category: str = "general"
    confidence: float = 0.5
    impact: str = ""
    recommendation: str = ""
    detector: str = ""
    rule_id: str = ""
    changed_line: bool = False
    patch_preview: str | None = None

    @property
    def evidence_quote(self) -> str:
        """Return the primary, user-visible source quote for this finding."""
        return self.evidence[0].excerpt if self.evidence else ""

    @property
    def path(self) -> str:
        """Return the primary evidence path for compact review presentation."""
        return self.evidence[0].path if self.evidence else ""

    @property
    def line(self) -> int:
        """Return the primary evidence line for compact review presentation."""
        return self.evidence[0].line_start if self.evidence else 0


@dataclass(frozen=True, slots=True)
class ReviewScope:
    mode: ReviewMode
    focus_categories: tuple[ReviewFocus, ...] = tuple(ReviewFocus)
    include_paths: tuple[str, ...] = ()
    exclude_paths: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    status: ReviewStatus
    message: str
    completed: int = 0
    total: int = 0
    metadata: dict[str, str] = field(default_factory=dict)
