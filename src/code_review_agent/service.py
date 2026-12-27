"""Application service: safe source collection, workflow execution, and audit artifacts."""

from __future__ import annotations

from collections import Counter
from queue import Queue
from threading import Thread
from dataclasses import asdict, replace
import json
from pathlib import Path
from typing import Any, Callable, Mapping

import httpx

from .domain import Finding, LocalSource, RepositoryFile, ReviewFocus, ReviewMode
from .graph import ReviewGraph
from .metrics import calculate_metrics
from .providers import GitHubProvider, LocalGitProvider
from .providers.local_git import MAX_FILE_BYTES
from .reviewer import OpenAICompatibleSupplement
from .settings import Settings
from .store import ReviewStore, SecretSanitizer


class ReviewRequestError(ValueError):
    """A source request is malformed or cannot be reviewed safely."""


class ReviewerConfigurationError(ValueError):
    """An explicit online reviewer mode is missing required server-side configuration."""


_DEFAULT_FOCUS = tuple(item.value for item in ReviewFocus)
_MAX_DIFF_PREVIEW_CHARS = 120_000


class ReviewService:
    """Runs reviews without executing source, using only provider-approved reads."""

    def __init__(
        self,
        settings: Settings,
        *,
        runtime_root: Path | str = "runtime",
        github_transport: httpx.BaseTransport | None = None,
        reviewer: Any | None = None,
    ) -> None:
        self.settings = settings
        self.runtime_root = Path(runtime_root)
        self._github_transport = github_transport
        selected_reviewer = reviewer if reviewer is not None else _build_reviewer(settings)
        self.reviewer = selected_reviewer
        self.runtime_root.mkdir(parents=True, exist_ok=True)
        self.sanitizer = SecretSanitizer(
            tuple(secret for secret in (settings.github_token, settings.reviewer_api_key) if secret)
        )
        self.store = ReviewStore(
            self.runtime_root / "reviews.sqlite", sanitizer=self.sanitizer
        )
        self.graph = ReviewGraph(selected_reviewer)

    def create_review(
        self,
        source: Mapping[str, Any],
        *,
        mode: ReviewMode | str,
        base_ref: str | None = None,
        head_ref: str | None = None,
        uncommitted: bool | None = None,
        focus_categories: tuple[ReviewFocus | str, ...] = _DEFAULT_FOCUS,
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        mode = ReviewMode(mode)
        focus_categories = _normalize_focus(focus_categories)
        source_data = dict(source)
        self._validate_source_contract(source_data, mode, base_ref, head_ref, uncommitted)
        working_tree = (
            True
            if source_data.get("kind") == "local" and uncommitted is None
            else uncommitted
        )
        repository = str(source_data.get("path") or source_data.get("url") or "unknown")
        review_id = self.store.create_review(repository=repository, mode=mode.value, metadata={"status": "in_progress"})
        artifact_dir = self.runtime_root / "artifacts" / str(review_id)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        trace: list[dict[str, Any]] = []

        def persist_event(event: dict[str, Any]) -> None:
            safe_event = self.sanitizer.sanitize(event)
            trace.append(safe_event)
            self.store.record_event(review_id, str(safe_event["node"]), safe_event)
            if on_event is not None:
                on_event(safe_event)

        try:
            snapshot = self._snapshot(source_data, mode, base_ref, head_ref, working_tree)
            snapshot = self._hydrate_local_text(snapshot)
            available_test_paths, test_index_complete = self._available_test_paths(snapshot)
            snapshot = replace(
                snapshot,
                available_paths=available_test_paths,
                available_paths_complete=test_index_complete,
            )
            run = self.graph.run(
                snapshot,
                available_test_paths=available_test_paths,
                test_index_complete=test_index_complete,
                focus_categories=focus_categories,
                on_event=persist_event,
            )
            finding_ids = self.store.save_verification(review_id, run.verification)
            comments = []
            for finding_id, comment in zip(finding_ids, run.draft_comments):
                comment_id = self.store.add_draft_comment(review_id, finding_id, comment["body"], path=comment["path"], line=comment["line"], rule_id=comment["rule_id"])
                comments.append({"id": comment_id, **comment})
            metrics = asdict(calculate_metrics(
                (),
                run.verification.accepted,
                candidate_count=len(run.candidates),
                rejected_count=len(run.verification.rejected),
            ))
            for quality_metric in (
                "literal_precision", "literal_recall", "literal_f1",
                "high_severity_recall", "line_localization_within_2",
                "severity_accuracy", "severity_macro_f1", "test_gap_recall",
            ):
                metrics[quality_metric] = None
            severity_counts = Counter(item.severity.value for item in run.verification.accepted)
            risk_counts = {
                "critical_or_high": severity_counts["critical"] + severity_counts["high"],
                "medium": severity_counts["medium"],
                "low_or_info": severity_counts["low"] + severity_counts["info"],
            }
            self.store.save_evaluation(review_id, metrics)
            result = {
                "id": review_id,
                "status": "completed",
                "repository": snapshot.repository,
                "mode": mode.value,
                "artifact_dir": str(artifact_dir),
                "available_test_paths": list(available_test_paths),
                "test_index_complete": test_index_complete,
                "focus_categories": list(focus_categories),
                "reviewed_file_count": len(snapshot.files),
                "diff_line_count": sum(len(hunk.added_lines) for file in snapshot.files for hunk in file.hunks),
                "diff_preview": _bounded_diff_preview(snapshot.files),
                "summary": run.summary,
                "severity_counts": dict(sorted(severity_counts.items())),
                "risk_counts": risk_counts,
                "risk_files": sorted({item.path for item in run.verification.accepted if item.severity.value in {"critical", "high"}}),
                "maintenance_debt": sum(item.category == "maintainability" for item in run.verification.accepted),
                "findings": [_finding_dict(item) for item in run.verification.accepted],
                "rejected": [{"finding": _finding_dict(item.finding), "reason": item.reason} for item in run.verification.rejected],
                "draft_comments": comments,
                "metrics": metrics,
                "trace": trace,
            }
            self._write_artifacts(artifact_dir, snapshot, result, run)
            self.store.update_review_metadata(review_id, {"status": "completed", "artifact_dir": str(artifact_dir)})
            return self.sanitizer.sanitize(result)

        except Exception as error:
            event = {"sequence": len(trace) + 1, "timestamp": _timestamp(), "node": "run", "status": "failed", "metadata": {"error": str(error)}}
            persist_event(event)
            result = {
                "id": review_id, "status": "failed", "repository": repository, "mode": mode.value,
                "artifact_dir": str(artifact_dir), "error": str(error), "findings": [], "trace": trace,
            }
            self._write_json(artifact_dir / "trace.jsonl", trace, lines=True)
            self._write_json(artifact_dir / "result.json", result)
            self.store.update_review_metadata(review_id, {"status": "failed", "artifact_dir": str(artifact_dir)})
            return self.sanitizer.sanitize(result)

    def stream_review(self, source: Mapping[str, Any], **kwargs: Any):
        """Yield progress as the worker runs, rather than buffering a completed review."""
        queue: Queue[tuple[str, dict[str, Any]]] = Queue()
        def worker() -> None:
            result = self.create_review(source, on_event=lambda event: queue.put(("progress", event)), **kwargs)
            queue.put(("result", result))
        Thread(target=worker, daemon=True).start()
        while True:
            item = queue.get()
            yield item
            if item[0] == "result":
                return

    def get_review(self, review_id: int) -> dict[str, Any]:
        record = self.store.get_review(review_id)
        artifact_dir = record["metadata"].get("artifact_dir")
        if artifact_dir:
            path = Path(artifact_dir) / "result.json"
            if path.is_file():
                return json.loads(path.read_text(encoding="utf-8"))
        return record

    def draft_comments(self, review_id: int) -> list[dict[str, Any]]:
        self.store.get_review(review_id)
        return list(self.store.list_draft_comments(review_id))

    def trace(self, review_id: int) -> list[dict[str, Any]]:
        self.store.get_review(review_id)
        return list(self.store.list_events(review_id))

    def validate_local(self, path: str) -> dict[str, Any]:
        snapshot = LocalGitProvider(self.settings).snapshot(path, mode=ReviewMode.CHANGESET)
        return {"valid": True, "repository": snapshot.repository, "file_count": len(snapshot.files)}

    def _snapshot(
        self, source: Mapping[str, Any], mode: ReviewMode, base_ref: str | None,
        head_ref: str | None, uncommitted: bool | None,
    ):
        kind = source.get("kind")
        if kind == "local":
            path = source.get("path")
            if not isinstance(path, str) or not path:
                raise ReviewRequestError("local source requires a path")
            if not uncommitted and not (base_ref and head_ref):
                raise ReviewRequestError("base_ref and head_ref are required when uncommitted is false")
            return LocalGitProvider(self.settings).snapshot(path, mode=mode, base_ref=base_ref, head_ref=head_ref)
        if kind == "github":
            url = source.get("url")
            if not isinstance(url, str) or not url:
                raise ReviewRequestError("GitHub source requires a pull-request URL")
            if base_ref or head_ref:
                raise ReviewRequestError("GitHub review sources do not accept local Git revisions")
            return GitHubProvider(self.settings, transport=self._github_transport).snapshot(url, mode=mode)
        raise ReviewRequestError("source kind must be local or github")

    @staticmethod
    def _validate_source_contract(
        source: Mapping[str, Any], mode: ReviewMode, base_ref: str | None,
        head_ref: str | None, uncommitted: bool | None,
    ) -> None:
        kind = source.get("kind")
        if kind == "local":
            working_tree = True if uncommitted is None else uncommitted
            if working_tree and (base_ref or head_ref):
                raise ReviewRequestError("working-tree reviews do not accept base/head refs")
            if not working_tree and not (base_ref and head_ref):
                raise ReviewRequestError("historical reviews require both base/head refs")
            return
        if kind == "github":
            if mode is not ReviewMode.CHANGESET:
                raise ReviewRequestError("GitHub sources support changeset mode only")
            if base_ref or head_ref or uncommitted is not None:
                raise ReviewRequestError("GitHub review sources do not accept local Git options")

    def _hydrate_local_text(self, snapshot):
        if not isinstance(snapshot.source, LocalSource):
            return snapshot
        root = snapshot.source.path.resolve()
        provider = LocalGitProvider(self.settings)
        hydrated: list[RepositoryFile] = []
        for file in snapshot.files:
            candidate = (root / file.path).resolve()
            if snapshot.head_ref:
                historical = provider.read_file_at_ref(root, snapshot.head_ref, file.path)
                if historical is not None:
                    hydrated.append(replace(file, content=historical))
                else:
                    hydrated.append(file)
                continue
            if not _within(candidate, root) or not candidate.is_file() or candidate.stat().st_size > MAX_FILE_BYTES:
                hydrated.append(file)
                continue
            try:
                hydrated.append(replace(file, content=candidate.read_text(encoding="utf-8")))
            except UnicodeDecodeError:
                hydrated.append(file)
        return replace(snapshot, files=tuple(hydrated))

    def _available_test_paths(self, snapshot) -> tuple[tuple[str, ...], bool]:
        if isinstance(snapshot.source, LocalSource):
            root = snapshot.source.path.resolve()
            provider = LocalGitProvider(self.settings)
            if snapshot.head_ref:
                paths = provider.list_paths_at_ref(root, snapshot.head_ref, limit=81)
            else:
                paths = provider.list_worktree_paths(root, limit=81)
            complete = len(paths) <= 80
            return tuple(sorted(path for path in paths[:80] if _is_test_path(path))), complete
        paths = snapshot.available_paths or tuple(file.path for file in snapshot.files)
        return (
            tuple(sorted(path for path in paths if _is_test_path(path))),
            snapshot.available_paths_complete,
        )

    def _write_artifacts(self, directory: Path, snapshot, result: dict[str, Any], run) -> None:
        self._write_json(directory / "scope.json", {"repository": snapshot.repository, "mode": snapshot.mode.value, "files": [file.path for file in snapshot.files], "skipped_files": list(snapshot.skipped_files), "test_index_complete": snapshot.available_paths_complete})
        self._write_text(directory / "diff.patch", "\n".join(file.patch for file in snapshot.files))
        self._write_json(directory / "findings.jsonl", result["findings"], lines=True)
        self._write_json(directory / "verifier.json", {"accepted": result["findings"], "rejected": result["rejected"]})
        self._write_text(directory / "draft_review.md", run.summary + "\n".join(f"\n### {item['path']}:{item['line']}\n\n{item['body']}\n" for item in result["draft_comments"]))
        self._write_json(directory / "metrics.json", result["metrics"])
        self._write_json(directory / "trace.jsonl", result["trace"], lines=True)
        self._write_json(directory / "result.json", result)

    def _write_json(self, path: Path, value: Any, *, lines: bool = False) -> None:
        safe = self.sanitizer.sanitize(value)
        with path.open("w", encoding="utf-8") as destination:
            if lines:
                for item in safe:
                    destination.write(json.dumps(item, sort_keys=True, default=str) + "\n")
            else:
                json.dump(safe, destination, sort_keys=True, indent=2, default=str)

    def _write_text(self, path: Path, value: str) -> None:
        path.write_text(self.sanitizer.sanitize(value), encoding="utf-8")


def _finding_dict(finding: Finding) -> dict[str, Any]:
    return {
        "title": finding.title, "message": finding.message, "severity": finding.severity.value,
        "category": finding.category, "confidence": finding.confidence, "impact": finding.impact,
        "recommendation": finding.recommendation, "detector": finding.detector, "rule_id": finding.rule_id,
        "path": finding.path, "line": finding.line, "changed_line": finding.changed_line,
        "evidence": [
            {"path": item.path, "line_start": item.line_start, "line_end": item.line_end, "excerpt": item.excerpt}
            for item in finding.evidence
        ],
        "patch_preview": finding.patch_preview,
    }


def _build_reviewer(settings: Settings) -> Any | None:
    """Build the optional online reviewer according to the explicit server-side mode."""
    configured = bool(settings.reviewer_base_url and settings.reviewer_api_key)
    if settings.reviewer_mode == "offline":
        return None
    if settings.reviewer_mode == "online" and not configured:
        raise ReviewerConfigurationError(
            "CODE_REVIEW_REVIEWER_MODE=online requires both "
            "CODE_REVIEW_REVIEWER_BASE_URL and CODE_REVIEW_REVIEWER_API_KEY; "
            "no reviewer was constructed and no provider call was made."
        )
    if not configured:
        return None
    return OpenAICompatibleSupplement(
        base_url=settings.reviewer_base_url,
        api_key=settings.reviewer_api_key,
        model=settings.reviewer_model,
        timeout_seconds=settings.reviewer_timeout_seconds,
    )


def _normalize_focus(values: tuple[ReviewFocus | str, ...]) -> tuple[str, ...]:
    selected = tuple(dict.fromkeys(str(item.value if isinstance(item, ReviewFocus) else item) for item in values))
    if not selected:
        return _DEFAULT_FOCUS
    if unknown := set(selected) - set(_DEFAULT_FOCUS):
        raise ReviewRequestError(f"unknown focus categories: {', '.join(sorted(unknown))}")
    return selected


def _bounded_diff_preview(files: tuple[RepositoryFile, ...]) -> dict[str, Any]:
    remaining = _MAX_DIFF_PREVIEW_CHARS
    preview: list[dict[str, str]] = []
    truncated = False
    for file in files:
        if remaining <= 0:
            truncated = True
            break
        patch = file.patch
        if len(patch) > remaining:
            patch = patch[:remaining] + "\n… [diff preview truncated]\n"
            truncated = True
        preview.append({"path": file.path, "patch": patch})
        remaining -= len(patch)
    return {"files": preview, "truncated": truncated}


def _is_test_path(path: str) -> bool:
    value = path.replace("\\", "/").casefold()
    name = value.rsplit("/", 1)[-1]
    return "/tests/" in f"/{value}" or "/test/" in f"/{value}" or name.startswith("test_") or name.endswith(("_test.py", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx"))


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _timestamp() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
