from __future__ import annotations

import os
import re
from pathlib import Path

from src.safety.permissions import _is_self_protected

MAX_GREP_MATCHES = 50
MAX_FIND_RESULTS = 200
MAX_FILE_SIZE_BYTES = 1_000_000  # 1MB

SKIP_DIRS = {
    "__pycache__", ".git", "node_modules", ".venv", "venv",
    ".idea", ".vscode", "dist", "build", ".next",
}
SKIP_EXTS = {
    ".pyc", ".pyo", ".exe", ".dll", ".so", ".dylib",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp",
    ".pdf", ".zip", ".tar", ".gz", ".rar", ".7z",
    ".mp3", ".mp4", ".avi", ".mov", ".wav",
    ".woff", ".woff2", ".ttf", ".otf",
}


def _resolve_base(path: str | None) -> Path:
    """Resolve o path para absoluto, usando workdir como base se for relativo ou ausente."""
    workdir = os.getenv("IA_CURRENT_WORKDIR") or str(Path.cwd())
    if not path:
        return Path(workdir).expanduser().resolve()
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = Path(workdir).expanduser() / p
    return p.resolve()


# ============================ grep_files ============================

def grep_files(pattern: str, path: str | None = None) -> str:
    """Busca um padrão (regex) em todos os arquivos de texto sob `path`."""
    if not isinstance(pattern, str) or not pattern:
        return "Erro: 'pattern' vazio."

    base = _resolve_base(path)
    if not base.exists():
        return f"Erro: caminho não existe: {base}"
    if not base.is_dir():
        return f"Erro: não é um diretório: {base}"

    try:
        regex = re.compile(pattern)
    except re.error as e:
        return f"Erro: regex inválido — {e}"

    matches: list[str] = []
    files_scanned = 0

    for root, dirs, files in os.walk(base):
        # filtra subdirs sensíveis e protegidos
        dirs[:] = [
            d for d in dirs
            if d not in SKIP_DIRS and not _is_self_protected(Path(root) / d)
        ]

        for fname in files:
            ext = Path(fname).suffix.lower()
            if ext in SKIP_EXTS:
                continue
            fpath = Path(root) / fname
            if _is_self_protected(fpath):
                continue
            try:
                if fpath.stat().st_size > MAX_FILE_SIZE_BYTES:
                    continue
                with fpath.open("r", encoding="utf-8", errors="ignore") as f:
                    files_scanned += 1
                    for lineno, line in enumerate(f, start=1):
                        if regex.search(line):
                            try:
                                rel = fpath.relative_to(base)
                            except ValueError:
                                rel = fpath
                            matches.append(f"{rel}:{lineno}: {line.rstrip()}")
                            if len(matches) >= MAX_GREP_MATCHES:
                                break
            except (OSError, UnicodeDecodeError):
                continue
            if len(matches) >= MAX_GREP_MATCHES:
                break
        if len(matches) >= MAX_GREP_MATCHES:
            break

    if not matches:
        return f"Nenhum match para '{pattern}' em {base} ({files_scanned} arquivos verificados)"

    suffix = " (limite atingido)" if len(matches) >= MAX_GREP_MATCHES else ""
    return "\n".join(matches) + f"\n\n{len(matches)} matches{suffix}"


# ============================ find_files ============================

def find_files(pattern: str, path: str | None = None) -> str:
    """Busca arquivos por glob ou nome literal sob `path`. Aceita 'foo.py', '*.py', '**/*.ts'."""
    if not isinstance(pattern, str) or not pattern:
        return "Erro: 'pattern' vazio."

    base = _resolve_base(path)
    if not base.exists():
        return f"Erro: caminho não existe: {base}"
    if not base.is_dir():
        return f"Erro: não é um diretório: {base}"

    # Normaliza pattern: nome puro ou glob simples vira recursivo
    normalized = pattern
    if "*" not in normalized and "?" not in normalized and "/" not in normalized and "\\" not in normalized:
        normalized = f"**/{normalized}"
    elif not normalized.startswith("**/") and "/" not in normalized and "\\" not in normalized:
        normalized = f"**/{normalized}"

    results: list[str] = []
    try:
        for p in base.glob(normalized):
            if _is_self_protected(p):
                continue
            # também filtra dentro de SKIP_DIRS
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            try:
                rel = p.relative_to(base)
            except ValueError:
                continue
            kind = "dir" if p.is_dir() else "file"
            results.append(f"[{kind}] {rel}")
            if len(results) >= MAX_FIND_RESULTS:
                break
    except Exception as e:
        return f"Erro no glob: {e}"

    if not results:
        return f"Nenhum resultado para '{pattern}' em {base}"

    suffix = " (limite atingido)" if len(results) >= MAX_FIND_RESULTS else ""
    return "\n".join(results) + f"\n\n{len(results)} resultados{suffix}"
