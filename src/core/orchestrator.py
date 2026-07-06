from __future__ import annotations

import os
from pathlib import Path

from pydantic import ValidationError

from src.core.contracts import ToolExecutionRequest, ToolResult, RuntimeErrorMessage
from src.core.planner import Planner
from src.execution.executor import Executor
from src.safety.approval import ApprovalCallback, check_approval
from src.safety.permissions import PATH_TOOLS as LOCAL_PATH_TOOLS, check_permission
from src.safety.tool_filter import ToolFilter
from src.safety.validator import validate
from src.tools.registry import TOOL_REGISTRY


def _resolve_against_workdir(args: dict) -> dict:
    """Retorna SEMPRE uma cópia do dict. Resolve `path` relativo contra o workdir atual."""
    new_args = dict(args)
    workdir = os.getenv("IA_CURRENT_WORKDIR", "").strip()
    if not workdir:
        return new_args
    raw = new_args.get("path")
    if not raw:
        return new_args
    raw_str = str(raw).strip()
    if not raw_str:
        return new_args
    p = Path(raw_str).expanduser()
    if p.is_absolute():
        return new_args
    new_args["path"] = str(Path(workdir).expanduser() / p)
    return new_args


class Orchestrator:
    """Executa uma tool: filter -> normalize -> registry -> validate -> permission -> executor."""

    def __init__(
        self,
        planner: Planner,
        executor: Executor,
        tool_filter: ToolFilter | None = None,
        approval_callback: ApprovalCallback | None = None,
    ):
        self.planner = planner
        self.executor = executor
        self.tool_filter = tool_filter or ToolFilter()
        self.approval_callback = approval_callback

    def execute_tool(self, tool: str, args: dict, user_input: str) -> ToolResult:
        try:
            req = ToolExecutionRequest(tool=tool, args=args if isinstance(args, dict) else {})
        except ValidationError as e:
            return ToolResult(
                ok=False,
                tool="runtime",
                output=RuntimeErrorMessage(
                    code="SCHEMA_TOOL_REQUEST",
                    user_message="Erro de validacao da requisicao da ferramenta",
                    technical_detail=str(e),
                ).to_text(),
            )

        tool = req.tool
        args = req.args

        if self.tool_filter.is_blocked(tool):
            return ToolResult(
                ok=False,
                tool=tool or "",
                output=RuntimeErrorMessage(
                    code="TOOL_FILTERED",
                    user_message=f"Ferramenta '{tool}' bloqueada pela configuração",
                    technical_detail="ToolFilter denied by name",
                ).to_text(),
            )

        if tool not in TOOL_REGISTRY:
            return ToolResult(
                ok=False,
                tool=tool or "",
                output=RuntimeErrorMessage(
                    code="TOOL_NOT_FOUND",
                    user_message=f"Ferramenta '{tool}' nao encontrada",
                    technical_detail="verifique TOOL_REGISTRY",
                ).to_text(),
            )

        normalized_args = self.planner.normalize_args(tool, args, user_input)
        # Só resolve contra workdir se for uma tool que opera em arquivos locais.
        # Tools como fetch_github_file usam `path` dentro do repo remoto, não local.
        if tool in LOCAL_PATH_TOOLS:
            normalized_args = _resolve_against_workdir(normalized_args)

        valid, error = validate(tool, normalized_args)
        if not valid:
            return ToolResult(
                ok=False,
                tool=tool,
                output=RuntimeErrorMessage(
                    code="TOOL_ARGS_INVALID",
                    user_message="Argumentos invalidos para a ferramenta",
                    technical_detail=error or "",
                ).to_text(),
            )

        allowed, error = check_permission(tool, normalized_args)
        if not allowed:
            return ToolResult(
                ok=False,
                tool=tool,
                output=RuntimeErrorMessage(
                    code="TOOL_PERMISSION_DENIED",
                    user_message="Permissao negada para executar a ferramenta",
                    technical_detail=error or "",
                ).to_text(),
            )

        # Gate para tools de execução arbitrária (run_python/run_shell), que NÃO
        # são cobertas por check_permission. Exige aprovação humana ou opt-in.
        approved, approval_error = check_approval(tool, normalized_args, self.approval_callback)
        if not approved:
            return ToolResult(
                ok=False,
                tool=tool,
                output=RuntimeErrorMessage(
                    code="TOOL_APPROVAL_DENIED",
                    user_message="Execução não aprovada",
                    technical_detail=approval_error or "",
                ).to_text(),
            )

        result = self.executor.execute(tool, normalized_args)
        return ToolResult(ok=True, tool=tool, output=str(result))
