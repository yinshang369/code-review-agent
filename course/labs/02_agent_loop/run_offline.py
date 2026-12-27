"""Run the bounded teaching loop offline with a scripted MockModel."""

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


def fixture_files() -> tuple[RepositoryFile, ...]:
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


def main() -> int:
    script = [
        {
            "plan": "List the changed files before reading anything.",
            "tool": "list_changed_files",
            "arguments": {},
        },
        {
            "plan": "Read the changed file that looks relevant.",
            "tool": "read_changed_file",
            "arguments": {"path": "src/app.py"},
        },
        {
            "plan": "Submit one valid candidate and one unchanged-line candidate.",
            "tool": "submit_findings",
            "arguments": {
                "findings": [
                    {
                        "path": "src/app.py",
                        "line": 2,
                        "description": "The new eval call executes untrusted input.",
                    },
                    {
                        "path": "src/app.py",
                        "line": 1,
                        "description": "This line was not changed and must be rejected.",
                    },
                ]
            },
        },
    ]
    result = ReviewAgentLoop(
        fixture_files(),
        MockModel(script),
        max_steps=6,
        max_tool_calls=6,
    ).run()

    print("== Lab 02: bounded plan -> tool -> observe -> submit ==")
    print(f"stop_reason: {result.stop_reason}")
    print(f"steps: {result.steps}, tool_calls: {result.tool_calls}")
    print(f"accepted: {len(result.accepted)}, rejected: {len(result.rejected)}")
    for finding in result.accepted:
        print(f"  accepted: {finding.rule_id} {finding.path}:{finding.line}")
    for rejected in result.rejected:
        print(
            f"  rejected: {rejected.finding.path}:{rejected.finding.line} "
            f"({rejected.reason})"
        )
    print("trace types: " + " -> ".join(event["type"] for event in result.trace))
    return 0 if result.completed and len(result.accepted) == 1 and len(result.rejected) == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
