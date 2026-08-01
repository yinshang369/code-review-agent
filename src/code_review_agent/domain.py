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


@dataclass(frozen=True, slots=True)
class RepositorySnapshot:
    source: LocalSource | GitHubPullRequestSource
    mode: ReviewMode
    files: tuple[RepositoryFile, ...]
    repository: str
    base_ref: str | None = None
    head_ref: str | None = None
    skipped_files: tuple[str, ...] = ()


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


@dataclass(frozen=True, slots=True)
class ReviewScope:
    mode: ReviewMode
    include_paths: tuple[str, ...] = ()
    exclude_paths: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    status: ReviewStatus
    message: str
    completed: int = 0
    total: int = 0
    metadata: dict[str, str] = field(default_factory=dict)
