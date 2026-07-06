"""Abstração de providers LLM com fallback automático.

Suporta múltiplos providers (Gemini, Groq) com endpoint OpenAI-compatible.
Em caso de 429 (rate limit) ou erro temporário no primário, tenta o próximo.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Iterable

import requests
from dotenv import load_dotenv

load_dotenv()


def _looks_like_json_object(text: str) -> bool:
    """Verifica se o texto contém um objeto JSON válido (top-level ou em fence markdown)."""
    if not text:
        return False
    text = text.strip()
    # tenta JSON puro
    try:
        obj = json.loads(text)
        return isinstance(obj, dict)
    except (ValueError, TypeError):
        pass
    # tenta JSON em fence markdown
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            obj = json.loads(fenced.group(1))
            return isinstance(obj, dict)
        except (ValueError, TypeError):
            pass
    # tenta extrair primeiro objeto JSON
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            return isinstance(obj, dict)
        except (ValueError, TypeError):
            pass
    return False


class ProviderRateLimited(Exception):
    """Sinaliza 429 — bom momento de cair pra próximo provider."""


class ProviderUnauthorized(Exception):
    """401 — chave inválida. Não retenta, mas tenta o próximo."""


class ProviderError(Exception):
    """Outros erros HTTP/de rede."""


class LLMProvider:
    """Cliente de um provider LLM com endpoint OpenAI-compatible."""

    def __init__(
        self,
        name: str,
        url: str,
        api_key: str,
        model: str,
        timeout: int = 60,
        max_retries: int = 1,
    ):
        self.name = name
        self.url = url
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    def chat(
        self,
        messages: list[dict[str, str]],
        json_mode: bool = False,
        temperature: float = 0.1,
    ) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(self.url, json=payload, headers=headers, timeout=self.timeout)
                if response.status_code == 429:
                    raise ProviderRateLimited(f"{self.name}: rate limit (429)")
                if response.status_code == 401:
                    raise ProviderUnauthorized(f"{self.name}: chave inválida (401)")
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"].strip()
            except (ProviderRateLimited, ProviderUnauthorized):
                raise
            except requests.exceptions.ReadTimeout as e:
                last_err = e
                if attempt < self.max_retries:
                    time.sleep(1 + attempt)
                    continue
                raise ProviderError(f"{self.name}: timeout") from e
            except requests.exceptions.HTTPError as e:
                status = e.response.status_code if e.response is not None else 0
                last_err = e
                # 5xx é transitório — pode retry, depois cai pro próximo
                if 500 <= status < 600 and attempt < self.max_retries:
                    time.sleep(1 + attempt)
                    continue
                raise ProviderError(f"{self.name}: HTTP {status}") from e
            except requests.RequestException as e:
                last_err = e
                if attempt < self.max_retries:
                    time.sleep(1 + attempt)
                    continue
                raise ProviderError(f"{self.name}: {e}") from e

        raise ProviderError(f"{self.name}: falhou sem erro específico ({last_err})")


class MultiProvider:
    """Tenta uma lista de providers em ordem; cai pro próximo em rate limit/erro."""

    def __init__(self, providers: list[LLMProvider]):
        if not providers:
            raise ValueError("MultiProvider precisa de pelo menos 1 provider")
        self.providers = providers

    def chat(
        self,
        messages: list[dict[str, str]],
        json_mode: bool = False,
        temperature: float = 0.1,
    ) -> str:
        last_error: Exception | None = None
        attempted: list[str] = []

        for provider in self.providers:
            try:
                result = provider.chat(messages, json_mode=json_mode, temperature=temperature)
                # Modelos pequenos às vezes ignoram json_mode — valida e cai pro próximo se inválido
                if json_mode and not _looks_like_json_object(result):
                    raise ProviderError(f"{provider.name}: resposta não é JSON válido em json_mode")
                return result
            except ProviderRateLimited as e:
                attempted.append(f"{provider.name}(429)")
                last_error = e
                continue
            except ProviderUnauthorized as e:
                attempted.append(f"{provider.name}(401)")
                last_error = e
                continue
            except ProviderError as e:
                attempted.append(f"{provider.name}(erro)")
                last_error = e
                continue

        chain = " -> ".join(attempted) if attempted else "nenhum"
        raise RuntimeError(f"Todos os providers falharam ({chain}). Último erro: {last_error}")

    def primary(self) -> LLMProvider:
        return self.providers[0]


# ---------------- Builders ----------------

_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


def _gemini_provider() -> LLMProvider | None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    return LLMProvider(
        name="gemini",
        url=_GEMINI_URL,
        api_key=key,
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        timeout=int(os.getenv("GEMINI_TIMEOUT", "60")),
    )


def _gemini_lite_provider() -> LLMProvider | None:
    """Modelo menor do Gemini — cota independente do principal, ótimo como segunda camada."""
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    return LLMProvider(
        name="gemini-lite",
        url=_GEMINI_URL,
        api_key=key,
        model=os.getenv("GEMINI_LITE_MODEL", "gemini-2.5-flash-lite"),
        timeout=int(os.getenv("GEMINI_TIMEOUT", "60")),
    )


def _gemini_flash_latest_provider() -> LLMProvider | None:
    """Mais um modelo Gemini com quota separada — última linha de defesa antes do Groq."""
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    return LLMProvider(
        name="gemini-flash-latest",
        url=_GEMINI_URL,
        api_key=key,
        model="gemini-flash-latest",
        timeout=int(os.getenv("GEMINI_TIMEOUT", "60")),
    )


def _groq_provider() -> LLMProvider | None:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return None
    return LLMProvider(
        name="groq",
        url="https://api.groq.com/openai/v1/chat/completions",
        api_key=key,
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        timeout=int(os.getenv("GROQ_TIMEOUT_SECONDS", "60")),
    )


_BUILDERS = {
    "gemini": _gemini_provider,
    "gemini-lite": _gemini_lite_provider,
    "gemini-flash-latest": _gemini_flash_latest_provider,
    "groq": _groq_provider,
}


def build_for_model(primary_model: str) -> MultiProvider:
    """Constrói um cascade com `primary_model` como Gemini primário + fallbacks padrão.

    Usado para personas: cada persona tem seu modelo Gemini, mas todas compartilham
    o mesmo conjunto de fallbacks (outros Geminis + Groq).
    """
    key = os.getenv("GEMINI_API_KEY", "").strip()
    providers: list[LLMProvider] = []

    if key:
        # Primário customizado para a persona
        providers.append(LLMProvider(
            name=f"gemini[{primary_model}]",
            url=_GEMINI_URL,
            api_key=key,
            model=primary_model,
            timeout=int(os.getenv("GEMINI_TIMEOUT", "60")),
        ))

        # Fallbacks Gemini com modelos diferentes do primário (cota independente)
        all_gemini_models = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-latest"]
        for m in all_gemini_models:
            if m != primary_model:
                providers.append(LLMProvider(
                    name=f"gemini[{m}]",
                    url=_GEMINI_URL,
                    api_key=key,
                    model=m,
                    timeout=int(os.getenv("GEMINI_TIMEOUT", "60")),
                ))

    # Groq como último recurso
    groq = _groq_provider()
    if groq is not None:
        providers.append(groq)

    if not providers:
        raise RuntimeError("Nenhum provider LLM configurado. Defina GEMINI_API_KEY e/ou GROQ_API_KEY no .env")

    return MultiProvider(providers)


def build_default_multi() -> MultiProvider:
    """Constrói MultiProvider a partir de IA_LLM_PROVIDERS (default cascade de 4 camadas)."""
    raw = os.getenv("IA_LLM_PROVIDERS", "gemini,gemini-lite,gemini-flash-latest,groq").strip()
    names: Iterable[str] = (n.strip().lower() for n in raw.split(",") if n.strip())

    providers: list[LLMProvider] = []
    seen: set[str] = set()
    for name in names:
        if name in seen:
            continue
        seen.add(name)
        builder = _BUILDERS.get(name)
        if builder is None:
            continue
        provider = builder()
        if provider is not None:
            providers.append(provider)

    if not providers:
        raise RuntimeError(
            "Nenhum provider LLM configurado. Defina GEMINI_API_KEY e/ou GROQ_API_KEY no .env"
        )

    return MultiProvider(providers)
