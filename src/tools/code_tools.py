from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PY_TIMEOUT = int(os.getenv("IA_PYTHON_TIMEOUT", "10"))
SH_TIMEOUT = int(os.getenv("IA_SHELL_TIMEOUT", "30"))
MAX_OUTPUT_CHARS = 8000


def _truncate(text: str, label: str = "saída") -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + f"\n... ({label} truncada em {MAX_OUTPUT_CHARS} caracteres)"


def _format_run_result(stdout: str, stderr: str, exit_code: int, duration: float) -> str:
    lines = [f"exit_code: {exit_code}", f"duration: {duration:.2f}s"]
    if stdout.strip():
        lines.append("stdout:\n" + _truncate(stdout, "stdout"))
    else:
        lines.append("stdout: (vazio)")
    if stderr.strip():
        lines.append("stderr:\n" + _truncate(stderr, "stderr"))
    else:
        lines.append("stderr: (vazio)")
    return "\n".join(lines)


def _workdir() -> str:
    return os.getenv("IA_CURRENT_WORKDIR") or str(Path.cwd())


def _safe_env() -> dict[str, str]:
    """Env mínimo — exclui chaves sensíveis do projeto Summer."""
    blocked_prefixes = ("GROQ_", "IA_", "ANTHROPIC_", "OPENAI_", "GEMINI_", "GITHUB_")
    return {k: v for k, v in os.environ.items() if not k.startswith(blocked_prefixes)}


# Arquivos de segredo cujo acesso é bloqueado dentro de código/comandos gerados.
# Defesa em profundidade: fácil de contornar com ofuscação, mas barra o caso óbvio
# (ex.: print(open('.env').read())). A proteção real é o gate de aprovação.
_SECRET_ACCESS_PATTERN = re.compile(r"\.env\b|id_rsa\b|id_ed25519\b", re.IGNORECASE)


def _detect_secret_access(text: str) -> str | None:
    m = _SECRET_ACCESS_PATTERN.search(text)
    return m.group(0) if m else None


# ============================ run_python ============================

def run_python(code: str) -> str:
    """Executa código Python em subprocess isolado, com timeout e captura de saída."""
    if not isinstance(code, str) or not code.strip():
        return "Erro: 'code' vazio."

    secret = _detect_secret_access(code)
    if secret:
        return (
            f"Erro: acesso a arquivo sensível bloqueado (padrão '{secret}' detectado). "
            "run_python não pode ler segredos (.env, chaves SSH)."
        )

    workdir = _workdir()

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(code)
        tmp_path = tmp.name

    try:
        start = time.monotonic()
        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True,
            text=True,
            timeout=PY_TIMEOUT,
            cwd=workdir,
            env=_safe_env(),
            encoding="utf-8",
            errors="replace",
        )
        duration = time.monotonic() - start
        return _format_run_result(result.stdout, result.stderr, result.returncode, duration)
    except subprocess.TimeoutExpired:
        return f"Erro: a execução excedeu {PY_TIMEOUT}s e foi interrompida."
    except Exception as e:
        return f"Erro ao executar Python: {e}"
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


# ============================ run_shell ============================

# Padrões considerados destrutivos — cobrem rm -rf, del /s, format, dd, fork bomb, etc.
SHELL_DENY_PATTERNS = [
    re.compile(r"\brm\s+(-rf?|-fr|-r|--recursive|--force)", re.IGNORECASE),
    re.compile(r"\bdel\s+/[sqf]", re.IGNORECASE),
    re.compile(r"\brmdir\s+/[sq]", re.IGNORECASE),
    re.compile(r"\bformat\s+[a-z]:", re.IGNORECASE),
    re.compile(r"\bdiskpart\b", re.IGNORECASE),
    re.compile(r"\bdd\s+if=", re.IGNORECASE),
    re.compile(r"\bmkfs\.", re.IGNORECASE),
    re.compile(r":\s*\(\s*\)\s*\{\s*:\|:&", re.IGNORECASE),  # fork bomb
    re.compile(r">\s*/dev/sd[a-z]", re.IGNORECASE),
    re.compile(r"\bshutdown\b", re.IGNORECASE),
    re.compile(r"\breboot\b", re.IGNORECASE),
    re.compile(r"\bhalt\b", re.IGNORECASE),
    re.compile(r"\bsudo\s+rm\b", re.IGNORECASE),
    re.compile(r"\bcurl\b[^|]*\|\s*(sh|bash|zsh|cmd|powershell)", re.IGNORECASE),
    re.compile(r"\bwget\b[^|]*\|\s*(sh|bash|zsh|cmd|powershell)", re.IGNORECASE),
    re.compile(r"\.env\b", re.IGNORECASE),  # bloqueia leitura/escrita de .env
]


def _detect_dangerous(command: str) -> str | None:
    for pattern in SHELL_DENY_PATTERNS:
        m = pattern.search(command)
        if m:
            return m.group(0)
    return None


def run_shell(command: str) -> str:
    """Executa comando shell com timeout e denylist contra padrões destrutivos."""
    if not isinstance(command, str) or not command.strip():
        return "Erro: 'command' vazio."

    danger = _detect_dangerous(command)
    if danger:
        return (
            f"Erro: comando bloqueado por segurança (padrão '{danger}' detectado). "
            "Se for legítimo, reescreva sem esse padrão."
        )

    workdir = _workdir()

    try:
        start = time.monotonic()
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=SH_TIMEOUT,
            cwd=workdir,
            env=_safe_env(),
            encoding="utf-8",
            errors="replace",
        )
        duration = time.monotonic() - start
        return _format_run_result(result.stdout, result.stderr, result.returncode, duration)
    except subprocess.TimeoutExpired:
        return f"Erro: o comando excedeu {SH_TIMEOUT}s e foi interrompido."
    except Exception as e:
        return f"Erro ao executar shell: {e}"
