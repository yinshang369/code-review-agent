"""A small, bounded plan -> tool -> observe -> submit loop for teaching.

This module is intentionally outside the production package. It is a reference
implementation, not a production reviewer: production code must not import it.
The deterministic FindingVerifier still decides what is accepted.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
import json
from typing import Any

from code_review_agent.domain import Evidence, Finding, FindingSeverity, RepositoryFile
from code_review_agent.verifier import FindingVerifier, RejectedFinding


LLM_RULE_ID = "LLM001"
LLM_DETECTOR = "openai_compatible_supplement"
ALLOWED_TOOLS = frozenset(
    {"list_changed_files", "read_changed_file", "submit_findings"}
)


class ToolError(Exception):
    """A controlled tool failure that can be shown back to the model."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class AgentLoopResult:
    accepted: tuple[Finding, ...]
    rejected: tuple[RejectedFinding, ...]
    trace: tuple[dict[str, Any], ...]
    steps: int
    tool_calls: int
    duplicate_tool_calls: int
    stop_reason: str
    submitted: bool

    @property
    def completed(self) -> bool:
        return self.stop_reason == "submitted"


class MockModel:
    """Return a deterministic script of turns; each turn may call one tool."""

    def __init__(self, script: Sequence[Mapping[str, Any]]) -> None:
        self._script = [deepcopy(dict(turn)) for turn in script]
        self._index = 0

    def next_action(
        self, *, step: int, observation: Mapping[str, Any] | None
    ) -> dict[str, Any]:
        del step, observation
        if self._index >= len(self._script):
            return {"plan": "The script has no more steps.", "tool": None, "arguments": {}}
        action = self._script[self._index]
        self._index += 1
        return action


class ReviewAgentLoop:
    """Run a bounded model/tool loop and verify the final submitted candidates.

    ``max_tool_calls`` counts every attempted tool invocation, including unknown
    tools, bad arguments, duplicates, and the terminal submit_findings call.
    """

    def __init__(
        self,
        files: Sequence[RepositoryFile],
        model: MockModel,
        *,
        max_steps: int = 6,
        max_tool_calls: int = 6,
    ) -> None:
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        if max_tool_calls < 1:
            raise ValueError("max_tool_calls must be at least 1")
        self._files = {file.path: file for file in files}
        self._model = model
        self._max_steps = max_steps
        self._max_tool_calls = max_tool_calls

    def run(self) -> AgentLoopResult:
        trace: list[dict[str, Any]] = []
        accepted: tuple[Finding, ...] = ()
        rejected: tuple[RejectedFinding, ...] = ()
        candidates: list[Finding] | None = None
        cache: dict[str, Any] = {}
        last_observation: dict[str, Any] | None = None
        steps = 0
        tool_calls = 0
        duplicate_tool_calls = 0
        stop_reason = "max_steps"
        submitted = False

        for step in range(1, self._max_steps + 1):
            steps = step
            action = self._model.next_action(step=step, observation=last_observation)
            plan = action.get("plan")
            if not isinstance(plan, str) or not plan.strip():
                plan = "(no plan provided)"
            trace.append({"step": step, "type": "plan", "plan": plan})

            tool = action.get("tool")
            if tool is None:
                stop_reason = "no_tool"
                break
            if tool_calls >= self._max_tool_calls:
                trace.append(
                    {
                        "step": step,
                        "type": "limit",
                        "reason": "max_tool_calls",
                        "tool": str(tool),
                    }
                )
                stop_reason = "max_tool_calls"
                break

            tool_calls += 1
            if not isinstance(tool, str) or tool not in ALLOWED_TOOLS:
                trace.append(
                    {"step": step, "type": "tool_error", "tool": str(tool), "error": "unknown_tool"}
                )
                last_observation = {
                    "ok": False,
                    "tool": str(tool),
                    "error": "unknown_tool",
                }
                continue

            arguments = action.get("arguments", {})
            signature = _signature(tool, arguments)
            if signature is not None and signature in cache:
                duplicate_tool_calls += 1
                trace.append(
                    {
                        "step": step,
                        "type": "tool_call",
                        "tool": tool,
                        "arguments": arguments,
                        "duplicate": True,
                    }
                )
                trace.append(
                    {
                        "step": step,
                        "type": "observe",
                        "tool": tool,
                        "observation": cache[signature],
                        "duplicate": True,
                    }
                )
                last_observation = {
                    "ok": True,
                    "tool": tool,
                    "result": cache[signature],
                    "duplicate": True,
                }
                continue

            trace.append(
                {"step": step, "type": "tool_call", "tool": tool, "arguments": arguments}
            )
            try:
                result = self._execute_tool(tool, arguments)
            except ToolError as error:
                trace.append(
                    {
                        "step": step,
                        "type": "tool_error",
                        "tool": tool,
                        "error": error.code,
                        "message": error.message,
                    }
                )
                last_observation = {
                    "ok": False,
                    "tool": tool,
                    "error": error.code,
                    "message": error.message,
                }
                continue

            if tool == "submit_findings":
                candidates = result
                submitted = True
                stop_reason = "submitted"
                trace.append(
                    {
                        "step": step,
                        "type": "submit",
                        "tool": tool,
                        "candidate_count": len(candidates),
                    }
                )
                break

            if signature is not None:
                cache[signature] = result
            trace.append(
                {
                    "step": step,
                    "type": "observe",
                    "tool": tool,
                    "observation": result,
                }
            )
            last_observation = {"ok": True, "tool": tool, "result": result}
        else:
            stop_reason = "max_steps"

        if submitted and candidates is not None:
            verification = FindingVerifier(self._files.values()).verify(candidates)
            accepted = verification.accepted
            rejected = verification.rejected
            trace.append(
                {
                    "step": steps,
                    "type": "verify",
                    "accepted": len(accepted),
                    "rejected": len(rejected),
                }
            )
        else:
            trace.append({"step": steps, "type": "stop", "reason": stop_reason})

        return AgentLoopResult(
            accepted=accepted,
            rejected=rejected,
            trace=tuple(trace),
            steps=steps,
            tool_calls=tool_calls,
            duplicate_tool_calls=duplicate_tool_calls,
            stop_reason=stop_reason,
            submitted=submitted,
        )

    def _execute_tool(self, tool: str, arguments: Any) -> Any:
        if not isinstance(arguments, Mapping):
            raise ToolError("bad_arguments", "arguments must be an object")
        args = dict(arguments)

        if tool == "list_changed_files":
            if args:
                raise ToolError("bad_arguments", "list_changed_files takes no arguments")
            return [
                {
                    "path": file.path,
                    "changed_lines": sorted(
                        {
                            line
                            for hunk in file.hunks
                            for line in hunk.added_lines
                        }
                    ),
                }
                for file in self._files.values()
            ]

        if tool == "read_changed_file":
            if set(args) != {"path"} or not isinstance(args.get("path"), str) or not args["path"]:
                raise ToolError(
                    "bad_arguments",
                    "read_changed_file requires exactly one non-empty string 'path'",
                )
            file = self._files.get(args["path"])
            if file is None:
                raise ToolError("bad_arguments", "read_changed_file path is not in the snapshot")
            return {
                "path": file.path,
                "patch": file.patch,
                "content": file.content,
            }

        if tool == "submit_findings":
            if set(args) != {"findings"} or not isinstance(args["findings"], list):
                raise ToolError(
                    "bad_arguments",
                    "submit_findings requires exactly one 'findings' list",
                )
            return [self._to_finding(item) for item in args["findings"]]

        raise ToolError("unknown_tool", "tool is not in the allowlist")

    def _to_finding(self, item: Any) -> Finding:
        if isinstance(item, Finding):
            return item
        if not isinstance(item, Mapping):
            raise ToolError("bad_arguments", "each finding must be an object or Finding")

        path = item.get("path")
        line = item.get("line")
        description = item.get("description")
        if not isinstance(path, str) or not path:
            raise ToolError("bad_arguments", "finding.path must be a non-empty string")
        if not isinstance(line, int) or isinstance(line, bool):
            raise ToolError("bad_arguments", "finding.line must be an integer")
        if not isinstance(description, str) or not description.strip():
            raise ToolError("bad_arguments", "finding.description must be a non-empty string")

        excerpt = ""
        file = self._files.get(path)
        if file is not None and file.content is not None:
            source_lines = file.content.splitlines()
            if 1 <= line <= len(source_lines):
                excerpt = source_lines[line - 1].strip()
        title = item.get("title")
        if not isinstance(title, str) or not title.strip():
            title = "Submitted review observation"
        return Finding(
            title=title.strip(),
            message=description.strip()[:1000],
            severity=FindingSeverity.LOW,
            evidence=(Evidence(path, line, line, excerpt),),
            category="llm_supplement",
            confidence=0.5,
            impact="A reviewer identified a change worth checking.",
            recommendation="Validate the observation against the changed source.",
            detector=LLM_DETECTOR,
            rule_id=LLM_RULE_ID,
            changed_line=True,
        )


def _signature(tool: str, arguments: Any) -> str | None:
    try:
        return json.dumps(
            {"tool": tool, "arguments": arguments},
            sort_keys=True,
            default=str,
        )
    except (TypeError, ValueError):
        return None
