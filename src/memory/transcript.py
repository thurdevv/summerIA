"""Activity transcript — log em memória de eventos do runtime (steps, comandos, troca de persona).

Buffer circular pequeno, usado pra `/log` mostrar atividade recente da sessão.
Não persiste em disco — pra isso use o ConversationLogger.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass(frozen=True)
class TranscriptEntry:
    timestamp: float
    kind: str       # ex: "tool_start", "tool_done", "persona_change", "command"
    text: str

    def short(self) -> str:
        ts = time.strftime("%H:%M:%S", time.localtime(self.timestamp))
        return f"[{ts}] {self.kind:14s} {self.text}"


@dataclass
class TranscriptStore:
    """Buffer circular de eventos da sessão. Cap default: 100 entradas."""
    entries: list[TranscriptEntry] = field(default_factory=list)
    max_entries: int = 100

    def append(self, kind: str, text: str) -> None:
        self.entries.append(TranscriptEntry(timestamp=time.time(), kind=kind, text=text))
        if len(self.entries) > self.max_entries:
            self.entries[:] = self.entries[-self.max_entries:]

    def recent(self, n: int = 20) -> list[TranscriptEntry]:
        return list(self.entries[-n:])

    def clear(self) -> None:
        self.entries.clear()

    def __len__(self) -> int:
        return len(self.entries)
