"""Evidence validation and deterministic calibration for review findings."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from .analyzers import _RULES, _content
from .domain import Finding, RepositoryFile


@dataclass(frozen=True, slots=True)
class RejectedFinding:
    finding: Finding
    reason: str


@dataclass(frozen=True, slots=True)
class VerificationResult:
    accepted: tuple[Finding, ...]
    rejected: tuple[RejectedFinding, ...]


class FindingVerifier:
    """Verifies only supplied snapshot text and never reads a repository path."""

    def __init__(self, files: Iterable[RepositoryFile]) -> None:
        self._sources = {file.path: _content(file).splitlines() for file in files}

    def verify(self, findings: Iterable[Finding]) -> VerificationResult:
        accepted: list[Finding] = []
        rejected: list[RejectedFinding] = []
        for finding in findings:
            reason = self._rejection_reason(finding, accepted)
            if reason is not None:
                rejected.append(RejectedFinding(finding, reason))
                continue
            rule = _RULES[finding.rule_id]
            accepted.append(
                replace(
                    finding,
                    severity=rule.severity,
                    confidence=rule.confidence,
                    category=rule.category,
                    detector=rule.detector,
                )
            )
        return VerificationResult(tuple(accepted), tuple(rejected))

    def _rejection_reason(self, finding: Finding, accepted: list[Finding]) -> str | None:
        if finding.rule_id not in _RULES:
            return "unsupported rule"
        if not all(
            (
                finding.title.strip(),
                finding.message.strip(),
                finding.category.strip(),
                finding.impact.strip(),
                finding.recommendation.strip(),
                finding.detector.strip(),
                finding.rule_id.strip(),
                finding.evidence,
            )
        ):
            return "missing actionable fields"
        evidence = finding.evidence[0]
        lines = self._sources.get(evidence.path)
        if lines is None:
            return "evidence file does not exist"
        if evidence.line_start < 1 or evidence.line_end < evidence.line_start or evidence.line_end > len(lines):
            return "evidence line does not exist"
        excerpt = "\n".join(lines[evidence.line_start - 1 : evidence.line_end]).strip()
        if excerpt != evidence.excerpt.strip():
            return "evidence quote does not match source"
        if any(
            prior.rule_id == finding.rule_id
            and prior.path == evidence.path
            and abs(prior.line - evidence.line_start) <= 2
            for prior in accepted
        ):
            return "duplicate finding"
        return None
