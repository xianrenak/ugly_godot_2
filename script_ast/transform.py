from __future__ import annotations

from .ast import ScriptModule


def _previous_significant(tokens: list, index: int) -> int | None:
    for cursor in range(index - 1, -1, -1):
        if tokens[cursor].kind not in {"ws", "newline", "comment"}:
            return cursor
    return None


def _next_significant(tokens: list, index: int) -> int | None:
    for cursor in range(index + 1, len(tokens)):
        if tokens[cursor].kind not in {"ws", "newline", "comment"}:
            return cursor
    return None


def rewrite_function_identifiers(text: str, module: ScriptModule, function_map: dict[str, str], legacy) -> str:
    if not function_map:
        return text

    tokens = legacy.tokenize(text)
    replacements: dict[int, str] = {}
    for function in module.functions:
        if function.name in function_map:
            replacements[function.name_index] = function_map[function.name]

    for ref in module.qualified_refs:
        if len(ref.parts) != 1 or ref.parts[0] not in function_map:
            if len(ref.parts) >= 2 and ref.parts[0] in function_map and ref.parts[1] == "bind":
                replacements[ref.token_indexes[0]] = function_map[ref.parts[0]]
            elif ref.kind == "member_call" and ref.parts[-1] in function_map:
                replacements[ref.token_indexes[-1]] = function_map[ref.parts[-1]]
            continue
        if ref.kind in {"call", "bind_target"}:
            replacements[ref.token_indexes[0]] = function_map[ref.parts[0]]

    rewritten: list[str] = []
    for index, token in enumerate(tokens):
        rewritten.append(replacements.get(index, token.text))
    return "".join(rewritten)


def rewrite_script_symbols(text: str, module: ScriptModule, script_symbol_map: dict[str, str], legacy) -> str:
    if not script_symbol_map:
        return text

    tokens = legacy.tokenize(text)
    replacements: dict[int, str] = {}

    for declaration in module.script_symbols:
        if declaration.name in script_symbol_map:
            replacements[declaration.name_index] = script_symbol_map[declaration.name]

    for ref in module.qualified_refs:
        if not ref.parts:
            continue
        first_name = ref.parts[0]
        if first_name in script_symbol_map:
            replacements[ref.token_indexes[0]] = script_symbol_map[first_name]
        elif len(ref.parts) >= 2 and ref.parts[0] == "self" and ref.parts[1] in script_symbol_map:
            replacements[ref.token_indexes[1]] = script_symbol_map[ref.parts[1]]

    rewritten: list[str] = []
    for index, token in enumerate(tokens):
        rewritten.append(replacements.get(index, token.text))
    return "".join(rewritten)


def collect_protected_enum_names(modules: list[ScriptModule]) -> dict[str, set[str]]:
    protected = {module.rel_path: set() for module in modules}
    enum_names_by_module = {
        module.rel_path: {enum.name for enum in module.enums}
        for module in modules
    }

    for module in modules:
        enum_names = enum_names_by_module[module.rel_path]
        if not enum_names:
            continue
        for other in modules:
            if other.rel_path == module.rel_path:
                continue
            for ref in other.qualified_refs:
                for enum_name in enum_names:
                    if enum_name in ref.parts[:-1]:
                        protected[module.rel_path].add(enum_name)
    return protected


def inline_constants_and_enums(
    text: str,
    module: ScriptModule,
    *,
    inline_constants: bool,
    inline_enums: bool,
    protected_enum_names: set[str] | None = None,
) -> tuple[str, list[str], list[str]]:
    protected_enum_names = protected_enum_names or set()
    remove_lines: set[int] = set()
    skipped: list[str] = []
    actions: list[str] = []
    const_map: dict[str, str] = {}
    enum_map: dict[tuple[str, str], int] = {}

    if inline_constants:
        for const in module.consts:
            if const.inlineable:
                const_map[const.name] = const.expression
                remove_lines.update(range(const.start_line, const.end_line + 1))
            elif const.skip_reason:
                skipped.append(f"{const.name}: {const.skip_reason}")
        if const_map:
            actions.append(f"inline_constants:{len(const_map)}")

    if inline_enums:
        for enum_decl in module.enums:
            if enum_decl.name in protected_enum_names:
                skipped.append(f"{enum_decl.name}: kept for external enum access")
                continue
            for skip_reason in enum_decl.skip_reasons:
                skipped.append(f"{enum_decl.name}.{skip_reason}")
            if enum_decl.members:
                for member_name, value in enum_decl.members.items():
                    enum_map[(enum_decl.name, member_name)] = value
                remove_lines.update(range(enum_decl.start_line, enum_decl.end_line + 1))
        if enum_map:
            actions.append(f"inline_enums:{len(enum_map)}")

    if not const_map and not enum_map and not remove_lines:
        return text, actions, skipped

    skip_indexes: set[int] = set()
    replacements: dict[int, str] = {}
    tokens = module.tokens

    for ref in module.qualified_refs:
        if ref.parts and ref.parts[0] in const_map and ref.line not in remove_lines:
            token_index = ref.token_indexes[0]
            prev_index = _previous_significant(tokens, token_index)
            next_index = _next_significant(tokens, token_index)
            if prev_index is not None and tokens[prev_index].text == ".":
                continue
            if next_index is not None and tokens[next_index].text in {":=", "="}:
                continue
            replacements[token_index] = f"({const_map[ref.parts[0]]})"

        if len(ref.parts) == 2 and (ref.parts[0], ref.parts[1]) in enum_map and ref.line not in remove_lines:
            replacements[ref.token_indexes[0]] = str(enum_map[(ref.parts[0], ref.parts[1])])
            skip_indexes.add(ref.token_indexes[1])
            for cursor in range(ref.token_indexes[0] + 1, ref.token_indexes[1]):
                if tokens[cursor].kind not in {"ws", "newline", "comment"} or tokens[cursor].text == ".":
                    skip_indexes.add(cursor)

    rewritten: list[str] = []
    for index, token in enumerate(tokens):
        if token.line in remove_lines:
            continue
        if index in skip_indexes:
            continue
        rewritten.append(replacements.get(index, token.text))

    return "".join(rewritten), actions, skipped
