#!/usr/bin/env python3
"""Compare a fresh offline evaluation report with the checked-in baseline.

Latency is host-dependent and intentionally ignored.  Every deterministic
field (cases, labels, predictions, pass flags, boundaries, task_success and
all non-latency metrics) must match exactly (floats within a tiny tolerance).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = REPO_ROOT / "eval_results" / "offline_baseline.json"
IGNORED_METRICS = {"mean_latency_ms", "p95_latency_ms"}
CASE_FIELDS = ("label", "expected", "predicted", "passed", "execution")


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"ERROR: cannot read JSON report {path}: {error}") from error
    if not isinstance(value, dict):
        raise SystemExit(f"ERROR: report is not a JSON object: {path}")
    return value


def _equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(float(left), float(right), rel_tol=1e-9, abs_tol=1e-12)
    return left == right


def _format(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def compare(actual: dict[str, Any], baseline: dict[str, Any]) -> list[str]:
    differences: list[str] = []

    for field in ("case_count", "labels", "task_success"):
        if not _equal(actual.get(field), baseline.get(field)):
            differences.append(
                f"{field}: expected {_format(baseline.get(field))}, got {_format(actual.get(field))}"
            )

    baseline_cases = baseline.get("cases", [])
    actual_cases = actual.get("cases", [])
    if not isinstance(baseline_cases, list) or not isinstance(actual_cases, list):
        differences.append("cases: report does not contain a case list")
        return differences

    baseline_by_name = {
        case.get("name"): case for case in baseline_cases if isinstance(case, dict)
    }
    actual_by_name = {
        case.get("name"): case for case in actual_cases if isinstance(case, dict)
    }
    missing = sorted(set(baseline_by_name) - set(actual_by_name))
    extra = sorted(set(actual_by_name) - set(baseline_by_name))
    if missing:
        differences.append(f"cases missing from fresh report: {missing}")
    if extra:
        differences.append(f"unexpected cases in fresh report: {extra}")

    for name in sorted(set(baseline_by_name) & set(actual_by_name)):
        expected_case = baseline_by_name[name]
        actual_case = actual_by_name[name]
        for field in CASE_FIELDS:
            if not _equal(actual_case.get(field), expected_case.get(field)):
                differences.append(
                    f"case {name}.{field}: expected {_format(expected_case.get(field))}, "
                    f"got {_format(actual_case.get(field))}"
                )

    baseline_metrics = baseline.get("metrics", {})
    actual_metrics = actual.get("metrics", {})
    if not isinstance(baseline_metrics, dict) or not isinstance(actual_metrics, dict):
        differences.append("metrics: report does not contain a metrics object")
        return differences
    for key, expected_value in baseline_metrics.items():
        if key in IGNORED_METRICS:
            continue
        if key not in actual_metrics:
            differences.append(f"metrics.{key}: missing from fresh report")
        elif not _equal(actual_metrics[key], expected_value):
            differences.append(
                f"metrics.{key}: expected {_format(expected_value)}, got {_format(actual_metrics[key])}"
            )
    return differences


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "actual",
        nargs="?",
        default="runtime/offline_baseline.json",
        help="Fresh evaluation JSON (default: runtime/offline_baseline.json).",
    )
    parser.add_argument(
        "--baseline",
        default=str(DEFAULT_BASELINE),
        help="Checked-in baseline JSON (default: eval_results/offline_baseline.json).",
    )
    args = parser.parse_args(argv)

    actual_path = Path(args.actual)
    baseline_path = Path(args.baseline)
    if not actual_path.is_absolute():
        actual_path = REPO_ROOT / actual_path
    if not baseline_path.is_absolute():
        baseline_path = REPO_ROOT / baseline_path

    actual = _load(actual_path)
    baseline = _load(baseline_path)
    differences = compare(actual, baseline)

    if differences:
        for difference in differences:
            print(f"ERROR {difference}")
        print(
            f"FAIL: {len(differences)} deterministic difference(s) between "
            f"{actual_path} and {baseline_path}; latency fields ignored."
        )
        return 1

    case_count = actual.get("case_count")
    print(
        f"PASS: {case_count} cases match the baseline on labels, expected/predicted "
        "findings, pass flags, boundaries, task_success and non-latency metrics."
    )
    print(f"Compared: {actual_path} vs {baseline_path} (mean/p95 latency ignored).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
