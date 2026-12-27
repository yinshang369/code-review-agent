#!/usr/bin/env python3
"""Check relative Markdown links/images and fenced code blocks in current docs.

The historical archive (``docs/archive`` and the old ``docs/superpowers``
plans) is intentionally excluded.  This script uses only the Python standard
library and works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import sys
from pathlib import Path
from urllib.parse import unquote


REPO_ROOT = Path(__file__).resolve().parents[1]

EXCLUDED_PARTS = {
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "runtime",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}
EXCLUDED_PREFIXES = ("docs/archive/", "docs/superpowers/")
EXCLUDED_NAME_PATTERNS = (
    "pytest-of-*",
    "code-review-agent-index-*",
    "code-review-agent-empty-hooks-*",
    "pip-*",
    "tmp????????",
)
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
REFERENCE_DEFINITION_RE = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*(?:<([^>]+)>|(\S+))")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
INLINE_CODE_RE = re.compile(r"(`+)(.*?)\1")


def _is_excluded(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return True
    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return True
    if any(relative.as_posix().startswith(prefix) for prefix in EXCLUDED_PREFIXES):
        return True
    return any(
        fnmatch.fnmatch(part, pattern)
        for part in relative.parts
        for pattern in EXCLUDED_NAME_PATTERNS
    )


def _discover(root: Path, requested: list[str]) -> list[Path]:
    if requested:
        candidates: list[Path] = []
        for value in requested:
            path = (root / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
            if path.is_dir():
                candidates.extend(path.rglob("*.md"))
            else:
                candidates.append(path)
    else:
        candidates = list(root.rglob("*.md"))
    return sorted(
        {path.resolve() for path in candidates if path.is_file() and not _is_excluded(path.resolve(), root)},
        key=lambda path: path.relative_to(root).as_posix(),
    )


def _strip_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub("", line)


def _matching_open_bracket(text: str, close_index: int) -> int | None:
    depth = 0
    index = close_index - 1
    while index >= 0:
        char = text[index]
        if char == "]" and (index == 0 or text[index - 1] != "\\"):
            depth += 1
        elif char == "[" and (index == 0 or text[index - 1] != "\\"):
            if depth == 0:
                return index
            depth -= 1
        index -= 1
    return None


def _parse_destination(text: str, start: int) -> tuple[str | None, int]:
    index = start
    while index < len(text) and text[index] in " \t":
        index += 1
    if index >= len(text):
        return None, start

    if text[index] == "<":
        end = text.find(">", index + 1)
        if end == -1:
            return None, start
        target = text[index + 1 : end]
        index = end + 1
    else:
        buffer: list[str] = []
        depth = 0
        while index < len(text):
            char = text[index]
            if char == "\\" and index + 1 < len(text):
                buffer.append(text[index + 1])
                index += 2
                continue
            if char == "(":
                depth += 1
                buffer.append(char)
                index += 1
                continue
            if char == ")":
                if depth == 0:
                    break
                depth -= 1
                buffer.append(char)
                index += 1
                continue
            if char.isspace() and depth == 0:
                break
            buffer.append(char)
            index += 1
        target = "".join(buffer)

    while index < len(text) and text[index] in " \t":
        index += 1
    if index < len(text) and text[index] in "\"'(":
        opener = text[index]
        closer = ")" if opener == "(" else opener
        index += 1
        while index < len(text) and text[index] != closer:
            index += 1
        if index < len(text):
            index += 1
    while index < len(text) and text[index] in " \t":
        index += 1
    if index < len(text) and text[index] == ")":
        index += 1
    return target, index


def _inline_links(text: str):
    position = 0
    while True:
        close = text.find("](", position)
        if close == -1:
            return
        open_index = _matching_open_bracket(text, close)
        if open_index is None:
            position = close + 2
            continue
        target, end = _parse_destination(text, close + 2)
        if target is not None:
            yield target, open_index > 0 and text[open_index - 1] == "!"
        position = max(end, close + 2)


def _check_target(
    target: str,
    source: Path,
    line_number: int,
    *,
    root: Path,
    relative: str,
    is_image: bool,
) -> str | None:
    raw = target.strip()
    if not raw or raw.startswith("#") or raw.startswith("//"):
        return None
    if raw.startswith("<") and raw.endswith(">"):
        raw = raw[1:-1]
    if re.match(r"^[A-Za-z]:[\\/]", raw):
        return f"{relative}:{line_number}: absolute local {'image' if is_image else 'link'} target is not portable: {target}"
    if SCHEME_RE.match(raw):
        return None

    path_part = unquote(raw.split("#", 1)[0].split("?", 1)[0])
    if not path_part:
        return None
    if path_part.startswith("/"):
        candidate = root / path_part.lstrip("/")
    else:
        candidate = source.parent / path_part
    try:
        resolved = candidate.resolve()
    except OSError:
        resolved = candidate
    if resolved.exists():
        return None
    kind = "image" if is_image else "link"
    return f"{relative}:{line_number}: missing {kind} target: {target}"


def _check_file(
    path: Path,
    *,
    root: Path,
    check_unlabeled: bool,
) -> tuple[list[str], list[str], dict[str, int]]:
    relative = path.relative_to(root).as_posix()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        return [f"{relative}: cannot read UTF-8 Markdown: {error}"], [], {}

    errors: list[str] = []
    warnings: list[str] = []
    stats = {"links": 0, "images": 0, "fences": 0}
    open_fence: dict[str, object] | None = None

    for line_number, raw_line in enumerate(lines, 1):
        fence_match = FENCE_RE.match(raw_line)
        if fence_match:
            marker = fence_match.group(1)
            info = fence_match.group(2).strip()
            if open_fence is None:
                open_fence = {
                    "char": marker[0],
                    "length": len(marker),
                    "line": line_number,
                    "info": info,
                }
                stats["fences"] += 1
                if not info:
                    message = f"{relative}:{line_number}: code fence has no language tag"
                    if check_unlabeled:
                        errors.append(message)
                    else:
                        warnings.append(message)
            elif (
                marker[0] == open_fence["char"]
                and len(marker) >= int(open_fence["length"])
                and not info
            ):
                open_fence = None
            continue
        if open_fence is not None:
            continue

        reference = REFERENCE_DEFINITION_RE.match(raw_line)
        if reference:
            target = reference.group(2) or reference.group(3)
            stats["links"] += 1
            problem = _check_target(
                target,
                path,
                line_number,
                root=root,
                relative=relative,
                is_image=False,
            )
            if problem:
                errors.append(problem)
            continue

        for target, is_image in _inline_links(_strip_inline_code(raw_line)):
            stats["images" if is_image else "links"] += 1
            problem = _check_target(
                target,
                path,
                line_number,
                root=root,
                relative=relative,
                is_image=is_image,
            )
            if problem:
                errors.append(problem)

    if open_fence is not None:
        errors.append(
            f"{relative}:{open_fence['line']}: unclosed code fence "
            f"({open_fence['char']} x {open_fence['length']})"
        )
    return errors, warnings, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "paths",
        nargs="*",
        help="Optional files or directories relative to the repository root; default: all current Markdown.",
    )
    parser.add_argument(
        "--check-unlabeled",
        action="store_true",
        help="Treat code fences without a language tag as errors instead of warnings.",
    )
    args = parser.parse_args(argv)

    files = _discover(REPO_ROOT, args.paths)
    if not files:
        print("ERROR: no Markdown files found to check", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    all_warnings: list[str] = []
    totals = {"links": 0, "images": 0, "fences": 0}
    for path in files:
        errors, warnings, stats = _check_file(
            path,
            root=REPO_ROOT,
            check_unlabeled=args.check_unlabeled,
        )
        all_errors.extend(errors)
        all_warnings.extend(warnings)
        for key in totals:
            totals[key] += stats.get(key, 0)

    for warning in all_warnings:
        print(f"WARN  {warning}")
    for error in all_errors:
        print(f"ERROR {error}")

    print(
        f"Checked {len(files)} Markdown files, {totals['links']} links, "
        f"{totals['images']} images, {totals['fences']} fenced code blocks."
    )
    print(
        f"Result: {len(all_errors)} error(s), {len(all_warnings)} warning(s). "
        "Archive docs/archive and old docs/superpowers are excluded."
    )
    return 1 if all_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
