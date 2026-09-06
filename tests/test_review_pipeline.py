from code_review_agent.domain import Evidence, Finding, FindingSeverity, RepositoryFile


def changed_file(path: str, content: str) -> RepositoryFile:
    lines = content.splitlines()
    patch = (
        f"diff --git a/{path} b/{path}\n--- /dev/null\n+++ b/{path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        + "".join(f"+{line}\n" for line in lines)
    )
    return RepositoryFile(path=path, patch=patch, content=content)


def candidate(
    rule_id: str,
    file: RepositoryFile,
    line: int,
    *,
    excerpt: str | None = None,
    severity: FindingSeverity = FindingSeverity.LOW,
    confidence: float = 0.2,
    recommendation: str = "Use a safe alternative.",
) -> Finding:
    line_text = excerpt if excerpt is not None else file.content.splitlines()[line - 1]
    return Finding(
        title="Candidate",
        message="A reviewable problem was detected.",
        severity=severity,
        evidence=(Evidence(file.path, line, line, line_text),),
        category="security",
        confidence=confidence,
        impact="This can harm users.",
        recommendation=recommendation,
        detector="deterministic",
        rule_id=rule_id,
        changed_line=True,
    )


def test_repository_file_preserves_optional_source_text_for_static_analysis():
    """Removing supplied source text would prevent AST analyzers from inspecting it."""
    source = "value = eval(user_input)\n"

    file = RepositoryFile(path="src/app.py", content=source)

    assert file.content == source


def test_finding_carries_actionable_detector_metadata():
    """Dropping rule metadata or remediation fields would make a finding unactionable."""
    finding = Finding(
        title="Dynamic execution",
        message="Untrusted input reaches eval.",
        severity=FindingSeverity.HIGH,
        evidence=(Evidence("src/app.py", 3, 3, "value = eval(user_input)"),),
        category="security",
        confidence=0.92,
        impact="An attacker can execute arbitrary Python.",
        recommendation="Replace eval with a constrained parser.",
        detector="python_ast",
        rule_id="PY001",
        changed_line=True,
        patch_preview="- eval(user_input)\n+ parse(user_input)",
    )

    assert finding.rule_id == "PY001"
    assert finding.confidence == 0.92
    assert finding.evidence_quote == "value = eval(user_input)"
    assert finding.changed_line is True


def test_python_analyzer_reports_stable_ast_rules_with_precise_evidence():
    """Removing an AST check or its line mapping would hide an unsafe construct."""
    from code_review_agent.analyzers import analyze_files

    file = changed_file(
        "src/risky.py",
        "def risky(value=[]):\n"
        "    try:\n"
        "        return eval(value)\n"
        "    except Exception:\n"
        "        return subprocess.run(value, shell=True)\n"
        "handle = open('data.txt')\n",
    )

    findings = analyze_files((file,), available_test_paths=())
    by_rule = {finding.rule_id: finding for finding in findings}

    assert set(by_rule) >= {"PY001", "PY002", "PY003", "PY004", "PY005"}
    assert by_rule["PY001"].evidence[0] == Evidence(
        "src/risky.py", 3, 3, "return eval(value)"
    )
    assert by_rule["PY001"].changed_line is True
    assert by_rule["PY001"].recommendation


def test_typescript_and_general_analyzers_cover_risky_maintenance_patterns():
    """Deleting deterministic source heuristics would miss these reviewable smells."""
    from code_review_agent.analyzers import analyze_files

    file = changed_file(
        "web/component.ts",
        "const payload: any = eval(input);\n"
        "element.innerHTML = payload;\n"
        "fetch('/api');\n"
        "const api_key = 'not-a-real-secret';\n"
        "console.log(api_key); // TODO remove\n",
    )

    findings = analyze_files((file,), available_test_paths=())
    by_rule = {finding.rule_id: finding for finding in findings}

    assert set(by_rule) >= {"JS001", "JS002", "JS003", "JS004", "GEN001", "GEN002", "GEN003"}
    assert by_rule["JS002"].evidence[0].line_start == 2
    assert by_rule["GEN001"].category == "security"


def test_analyzers_detect_size_duplicates_config_drift_and_missing_changed_tests():
    """Removing deterministic maintenance or test-gap checks would make review coverage regress."""
    from code_review_agent.analyzers import analyze_files

    long_body = "\n".join(f"    value_{index} = {index}" for index in range(55))
    production = changed_file(
        "src/service.py",
        "def too_large():\n" + long_body + "\n\n" + "value = 1\nvalue = 1\nvalue = 1\n",
    )
    config = changed_file("pyproject.toml", "[tool.black]\nline-length = 88\n[tool.ruff]\nline-length = 100\n")
    docs = changed_file("README.md", "Documentation only\n")
    unrelated_test = changed_file("tests/test_unrelated.py", "def test_other():\n    assert True\n")

    findings = analyze_files((production, config, docs, unrelated_test), available_test_paths=())
    rules = {finding.rule_id for finding in findings}

    assert {"GEN004", "GEN005", "GEN006", "TEST001"} <= rules
    test_gap = next(finding for finding in findings if finding.rule_id == "TEST001")
    assert test_gap.path == "src/service.py"
    assert all(finding.path != "README.md" for finding in findings if finding.rule_id == "TEST001")


def test_verifier_checks_evidence_calibrates_and_deduplicates_candidates():
    """Accepting stale evidence, raw calibration, or duplicate comments would degrade review trust."""
    from code_review_agent.verifier import FindingVerifier

    file = changed_file("src/app.py", "value = eval(user_input)\nnext_line = 1\n")
    valid = candidate("PY001", file, 1)
    duplicate = candidate("PY001", file, 2)
    bad_evidence = candidate("PY001", file, 1, excerpt="value = eval(other)")
    unsupported = candidate("UNKNOWN", file, 1)
    incomplete = candidate("PY001", file, 1, recommendation="")

    result = FindingVerifier((file,)).verify((valid, duplicate, bad_evidence, unsupported, incomplete))

    assert len(result.accepted) == 1
    accepted = result.accepted[0]
    assert accepted.severity is FindingSeverity.HIGH
    assert accepted.confidence == 0.95
    assert {rejected.reason for rejected in result.rejected} >= {
        "duplicate finding",
        "evidence quote does not match source",
        "unsupported rule",
        "missing actionable fields",
    }


def test_sqlite_store_persists_review_records_without_secret_metadata(tmp_path):
    """Dropping a schema table or secret filter would lose audit data or persist credentials."""
    from code_review_agent.store import ReviewStore
    from code_review_agent.verifier import FindingVerifier

    file = changed_file("src/app.py", "value = eval(user_input)\n")
    verified = FindingVerifier((file,)).verify((candidate("PY001", file, 1),))
    store = ReviewStore(tmp_path / "reviews.sqlite")
    review_id = store.create_review(
        repository="owner/repository",
        mode="changeset",
        metadata={"branch": "feature", "github_token": "must-not-persist"},
    )
    finding_ids = store.save_verification(review_id, verified)
    store.add_draft_comment(review_id, finding_ids[0], "Please use a parser.")
    store.record_event(review_id, "completed", {"duration_ms": 15})
    store.save_evaluation(review_id, {"precision": 1.0})

    review = store.get_review(review_id)

    assert review["metadata"] == {"branch": "feature", "github_token": "[redacted]"}
    assert store.list_findings(review_id)[0]["rule_id"] == "PY001"
    assert store.count_records("evidence", review_id) == 1
    assert store.count_records("draft_comments", review_id) == 1
    assert store.count_records("events", review_id) == 1
    assert store.count_records("evaluations", review_id) == 1
    assert "must-not-persist" not in (tmp_path / "reviews.sqlite").read_bytes().decode("utf-8", "ignore")


def test_sqlite_store_redacts_secret_values_from_persisted_finding_evidence(tmp_path):
    """Persisting an observed credential from a security finding would create a second secret leak."""
    from code_review_agent.store import ReviewStore
    from code_review_agent.verifier import FindingVerifier

    file = changed_file("src/settings.py", "api_key = 'live-secret-value'\n")
    verified = FindingVerifier((file,)).verify((candidate("GEN001", file, 1),))
    store = ReviewStore(tmp_path / "reviews.sqlite")
    review_id = store.create_review(repository="owner/repository", mode="changeset")
    store.save_verification(review_id, verified)

    assert "live-secret-value" not in (tmp_path / "reviews.sqlite").read_bytes().decode("utf-8", "ignore")


def test_metrics_calculate_quality_latency_and_currency_cost_without_fake_zeroes():
    """Changing matching, percentile, or empty-denominator behavior would distort quality reporting."""
    from code_review_agent.metrics import CostCalculator, calculate_metrics

    file = changed_file("src/app.py", "one\ntwo\nthree\n")
    expected = (
        candidate("PY001", file, 1, severity=FindingSeverity.HIGH),
        candidate("JS004", file, 2, severity=FindingSeverity.MEDIUM),
        candidate("TEST001", file, 3, severity=FindingSeverity.MEDIUM),
    )
    predicted = (
        candidate("PY001", file, 1, severity=FindingSeverity.HIGH),
        candidate("JS004", file, 3, severity=FindingSeverity.LOW),
        candidate("TEST001", file, 3, severity=FindingSeverity.MEDIUM),
    )
    calculator = CostCalculator(input_usd_per_million=1.0, output_usd_per_million=2.0, usd_to_cny=7.0)

    report = calculate_metrics(
        expected,
        predicted,
        candidate_count=4,
        rejected_count=1,
        latencies_ms=(10, 20, 30),
        input_tokens=1_000_000,
        output_tokens=1_000_000,
        cost_calculator=calculator,
    )
    empty = calculate_metrics((), ())

    assert report.literal_precision == 2 / 3
    assert report.literal_recall == 2 / 3
    assert report.high_severity_recall == 1.0
    assert report.line_localization_within_2 == 1.0
    assert report.severity_accuracy == 2 / 3
    assert report.test_gap_recall == 1.0
    assert report.verifier_rejection_rate == 0.25
    assert report.actionable_rate == 1.0
    assert report.mean_latency_ms == 20.0
    assert report.p95_latency_ms == 30.0
    assert report.token_use == 2_000_000
    assert report.cny_estimate == 21.0
    assert empty.literal_precision is None
    assert empty.mean_latency_ms is None
