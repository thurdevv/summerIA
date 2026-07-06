"""Tier 2 — inspeção de código e arquivos.

Tools complementares aos read_file/write_file/edit_file: focadas em "olhar" arquivos
de forma econômica em tokens (intervalos, contagens, símbolos, metadata).
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

MAX_LINES_RANGE = 500       # cap pra read_lines (proteção contra dump de arquivo inteiro)
MAX_FILE_SIZE_BYTES = 2_000_000  # 2MB — acima disso, recusa pra evitar OOM


def _workdir() -> str:
    return os.getenv("IA_CURRENT_WORKDIR") or str(Path.cwd())


def _resolve(path: str) -> Path:
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = Path(_workdir()).expanduser() / p
    return p.resolve()


def _format_size(bytes_count: int) -> str:
    n: float = float(bytes_count)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(n)} {unit}"
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


# ============================ read_lines ============================

def read_lines(path: str, start: int | str = 1, end: int | str | None = None) -> str:
    """Lê um intervalo de linhas (1-indexed, ambos inclusos). Cap de 500 linhas."""
    try:
        start_i = int(start)
    except (ValueError, TypeError):
        return "Erro: 'start' deve ser inteiro"
    end_i: int | None
    if end is None:
        end_i = None
    else:
        try:
            end_i = int(end)
        except (ValueError, TypeError):
            return "Erro: 'end' deve ser inteiro"

    if start_i < 1:
        return "Erro: 'start' deve ser >= 1"
    if end_i is not None and end_i < start_i:
        return "Erro: 'end' deve ser >= start"

    target = _resolve(path)
    if not target.exists():
        return f"Erro: arquivo não existe: {target}"
    if not target.is_file():
        return f"Erro: não é um arquivo: {target}"
    if target.stat().st_size > MAX_FILE_SIZE_BYTES:
        return f"Erro: arquivo muito grande ({_format_size(target.stat().st_size)})"

    try:
        with target.open("r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
    except OSError as e:
        return f"Erro ao ler: {e}"

    total = len(all_lines)
    actual_end = total if end_i is None else min(end_i, total)

    if start_i > total:
        return f"Erro: 'start' ({start_i}) maior que total de linhas ({total})"

    if actual_end - start_i + 1 > MAX_LINES_RANGE:
        return (
            f"Erro: intervalo muito grande ({actual_end - start_i + 1} linhas, "
            f"máx {MAX_LINES_RANGE}). Reduza ou use read_file."
        )

    selected = all_lines[start_i - 1:actual_end]
    width = len(str(actual_end))
    rendered = "\n".join(
        f"{(start_i + i):>{width}}: {line.rstrip()}" for i, line in enumerate(selected)
    )
    return f"{target.name} (linhas {start_i}-{actual_end} de {total}):\n{rendered}"


# ============================ count_lines ============================

def count_lines(path: str) -> str:
    """Retorna o número de linhas e tamanho de um arquivo."""
    target = _resolve(path)
    if not target.exists():
        return f"Erro: arquivo não existe: {target}"
    if not target.is_file():
        return f"Erro: não é um arquivo: {target}"

    try:
        with target.open("rb") as f:
            count = sum(1 for _ in f)
        size = target.stat().st_size
    except OSError as e:
        return f"Erro ao contar: {e}"

    return f"{target.name}: {count} linhas, {_format_size(size)}"


# ============================ list_symbols ============================

# Regex por extensão. Cada tupla: (padrão, tipo).
# Sempre captura o nome do símbolo no group 1.
SYMBOL_PATTERNS: dict[str, list[tuple[re.Pattern[str], str]]] = {
    ".py": [
        (re.compile(r"^\s*async\s+def\s+(\w+)\s*\("), "async function"),
        (re.compile(r"^\s*def\s+(\w+)\s*\("), "function"),
        (re.compile(r"^\s*class\s+(\w+)"), "class"),
    ],
    ".js": [
        (re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\("), "function"),
        (re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?(?:\(|function)"), "function"),
        (re.compile(r"^\s*(?:export\s+)?class\s+(\w+)"), "class"),
    ],
    ".ts": [
        (re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*[(<]"), "function"),
        (re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?(?:\(|function)"), "function"),
        (re.compile(r"^\s*(?:export\s+)?(?:abstract\s+)?class\s+(\w+)"), "class"),
        (re.compile(r"^\s*(?:export\s+)?interface\s+(\w+)"), "interface"),
        (re.compile(r"^\s*(?:export\s+)?type\s+(\w+)"), "type"),
        (re.compile(r"^\s*(?:export\s+)?enum\s+(\w+)"), "enum"),
    ],
    ".go": [
        (re.compile(r"^\s*func\s+(?:\([^)]+\)\s+)?(\w+)\s*\("), "function"),
        (re.compile(r"^\s*type\s+(\w+)\s+(?:struct|interface)"), "type"),
    ],
    ".rs": [
        (re.compile(r"^\s*(?:pub\s+(?:\([^)]*\)\s+)?)?(?:async\s+)?fn\s+(\w+)"), "function"),
        (re.compile(r"^\s*(?:pub\s+)?struct\s+(\w+)"), "struct"),
        (re.compile(r"^\s*(?:pub\s+)?enum\s+(\w+)"), "enum"),
        (re.compile(r"^\s*(?:pub\s+)?trait\s+(\w+)"), "trait"),
    ],
}
# Aliases
SYMBOL_PATTERNS[".jsx"] = SYMBOL_PATTERNS[".js"]
SYMBOL_PATTERNS[".tsx"] = SYMBOL_PATTERNS[".ts"]
SYMBOL_PATTERNS[".mjs"] = SYMBOL_PATTERNS[".js"]
SYMBOL_PATTERNS[".cjs"] = SYMBOL_PATTERNS[".js"]


def list_symbols(path: str) -> str:
    """Lista funções/classes/types em um arquivo via regex (Python, JS, TS, Go, Rust)."""
    target = _resolve(path)
    if not target.exists():
        return f"Erro: arquivo não existe: {target}"
    if not target.is_file():
        return f"Erro: não é um arquivo: {target}"

    ext = target.suffix.lower()
    patterns = SYMBOL_PATTERNS.get(ext)
    if not patterns:
        supported = ", ".join(sorted(set(SYMBOL_PATTERNS.keys())))
        return f"Erro: extensão '{ext}' não suportada. Suportadas: {supported}"

    if target.stat().st_size > MAX_FILE_SIZE_BYTES:
        return f"Erro: arquivo muito grande ({_format_size(target.stat().st_size)})"

    try:
        with target.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError as e:
        return f"Erro ao ler: {e}"

    symbols: list[str] = []
    for lineno, line in enumerate(lines, start=1):
        for pattern, kind in patterns:
            m = pattern.search(line)
            if m:
                name = m.group(1)
                symbols.append(f"{lineno:>4}: {kind:>10} {name}")
                break  # primeiro match vence

    if not symbols:
        return f"Nenhum símbolo encontrado em {target.name}"

    return f"{target.name} ({len(symbols)} símbolos):\n" + "\n".join(symbols)


# ============================ file_info ============================

def file_info(path: str) -> str:
    """Metadata de um arquivo ou diretório."""
    target = _resolve(path)
    if not target.exists():
        return f"Erro: caminho não existe: {target}"

    try:
        stat = target.stat()
    except OSError as e:
        return f"Erro ao ler stat: {e}"

    is_dir = target.is_dir()
    info: dict[str, str] = {
        "path": str(target),
        "tipo": "diretório" if is_dir else "arquivo",
        "tamanho": _format_size(stat.st_size),
        "mtime": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
    }

    if not is_dir:
        info["extensao"] = target.suffix.lower() or "(sem)"
        if stat.st_size <= MAX_FILE_SIZE_BYTES:
            try:
                with target.open("rb") as f:
                    info["linhas"] = str(sum(1 for _ in f))
            except OSError:
                pass
    else:
        try:
            children = list(target.iterdir())
            info["itens"] = str(len(children))
        except OSError:
            pass

    return "\n".join(f"{k}: {v}" for k, v in info.items())
