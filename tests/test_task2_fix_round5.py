import pytest

from code_review_agent.analyzers import analyze_files
from code_review_agent.diff_parser import parse_unified_diff


def _py005_lines(patch: str) -> list[int]:
    file = parse_unified_diff(patch)[0]
    return [
        finding.line
        for finding in analyze_files((file,), available_test_paths=())
        if finding.rule_id == "PY005"
    ]


@pytest.mark.parametrize(
    "terminator",
    ("return (", "raise (", "break \\", "continue \\"),
    ids=("return", "raise", "break", "continue"),
)
def test_unparseable_hunk_fallback_rejects_close_after_terminator(terminator):
    """An incomplete standalone terminator must not be skipped before a close."""
    patch = (
        "diff --git a/src/files.py b/src/files.py\n"
        "--- a/src/files.py\n"
        "+++ b/src/files.py\n"
        "@@ -0,0 +20,3 @@\n"
        "+    handle = open('data.txt')\n"
        f"+    {terminator}\n"
        "+    handle.close()\n"
    )

    assert _py005_lines(patch) == [20]


def test_unparseable_hunk_fallback_keeps_finding_after_unknown_syntax():
    """Fallback must not use a close beyond syntax it cannot safely classify."""
    patch = """diff --git a/src/files.py b/src/files.py
--- a/src/files.py
+++ b/src/files.py
@@ -0,0 +40,5 @@
+    else:
+        recover()
+    handle = open('data.txt')
+    incomplete = (
+    handle.close()
"""

    assert _py005_lines(patch) == [42]
