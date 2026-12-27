"""Offline tests for the teaching-only bounded agent loop."""

from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
LAB = Path(__file__).resolve().parent
for path in (SRC, LAB):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from agent_loop import MockModel, ReviewAgentLoop  # noqa: E402
from code_review_agent.diff_parser import parse_unified_diff  # noqa: E402
from code_review_agent.domain import RepositoryFile  # noqa: E402


PATCH = """diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -1 +1,2 @@
 old = 1
+value = eval(user_input)
"""


def _files() -> tuple[RepositoryFile, ...]:
    content = "old = 1\nvalue = eval(user_input)\n"
    return tuple(
        RepositoryFile(
            path=file.path,
            patch=file.patch,
            hunks=file.hunks,
            content=content,
        )
        for file in parse_unified_diff(PATCH)
    )


def _valid_payload() -> dict[str, object]:
    return {
        "path": "src/app.py",
        "line": 2,
        "description": "The new eval call executes untrusted input.",
    }


def _submit(findings: list[object]) -> dict[str, object]:
    return {
        "plan": "Submit candidates for the deterministic verifier.",
        "tool": "submit_findings",
        "arguments": {"findings": findings},
    }


def test_successful_plan_tool_observe_submit_loop():
    script = [
        {"plan": "List changed files.", "tool": "list_changed_files", "arguments": {}},
        {
            "plan": "Read the changed file.",
            "tool": "read_changed_file",
            "arguments": {"path": "src/app.py"},
        },
        _submit([_valid_payload()]),
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=6, max_tool_calls=6
    ).run()

    assert result.completed and result.stop_reason == "submitted"
    assert len(result.accepted) == 1
    assert result.accepted[0].rule_id == "LLM001"
    assert result.rejected == ()
    assert result.tool_calls == 3
    event_types = [event["type"] for event in result.trace]
    assert event_types[0] == "plan"
    assert "tool_call" in event_types
    assert "observe" in event_types
    assert "submit" in event_types
    assert event_types[-1] == "verify"


def test_unknown_tool_is_reported_and_loop_can_recover():
    script = [
        {"plan": "Try a tool that is not allowed.", "tool": "delete_repository", "arguments": {}},
        {"plan": "List changed files instead.", "tool": "list_changed_files", "arguments": {}},
        _submit([_valid_payload()]),
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=6, max_tool_calls=6
    ).run()

    errors = [event for event in result.trace if event["type"] == "tool_error"]
    assert errors and errors[0]["error"] == "unknown_tool"
    assert result.completed
    assert len(result.accepted) == 1
    assert result.tool_calls == 3


def test_bad_tool_arguments_are_reported_and_loop_can_recover():
    script = [
        {
            "plan": "Read a file with a bad argument type.",
            "tool": "read_changed_file",
            "arguments": {"path": 123},
        },
        _submit([_valid_payload()]),
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=6, max_tool_calls=6
    ).run()

    errors = [event for event in result.trace if event["type"] == "tool_error"]
    assert errors and errors[0]["error"] == "bad_arguments"
    assert result.completed
    assert len(result.accepted) == 1


def test_max_steps_stops_without_accepting_unsubmitted_candidates():
    script = [
        {"plan": "List files.", "tool": "list_changed_files", "arguments": {}},
        {"plan": "List files again.", "tool": "list_changed_files", "arguments": {}},
        {"plan": "This step must never run.", "tool": "list_changed_files", "arguments": {}},
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=2, max_tool_calls=10
    ).run()

    assert result.stop_reason == "max_steps"
    assert not result.submitted
    assert result.accepted == ()
    assert result.steps == 2
    assert result.tool_calls == 2
    assert result.trace[-1]["type"] == "stop"
    assert result.trace[-1]["reason"] == "max_steps"


def test_max_tool_calls_stops_before_the_next_tool():
    script = [
        {"plan": "List files.", "tool": "list_changed_files", "arguments": {}},
        {"plan": "List files again.", "tool": "list_changed_files", "arguments": {}},
        _submit([_valid_payload()]),
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=5, max_tool_calls=2
    ).run()

    assert result.stop_reason == "max_tool_calls"
    assert not result.submitted
    assert result.tool_calls == 2
    assert result.accepted == ()
    assert any(event["type"] == "limit" for event in result.trace)


def test_verifier_rejects_a_submitted_unchanged_line():
    script = [
        _submit(
            [
                {
                    "path": "src/app.py",
                    "line": 1,
                    "description": "This unchanged line must not be accepted.",
                }
            ]
        )
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=3, max_tool_calls=3
    ).run()

    assert result.completed
    assert result.accepted == ()
    assert len(result.rejected) == 1
    assert result.rejected[0].reason == "supplement evidence is not on a changed line"
    assert result.trace[-1] == {
        "step": 1,
        "type": "verify",
        "accepted": 0,
        "rejected": 1,
    }


def test_duplicate_tool_call_uses_the_cached_observation():
    script = [
        {"plan": "List files.", "tool": "list_changed_files", "arguments": {}},
        {"plan": "Repeat the same call.", "tool": "list_changed_files", "arguments": {}},
        _submit([_valid_payload()]),
    ]
    result = ReviewAgentLoop(
        _files(), MockModel(script), max_steps=5, max_tool_calls=5
    ).run()

    assert result.duplicate_tool_calls == 1
    assert result.completed
    assert len(result.accepted) == 1
    assert result.tool_calls == 3
    duplicates = [
        event for event in result.trace if event.get("duplicate") is True
    ]
    assert duplicates
