from code_review_agent.diff_parser import parse_unified_diff
from code_review_agent.domain import Evidence, Finding, FindingSeverity, RepositoryFile


def test_diff_only_provider_shape_keeps_real_lines_across_multiple_hunks():
    """Collapsing synthetic patch lines would point reviewers at the wrong source lines."""
    from code_review_agent.analyzers import analyze_files

    patch = """diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -8,2 +10,2 @@
 context = 1
+api_key = 'placeholder'
-old = 1
@@ -28,1 +31,2 @@
 context = 2
+console.log('debug')
+    return eval(value)
"""
    file = parse_unified_diff(patch)[0]

    findings = analyze_files((file,), available_test_paths=())
    by_rule = {finding.rule_id: finding for finding in findings}

    assert by_rule["GEN001"].evidence[0].line_start == 11
    assert by_rule["GEN001"].changed_line is True
    assert by_rule["GEN002"].evidence[0].line_start == 32
    assert by_rule["GEN002"].changed_line is True
    assert by_rule["PY001"].line == 33


def test_verifier_rejects_a_candidate_when_any_evidence_item_is_invalid():
    """Checking only primary evidence would accept a finding with a fabricated secondary claim."""
    from code_review_agent.verifier import FindingVerifier

    file = RepositoryFile(path="src/app.py", content="value = 1\n")
    finding = Finding(
        title="Candidate", message="message", severity=FindingSeverity.HIGH,
        evidence=(Evidence("src/app.py", 1, 1, "value = 1"), Evidence("src/app.py", 2, 2, "missing")),
        category="security", confidence=0.9, impact="impact", recommendation="recommendation",
        detector="python_ast", rule_id="PY001", changed_line=True,
    )

    result = FindingVerifier((file,)).verify((finding,))

    assert not result.accepted
    assert result.rejected[0].reason == "evidence line does not exist"


def test_open_rule_requires_with_open_and_recognizes_same_scope_close():
    """Treating any with as protection or ignoring close creates false review findings."""
    from code_review_agent.analyzers import analyze_files

    file = RepositoryFile(
        path="src/files.py",
        content="with lock:\n    leaky = open('leaky.txt')\nhandle = open('safe.txt')\nhandle.close()\nwith open('also-safe.txt') as source:\n    source.read()\n",
    )

    findings = [finding for finding in analyze_files((file,), available_test_paths=()) if finding.rule_id == "PY005"]

    assert [(finding.line, finding.evidence_quote) for finding in findings] == [(2, "leaky = open('leaky.txt')")]


def test_test_gap_uses_available_test_index_before_reporting_gap():
    """A changed source file with an existing corresponding test must not be labelled uncovered."""
    from code_review_agent.analyzers import analyze_files

    file = RepositoryFile(
        path="src/service.py",
        patch="diff --git a/src/service.py b/src/service.py\n--- a/src/service.py\n+++ b/src/service.py\n@@ -1 +1 @@\n-old = 1\n+new = 1\n",
        content="new = 1\n",
    )

    with_available_test = analyze_files((file,), available_test_paths=("tests/test_service.py",))
    proven_absent = analyze_files((file,), available_test_paths=())

    assert not [finding for finding in with_available_test if finding.rule_id == "TEST001"]
    assert [finding for finding in proven_absent if finding.rule_id == "TEST001"]


def test_store_never_persists_bearer_or_known_provider_tokens(tmp_path):
    """Redacting only assignments leaves credentials exposed in free-text review fields."""
    from code_review_agent.store import ReviewStore
    from code_review_agent.verifier import VerificationResult

    secret = "ghp_abcdefghijklmnopqrstuvwxyz1234567890"
    bearer = "Bearer sk-proj-abcdefghijklmnopqrstuvwxyz1234567890"
    finding = Finding(
        title="Token", message=f"Authorization: {bearer}", severity=FindingSeverity.HIGH,
        evidence=(Evidence("src/app.py", 1, 1, secret),), category="security", confidence=0.9,
        impact=secret, recommendation="Remove it", detector="general_heuristic", rule_id="GEN001",
        changed_line=True, patch_preview=bearer,
    )
    store = ReviewStore(tmp_path / "reviews.sqlite")
    review_id = store.create_review(repository="owner/repo", mode="changeset", metadata={"note": bearer})
    finding_id = store.save_verification(review_id, VerificationResult((finding,), ()))[0]
    store.add_draft_comment(review_id, finding_id, f"rotate {secret} and {bearer}")

    database = (tmp_path / "reviews.sqlite").read_bytes().decode("utf-8", "ignore")
    assert secret not in database
    assert bearer not in database


def test_diff_only_python_fallback_reports_explicit_rules_at_real_hunk_lines():
    """Skipping all Python checks for partial hunks would hide unambiguous dangerous additions."""
    from code_review_agent.analyzers import analyze_files

    patch = """diff --git a/src/worker.py b/src/worker.py
--- a/src/worker.py
+++ b/src/worker.py
@@ -40,1 +44,3 @@
 context = 1
+result = eval(payload)
+subprocess.run(command, shell=True)
+except:
"""
    file = parse_unified_diff(patch)[0]

    findings = analyze_files((file,), available_test_paths=())
    by_rule = {finding.rule_id: finding for finding in findings}

    assert by_rule["PY001"].line == 45
    assert by_rule["PY002"].line == 46
    assert by_rule["PY003"].line == 47
    assert all(finding.changed_line for finding in by_rule.values())


def test_store_redacts_known_provider_tokens_but_preserves_normal_evidence(tmp_path):
    """Known provider prefixes are secrets; an ordinary identifier is exact evidence."""
    from code_review_agent.store import ReviewStore
    from code_review_agent.verifier import VerificationResult

    tokens = ("glpat-abcdefghijklmnopqrst", "xox" + "b-" + "0" * 12 + "-" + "a" * 16, "AbcD1234EfGh5678")
    finding = Finding(
        title=tokens[0], message=tokens[1], severity=FindingSeverity.HIGH,
        evidence=(Evidence("src/app.py", 1, 1, tokens[2]),), category="security", confidence=0.9,
        impact=tokens[0], recommendation=tokens[1], detector="general_heuristic", rule_id="GEN001",
        changed_line=True, patch_preview=tokens[2],
    )
    store = ReviewStore(tmp_path / "reviews.sqlite")
    review_id = store.create_review(repository="owner/repo", mode="changeset", metadata={"note": tokens[0]})
    finding_id = store.save_verification(review_id, VerificationResult((finding,), ()))[0]
    store.add_draft_comment(review_id, finding_id, " ".join(tokens))

    contents = (tmp_path / "reviews.sqlite").read_bytes().decode("utf-8", "ignore")
    assert all(token not in contents for token in tokens[:2])
    assert tokens[2] in contents


def test_open_close_must_follow_assignment_without_same_name_rebind():
    """A close before a later rebind cannot prove the later file handle is managed."""
    from code_review_agent.analyzers import analyze_files

    file = RepositoryFile(
        path="src/files.py",
        content="handle = open('first.txt')\nhandle.close()\nhandle = open('second.txt')\n",
    )

    findings = [finding for finding in analyze_files((file,), available_test_paths=()) if finding.rule_id == "PY005"]

    assert [(finding.line, finding.evidence_quote) for finding in findings] == [(3, "handle = open('second.txt')")]


def test_test_gap_requires_an_explicit_available_test_index():
    """Silently treating unknown test availability as no gap makes review coverage ambiguous."""
    from code_review_agent.analyzers import analyze_files
    import pytest

    file = RepositoryFile(path="src/service.py", content="value = 1\n")

    with pytest.raises(ValueError, match="available_test_paths"):
        analyze_files((file,))


def test_diff_only_python_fallback_ignores_comments_and_strings_but_keeps_syntax():
    """Text matching eval in a comment or string would create a fabricated security finding."""
    from code_review_agent.analyzers import analyze_files

    patch = """diff --git a/src/worker.py b/src/worker.py
--- a/src/worker.py
+++ b/src/worker.py
@@ -9,1 +10,4 @@
 context = 1
+# eval(payload)
+message = 'eval(payload)'
+result = eval(payload)
+except Exception as error:
"""
    file = parse_unified_diff(patch)[0]

    findings = analyze_files((file,), available_test_paths=())
    eval_findings = [finding for finding in findings if finding.rule_id == "PY001"]
    broad_findings = [finding for finding in findings if finding.rule_id == "PY003"]

    assert [(finding.line, finding.evidence_quote) for finding in eval_findings] == [(13, "result = eval(payload)")]
    assert [(finding.line, finding.evidence_quote) for finding in broad_findings] == [(14, "except Exception as error:")]


def test_diff_only_open_assignment_uses_later_unconditional_close_before_rebind():
    """Reporting a handle that is deterministically closed in the same hunk is a false positive."""
    from code_review_agent.analyzers import analyze_files

    patch = """diff --git a/src/files.py b/src/files.py
--- a/src/files.py
+++ b/src/files.py
@@ -20,1 +21,2 @@
 context = 1
+handle = open('safe.txt')
+handle.close()
"""
    file = parse_unified_diff(patch)[0]

    findings = analyze_files((file,), available_test_paths=())

    assert not [finding for finding in findings if finding.rule_id == "PY005"]


def test_full_source_conditional_close_does_not_prove_handle_is_closed():
    """A close inside a branch is not an unconditional same-block resource guarantee."""
    from code_review_agent.analyzers import analyze_files

    file = RepositoryFile(
        path="src/files.py",
        content="handle = open('maybe.txt')\nif enabled:\n    handle.close()\n",
    )

    findings = analyze_files((file,), available_test_paths=())

    assert [(finding.line, finding.rule_id) for finding in findings if finding.rule_id == "PY005"] == [(1, "PY005")]


def test_store_preserves_unconfigured_long_identifiers(tmp_path):
    """Entropy alone must not destroy paths, identifiers, or exact evidence."""
    from code_review_agent.store import ReviewStore
    from code_review_agent.verifier import VerificationResult

    tokens = ("0123456789abcdef0123456789abcdef", "lowercaselongcredentialtoken")
    finding = Finding(
        title=tokens[0], message=tokens[1], severity=FindingSeverity.HIGH,
        evidence=(Evidence("src/app.py", 1, 1, tokens[0]),), category="security", confidence=0.9,
        impact=tokens[1], recommendation=tokens[0], detector="general_heuristic", rule_id="GEN001",
        changed_line=True, patch_preview=tokens[1],
    )
    store = ReviewStore(tmp_path / "reviews.sqlite")
    review_id = store.create_review(repository="owner/repo", mode="changeset", metadata={"note": tokens[0]})
    finding_id = store.save_verification(review_id, VerificationResult((finding,), ()))[0]
    store.add_draft_comment(review_id, finding_id, " ".join(tokens))

    contents = (tmp_path / "reviews.sqlite").read_bytes().decode("utf-8", "ignore")
    assert all(token in contents for token in tokens)
