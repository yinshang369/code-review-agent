"""Small, single-process SQLite audit store for deterministic review results."""

from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path
import re
import sqlite3
from threading import RLock
from typing import Any

from .domain import Finding
from .verifier import VerificationResult


_SECRET_KEYS = ("token", "secret", "password", "authorization", "credential", "api_key", "apikey")
_COUNTABLE_TABLES = {"evidence", "draft_comments", "events", "evaluations"}
_SECRET_ASSIGNMENT = re.compile(
    r"(?P<prefix>\b(?:api[_-]?key|secret|password|token|credential)\b\s*[:=]\s*['\"]?)(?P<value>[^\s'\";,]+)(?P<suffix>['\"]?)",
    re.IGNORECASE,
)
_SECRET_TEXT = re.compile(
    r"(?ix)"
    r"(?:authorization\s*:\s*(?:bearer\s+)?[^\s,;]+)"
    r"|(?:\bbearer\s+[A-Za-z0-9._-]{12,})"
    r"|(?:\bgh[pousr]_[A-Za-z0-9]{20,}\b)"
    r"|(?:\bgithub_pat_[A-Za-z0-9_]{20,}\b)"
    r"|(?:\bglpat-[A-Za-z0-9_-]{16,}\b)"
    r"|(?:\bxox[baprs]-[A-Za-z0-9-]{16,}\b)"
    r"|(?:\bnpm_[A-Za-z0-9]{16,}\b)"
    r"|(?:\bpypi-[A-Za-z0-9_-]{16,}\b)"
    r"|(?:\bAKIA[A-Z0-9]{16}\b)"
    r"|(?:\b[A-Za-z0-9_/-]{16,}\b)"
    r"|(?:\bsk-(?:proj-)?[A-Za-z0-9_-]{16,}\b)"
    r"|(?:\bAIza[A-Za-z0-9_-]{20,}\b)"
    r"|(?:\b[A-Za-z0-9_-]{40,}\b)"
    r"|(?:(?=[A-Za-z0-9_~+./=-]{16,}\b)(?=[A-Za-z0-9_~+./=-]*[a-z])(?=[A-Za-z0-9_~+./=-]*[A-Z])(?=[A-Za-z0-9_~+./=-]*\d)[A-Za-z0-9_~+./=-]{16,})"
)


class ReviewStore:
    """Serializes writes through one connection; this is deliberately not multi-process storage."""

    def __init__(self, database_path: Path | str) -> None:
        self._lock = RLock()
        self._connection = sqlite3.connect(Path(database_path), check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._create_schema()

    def _create_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY, repository TEXT NOT NULL, mode TEXT NOT NULL,
                metadata_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS findings (
                id INTEGER PRIMARY KEY, review_id INTEGER NOT NULL REFERENCES reviews(id),
                title TEXT NOT NULL, message TEXT NOT NULL, severity TEXT NOT NULL,
                category TEXT NOT NULL, confidence REAL NOT NULL, detector TEXT NOT NULL,
                rule_id TEXT NOT NULL, changed_line INTEGER NOT NULL, status TEXT NOT NULL,
                impact TEXT NOT NULL, recommendation TEXT NOT NULL, patch_preview TEXT,
                rejected_reason TEXT
            );
            CREATE TABLE IF NOT EXISTS evidence (
                id INTEGER PRIMARY KEY, finding_id INTEGER NOT NULL REFERENCES findings(id),
                path TEXT NOT NULL, line_start INTEGER NOT NULL, line_end INTEGER NOT NULL, excerpt TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS draft_comments (
                id INTEGER PRIMARY KEY, review_id INTEGER NOT NULL REFERENCES reviews(id),
                finding_id INTEGER NOT NULL REFERENCES findings(id), body TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, review_id INTEGER NOT NULL REFERENCES reviews(id), status TEXT NOT NULL,
                metadata_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS evaluations (
                id INTEGER PRIMARY KEY, review_id INTEGER NOT NULL REFERENCES reviews(id),
                metrics_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        self._connection.commit()

    def create_review(self, *, repository: str, mode: str, metadata: Mapping[str, Any] | None = None) -> int:
        with self._lock:
            cursor = self._connection.execute(
                "INSERT INTO reviews(repository, mode, metadata_json) VALUES (?, ?, ?)",
                (_redact(repository), _redact(mode), _json_without_secrets(metadata or {})),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def save_verification(self, review_id: int, result: VerificationResult) -> tuple[int, ...]:
        with self._lock:
            accepted_ids = tuple(self._save_finding(review_id, finding, None) for finding in result.accepted)
            for rejected in result.rejected:
                self._save_finding(review_id, rejected.finding, rejected.reason)
            self._connection.commit()
            return accepted_ids

    def _save_finding(self, review_id: int, finding: Finding, rejected_reason: str | None) -> int:
        cursor = self._connection.execute(
            """
            INSERT INTO findings(review_id, title, message, severity, category, confidence, detector, rule_id,
                                 changed_line, status, impact, recommendation, patch_preview, rejected_reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                review_id, _redact(finding.title), _redact(finding.message), _redact(finding.severity.value),
                _redact(finding.category), finding.confidence, _redact(finding.detector), _redact(finding.rule_id),
                int(finding.changed_line), _redact(finding.status.value), _redact(finding.impact),
                _redact(finding.recommendation), _redact(finding.patch_preview), _redact(rejected_reason),
            ),
        )
        finding_id = int(cursor.lastrowid)
        self._connection.executemany(
            "INSERT INTO evidence(finding_id, path, line_start, line_end, excerpt) VALUES (?, ?, ?, ?, ?)",
            [
                (finding_id, _redact(item.path), item.line_start, item.line_end, _redact(item.excerpt))
                for item in finding.evidence
            ],
        )
        return finding_id

    def add_draft_comment(self, review_id: int, finding_id: int, body: str) -> int:
        with self._lock:
            cursor = self._connection.execute(
                "INSERT INTO draft_comments(review_id, finding_id, body) VALUES (?, ?, ?)",
                (review_id, finding_id, _redact(body)),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def record_event(self, review_id: int, status: str, metadata: Mapping[str, Any] | None = None) -> int:
        with self._lock:
            cursor = self._connection.execute(
                "INSERT INTO events(review_id, status, metadata_json) VALUES (?, ?, ?)",
                (review_id, _redact(status), _json_without_secrets(metadata or {})),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def save_evaluation(self, review_id: int, metrics: Mapping[str, Any]) -> int:
        with self._lock:
            cursor = self._connection.execute(
                "INSERT INTO evaluations(review_id, metrics_json) VALUES (?, ?)",
                (review_id, _json_without_secrets(metrics)),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def get_review(self, review_id: int) -> dict[str, Any]:
        with self._lock:
            row = self._connection.execute(
                "SELECT id, repository, mode, metadata_json FROM reviews WHERE id = ?", (review_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"review {review_id} does not exist")
        return {"id": row["id"], "repository": row["repository"], "mode": row["mode"], "metadata": json.loads(row["metadata_json"])}

    def list_findings(self, review_id: int) -> tuple[dict[str, Any], ...]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT id, rule_id, severity, rejected_reason FROM findings WHERE review_id = ? ORDER BY id", (review_id,)
            ).fetchall()
        return tuple(dict(row) for row in rows)

    def count_records(self, table: str, review_id: int) -> int:
        if table not in _COUNTABLE_TABLES:
            raise ValueError("table is not countable")
        with self._lock:
            if table == "evidence":
                query = "SELECT COUNT(*) FROM evidence JOIN findings ON findings.id = evidence.finding_id WHERE findings.review_id = ?"
            else:
                query = f"SELECT COUNT(*) FROM {table} WHERE review_id = ?"
            return int(self._connection.execute(query, (review_id,)).fetchone()[0])


def _json_without_secrets(value: Mapping[str, Any]) -> str:
    return json.dumps(_without_secrets(value), sort_keys=True, separators=(",", ":"), default=str)


def _without_secrets(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            _redact(str(key)): _without_secrets(item)
            for key, item in value.items()
            if not any(term in str(key).casefold() for term in _SECRET_KEYS)
        }
    if isinstance(value, list | tuple):
        return [_without_secrets(item) for item in value]
    return _redact(value) if isinstance(value, str) else value


def _redact(value: str | None) -> str | None:
    if value is None:
        return None
    assigned = _SECRET_ASSIGNMENT.sub(r"\g<prefix>[redacted]\g<suffix>", value)
    return _SECRET_TEXT.sub("[redacted]", assigned)
