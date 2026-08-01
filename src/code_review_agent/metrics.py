"""Pure metric and cost calculations for review-quality evaluation."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import math

from .domain import Finding, FindingSeverity


@dataclass(frozen=True, slots=True)
class CostCalculator:
    """Converts configured model-token USD prices into a CNY estimate.

    Search and GitHub API product cost is zero because they are read-only/free;
    TODO: account for actual shared infrastructure cost when it is measurable.
    """

    input_usd_per_million: float
    output_usd_per_million: float
    usd_to_cny: float

    def __post_init__(self) -> None:
        if min(self.input_usd_per_million, self.output_usd_per_million, self.usd_to_cny) < 0:
            raise ValueError("cost configuration values must be non-negative")

    def estimate_cny(self, input_tokens: int, output_tokens: int) -> float:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts must be non-negative")
        usd = (
            input_tokens / 1_000_000 * self.input_usd_per_million
            + output_tokens / 1_000_000 * self.output_usd_per_million
        )
        return usd * self.usd_to_cny


@dataclass(frozen=True, slots=True)
class MetricReport:
    literal_precision: float | None
    literal_recall: float | None
    literal_f1: float | None
    high_severity_recall: float | None
    line_localization_within_2: float | None
    severity_accuracy: float | None
    severity_macro_f1: float | None
    duplicate_rate: float | None
    verifier_rejection_rate: float | None
    actionable_rate: float | None
    test_gap_recall: float | None
    mean_latency_ms: float | None
    p95_latency_ms: float | None
    token_use: int | None
    cny_estimate: float | None


def calculate_metrics(
    expected: Iterable[Finding],
    predicted: Iterable[Finding],
    *,
    candidate_count: int | None = None,
    rejected_count: int | None = None,
    latencies_ms: Sequence[float] = (),
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    cost_calculator: CostCalculator | None = None,
) -> MetricReport:
    """Return metrics from literal labels, then nearest rule/path matches where appropriate."""
    truth = tuple(expected)
    guesses = tuple(predicted)
    truth_labels = Counter(_literal_label(item) for item in truth)
    guess_labels = Counter(_literal_label(item) for item in guesses)
    true_positives = sum((truth_labels & guess_labels).values())
    precision = _ratio(true_positives, len(guesses))
    recall = _ratio(true_positives, len(truth))
    matched = _nearest_matches(truth, guesses)
    high_truth = [item for item in truth if item.severity is FindingSeverity.HIGH]
    high_recalled = sum(1 for item in high_truth if _has_nearby_match(item, guesses))
    line_localized = sum(1 for item, _ in matched if abs(item.line - _[1].line) <= 2)
    severity_correct = sum(1 for item, match in matched if item.severity is match[1].severity)
    test_gaps = [item for item in truth if item.rule_id == "TEST001"]
    test_gap_recalled = sum(1 for item in test_gaps if _has_literal_match(item, guesses))
    token_use = input_tokens + output_tokens if input_tokens is not None and output_tokens is not None else None
    estimate = (
        cost_calculator.estimate_cny(input_tokens, output_tokens)
        if cost_calculator is not None and input_tokens is not None and output_tokens is not None
        else None
    )
    return MetricReport(
        literal_precision=precision,
        literal_recall=recall,
        literal_f1=_f1(precision, recall),
        high_severity_recall=_ratio(high_recalled, len(high_truth)),
        line_localization_within_2=_ratio(line_localized, len(matched)),
        severity_accuracy=_ratio(severity_correct, len(matched)),
        severity_macro_f1=_severity_macro_f1(matched),
        duplicate_rate=_ratio(sum(count - 1 for count in guess_labels.values() if count > 1), len(guesses)),
        verifier_rejection_rate=_ratio(rejected_count, candidate_count) if rejected_count is not None else None,
        actionable_rate=_ratio(sum(_is_actionable(item) for item in guesses), len(guesses)),
        test_gap_recall=_ratio(test_gap_recalled, len(test_gaps)),
        mean_latency_ms=sum(latencies_ms) / len(latencies_ms) if latencies_ms else None,
        p95_latency_ms=_p95(latencies_ms),
        token_use=token_use,
        cny_estimate=estimate,
    )


def _literal_label(finding: Finding) -> tuple[str, str, int]:
    return finding.rule_id, finding.path, finding.line


def _nearest_matches(expected: tuple[Finding, ...], predicted: tuple[Finding, ...]) -> list[tuple[Finding, tuple[int, Finding]]]:
    unmatched = list(enumerate(predicted))
    matches: list[tuple[Finding, tuple[int, Finding]]] = []
    for item in expected:
        candidates = [candidate for candidate in unmatched if candidate[1].rule_id == item.rule_id and candidate[1].path == item.path]
        if not candidates:
            continue
        best = min(candidates, key=lambda candidate: abs(candidate[1].line - item.line))
        unmatched.remove(best)
        matches.append((item, best))
    return matches


def _has_nearby_match(item: Finding, predicted: tuple[Finding, ...]) -> bool:
    return any(guess.rule_id == item.rule_id and guess.path == item.path and abs(guess.line - item.line) <= 2 for guess in predicted)


def _has_literal_match(item: Finding, predicted: tuple[Finding, ...]) -> bool:
    return any(_literal_label(guess) == _literal_label(item) for guess in predicted)


def _severity_macro_f1(matches: list[tuple[Finding, tuple[int, Finding]]]) -> float | None:
    if not matches:
        return None
    expected_labels = [item.severity for item, _ in matches]
    predicted_labels = [match.severity for _, (_, match) in matches]
    scores: list[float] = []
    for severity in set(expected_labels) | set(predicted_labels):
        true_positive = sum(expected == predicted == severity for expected, predicted in zip(expected_labels, predicted_labels))
        false_positive = sum(expected != severity and predicted == severity for expected, predicted in zip(expected_labels, predicted_labels))
        false_negative = sum(expected == severity and predicted != severity for expected, predicted in zip(expected_labels, predicted_labels))
        scores.append(_f1(_ratio(true_positive, true_positive + false_positive), _ratio(true_positive, true_positive + false_negative)) or 0.0)
    return sum(scores) / len(scores)


def _is_actionable(finding: Finding) -> bool:
    return bool(finding.evidence and finding.impact.strip() and finding.recommendation.strip())


def _ratio(numerator: int | None, denominator: int | None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def _f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None or precision + recall == 0:
        return None
    return 2 * precision * recall / (precision + recall)


def _p95(values: Sequence[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * 0.95) - 1]
