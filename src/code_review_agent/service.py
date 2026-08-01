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
from .store import ReviewStore, sanitize_value


class ReviewRequestError(ValueError):
    """A source request is malformed or cannot be reviewed safely."""


_DEFAULT_FOCUS = tuple(item.value for item in ReviewFocus)
_MAX_DIFF_PREVIEW_CHARS = 120_000


class ReviewService:
    """Runs reviews without executing source, using only provider-approved reads."""

    def __init__(self, settings: Settings, *, runtime_root: Path | str = "runtime", github_transport: httpx.BaseTransport | None = None) -> None:
        self.settings = settings
        self.runtime_root = Path(runtime_root)
        self.runtime_root.mkdir(parents=True, exist_ok=True)
        self.store = ReviewStore(self.runtime_root / "reviews.sqlite")
        self._github_transport = github_transport
        supplement = (
            OpenAICompatibleSupplement(base_url=settings.reviewer_base_url, api_key=settings.reviewer_api_key, model=settings.reviewer_model)
            if settings.reviewer_base_url and settings.reviewer_api_key else None
        )
        self.graph = ReviewGraph(supplement)

    def create_review(
        self,
        source: Mapping[str, Any],
        *,
        mode: ReviewMode | str,
        base_ref: str | None = None,
        head_ref: str | None = None,
        uncommitted: bool = True,
        focus_categories: tuple[ReviewFocus | str, ...] = _DEFAULT_FOCUS,
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        mode = ReviewMode(mode)
        focus_categories = _normalize_focus(focus_categories)
        source_data = dict(source)
        repository = str(source_data.get("path") or source_data.get("url") or "unknown")
        review_id = self.store.create_review(repository=repository, mode=mode.value, metadata={"status": "in_progress"})
        artifact_dir = self.runtime_root / "artifacts" / str(review_id)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        trace: list[dict[str, Any]] = []

        def persist_event(event: dict[str, Any]) -> None:
            safe_event = sanitize_value(event)
            trace.append(safe_event)
            self.store.record_event(review_id, str(safe_event["node"]), safe_event)
            if on_event is not None:
                on_event(safe_event)

        try:
            snapshot = self._snapshot(source_data, mode, base_ref, head_ref, uncommitted)
            snapshot = self._hydrate_local_text(snapshot)
            available_test_paths = self._available_test_paths(snapshot)
            test_index_complete = snapshot.available_paths_complete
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
                run.verification.accepted,
                run.verification.accepted,
                candidate_count=len(run.candidates),
                rejected_count=len(run.verification.rejected),
            ))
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
            return sanitize_value(result)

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
            return sanitize_value(result)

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

    def _snapshot(self, source: Mapping[str, Any], mode: ReviewMode, base_ref: str | None, head_ref: str | None, uncommitted: bool):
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

    def _available_test_paths(self, snapshot) -> tuple[str, ...]:
        if isinstance(snapshot.source, LocalSource):
            root = snapshot.source.path.resolve()
            if snapshot.head_ref:
                return tuple(sorted(path for path in LocalGitProvider(self.settings).list_paths_at_ref(root, snapshot.head_ref) if _is_test_path(path)))
            paths = []
            for candidate in root.rglob("*"):
                if not candidate.is_file() or not _within(candidate.resolve(), root):
                    continue
                relative = candidate.relative_to(root).as_posix()
                if _is_test_path(relative):
                    paths.append(relative)
            return tuple(sorted(paths))
        return tuple(sorted(path for path in (snapshot.available_paths or tuple(file.path for file in snapshot.files)) if _is_test_path(path)))

    def _write_artifacts(self, directory: Path, snapshot, result: dict[str, Any], run) -> None:
        self._write_json(directory / "scope.json", {"repository": snapshot.repository, "mode": snapshot.mode.value, "files": [file.path for file in snapshot.files], "skipped_files": list(snapshot.skipped_files), "test_index_complete": snapshot.available_paths_complete})
        self._write_text(directory / "diff.patch", "\n".join(file.patch for file in snapshot.files))
        self._write_json(directory / "findings.jsonl", result["findings"], lines=True)
        self._write_json(directory / "verifier.json", {"accepted": result["findings"], "rejected": result["rejected"]})
        self._write_text(directory / "draft_review.md", run.summary + "\n".join(f"\n### {item['path']}:{item['line']}\n\n{item['body']}\n" for item in result["draft_comments"]))
        self._write_json(directory / "metrics.json", result["metrics"])
        self._write_json(directory / "trace.jsonl", result["trace"], lines=True)
        self._write_json(directory / "result.json", result)

    @staticmethod
    def _write_json(path: Path, value: Any, *, lines: bool = False) -> None:
        safe = sanitize_value(value)
        with path.open("w", encoding="utf-8") as destination:
            if lines:
                for item in safe:
                    destination.write(json.dumps(item, sort_keys=True, default=str) + "\n")
            else:
                json.dump(safe, destination, sort_keys=True, indent=2, default=str)

    @staticmethod
    def _write_text(path: Path, value: str) -> None:
        path.write_text(sanitize_value(value), encoding="utf-8")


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
