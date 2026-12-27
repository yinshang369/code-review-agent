"""Lab 05: probe what the deterministic FindingVerifier accepts and rejects."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from code_review_agent.diff_parser import parse_unified_diff  # noqa: E402
from code_review_agent.domain import (  # noqa: E402
    Evidence,
    Finding,
    FindingSeverity,
    RepositoryFile,
)
from code_review_agent.verifier import FindingVerifier  # noqa: E402


PATCH = """diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -1 +1,2 @@
 old = 1
+value = eval(user_input)
"""
CONTENT = "old = 1\nvalue = eval(user_input)\n"


@dataclass(frozen=True)
class Case:
    name: str
    candidates: tuple[Finding, ...]
    expected_accepted: int
    expected_rejected: int
    expected_reason: str | None


def _files() -> tuple[RepositoryFile, ...]:
    return tuple(
        RepositoryFile(
            path=file.path,
            patch=file.patch,
            hunks=file.hunks,
            content=CONTENT,
        )
        for file in parse_unified_diff(PATCH)
    )


def _candidate(
    *,
    line: int = 2,
    excerpt: str = "value = eval(user_input)",
    detector: str = "openai_compatible_supplement",
    rule_id: str = "LLM001",
    changed_line: bool = True,
) -> Finding:
    return Finding(
        title="Submitted review observation",
        message="A reviewer identified a change worth checking.",
        severity=FindingSeverity.LOW,
        evidence=(Evidence("src/app.py", line, line, excerpt),),
        category="llm_supplement",
        confidence=0.5,
        impact="A reviewer identified a change worth checking.",
        recommendation="Validate the observation against the changed source.",
        detector=detector,
        rule_id=rule_id,
        changed_line=changed_line,
    )


def _cases() -> tuple[Case, ...]:
    legal = _candidate()
    return (
        Case("legal", (legal,), 1, 0, None),
        Case(
            "wrong_quote",
            (_candidate(excerpt="value = eval(trusted_input)"),),
            0,
            1,
            "evidence quote does not match source",
        ),
        Case(
            "wrong_line_number",
            (_candidate(line=999),),
            0,
            1,
            "evidence line does not exist",
        ),
        Case(
            "wrong_detector",
            (_candidate(detector="python_ast"),),
            0,
            1,
            "unsupported supplement detector",
        ),
        Case(
            "unchanged_line",
            (_candidate(line=1, excerpt="old = 1"),),
            0,
            1,
            "supplement evidence is not on a changed line",
        ),
        Case(
            "duplicate_candidate",
            (legal, legal),
            1,
            1,
            "duplicate finding",
        ),
    )


def main() -> int:
    files = _files()
    print("== Lab 05: FindingVerifier probe ==")
    passed = True
    for case in _cases():
        verification = FindingVerifier(files).verify(case.candidates)
        reasons = [item.reason for item in verification.rejected]
        ok = (
            len(verification.accepted) == case.expected_accepted
            and len(verification.rejected) == case.expected_rejected
            and (case.expected_reason is None or case.expected_reason in reasons)
        )
        passed = passed and ok
        status = "PASS" if ok else "FAIL"
        print(
            f"[{status}] {case.name}: "
            f"accepted={len(verification.accepted)}, rejected={len(verification.rejected)}"
        )
        for reason in reasons:
            print(f"  rejected reason: {reason}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
