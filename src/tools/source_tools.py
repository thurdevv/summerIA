"""Tier 3 — fontes externas (GitHub e PyPI).

3 tools que destravam a diretriz do spec original "sistema de fontes priorizadas":
- fetch_github_file: puxa arquivo raw de qualquer repo público no GitHub
- search_github: busca repositórios pela API oficial
- pypi_info: metadata real de pacotes Python via API JSON oficial

GitHub Search rate limit:
- sem token: 60 req/h
- com GITHUB_TOKEN no .env: 5000 req/h
"""
from __future__ import annotations

import os

import requests

REQUEST_TIMEOUT = 12
MAX_FILE_CHARS = 50_000  # cap por arquivo do GitHub (50k chars ≈ ~1500 linhas de código)
USER_AGENT = "Summer-IA/1.0 (+https://github.com)"


# ============================ fetch_github_file ============================

DEFAULT_BRANCHES = ("main", "master")


def fetch_github_file(repo: str, path: str, ref: str | None = None) -> str:
    """Puxa um arquivo raw do GitHub.

    Args:
        repo: 'owner/name' (ex: 'pallets/flask')
        path: caminho dentro do repo (ex: 'src/flask/app.py')
        ref: branch/tag/commit. Default: tenta 'main', depois 'master'
    """
    if not isinstance(repo, str) or repo.count("/") != 1 or not all(repo.split("/")):
        return "Erro: 'repo' deve estar no formato 'owner/name' (ex: 'pallets/flask')"
    if not isinstance(path, str) or not path.strip():
        return "Erro: 'path' obrigatório"

    owner, name = repo.split("/")
    branches = (ref,) if ref else DEFAULT_BRANCHES

    last_status = None
    for branch in branches:
        url = f"https://raw.githubusercontent.com/{owner}/{name}/{branch}/{path.lstrip('/')}"
        try:
            r = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            last_status = r.status_code
            if r.status_code == 404:
                continue
            r.raise_for_status()

            content = r.text
            total = len(content)
            if total > MAX_FILE_CHARS:
                content = content[:MAX_FILE_CHARS] + f"\n\n... (truncado em {MAX_FILE_CHARS} de {total} chars)"

            header = f"GitHub: {repo}@{branch}/{path.lstrip('/')}\nTamanho: {total} chars\n"
            return header + "\n" + content
        except requests.RequestException as e:
            return f"Erro ao buscar GitHub ({repo}@{branch}): {e}"

    branches_tried = ", ".join(branches)
    return f"Arquivo não encontrado: {repo}/{path} (tentei branches: {branches_tried}; último status: {last_status})"


# ============================ search_github ============================

def search_github(query: str) -> str:
    """Busca repositórios públicos no GitHub via API oficial.
    Top 5 ordenados por estrelas. Configure GITHUB_TOKEN pra subir o rate limit."""
    if not isinstance(query, str) or not query.strip():
        return "Erro: 'query' obrigatória"

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        r = requests.get(
            "https://api.github.com/search/repositories",
            params={"q": query, "sort": "stars", "order": "desc", "per_page": 5},
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        if r.status_code == 403:
            detail = r.json().get("message", "") if r.headers.get("Content-Type", "").startswith("application/json") else ""
            hint = " Configure GITHUB_TOKEN no .env pra 5000 req/h." if not token else ""
            return f"Erro: rate limit do GitHub (403). {detail}.{hint}"
        if r.status_code == 422:
            return f"Erro: query inválida — {r.json().get('message', '')}"
        r.raise_for_status()

        items = r.json().get("items", [])
        if not items:
            return f"Nenhum repositório encontrado para '{query}'"

        lines: list[str] = []
        for i, item in enumerate(items[:5], start=1):
            name = item.get("full_name", "?")
            stars = item.get("stargazers_count", 0)
            lang = item.get("language") or "?"
            desc = (item.get("description") or "(sem descrição)").strip()
            url = item.get("html_url", "")
            lines.append(
                f"{i}. {name}  [{stars} estrelas, {lang}]\n"
                f"   {desc}\n"
                f"   {url}"
            )
        return "\n\n".join(lines)
    except requests.RequestException as e:
        return f"Erro ao buscar GitHub: {e}"


# ============================ pypi_info ============================

def pypi_info(name: str) -> str:
    """Metadata oficial de um pacote PyPI (via JSON API): versão, descrição, autor, dependências, links."""
    if not isinstance(name, str) or not name.strip():
        return "Erro: 'name' obrigatório"

    pkg = name.strip().replace(" ", "-")

    try:
        r = requests.get(
            f"https://pypi.org/pypi/{pkg}/json",
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": USER_AGENT},
        )
        if r.status_code == 404:
            return f"Pacote '{pkg}' não encontrado no PyPI"
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        return f"Erro ao consultar PyPI: {e}"
    except ValueError:
        return "Erro: resposta inválida do PyPI"

    info = data.get("info", {}) or {}
    releases = list((data.get("releases") or {}).keys())

    lines = [f"Pacote: {info.get('name', pkg)}"]
    if info.get("version"):
        lines.append(f"Versão atual: {info['version']}")
    if info.get("summary"):
        lines.append(f"Descrição: {info['summary']}")
    author = info.get("author") or info.get("author_email")
    if author:
        lines.append(f"Autor: {author}")
    if info.get("license"):
        lines.append(f"Licença: {info['license']}")
    if info.get("requires_python"):
        lines.append(f"Python requerido: {info['requires_python']}")

    requires = info.get("requires_dist") or []
    if requires:
        # mostra até 8 dependências
        head = requires[:8]
        rest = len(requires) - len(head)
        deps = ", ".join(head)
        if rest > 0:
            deps += f" (+ {rest} outras)"
        lines.append(f"Dependências: {deps}")

    project_urls = info.get("project_urls") or {}
    home = info.get("home_page") or project_urls.get("Homepage") or project_urls.get("Home")
    if home:
        lines.append(f"Homepage: {home}")
    repo_url = (
        project_urls.get("Source")
        or project_urls.get("Repository")
        or project_urls.get("Source Code")
    )
    if repo_url:
        lines.append(f"Repositório: {repo_url}")
    docs = project_urls.get("Documentation")
    if docs:
        lines.append(f"Docs: {docs}")

    if releases:
        recent = releases[-5:][::-1]
        lines.append(f"Últimas versões: {', '.join(recent)}")

    return "\n".join(lines)
