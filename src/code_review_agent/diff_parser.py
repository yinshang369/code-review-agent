"""Unified-diff parsing without executing or interpreting repository code."""

from __future__ import annotations

import re

from .domain import Hunk, RepositoryFile


_HUNK_HEADER = re.compile(
    r"^@@ -(?P<old_start>\d+)(?:,(?P<old_count>\d+))? \+(?P<new_start>\d+)(?:,(?P<new_count>\d+))? @@(?P<context>.*)$"
)


def parse_unified_diff(diff: str, *, fallback_path: str | None = None) -> tuple[RepositoryFile, ...]:
    """Return changed files, preserving each file's exact input patch text."""
    if not diff:
        return ()
    chunks = _split_file_patches(diff)
    if not chunks and fallback_path is not None:
        chunks = [(fallback_path, diff)]
    return tuple(_parse_file(path, patch) for path, patch in chunks)


def _split_file_patches(diff: str) -> list[tuple[str, str]]:
    starts = [match.start() for match in re.finditer(r"(?m)^diff --git ", diff)]
    chunks: list[tuple[str, str]] = []
    for index, start in enumerate(starts):
        patch = diff[start : starts[index + 1] if index + 1 < len(starts) else len(diff)]
        path = _path_from_patch(patch)
        if path is not None:
            chunks.append((path, patch))
    return chunks


def _path_from_patch(patch: str) -> str | None:
    for line in patch.splitlines():
        if line.startswith("+++ "):
            value = line[4:]
            if value != "/dev/null":
                return value.removeprefix("b/")
        if line.startswith("--- "):
            value = line[4:]
            if value != "/dev/null":
                return value.removeprefix("a/")
    return None


def _parse_file(path: str, patch: str) -> RepositoryFile:
    hunks: list[Hunk] = []
    lines = patch.splitlines()
    index = 0
    while index < len(lines):
        match = _HUNK_HEADER.match(lines[index])
        if not match:
            index += 1
            continue
        new_line = int(match["new_start"])
        added: list[int] = []
        header = lines[index]
        index += 1
        while index < len(lines) and not _HUNK_HEADER.match(lines[index]):
            line = lines[index]
            if line.startswith("+") and not line.startswith("+++"):
                added.append(new_line)
                new_line += 1
            elif line.startswith("-") and not line.startswith("---"):
                pass
            elif not line.startswith("\\"):
                new_line += 1
            index += 1
        hunks.append(
            Hunk(
                old_start=int(match["old_start"]),
                old_count=int(match["old_count"] or 1),
                new_start=int(match["new_start"]),
                new_count=int(match["new_count"] or 1),
                header=header,
                added_lines=tuple(added),
            )
        )
    return RepositoryFile(
        path=path,
        patch=patch,
        hunks=tuple(hunks),
        is_binary="GIT binary patch" in patch or "Binary files " in patch,
    )
