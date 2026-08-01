import pytest

from code_review_agent.diff_parser import parse_unified_diff
from code_review_agent.domain import Evidence, Finding, FindingSeverity, RepositoryFile


def _python_findings(file: RepositoryFile):
    from code_review_agent.analyzers import analyze_files

    return [
        finding
        for finding in analyze_files((file,), available_test_paths=())
        if finding.rule_id.startswith("PY")
    ]


def test_diff_only_python_parses_wrapped_hunk_statements_at_real_lines():
    """Returning from a partial function hunk must not hide AST-backed findings."""
    patch = """diff --git a/src/worker.py b/src/worker.py
--- a/src/worker.py
+++ b/src/worker.py
@@ -79,0 +80,7 @@ def risky(value):
+    try:
+        message = "eval(value)"
+        # eval(value)
+        with eval(context):
+            work()
+    except (Exception, ValueError):
+        return eval(value)
"""

    findings = _python_findings(parse_unified_diff(patch)[0])

    assert sorted(
        [
            (finding.rule_id, finding.line, finding.evidence_quote)
            for finding in findings
            if finding.rule_id in {"PY001", "PY003"}
        ],
        key=lambda item: item[1],
    ) == [
        ("PY001", 83, "with eval(context):"),
        ("PY003", 85, "except (Exception, ValueError):"),
        ("PY001", 86, "return eval(value)"),
    ]


@pytest.mark.parametrize(
    "source, expected_line",
    (
        ("def load():\n    handle = open('data.txt')\n    return\n    handle.close()\n", 2),
        ("def load():\n    handle = open('data.txt')\n    raise RuntimeError\n    handle.close()\n", 2),
        ("for item in items:\n    handle = open('data.txt')\n    break\n    handle.close()\n", 2),
        ("for item in items:\n    handle = open('data.txt')\n    continue\n    handle.close()\n", 2),
    ),
    ids=("return", "raise", "break", "continue"),
)
def test_full_source_unreachable_close_does_not_manage_handle(source, expected_line):
    """A same-block close after a straight-line terminator is unreachable."""
    file = RepositoryFile(path="src/files.py", content=source)

    findings = _python_findings(file)

    assert [
        (finding.rule_id, finding.line)
        for finding in findings
        if finding.rule_id == "PY005"
    ] == [("PY005", expected_line)]


@pytest.mark.parametrize(
    "added_lines",
    (
        ("def load():", "    handle = open('data.txt')", "    return", "    handle.close()"),
        ("def load():", "    handle = open('data.txt')", "    raise RuntimeError", "    handle.close()"),
        ("for item in items:", "    handle = open('data.txt')", "    break", "    handle.close()"),
        ("for item in items:", "    handle = open('data.txt')", "    continue", "    handle.close()"),
    ),
    ids=("return", "raise", "break", "continue"),
)
def test_diff_only_unreachable_close_does_not_manage_handle(added_lines):
    """Diff-only cleanup must obey the same straight-line reachability rule."""
    patch = (
        "diff --git a/src/files.py b/src/files.py\n"
        "--- a/src/files.py\n"
        "+++ b/src/files.py\n"
        "@@ -0,0 +20,4 @@\n"
        + "".join(f"+{line}\n" for line in added_lines)
    )

    findings = _python_findings(parse_unified_diff(patch)[0])

    assert [
        (finding.rule_id, finding.line)
        for finding in findings
        if finding.rule_id == "PY005"
    ] == [("PY005", 21)]


def test_store_redacts_token_repository_and_evidence_path_from_sqlite_bytes(tmp_path):
    """Every user-controlled string column must pass through the same redactor."""
    from code_review_agent.store import ReviewStore
    from code_review_agent.verifier import RejectedFinding, VerificationResult

    token = "0123456789abcdef0123456789abcdef"
    finding = Finding(
        title=token,
        message=token,
        severity=FindingSeverity.HIGH,
        evidence=(Evidence(f"src/{token}.py", 1, 1, token),),
        category=token,
        confidence=0.9,
        impact=token,
        recommendation=token,
        detector=token,
        rule_id=token,
        changed_line=True,
        patch_preview=token,
    )
    store = ReviewStore(tmp_path / "reviews.sqlite")
    review_id = store.create_review(
        repository=f"owner/{token}", mode=token, metadata={token: token}
    )
    finding_id = store.save_verification(
        review_id,
        VerificationResult((finding,), (RejectedFinding(finding, token),)),
    )[0]
    store.add_draft_comment(review_id, finding_id, token)
    store.record_event(review_id, token, {token: token})
    store.save_evaluation(review_id, {token: token})

    database = (tmp_path / "reviews.sqlite").read_bytes().decode("utf-8", "ignore")
    assert token not in database
