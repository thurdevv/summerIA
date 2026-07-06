"""Tool filtering — bloqueia tools por NOME (complementa permissions.py que bloqueia por path).

Útil para criar modos restritos:
- "Summer Kids" = sem run_shell, http_post
- "Summer Sandbox" = sem nada que escreva
- "Summer Read-only" = só read_file, list_dir, grep_files, find_files

Configuração via env:
- IA_DENY_TOOLS=run_shell,http_post  → bloqueia exatamente esses nomes
- IA_DENY_TOOL_PREFIXES=run_,http_   → bloqueia qualquer tool que comece com esses prefixos
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolFilter:
    deny_names: frozenset[str] = field(default_factory=frozenset)
    deny_prefixes: tuple[str, ...] = ()

    @classmethod
    def from_iterables(
        cls,
        deny_names: list[str] | None = None,
        deny_prefixes: list[str] | None = None,
    ) -> "ToolFilter":
        return cls(
            deny_names=frozenset((name or "").strip().lower() for name in (deny_names or []) if (name or "").strip()),
            deny_prefixes=tuple((p or "").strip().lower() for p in (deny_prefixes or []) if (p or "").strip()),
        )

    def is_blocked(self, tool_name: str) -> bool:
        lowered = tool_name.lower()
        if lowered in self.deny_names:
            return True
        return any(lowered.startswith(p) for p in self.deny_prefixes)

    def has_rules(self) -> bool:
        return bool(self.deny_names) or bool(self.deny_prefixes)


def from_env() -> ToolFilter:
    """Lê IA_DENY_TOOLS e IA_DENY_TOOL_PREFIXES do ambiente."""
    raw_names = os.getenv("IA_DENY_TOOLS", "").strip()
    raw_prefixes = os.getenv("IA_DENY_TOOL_PREFIXES", "").strip()
    names = [n.strip() for n in raw_names.split(",") if n.strip()] if raw_names else []
    prefixes = [p.strip() for p in raw_prefixes.split(",") if p.strip()] if raw_prefixes else []
    return ToolFilter.from_iterables(deny_names=names, deny_prefixes=prefixes)
