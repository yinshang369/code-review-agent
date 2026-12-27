#!/usr/bin/env python3
"""Check English/Chinese documentation pairs for structural parity.

Scope: the required root pairs, paired ``course/**/*.md`` files, and the
evidence register.  Single-language files such as ``SECURITY.md`` are allowed.
The historical ``docs/archive`` tree is intentionally out of scope.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote


REPO_ROOT = Path(__file__).resolve().parents[1]
CHINESE_SUFFIX = ".zh-CN.md"

REQUIRED_ROOT_PAIRS = (
    "README.md",
    "ARCHITECTURE.md",
    "METRICS.md",
    "DEMO_SCRIPT.md",
    "INTERVIEW.md",
    "RESUME.md",
    "TODO.md",
    "VERIFICATION.md",
    "docs/reference/evidence-register.md",
)

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+")
INLINE_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
INLINE_CODE_RE = re.compile(r"(`+)(.*?)\1")

LANGUAGE_ALIASES = {
    "pwsh": "powershell",
    "ps1": "powershell",
    "sh": "bash",
    "shell": "bash",
    "js": "javascript",
    "ts": "typescript",
    "yml": "yaml",
}


def _chinese_counterpart(english: Path) -> Path:
    return english.with_name(english.name[: -len(".md")] + CHINESE_SUFFIX)


def _english_counterpart(chinese: Path) -> Path:
    return chinese.with_name(chinese.name[: -len(CHINESE_SUFFIX)] + ".md")


def _is_chinese(path: Path) -> bool:
    return path.name.endswith(CHINESE_SUFFIX)


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _top_language_switch(text: str, source: Path, counterpart: Path, root: Path) -> tuple[bool, bool]:
    """Return (has_both_labels, links_to_counterpart) for the first 30 lines."""
    top = "\n".join(text.splitlines()[:30])
    has_labels = "English" in top and ("简体中文" in top or "中文" in top)
    linked = False
    for match in INLINE_LINK_RE.finditer(top):
        target = match.group(1).strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1]
        if not target or target.startswith("#") or target.startswith("//") or SCHEME_RE.match(target):
            continue
        target = unquote(target.split("#", 1)[0].split("?", 1)[0])
        candidate = root / target.lstrip("/") if target.startswith("/") else source.parent / target
        try:
            if candidate.resolve() == counterpart.resolve():
                linked = True
                break
        except OSError:
            continue
    return has_labels, linked


def _normalize_language(info: str) -> str:
    language = info.strip().split()[0].strip("{}.").lower() if info.strip() else "(none)"
    return LANGUAGE_ALIASES.get(language, language)


def _parse_structure(text: str) -> dict[str, object]:
    headings: list[tuple[int, int]] = []
    fences: list[tuple[int, str]] = []
    table_lines = 0
    images = 0
    open_fence: tuple[str, int, int] | None = None
    unclosed: int | None = None

    for line_number, raw_line in enumerate(text.splitlines(), 1):
        fence_match = FENCE_RE.match(raw_line)
        if fence_match:
            marker = fence_match.group(1)
            info = fence_match.group(2).strip()
            if open_fence is None:
                open_fence = (marker[0], len(marker), line_number)
                fences.append((line_number, _normalize_language(info)))
            elif marker[0] == open_fence[0] and len(marker) >= open_fence[1] and not info:
                open_fence = None
            continue
        if open_fence is not None:
            continue

        heading = HEADING_RE.match(raw_line)
        if heading:
            headings.append((line_number, len(heading.group(1))))
        if raw_line.strip().startswith("|"):
            table_lines += 1
        images += len(re.findall(r"!\[[^\]]*\]\([^)]+\)", INLINE_CODE_RE.sub("", raw_line)))

    if open_fence is not None:
        unclosed = open_fence[2]
    return {
        "headings": headings,
        "fences": fences,
        "table_lines": table_lines,
        "images": images,
        "unclosed": unclosed,
    }


def _compare_pair(
    english: Path,
    chinese: Path,
    root: Path,
) -> list[str]:
    errors: list[str] = []
    en_rel = _relative(english, root)
    zh_rel = _relative(chinese, root)
    try:
        en_text = english.read_text(encoding="utf-8")
        zh_text = chinese.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return [f"{en_rel} <-> {zh_rel}: cannot read UTF-8 pair: {error}"]

    for source, text, counterpart, label in (
        (english, en_text, chinese, "English"),
        (chinese, zh_text, english, "Chinese"),
    ):
        labels, linked = _top_language_switch(text, source, counterpart, root)
        rel = _relative(source, root)
        if not labels:
            errors.append(f"{rel}: top language switch must contain both 'English' and '简体中文'")
        if not linked:
            errors.append(
                f"{rel}: top language switch does not link to counterpart "
                f"{_relative(counterpart, root)}"
            )

    en_structure = _parse_structure(en_text)
    zh_structure = _parse_structure(zh_text)

    for label, structure, rel in (
        ("English", en_structure, en_rel),
        ("Chinese", zh_structure, zh_rel),
    ):
        if structure["unclosed"] is not None:
            errors.append(f"{rel}:{structure['unclosed']}: unclosed code fence")

    en_headings = en_structure["headings"]
    zh_headings = zh_structure["headings"]
    en_levels = [level for _, level in en_headings]
    zh_levels = [level for _, level in zh_headings]
    if en_levels != zh_levels:
        errors.append(
            f"{en_rel} <-> {zh_rel}: heading levels differ: "
            f"EN={en_levels} ZH={zh_levels}"
        )

    en_fences = en_structure["fences"]
    zh_fences = zh_structure["fences"]
    en_languages = [language for _, language in en_fences]
    zh_languages = [language for _, language in zh_fences]
    if en_languages != zh_languages:
        errors.append(
            f"{en_rel} <-> {zh_rel}: code fence sequence differs: "
            f"EN={en_languages} ZH={zh_languages}"
        )

    for key, label in (("table_lines", "table row"), ("images", "image")):
        if en_structure[key] != zh_structure[key]:
            errors.append(
                f"{en_rel} <-> {zh_rel}: {label} count differs: "
                f"EN={en_structure[key]} ZH={zh_structure[key]}"
            )
    return errors


def _collect_pairs(root: Path, require_course: bool) -> tuple[dict[Path, Path], list[str], list[str]]:
    pairs: dict[Path, Path] = {}
    errors: list[str] = []
    notes: list[str] = []

    def add_pair(english: Path, chinese: Path, *, required: bool) -> None:
        english_exists = english.is_file()
        chinese_exists = chinese.is_file()
        if not english_exists and not chinese_exists:
            if required:
                errors.append(
                    f"missing required pair: {_relative(english, root)} / {_relative(chinese, root)}"
                )
            return
        if not english_exists:
            errors.append(f"missing English counterpart: {_relative(english, root)} (Chinese exists: {_relative(chinese, root)})")
            return
        if not chinese_exists:
            errors.append(f"missing Chinese counterpart: {_relative(chinese, root)} (English exists: {_relative(english, root)})")
            return
        pairs[english.resolve()] = chinese.resolve()

    for relative in REQUIRED_ROOT_PAIRS:
        english = root / relative
        add_pair(english, _chinese_counterpart(english), required=True)

    course = root / "course"
    if not course.is_dir():
        if require_course:
            errors.append("course/ directory is missing (required by --require-course)")
        else:
            notes.append("course/ directory not found; course pairs were skipped")
    else:
        course_files = sorted(
            path for path in course.rglob("*.md") if "__pycache__" not in path.parts
        )
        for path in course_files:
            if _is_chinese(path):
                english = _english_counterpart(path)
                if not english.is_file():
                    errors.append(
                        f"missing English counterpart: {_relative(english, root)} "
                        f"(Chinese exists: {_relative(path, root)})"
                    )
            else:
                chinese = _chinese_counterpart(path)
                if not chinese.is_file():
                    errors.append(
                        f"missing Chinese counterpart: {_relative(chinese, root)} "
                        f"(English exists: {_relative(path, root)})"
                    )
                else:
                    pairs.setdefault(path.resolve(), chinese.resolve())

    return pairs, errors, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-course",
        action="store_true",
        help="Fail if the course/ directory is missing (use in CI once the course exists).",
    )
    args = parser.parse_args(argv)

    pairs, errors, notes = _collect_pairs(REPO_ROOT, args.require_course)
    for english, chinese in sorted(pairs.items(), key=lambda item: _relative(item[0], REPO_ROOT)):
        errors.extend(_compare_pair(english, chinese, REPO_ROOT))

    for note in notes:
        print(f"NOTE  {note}")
    for error in errors:
        print(f"ERROR {error}")

    single_language = sorted(
        path.name
        for path in REPO_ROOT.glob("*.md")
        if path.name not in {_relative(en, REPO_ROOT) for en in pairs}
        and not path.name.endswith(CHINESE_SUFFIX)
    )
    if single_language:
        print(f"Single-language root Markdown allowed (not paired): {', '.join(single_language)}")

    print(f"Checked {len(pairs)} English/Chinese pairs.")
    print(f"Result: {len(errors)} error(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
