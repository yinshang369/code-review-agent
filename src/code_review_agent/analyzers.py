"""Deterministic, non-executing source analyzers for review snapshots."""

from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
import re

from .diff_parser import parse_unified_diff
from .domain import Evidence, Finding, FindingSeverity, RepositoryFile


_PYTHON_SUFFIXES = (".py",)
_JAVASCRIPT_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
_PRODUCTION_SUFFIXES = _PYTHON_SUFFIXES + _JAVASCRIPT_SUFFIXES + (".java", ".go", ".rb", ".rs")
_CONFIG_NAMES = {"pyproject.toml", "package.json", "tsconfig.json", ".eslintrc", ".eslintrc.json"}


@dataclass(frozen=True, slots=True)
class _Rule:
    rule_id: str
    category: str
    severity: FindingSeverity
    confidence: float
    title: str
    impact: str
    recommendation: str
    detector: str


_RULES = {
    "PY001": _Rule("PY001", "security", FindingSeverity.HIGH, 0.95, "Dynamic code execution", "Untrusted input can execute arbitrary Python.", "Replace eval/exec with a constrained parser or explicit dispatch.", "python_ast"),
    "PY002": _Rule("PY002", "security", FindingSeverity.HIGH, 0.95, "Shell command enabled", "Shell parsing can turn input into command injection.", "Pass an argument list with shell=False.", "python_ast"),
    "PY003": _Rule("PY003", "reliability", FindingSeverity.MEDIUM, 0.9, "Broad exception handler", "Unexpected failures may be hidden.", "Catch the narrow exception types that can be handled.", "python_ast"),
    "PY004": _Rule("PY004", "reliability", FindingSeverity.MEDIUM, 0.95, "Mutable default argument", "State can leak between calls.", "Use None and initialize a new value inside the function.", "python_ast"),
    "PY005": _Rule("PY005", "reliability", FindingSeverity.MEDIUM, 0.85, "Unmanaged file handle", "The file handle may remain open after an error.", "Use a with block or close the handle in a finally block.", "python_ast"),
    "JS001": _Rule("JS001", "security", FindingSeverity.HIGH, 0.9, "Dynamic JavaScript execution", "Untrusted input can execute code in the page or runtime.", "Use a structured parser or explicit dispatch instead of eval.", "typescript_heuristic"),
    "JS002": _Rule("JS002", "security", FindingSeverity.HIGH, 0.88, "Unsafe HTML sink", "Untrusted markup can create an XSS path.", "Sanitize trusted HTML or render text through the framework.", "typescript_heuristic"),
    "JS003": _Rule("JS003", "maintainability", FindingSeverity.MEDIUM, 0.82, "Type escape", "The compiler cannot protect this value's contract.", "Use a concrete type, unknown, and a runtime narrowing step.", "typescript_heuristic"),
    "JS004": _Rule("JS004", "reliability", FindingSeverity.MEDIUM, 0.72, "Floating Promise", "A rejected asynchronous operation can be lost.", "Await, return, or explicitly handle the Promise.", "typescript_heuristic"),
    "GEN001": _Rule("GEN001", "security", FindingSeverity.HIGH, 0.78, "Secret-like assignment", "A credential may be committed into source control.", "Load the value from a secret manager or environment at runtime.", "general_heuristic"),
    "GEN002": _Rule("GEN002", "maintainability", FindingSeverity.LOW, 0.9, "Debug output", "Debug output can leak implementation details and add noise.", "Remove the debug output or route it through structured logging.", "general_heuristic"),
    "GEN003": _Rule("GEN003", "maintainability", FindingSeverity.LOW, 0.9, "Deferred maintenance marker", "The unfinished work can be forgotten.", "Create a tracked issue or resolve the TODO before merge.", "general_heuristic"),
    "GEN004": _Rule("GEN004", "maintainability", FindingSeverity.MEDIUM, 0.84, "Oversized function", "Large functions are difficult to test and change safely.", "Extract cohesive helpers and keep one responsibility per function.", "general_heuristic"),
    "GEN005": _Rule("GEN005", "maintainability", FindingSeverity.LOW, 0.8, "Repeated code block", "Duplicate logic can drift when one copy changes.", "Extract the repeated code into one named helper.", "general_heuristic"),
    "GEN006": _Rule("GEN006", "configuration", FindingSeverity.MEDIUM, 0.9, "Configuration drift", "Conflicting configuration produces inconsistent tooling behavior.", "Align the conflicting values in the relevant configuration sections.", "general_heuristic"),
    "TEST001": _Rule("TEST001", "testing", FindingSeverity.MEDIUM, 0.9, "Changed production code lacks test coverage", "The change can regress without a corresponding test signal.", "Add or update a focused test for the changed behavior.", "test_gap"),
}


def analyze_files(files: Iterable[RepositoryFile]) -> tuple[Finding, ...]:
    """Analyze supplied text only; no repository files are opened or executed."""
    materialized = tuple(files)
    findings: list[Finding] = []
    for file in materialized:
        if file.is_binary:
            continue
        content = _content(file)
        if file.path.endswith(_PYTHON_SUFFIXES):
            findings.extend(_analyze_python(file, content))
        if file.path.endswith(_JAVASCRIPT_SUFFIXES):
            findings.extend(_analyze_javascript(file, content))
        findings.extend(_analyze_general(file, content))
    findings.extend(_analyze_test_gaps(materialized))
    return tuple(findings)


def _content(file: RepositoryFile) -> str:
    if file.content is not None:
        return file.content
    current: dict[int, str] = {}
    for parsed in parse_unified_diff(file.patch, fallback_path=file.path):
        lines = parsed.patch.splitlines()
        line_number = 0
        for line in lines:
            match = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if match:
                line_number = int(match.group(1))
            elif line.startswith("+") and not line.startswith("+++"):
                current[line_number] = line[1:]
                line_number += 1
            elif not line.startswith("-") and not line.startswith("\\") and line_number:
                current[line_number] = line
                line_number += 1
    return "\n".join(text for _, text in sorted(current.items()))


def _changed_lines(file: RepositoryFile) -> set[int]:
    if file.hunks:
        return {line for hunk in file.hunks for line in hunk.added_lines}
    parsed = parse_unified_diff(file.patch, fallback_path=file.path)
    return {line for item in parsed for hunk in item.hunks for line in hunk.added_lines}


def _finding(rule_id: str, file: RepositoryFile, line: int, excerpt: str) -> Finding:
    rule = _RULES[rule_id]
    evidence = Evidence(file.path, line, line, excerpt.strip())
    return Finding(
        title=rule.title,
        message=f"{rule.title}: {excerpt.strip()}",
        severity=rule.severity,
        evidence=(evidence,),
        category=rule.category,
        confidence=rule.confidence,
        impact=rule.impact,
        recommendation=rule.recommendation,
        detector=rule.detector,
        rule_id=rule.rule_id,
        changed_line=line in _changed_lines(file),
    )


def _analyze_python(file: RepositoryFile, content: str) -> list[Finding]:
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []
    lines = content.splitlines()
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    findings: list[Finding] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in (*node.args.defaults, *node.args.kw_defaults):
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(_finding("PY004", file, node.lineno, lines[node.lineno - 1]))
            if (node.end_lineno or node.lineno) - node.lineno + 1 > 50:
                findings.append(_finding("GEN004", file, node.lineno, lines[node.lineno - 1]))
        elif isinstance(node, ast.ExceptHandler) and (
            node.type is None or isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}
        ):
            findings.append(_finding("PY003", file, node.lineno, lines[node.lineno - 1]))
        elif isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name in {"eval", "exec"}:
                findings.append(_finding("PY001", file, node.lineno, lines[node.lineno - 1]))
            if name.startswith("subprocess.") and any(
                keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True
                for keyword in node.keywords
            ):
                findings.append(_finding("PY002", file, node.lineno, lines[node.lineno - 1]))
            if name == "open" and not _inside_with(node, parents):
                findings.append(_finding("PY005", file, node.lineno, lines[node.lineno - 1]))
    return findings


def _call_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _inside_with(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> bool:
    current = node
    while current in parents:
        current = parents[current]
        if isinstance(current, (ast.With, ast.AsyncWith)):
            return True
    return False


def _analyze_javascript(file: RepositoryFile, content: str) -> list[Finding]:
    findings: list[Finding] = []
    for line_number, line in enumerate(content.splitlines(), start=1):
        if re.search(r"\beval\s*\(", line):
            findings.append(_finding("JS001", file, line_number, line))
        if re.search(r"\b(?:innerHTML|dangerouslySetInnerHTML)\b", line):
            findings.append(_finding("JS002", file, line_number, line))
        if re.search(r"(?:\:\s*any\b|\bas\s+any\b)", line):
            findings.append(_finding("JS003", file, line_number, line))
        if ("fetch(" in line or re.search(r"\w+\([^)]*\)\.then\(", line)) and not re.search(r"\b(await|return|void)\b", line):
            findings.append(_finding("JS004", file, line_number, line))
    return findings


def _analyze_general(file: RepositoryFile, content: str) -> list[Finding]:
    findings: list[Finding] = []
    lines = content.splitlines()
    for line_number, line in enumerate(lines, start=1):
        if re.search(r"\b(?:api[_-]?key|secret|password|token)\b\s*[:=]\s*['\"]", line, re.IGNORECASE):
            findings.append(_finding("GEN001", file, line_number, line))
        if re.search(r"\b(?:print|console\.log|debugger)\s*\(?", line):
            findings.append(_finding("GEN002", file, line_number, line))
        if re.search(r"\b(?:TODO|FIXME)\b", line, re.IGNORECASE):
            findings.append(_finding("GEN003", file, line_number, line))
    repeated = Counter(line.strip() for line in lines if line.strip() and not line.lstrip().startswith(("#", "//")))
    for line_number, line in enumerate(lines, start=1):
        if repeated[line.strip()] >= 3:
            findings.append(_finding("GEN005", file, line_number, line))
            break
    if file.path.rsplit("/", 1)[-1] in _CONFIG_NAMES:
        values = re.findall(r"(?:line-length|printWidth)\s*[:=]\s*(\d+)", content)
        if len(set(values)) > 1:
            line_number = next(index for index, line in enumerate(lines, 1) if re.search(r"(?:line-length|printWidth)", line))
            findings.append(_finding("GEN006", file, line_number, lines[line_number - 1]))
    return findings


def _analyze_test_gaps(files: tuple[RepositoryFile, ...]) -> list[Finding]:
    test_paths = {file.path.replace("\\", "/").casefold() for file in files if _is_test_path(file.path)}
    findings: list[Finding] = []
    for file in files:
        normalized = file.path.replace("\\", "/")
        if not _is_production_path(normalized) or not _changed_lines(file):
            continue
        stem = normalized.rsplit("/", 1)[-1].rsplit(".", 1)[0].casefold()
        has_corresponding_test = any(stem in path for path in test_paths)
        if not has_corresponding_test:
            line = min(_changed_lines(file))
            excerpt = _line_at(_content(file), line)
            findings.append(_finding("TEST001", file, line, excerpt))
    return findings


def _is_test_path(path: str) -> bool:
    normalized = path.replace("\\", "/").casefold()
    name = normalized.rsplit("/", 1)[-1]
    return "/test" in normalized or name.startswith("test_") or name.endswith((".test.ts", ".test.js", ".spec.ts", ".spec.js"))


def _is_production_path(path: str) -> bool:
    normalized = path.replace("\\", "/").casefold()
    return normalized.endswith(_PRODUCTION_SUFFIXES) and not _is_test_path(normalized)


def _line_at(content: str, line_number: int) -> str:
    lines = content.splitlines()
    return lines[line_number - 1].strip() if 0 < line_number <= len(lines) else "changed production code"
