"""Conversation logger — JSONL append-only para captura de dados de fine-tuning futuro.

Cada turno bem-sucedido vira uma linha JSON com persona, input, resposta, tools usadas, etc.
Default: ~/.summer/conversations.jsonl
Configurável: IA_LOG_FILE
Desligar: IA_DISABLE_LOGGING=1
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ConversationTurn:
    timestamp: float
    persona_id: str
    user_input: str
    final_response: str
    success: bool
    tools_used: tuple[str, ...]
    workdir: str
    history_len: int

    def to_jsonl(self) -> str:
        d = asdict(self)
        return json.dumps(d, ensure_ascii=False)


def _default_log_path() -> Path:
    raw = os.getenv("IA_LOG_FILE", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return Path.home() / ".summer" / "conversations.jsonl"


class ConversationLogger:
    """Persiste turnos de conversa em JSONL append-only.

    - Erros são silenciados (logger nunca quebra o runtime).
    - Diretório criado automaticamente.
    """

    def __init__(self, log_path: Path | None = None) -> None:
        self.disabled = os.getenv("IA_DISABLE_LOGGING", "").strip().lower() in {"1", "true", "yes"}
        self.log_path = log_path or _default_log_path()
        if not self.disabled:
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
            except OSError:
                self.disabled = True

    def log_turn(
        self,
        *,
        persona_id: str,
        user_input: str,
        final_response: str,
        success: bool,
        tools_used: list[str] | tuple[str, ...],
        workdir: str,
        history_len: int,
    ) -> None:
        if self.disabled:
            return
        turn = ConversationTurn(
            timestamp=time.time(),
            persona_id=persona_id,
            user_input=user_input,
            final_response=final_response,
            success=success,
            tools_used=tuple(tools_used),
            workdir=workdir,
            history_len=history_len,
        )
        try:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(turn.to_jsonl() + "\n")
        except OSError:
            pass

    def count(self) -> int:
        if self.disabled or not self.log_path.exists():
            return 0
        try:
            with self.log_path.open("r", encoding="utf-8") as f:
                return sum(1 for _ in f)
        except OSError:
            return 0

    def recent(self, n: int = 5) -> list[ConversationTurn]:
        if self.disabled or not self.log_path.exists():
            return []
        try:
            with self.log_path.open("r", encoding="utf-8") as f:
                lines = f.readlines()
        except OSError:
            return []

        result: list[ConversationTurn] = []
        for line in lines[-n:]:
            try:
                d = json.loads(line)
                result.append(ConversationTurn(
                    timestamp=float(d.get("timestamp", 0)),
                    persona_id=str(d.get("persona_id", "")),
                    user_input=str(d.get("user_input", "")),
                    final_response=str(d.get("final_response", "")),
                    success=bool(d.get("success", True)),
                    tools_used=tuple(d.get("tools_used", [])),
                    workdir=str(d.get("workdir", "")),
                    history_len=int(d.get("history_len", 0)),
                ))
            except (ValueError, KeyError, TypeError):
                continue
        return result
