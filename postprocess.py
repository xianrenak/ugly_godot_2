from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from script_ast import inline_constants_and_enums, parse_script


ANNOTATION_ONLY_RE = re.compile(r"^\s*@[A-Za-z_][A-Za-z0-9_]*(?:\([^)]*\))?\s*$")


@dataclass
class PostprocessResult:
    code: str
    actions: list[str] = field(default_factory=list)
    skipped_items: list[str] = field(default_factory=list)


def _line_indent(raw_line: str) -> str:
    return raw_line[: len(raw_line) - len(raw_line.lstrip(" \t"))]


def _strip_comments(text: str, legacy) -> str:
    lines = []
    for raw_line in text.splitlines():
        indent = _line_indent(raw_line)
        tokens = legacy.tokenize(raw_line[len(indent):])
        pieces = [token.text for token in tokens if token.kind != "comment"]
        lines.append(indent + "".join(pieces).rstrip())
    return "\n".join(lines) + "\n"


def _strip_editor_annotations(text: str) -> str:
    kept = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("@tool") or ANNOTATION_ONLY_RE.match(stripped):
            continue
        kept.append(raw_line)
    return "\n".join(kept) + ("\n" if kept else "")


def _compact_code_line(raw_line: str, legacy) -> str:
    indent = _line_indent(raw_line)
    tokens = legacy.tokenize(raw_line[len(indent):])
    pieces: list[str] = []
    previous = None

    for token in tokens:
        if token.kind in {"ws", "comment", "newline"}:
            continue
        need_space = False
        if previous is not None:
            prev_text = previous.text
            if previous.kind in {"ident", "number", "string"} and token.kind in {"ident", "number", "string"}:
                need_space = True
            elif prev_text in {")", "]", "}"} and token.kind in {"ident", "number", "string"}:
                need_space = True
            elif previous.kind in {"ident", "number", "string"} and token.text == "@":
                need_space = True
        if need_space:
            pieces.append(" ")
        pieces.append(token.text)
        previous = token

    return indent + "".join(pieces).rstrip()


def _strip_extraneous_spacing(text: str, legacy) -> str:
    compacted = [_compact_code_line(raw_line, legacy) for raw_line in text.splitlines()]
    return "\n".join(compacted) + ("\n" if compacted else "")


def _strip_empty_lines(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return "\n".join(lines) + ("\n" if lines else "")


def _top_level_function_blocks(lines: list[str], legacy) -> list[tuple[int, int]]:
    blocks: list[tuple[int, int]] = []
    index = 0
    while index < len(lines):
        raw_line = lines[index]
        masked = legacy.mask_non_code(raw_line)
        if legacy.leading_indent(raw_line) == 0 and re.match(r"^\s*func\s+", masked):
            end_index = index
            while end_index + 1 < len(lines):
                next_line = lines[end_index + 1]
                if next_line.strip() and legacy.leading_indent(next_line) == 0:
                    break
                end_index += 1
            blocks.append((index, end_index))
            index = end_index + 1
            continue
        index += 1
    return blocks


def _shuffle_top_level(text: str, legacy, rel_path: str, seed: int) -> str:
    lines = text.splitlines()
    blocks = _top_level_function_blocks(lines, legacy)
    if len(blocks) < 2:
        return text

    function_chunks = [lines[start : end + 1] for start, end in blocks]
    ordered = sorted(
        function_chunks,
        key=lambda chunk: hashlib.sha1(f"{seed}:{rel_path}:{chunk[0]}".encode("utf-8")).hexdigest(),
    )

    rebuilt: list[str] = []
    cursor = 0
    for (start, end), chunk in zip(blocks, ordered):
        rebuilt.extend(lines[cursor:start])
        rebuilt.extend(chunk)
        cursor = end + 1
    rebuilt.extend(lines[cursor:])
    return "\n".join(rebuilt) + ("\n" if rebuilt else "")


def apply_postprocess(
    rel_path: str,
    text: str,
    options,
    legacy,
    seed: int,
    *,
    script_module=None,
    protected_enum_names: set[str] | None = None,
) -> PostprocessResult:
    result = PostprocessResult(code=text)
    protected_enum_names = protected_enum_names or set()
    module = script_module or parse_script(rel_path, text, legacy)

    if options.inline_constants or options.inline_enums:
        result.code, actions, skipped = inline_constants_and_enums(
            result.code,
            module,
            inline_constants=options.inline_constants,
            inline_enums=options.inline_enums,
            protected_enum_names=protected_enum_names,
        )
        result.actions.extend(actions)
        result.skipped_items.extend(skipped)

    if options.strip_comments:
        result.code = _strip_comments(result.code, legacy)
        result.actions.append("strip_comments")

    if options.strip_editor_annotations:
        result.code = _strip_editor_annotations(result.code)
        result.actions.append("strip_editor_annotations")

    if options.shuffle_top_level:
        shuffled = _shuffle_top_level(result.code, legacy, rel_path, seed)
        if shuffled != result.code:
            result.code = shuffled
            result.actions.append("shuffle_top_level")

    if options.strip_extraneous_spacing:
        result.code = _strip_extraneous_spacing(result.code, legacy)
        result.actions.append("strip_extraneous_spacing")

    if options.strip_empty_lines:
        result.code = _strip_empty_lines(result.code)
        result.actions.append("strip_empty_lines")

    return result
