from __future__ import annotations

import re

from .ast import ConstDecl, EnumDecl, FunctionDecl, QualifiedRef, ScriptModule, ScriptSymbolDecl


FUNC_LINE_RE = re.compile(r"^\s*func\s+([A-Za-z_][A-Za-z0-9_]*)\b")
CONST_LINE_RE = re.compile(r"^\s*const\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?::[^=]+)?\s*(?::=|=)\s*(.*)$")
ENUM_LINE_RE = re.compile(r"^\s*enum\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")
VAR_LINE_RE = re.compile(r"^\s*(?:@[\w_]+(?:\([^)]*\))?\s*)*(?:static\s+)?var\s+([A-Za-z_][A-Za-z0-9_]*)\b")


def _significant_indexes(tokens: list) -> list[int]:
    return [index for index, token in enumerate(tokens) if token.kind not in {"ws", "newline", "comment"}]


def _next_significant(tokens: list, index: int) -> int | None:
    for cursor in range(index + 1, len(tokens)):
        if tokens[cursor].kind not in {"ws", "newline", "comment"}:
            return cursor
    return None


def _previous_significant(tokens: list, index: int) -> int | None:
    for cursor in range(index - 1, -1, -1):
        if tokens[cursor].kind not in {"ws", "newline", "comment"}:
            return cursor
    return None


def _token_index_for_function_name(tokens: list, line_number: int, function_name: str) -> int | None:
    for index, token in enumerate(tokens):
        if token.line != line_number or token.kind != "ident":
            continue
        if token.text == function_name:
            prev_index = _previous_significant(tokens, index)
            if prev_index is not None and tokens[prev_index].text == "func":
                return index
    return None


def _token_index_for_top_level_name(tokens: list, line_number: int, keyword: str, name: str) -> int | None:
    for index, token in enumerate(tokens):
        if token.line != line_number or token.kind != "ident" or token.text != name:
            continue
        prev_index = _previous_significant(tokens, index)
        if prev_index is not None and tokens[prev_index].text == keyword:
            return index
    return None


def _collect_block(lines: list[str], start_index: int, legacy) -> tuple[int, str]:
    parts = [lines[start_index]]
    depth = legacy.bracket_delta(legacy.mask_non_code(lines[start_index]))
    end_index = start_index
    while depth > 0 and end_index + 1 < len(lines):
        end_index += 1
        parts.append(lines[end_index])
        depth += legacy.bracket_delta(legacy.mask_non_code(lines[end_index]))
    return end_index, "\n".join(parts)


def _parse_enum_members(body: str) -> tuple[dict[str, int], tuple[str, ...]]:
    members: dict[str, int] = {}
    skipped: list[str] = []
    current_value = 0
    for part in [chunk.strip() for chunk in body.split(",") if chunk.strip()]:
        if "=" in part:
            name, raw_value = [piece.strip() for piece in part.split("=", 1)]
            try:
                current_value = int(raw_value, 0)
            except ValueError:
                skipped.append(f"{name}: unsupported enum value {raw_value!r}")
                continue
        else:
            name = part
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
            skipped.append(f"{name}: unsupported enum member syntax")
            continue
        members[name] = current_value
        current_value += 1
    return members, tuple(skipped)


def _parse_functions(module: ScriptModule, legacy) -> list[FunctionDecl]:
    functions: list[FunctionDecl] = []
    non_code_lines = legacy.multiline_string_lines(module.text)
    for line_number, raw_line in enumerate(module.lines, start=1):
        if legacy.leading_indent(raw_line) != 0:
            continue
        masked = legacy.mask_non_code(raw_line)
        match = FUNC_LINE_RE.match(masked)
        if not match:
            continue
        name = match.group(1)
        name_index = _token_index_for_function_name(module.tokens, line_number, name)
        if name_index is None:
            continue
        functions.append(
            FunctionDecl(
                name=name,
                name_index=name_index,
                start_line=line_number,
                end_line=legacy.function_end_line(module.lines, line_number, non_code_lines),
            )
        )
    return functions


def _parse_consts(module: ScriptModule, legacy) -> list[ConstDecl]:
    declarations: list[ConstDecl] = []
    index = 0
    while index < len(module.lines):
        raw_line = module.lines[index]
        if legacy.leading_indent(raw_line) != 0:
            index += 1
            continue
        masked = legacy.mask_non_code(raw_line)
        match = CONST_LINE_RE.match(masked)
        if not match:
            index += 1
            continue
        name = match.group(1)
        name_index = _token_index_for_top_level_name(module.tokens, index + 1, "const", name)
        end_index, rendered = _collect_block(module.lines, index, legacy)
        expression = rendered.split("=", 1)[1] if "=" in rendered else rendered.split(":=", 1)[1]
        expression = expression.strip()
        inlineable = True
        skip_reason = None
        if "preload(" in expression or "load(" in expression:
            inlineable = False
            skip_reason = "kept preload/load constant"
        elif not expression:
            inlineable = False
            skip_reason = "empty const expression"
        if name_index is not None:
            declarations.append(
                ConstDecl(
                    name=name,
                    name_index=name_index,
                    start_line=index + 1,
                    end_line=end_index + 1,
                    expression=expression,
                    inlineable=inlineable,
                    skip_reason=skip_reason,
                )
            )
        index = end_index + 1
    return declarations


def _parse_enums(module: ScriptModule, legacy) -> list[EnumDecl]:
    declarations: list[EnumDecl] = []
    index = 0
    while index < len(module.lines):
        raw_line = module.lines[index]
        if legacy.leading_indent(raw_line) != 0:
            index += 1
            continue
        masked = legacy.mask_non_code(raw_line)
        match = ENUM_LINE_RE.match(masked)
        if not match:
            index += 1
            continue
        name = match.group(1)
        name_index = _token_index_for_top_level_name(module.tokens, index + 1, "enum", name)
        end_index, block = _collect_block(module.lines, index, legacy)
        body = block.split("{", 1)[1].rsplit("}", 1)[0] if "{" in block and "}" in block else ""
        members, skip_reasons = _parse_enum_members(body)
        if name_index is not None:
            declarations.append(
                EnumDecl(
                    name=name,
                    name_index=name_index,
                    start_line=index + 1,
                    end_line=end_index + 1,
                    members=members,
                    skip_reasons=skip_reasons,
                )
            )
        index = end_index + 1
    return declarations


def _parse_script_symbols(module: ScriptModule, legacy) -> list[ScriptSymbolDecl]:
    declarations: list[ScriptSymbolDecl] = []
    seen_names: set[str] = set()

    for const_decl in module.consts:
        declarations.append(
            ScriptSymbolDecl(
                name=const_decl.name,
                name_index=const_decl.name_index,
                kind="const",
                start_line=const_decl.start_line,
                end_line=const_decl.end_line,
            )
        )
        seen_names.add(const_decl.name)

    for line_number, raw_line in enumerate(module.lines, start=1):
        if legacy.leading_indent(raw_line) != 0:
            continue
        masked = legacy.mask_non_code(raw_line)
        match = VAR_LINE_RE.match(masked)
        if not match:
            continue
        name = match.group(1)
        if name in seen_names:
            continue
        name_index = _token_index_for_top_level_name(module.tokens, line_number, "var", name)
        if name_index is None:
            continue
        declarations.append(
            ScriptSymbolDecl(
                name=name,
                name_index=name_index,
                kind="var",
                start_line=line_number,
                end_line=line_number,
            )
        )
        seen_names.add(name)

    return declarations


def _parse_qualified_refs(module: ScriptModule) -> list[QualifiedRef]:
    refs: list[QualifiedRef] = []
    tokens = module.tokens
    significant = _significant_indexes(tokens)
    cursor = 0

    while cursor < len(significant):
        token_index = significant[cursor]
        token = tokens[token_index]
        if token.kind != "ident":
            cursor += 1
            continue
        prev_sig = significant[cursor - 1] if cursor > 0 else None
        if prev_sig is not None and tokens[prev_sig].text == ".":
            cursor += 1
            continue

        parts = [token.text]
        indexes = [token_index]
        lookahead_cursor = cursor + 1
        while lookahead_cursor + 1 < len(significant):
            dot_index = significant[lookahead_cursor]
            ident_index = significant[lookahead_cursor + 1]
            if tokens[dot_index].text != "." or tokens[ident_index].kind != "ident":
                break
            parts.append(tokens[ident_index].text)
            indexes.append(ident_index)
            lookahead_cursor += 2

        next_sig = significant[lookahead_cursor] if lookahead_cursor < len(significant) else None
        next_next_sig = significant[lookahead_cursor + 1] if lookahead_cursor + 1 < len(significant) else None
        kind = "identifier"
        if next_sig is not None and tokens[next_sig].text == "(":
            kind = "call" if len(parts) == 1 else "member_call"
        elif (
            len(parts) == 1
            and next_sig is not None
            and next_next_sig is not None
            and tokens[next_sig].text == "."
            and tokens[next_next_sig].text == "bind"
        ):
            kind = "bind_target"
        elif len(parts) > 1:
            kind = "member_access"

        refs.append(
            QualifiedRef(
                parts=tuple(parts),
                token_indexes=tuple(indexes),
                kind=kind,
                line=token.line,
            )
        )
        cursor = lookahead_cursor
    return refs


def parse_script(rel_path: str, text: str, legacy) -> ScriptModule:
    module = ScriptModule(
        rel_path=rel_path,
        text=text,
        tokens=legacy.tokenize(text),
        lines=text.splitlines(),
    )
    module.functions = _parse_functions(module, legacy)
    module.consts = _parse_consts(module, legacy)
    module.enums = _parse_enums(module, legacy)
    module.script_symbols = _parse_script_symbols(module, legacy)
    module.qualified_refs = _parse_qualified_refs(module)
    return module
