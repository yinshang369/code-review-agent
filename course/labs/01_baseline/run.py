"""Lab 01: run the deterministic baseline without an API key.

This script only reads the existing production modules and writes lab output
under runtime/lab/. It never touches eval_results/offline_baseline.json.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile


REPO_ROOT = Path(__file__).resolve().parents[3]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from code_review_agent.evaluation import run_evaluation  # noqa: E402
from code_review_agent.service import ReviewService  # noqa: E402
from code_review_agent.settings import Settings  # noqa: E402


LAB_RUNTIME = REPO_ROOT / "runtime" / "lab"


def _metric(metrics: dict[str, object], key: str) -> str:
    value = metrics.get(key)
    if value is None:
        return "null"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", *arguments],
        cwd=repository,
        check=True,
        capture_output=True,
    )


def _run_offline_review_demo(lab_runtime: Path) -> dict[str, object] | None:
    """Create a tiny temporary Git repository and review it with the offline path."""
    try:
        with tempfile.TemporaryDirectory(dir=lab_runtime, prefix="review-demo-") as temporary:
            workspace = Path(temporary)
            allowed = workspace / "allowed"
            repository = allowed / "demo"
            repository.mkdir(parents=True)
            _git(repository, "init")
            _git(repository, "config", "user.email", "lab@example.invalid")
            _git(repository, "config", "user.name", "Lab User")
            (repository / "src").mkdir()
            source = repository / "src" / "app.py"
            source.write_text("value = 1\n", encoding="utf-8")
            _git(repository, "add", ".")
            _git(repository, "commit", "-m", "initial")
            source.write_text("value = eval(user_input)\n", encoding="utf-8")

            settings = Settings(
                allowed_roots=(allowed,),
                reviewer_mode="offline",
            )
            service = ReviewService(settings, runtime_root=lab_runtime / "runtime")
            try:
                return service.create_review(
                    {"kind": "local", "path": str(repository)},
                    mode="changeset",
                )
            finally:
                service.store.close()
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"review demo skipped: {type(error).__name__}")
        return None


def main() -> int:
    lab_runtime = LAB_RUNTIME
    lab_runtime.mkdir(parents=True, exist_ok=True)
    evaluation_path = lab_runtime / "evaluation.json"

    print("== Lab 01: offline deterministic baseline ==")
    print(f"evaluation output: {evaluation_path}")
    report = run_evaluation(output_path=evaluation_path)
    metrics = report["metrics"]
    print(f"cases: {report['case_count']}")
    for key in (
        "case_pass_rate",
        "boundary_success_rate",
        "literal_precision",
        "literal_recall",
        "literal_f1",
        "high_severity_recall",
        "duplicate_rate",
        "verifier_rejection_rate",
        "mean_latency_ms",
        "p95_latency_ms",
    ):
        print(f"{key}: {_metric(metrics, key)}")
    print(f"task_success: {report['task_success']}")

    print("\n== Offline review demo (no API key) ==")
    result = _run_offline_review_demo(lab_runtime)
    if result is None:
        print("review demo unavailable; evaluation result above is still valid.")
        return 0 if report["task_success"] else 1

    findings = result.get("findings", [])
    print(f"status: {result.get('status')}")
    print(f"findings: {len(findings)}")
    for finding in findings:
        print(
            f"  - {finding.get('rule_id')} "
            f"{finding.get('path')}:{finding.get('line')}"
        )
    print(f"rejected candidates: {len(result.get('rejected', []))}")
    print(f"trace events: {len(result.get('trace', []))}")
    print(f"artifact dir: {result.get('artifact_dir')}")
    return 0 if report["task_success"] and result.get("status") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
