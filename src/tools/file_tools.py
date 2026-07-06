from __future__ import annotations

from pathlib import Path
import os


def _safe_resolve(path: str) -> Path:
    target = Path(path).expanduser()
    if not target.is_absolute():
        target = Path.cwd() / target
    return target.resolve()


def read_file(path: str):
    file_path = _safe_resolve(path)
    with file_path.open("r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def write_file(path: str, content: str):
    file_path = _safe_resolve(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8") as f:
        f.write(content)
    return f"Arquivo escrito com sucesso: {file_path}"


def list_dir(path: str):
    dir_path = _safe_resolve(path)
    if not dir_path.is_dir():
        return f"Erro: diretório não encontrado: {dir_path}"
    return sorted(os.listdir(dir_path))


def edit_file(path: str, instruction: str):
    """
    Edição simples por regras:
    - "replace:old=>new"
    - "append:texto"
    """
    file_path = _safe_resolve(path)
    with file_path.open("r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    if instruction.startswith("replace:") and "=>" in instruction:
        payload = instruction[len("replace:") :]
        old, new = payload.split("=>", 1)
        if old not in content:
            return "Erro: trecho para replace não encontrado"
        updated = content.replace(old, new)
    elif instruction.startswith("append:"):
        updated = content + instruction[len("append:") :]
    else:
        return "Erro: instrução inválida. Use 'replace:old=>new' ou 'append:texto'"

    with file_path.open("w", encoding="utf-8") as f:
        f.write(updated)

    return f"Arquivo modificado com sucesso: {file_path}"