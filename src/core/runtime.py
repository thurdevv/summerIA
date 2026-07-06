from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable, Optional

from src.core.agent import Agent
from src.core.contracts import RuntimeErrorMessage
from src.core.orchestrator import Orchestrator
from src.core.personas import (
    DEFAULT_PERSONA_ID,
    Persona,
    create_user_persona_template,
    get_persona,
    list_personas,
    reload_personas,
)
from src.core.planner import Planner
from src.execution.executor import Executor
from src.memory.history import History
from src.memory.session_store import ConversationLogger
from src.memory.transcript import TranscriptStore
from src.safety.approval import ApprovalCallback
from src.safety.tool_filter import from_env as build_tool_filter


MAX_STEPS = int(os.getenv("IA_MAX_STEPS", "10"))
RESULT_PREVIEW_CHARS = 600


StepCallback = Callable[[dict], None]


def _default_step_callback(event: dict) -> None:
    kind = event.get("kind")
    if kind == "tool_start":
        args_str = json.dumps(event.get("args", {}), ensure_ascii=False)
        print(f"  [step {event['step']}] {event['tool']}({args_str})")
    elif kind == "tool_done":
        preview = (event.get("result") or "").replace("\n", " ")[:80]
        marker = "ok" if event.get("ok") else "fail"
        print(f"             -> {marker}: {preview}")
    elif kind == "max_steps":
        print(f"  [limite] {MAX_STEPS} passos atingido")


class PortRuntime:
    def __init__(
        self,
        step_callback: Optional[StepCallback] = None,
        approval_callback: Optional[ApprovalCallback] = None,
    ):
        self.agent = Agent()
        self.history = History()
        self.workdir = self._init_workdir()
        default_id = os.getenv("IA_DEFAULT_PERSONA", DEFAULT_PERSONA_ID).strip() or DEFAULT_PERSONA_ID
        self.persona: Persona = get_persona(default_id)
        self.tool_filter = build_tool_filter()
        self.orchestrator = Orchestrator(
            planner=Planner(),
            executor=Executor(),
            tool_filter=self.tool_filter,
            approval_callback=approval_callback,
        )
        self.transcript = TranscriptStore()
        self.logger = ConversationLogger()
        self.step_callback: StepCallback = step_callback or _default_step_callback

    # ---------- Persona ----------
    def set_persona(self, persona_id: str) -> Persona:
        new = get_persona(persona_id)
        prev = self.persona.id
        self.persona = new
        self.history.clear()
        self.transcript.append("persona_change", f"{prev} -> {new.id}")
        return new

    def current_persona(self) -> Persona:
        return self.persona

    def available_personas(self) -> list[Persona]:
        return list_personas()

    def reload_personas(self) -> int:
        """Recarrega personas do disco. Atualiza self.persona se ela mudou."""
        count = reload_personas()
        # Reaponta pro objeto novo (ou default se a persona ativa foi removida)
        self.persona = get_persona(self.persona.id)
        # Invalida cache de providers porque o modelo da persona pode ter mudado
        self.agent.clear_provider_cache()
        return count

    def create_persona_template(self, persona_id: str):
        """Cria template em ~/.summer/personas/<id>.yaml."""
        return create_user_persona_template(persona_id)

    def _init_workdir(self) -> Path:
        raw = os.getenv("IA_DEFAULT_WORKDIR", "~/Desktop")
        wd = Path(raw).expanduser().resolve()
        wd.mkdir(parents=True, exist_ok=True)
        self._publish_workdir(wd)
        return wd

    def _publish_workdir(self, wd: Path) -> None:
        os.environ["IA_CURRENT_WORKDIR"] = str(wd)
        existing = os.getenv("IA_WORKSPACE_ROOTS", "").strip()
        roots = [r.strip() for r in existing.split(";") if r.strip()] if existing else []
        if str(wd) not in roots:
            roots.append(str(wd))
            os.environ["IA_WORKSPACE_ROOTS"] = ";".join(roots)

    def set_workdir(self, path: str) -> Path:
        new = Path(path).expanduser().resolve()
        new.mkdir(parents=True, exist_ok=True)
        self.workdir = new
        self._publish_workdir(new)
        return new

    def current_workdir(self) -> Path:
        return self.workdir

    def reset_history(self) -> None:
        self.history.clear()

    # ---------- Loop principal ----------
    def _emit_step(self, event: dict) -> None:
        """Encaminha event para callback E para o transcript."""
        self.step_callback(event)
        kind = event.get("kind", "")
        if kind == "tool_start":
            args = event.get("args", {})
            self.transcript.append("tool_start", f"{event.get('tool')} {args}")
        elif kind == "tool_done":
            ok = "ok" if event.get("ok") else "fail"
            preview = (event.get("result") or "").replace("\n", " ")[:60]
            self.transcript.append("tool_done", f"{event.get('tool')} -> {ok}: {preview}")

    def run(self, user_input: str) -> str:
        history_snapshot = self.history.messages()
        scratch: list[dict[str, str]] = []
        tools_used: list[str] = []
        history_len_at_start = len(self.history)
        self.transcript.append("user_input", user_input[:120])

        def _log_outcome(text: str, success: bool) -> None:
            self.logger.log_turn(
                persona_id=self.persona.id,
                user_input=user_input,
                final_response=text,
                success=success,
                tools_used=tools_used,
                workdir=str(self.workdir),
                history_len=history_len_at_start,
            )

        for step in range(1, MAX_STEPS + 1):
            try:
                decision_raw = self.agent.decide_with_scratch(
                    user_input,
                    persona=self.persona,
                    history=history_snapshot,
                    scratch=scratch,
                )
            except Exception as e:
                err = RuntimeErrorMessage(
                    code="MODEL_REQUEST_FAILED",
                    user_message="Erro ao consultar modelo",
                    technical_detail=str(e),
                ).to_text()
                _log_outcome(err, success=False)
                return err

            decision = self.orchestrator.planner.parse_decision(decision_raw)
            if decision is None:
                err = RuntimeErrorMessage(
                    code="DECISION_SCHEMA_INVALID",
                    user_message="Resposta invalida da IA",
                    technical_detail=self.orchestrator.planner.last_error or "",
                ).to_text()
                _log_outcome(err, success=False)
                return err

            action = decision.action

            # Resposta final → encerra o turno
            if action == "response":
                final = decision.content if isinstance(decision.content, str) else ""
                if not final.strip():
                    err = RuntimeErrorMessage(
                        code="DECISION_RESPONSE_INVALID",
                        user_message="Resposta vazia",
                        technical_detail="content ausente",
                    ).to_text()
                    _log_outcome(err, success=False)
                    return err
                self.history.add_user(user_input)
                self.history.add_assistant(final)
                _log_outcome(final, success=True)
                return final

            # Defensivo: se vier multi_tool legado, pega o primeiro step
            if action == "multi_tool":
                if not decision.steps:
                    err = RuntimeErrorMessage(
                        code="DECISION_ACTION_INVALID",
                        user_message="Acao invalida da IA",
                        technical_detail="multi_tool vazio",
                    ).to_text()
                    _log_outcome(err, success=False)
                    return err
                first = decision.steps[0]
                if first.kind != "tool" or not first.tool:
                    err = RuntimeErrorMessage(
                        code="DECISION_ACTION_INVALID",
                        user_message="Acao invalida da IA",
                        technical_detail="primeiro step inválido",
                    ).to_text()
                    _log_outcome(err, success=False)
                    return err
                tool_name = first.tool
                tool_args = first.args
            elif action == "tool":
                tool_name = decision.tool or ""
                tool_args = decision.args
            else:
                err = RuntimeErrorMessage(
                    code="DECISION_ACTION_INVALID",
                    user_message="Acao invalida da IA",
                    technical_detail=f"action={action}",
                ).to_text()
                _log_outcome(err, success=False)
                return err

            # Visibilidade: tool_start
            self._emit_step({"kind": "tool_start", "step": step, "tool": tool_name, "args": tool_args})

            tool_result = self.orchestrator.execute_tool(tool_name, tool_args, user_input)
            tools_used.append(tool_name)

            self._emit_step({
                "kind": "tool_done",
                "step": step,
                "tool": tool_name,
                "ok": tool_result.ok,
                "result": tool_result.output,
            })

            # Adiciona ao scratch como (assistant decision, user resultado)
            scratch.append({"role": "assistant", "content": decision_raw})
            preview = tool_result.output if len(tool_result.output) <= RESULT_PREVIEW_CHARS else tool_result.output[:RESULT_PREVIEW_CHARS] + "\n... (truncado)"
            scratch.append({
                "role": "user",
                "content": f"<RESULTADO ferramenta=\"{tool_name}\" ok=\"{tool_result.ok}\">\n{preview}\n</RESULTADO>",
            })

        # Limite atingido sem resposta final
        self._emit_step({"kind": "max_steps"})
        err = RuntimeErrorMessage(
            code="MAX_STEPS_REACHED",
            user_message="A IA não conseguiu finalizar a tarefa em poucos passos",
            technical_detail=f"limite={MAX_STEPS}",
        ).to_text()
        _log_outcome(err, success=False)
        return err
