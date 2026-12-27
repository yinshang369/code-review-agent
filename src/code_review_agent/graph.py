"""Visible, deterministic LangGraph workflow for source-only reviews."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .analyzers import analyze_files
from .domain import Finding, RepositorySnapshot
from .verifier import FindingVerifier, VerificationResult


TraceCallback = Callable[[dict[str, Any]], None]


class _WorkflowState(TypedDict, total=False):
    snapshot: RepositorySnapshot
    available_test_paths: tuple[str, ...]
    test_index_complete: bool
    focus_categories: tuple[str, ...]
    candidates: tuple[Finding, ...]
    specialist_findings: tuple[Finding, ...]
    verification: VerificationResult
    summary: str
    draft_comments: tuple[dict[str, Any], ...]
    trace: list[dict[str, Any]]
    callback: TraceCallback | None


@dataclass(frozen=True, slots=True)
class GraphRun:
    """Complete deterministic graph output, suitable for audit persistence."""

    candidates: tuple[Finding, ...]
    verification: VerificationResult
    summary: str
    draft_comments: tuple[dict[str, Any], ...]
    trace: tuple[dict[str, Any], ...]


class ReviewGraph:
    """A serial, named LangGraph workflow; rules and verifier are always authoritative."""

    def __init__(self, supplemental_reviewer: Any | None = None) -> None:
        self._supplemental_reviewer = supplemental_reviewer
        workflow = StateGraph(_WorkflowState)
        workflow.add_node("scope_planner", self._scope_planner)
        workflow.add_node("context_collector", self._context_collector)
        workflow.add_node("correctness", self._specialist("correctness", {"reliability", "configuration", "llm_supplement"}))
        workflow.add_node("security", self._specialist("security", {"security"}))
        workflow.add_node("maintainability", self._specialist("maintainability", {"maintainability"}))
        workflow.add_node("testing", self._specialist("testing", {"testing"}))
        workflow.add_node("verifier", self._verifier)
        workflow.add_node("reporter", self._reporter)
        workflow.add_edge(START, "scope_planner")
        workflow.add_edge("scope_planner", "context_collector")
        workflow.add_edge("context_collector", "correctness")
        workflow.add_edge("correctness", "security")
        workflow.add_edge("security", "maintainability")
        workflow.add_edge("maintainability", "testing")
        workflow.add_edge("testing", "verifier")
        workflow.add_edge("verifier", "reporter")
        workflow.add_edge("reporter", END)
        self._compiled = workflow.compile()

    def run(
        self,
        snapshot: RepositorySnapshot,
        *,
        available_test_paths: Iterable[str],
        test_index_complete: bool = True,
        focus_categories: Iterable[str] = ("correctness", "security", "maintainability", "testing"),
        on_event: TraceCallback | None = None,
    ) -> GraphRun:
        trace: list[dict[str, Any]] = []
        initial: _WorkflowState = {
            "snapshot": snapshot,
            "available_test_paths": tuple(sorted(set(available_test_paths))),
            "test_index_complete": test_index_complete,
            "focus_categories": tuple(focus_categories) or ("correctness", "security", "maintainability", "testing"),
            "specialist_findings": (),
            "trace": trace,
            "callback": on_event,
        }
        self._emit(initial, "run", "in_progress")
        completed = self._compiled.invoke(initial)
        self._emit(completed, "run", "completed")
        return GraphRun(
            candidates=completed.get("candidates", ()),
            verification=completed["verification"],
            summary=completed["summary"],
            draft_comments=completed["draft_comments"],
            trace=tuple(completed["trace"]),
        )

    def _scope_planner(self, state: _WorkflowState) -> dict[str, Any]:
        self._emit(state, "scope_planner", "completed", file_count=len(state["snapshot"].files))
        return {}

    def _context_collector(self, state: _WorkflowState) -> dict[str, Any]:
        candidates = analyze_files(
            state["snapshot"].files,
            available_test_paths=state["available_test_paths"],
            test_index_complete=state["test_index_complete"],
            focus_categories=state["focus_categories"],
        )
        online_metadata: dict[str, Any] | None = None
        if self._supplemental_reviewer is not None:
            # Online suggestions are candidates only; the deterministic verifier retains final authority.
            try:
                online_result = self._supplemental_reviewer.review(state["snapshot"].files)
                if hasattr(online_result, "findings"):
                    online_findings = tuple(online_result.findings)
                    online_metadata = dict(online_result.metadata)
                else:
                    # Preserve compatibility with simple injected reviewers used by integrations.
                    online_findings = tuple(online_result)
                candidates += online_findings
            except Exception:
                # Never persist the raw exception text: provider errors can contain credentials.
                # Deterministic candidates remain authoritative and continue to the verifier.
                online_metadata = {
                    "status": "failed",
                    "error_type": "unexpected_exception",
                    "response_findings": 0,
                    "accepted_candidates": 0,
                }
        self._emit(
            state,
            "context_collector",
            "completed",
            file_count=len(state["snapshot"].files),
            online_review=online_metadata,
        )
        return {"candidates": candidates}

    def _specialist(self, name: str, categories: set[str]) -> Callable[[_WorkflowState], dict[str, Any]]:
        def node(state: _WorkflowState) -> dict[str, Any]:
            selected = tuple(item for item in state.get("candidates", ()) if name in state["focus_categories"] and item.category in categories)
            combined = state.get("specialist_findings", ()) + selected
            self._emit(state, name, "completed", finding_count=len(selected))
            return {"specialist_findings": combined}

        return node

    def _verifier(self, state: _WorkflowState) -> dict[str, Any]:
        result = FindingVerifier(state["snapshot"].files).verify(state.get("specialist_findings", ()))
        self._emit(state, "verifier", "completed", accepted=len(result.accepted), rejected=len(result.rejected))
        return {"verification": result}

    def _reporter(self, state: _WorkflowState) -> dict[str, Any]:
        verified = state["verification"].accepted
        counts = Counter(item.severity.value for item in verified)
        maintenance_debt = sum(item.category == "maintainability" for item in verified)
        summary = (
            f"## Code review summary\n\n"
            f"{len(verified)} verified finding(s): "
            + ", ".join(f"{severity}={counts.get(severity, 0)}" for severity in ("critical", "high", "medium", "low", "info"))
            + f". Maintenance debt: {maintenance_debt}.\n\n"
            + "Draft comments below are copy-only; this workflow never publishes comments or applies fixes.\n"
        )
        comments = tuple(
            {
                "path": finding.path,
                "line": finding.line,
                "body": f"**{finding.severity.value.upper()} — {finding.title}**\n\n{finding.message}\n\nRecommendation: {finding.recommendation}",
                "rule_id": finding.rule_id,
            }
            for finding in verified
        )
        self._emit(state, "reporter", "completed", finding_count=len(verified))
        return {"summary": summary, "draft_comments": comments}

    @staticmethod
    def _emit(state: _WorkflowState, node: str, status: str, **metadata: Any) -> None:
        next_node = {
            "scope_planner": "context_collector",
            "context_collector": "correctness",
            "correctness": "security",
            "security": "maintainability",
            "maintainability": "testing",
            "testing": "verifier",
            "verifier": "reporter",
            "reporter": "end",
        }.get(node, "end")
        if node == "run" and status == "in_progress":
            next_node = "scope_planner"
        event = {
            "sequence": len(state["trace"]) + 1,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "node": node,
            "status": status,
            "metadata": metadata,
            "state_keys": sorted(key for key in state if key not in {"callback", "trace"}),
            "next_node": next_node,
        }
        state["trace"].append(event)
        callback = state.get("callback")
        if callback is not None:
            callback(event)
