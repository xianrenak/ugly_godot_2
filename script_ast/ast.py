from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FunctionDecl:
    name: str
    name_index: int
    start_line: int
    end_line: int


@dataclass(frozen=True)
class ConstDecl:
    name: str
    name_index: int
    start_line: int
    end_line: int
    expression: str
    inlineable: bool
    skip_reason: str | None = None


@dataclass(frozen=True)
class EnumDecl:
    name: str
    name_index: int
    start_line: int
    end_line: int
    members: dict[str, int]
    skip_reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScriptSymbolDecl:
    name: str
    name_index: int
    kind: str
    start_line: int
    end_line: int


@dataclass(frozen=True)
class QualifiedRef:
    parts: tuple[str, ...]
    token_indexes: tuple[int, ...]
    kind: str
    line: int


@dataclass
class ScriptModule:
    rel_path: str
    text: str
    tokens: list
    lines: list[str]
    functions: list[FunctionDecl] = field(default_factory=list)
    consts: list[ConstDecl] = field(default_factory=list)
    enums: list[EnumDecl] = field(default_factory=list)
    script_symbols: list[ScriptSymbolDecl] = field(default_factory=list)
    qualified_refs: list[QualifiedRef] = field(default_factory=list)
