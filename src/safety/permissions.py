from __future__ import annotations

import os
from pathlib import Path

FORBIDDEN_PATHS = [Path("C:/Windows").resolve(), Path("C:/System32").resolve()]
PATH_TOOLS = {
    "read_file", "write_file", "edit_file", "list_dir",
    "grep_files", "find_files",
    "read_lines", "count_lines", "list_symbols", "file_info",
}
PATH_OPTIONAL_TOOLS = {"grep_files", "find_files"}


def _project_root() -> Path:
    """Raiz do projeto Summer (diretório-raiz do repositório summer-ia/)."""
    return Path(__file__).resolve().parent.parent.parent


def _self_protected_dirs() -> list[Path]:
    """Diretórios da Summer que ela nunca pode acessar."""
    root = _project_root()
    candidates = [root / "src", root / ".git", root / "archive"]
    return [p.resolve() for p in candidates if p.exists()]


def _is_self_protected(target: Path) -> bool:
    """True se o caminho pertence ao código-fonte ou aos segredos da Summer."""
    if os.getenv("IA_ALLOW_SELF_MODIFY", "").strip().lower() in {"1", "true", "yes"}:
        return False

    root = _project_root()

    # Bloqueia .env, .env.local, .env.production etc. na raiz do projeto
    if target.parent == root and target.name.startswith(".env"):
        return True

    for protected in _self_protected_dirs():
        if target == protected or protected in target.parents:
            return True

    return False


def _workspace_roots() -> list[Path]:
    """
    Define as raizes permitidas para acesso a arquivos.
    Prioridade:
    1) IA_WORKSPACE_ROOTS (separado por ';')
    2) IA_WORKSPACE_ROOT (compatibilidade)
    3) cwd, pasta pai e avo do cwd (default pratico local)
    """
    roots_env = os.getenv("IA_WORKSPACE_ROOTS", "").strip()
    if roots_env:
        roots = []
        for item in roots_env.split(";"):
            item = item.strip()
            if item:
                roots.append(Path(item).expanduser().resolve())
        if roots:
            return roots

    legacy_root = os.getenv("IA_WORKSPACE_ROOT", "").strip()
    if legacy_root:
        return [Path(legacy_root).expanduser().resolve()]

    # Fallback quando nada foi configurado: apenas o cwd e seu pai imediato.
    # (Antes subia até o "avô", expondo a home inteira.) No uso normal o runtime
    # já publica o workdir em IA_WORKSPACE_ROOTS, então este ramo raramente roda.
    cwd = Path.cwd().resolve()
    roots = [cwd]
    if cwd.parent != cwd:
        roots.append(cwd.parent)
    return roots


def check_permission(tool_name: str, args: dict):
    if tool_name not in PATH_TOOLS:
        return True, None

    full_access = os.getenv("IA_FULL_ACCESS", "").strip().lower() in {"1", "true", "yes"}
    if full_access:
        return True, None

    raw_path = args.get("path", "")
    if not raw_path:
        # Para tools com path opcional, fallback ao workdir é seguro (ele já é workspace root)
        if tool_name in PATH_OPTIONAL_TOOLS:
            return True, None
        return False, "Acesso negado: caminho ausente"

    target = Path(raw_path).expanduser()
    if not target.is_absolute():
        target = Path.cwd().resolve() / target
    target = target.resolve()

    allow_any = os.getenv("IA_ALLOW_ANY_PATH", "").strip().lower() in {"1", "true", "yes"}

    roots = _workspace_roots()
    inside_allowed_root = any(root == target or root in target.parents for root in roots) or allow_any
    if not inside_allowed_root:
        allowed = ", ".join(str(root) for root in roots)
        return False, f"Acesso negado: caminho fora das roots permitidas ({allowed})"

    for forbidden in FORBIDDEN_PATHS:
        if forbidden == target or forbidden in target.parents:
            return False, "Acesso negado a caminho protegido"

    if _is_self_protected(target):
        return False, "Acesso negado: este caminho faz parte do código ou configuração da Summer"

    return True, None