from __future__ import annotations

import os
from typing import Callable, Optional

# Tools que executam código/comandos arbitrários no sistema (RCE).
# Diferente das path-tools, elas NÃO são confinadas por check_permission,
# então passam por este gate de aprovação explícita.
DANGEROUS_TOOLS = {"run_python", "run_shell"}

# callback(tool_name, args) -> True se o usuário aprovar a execução.
ApprovalCallback = Callable[[str, dict], bool]


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


def requires_approval(tool_name: str) -> bool:
    return tool_name in DANGEROUS_TOOLS


def check_approval(
    tool_name: str,
    args: dict,
    callback: Optional[ApprovalCallback],
) -> tuple[bool, str]:
    """
    Gate para tools perigosas (execução arbitrária). Ordem de decisão:

    1. IA_ALLOW_UNATTENDED_EXEC=1 (ou IA_FULL_ACCESS=1)
         -> aprova automaticamente. Modo autônomo, opt-in EXPLÍCITO.
    2. callback interativo registrado (ex.: CLI)
         -> pergunta ao humano; segue a resposta.
    3. nenhum dos dois (GUI/web/headless sem opt-in)
         -> NEGA. Default seguro: sem humano no loop, não roda código.

    Retorna (permitido, motivo_da_negacao).
    """
    if not requires_approval(tool_name):
        return True, ""

    if _env_flag("IA_ALLOW_UNATTENDED_EXEC") or _env_flag("IA_FULL_ACCESS"):
        return True, ""

    if callback is not None:
        try:
            approved = bool(callback(tool_name, args))
        except Exception:
            approved = False
        if approved:
            return True, ""
        return False, "Execução recusada pelo usuário"

    return False, (
        f"'{tool_name}' executa código/comando arbitrário e exige aprovação humana. "
        "Use a CLI para confirmar interativamente, ou defina IA_ALLOW_UNATTENDED_EXEC=1 "
        "para permitir execução autônoma (use com cautela)."
    )
