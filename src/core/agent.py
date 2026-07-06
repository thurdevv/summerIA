"""Agente persona-aware.

Cada chamada usa uma Persona específica, que determina:
- system_prompt (identidade + tom + regras compartilhadas)
- modelo Gemini primário (cascade ainda cai pros outros se 429)
- temperature

O Agent mantém um cache de MultiProvider por modelo, então personas que usam
o mesmo modelo compartilham o mesmo cascade.
"""
from __future__ import annotations

from dotenv import load_dotenv

from src.core.llm import MultiProvider, build_for_model
from src.core.personas import Persona

load_dotenv()


class Agent:
    """Agente que constrói cascade por persona e delega a geração."""

    def __init__(self) -> None:
        self._provider_cache: dict[str, MultiProvider] = {}

    def _provider_for(self, persona: Persona) -> MultiProvider:
        if persona.model not in self._provider_cache:
            self._provider_cache[persona.model] = build_for_model(persona.model)
        return self._provider_cache[persona.model]

    def clear_provider_cache(self) -> None:
        """Invalida o cache de MultiProvider — usar após reload de personas
        que possam ter mudado o modelo associado."""
        self._provider_cache.clear()

    @staticmethod
    def _build_messages(
        system: str,
        user_input: str,
        history: list[dict[str, str]] | None,
        scratch: list[dict[str, str]] | None,
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [{"role": "system", "content": system}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_input})
        if scratch:
            messages.extend(scratch)
        return messages

    def decide_with_scratch(
        self,
        user_input: str,
        persona: Persona,
        history: list[dict[str, str]] | None = None,
        scratch: list[dict[str, str]] | None = None,
    ) -> str:
        """Pede a próxima decisão (tool ou response) considerando a trajetória do turno."""
        provider = self._provider_for(persona)
        messages = self._build_messages(persona.system_prompt(), user_input, history, scratch)
        return provider.chat(messages, json_mode=True, temperature=persona.temperature)
