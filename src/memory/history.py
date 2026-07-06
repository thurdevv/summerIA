from __future__ import annotations

import os
from collections import deque
from typing import Literal

Role = Literal["user", "assistant"]


def _default_max() -> int:
    raw = os.getenv("IA_HISTORY_MAX", "20").strip()
    try:
        value = int(raw)
        return max(2, value)
    except ValueError:
        return 20


class History:
    """Histórico de conversa entre usuário e Summer.

    Armazena mensagens em ordem cronológica com limite máximo.
    Quando o limite é atingido, descarta as mensagens mais antigas (FIFO).
    """

    def __init__(self, max_messages: int | None = None):
        self.max_messages = max_messages if max_messages is not None else _default_max()
        self._messages: deque[dict[str, str]] = deque(maxlen=self.max_messages)

    def add_user(self, content: str) -> None:
        self._messages.append({"role": "user", "content": content})

    def add_assistant(self, content: str) -> None:
        self._messages.append({"role": "assistant", "content": content})

    def messages(self) -> list[dict[str, str]]:
        return list(self._messages)

    def clear(self) -> None:
        self._messages.clear()

    def __len__(self) -> int:
        return len(self._messages)
