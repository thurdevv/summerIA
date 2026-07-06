from __future__ import annotations

PATH_TOOLS = {"read_file", "write_file", "edit_file", "list_dir"}


def validate(tool_name: str, args: dict):
    if not isinstance(args, dict):
        return False, "Erro: args inválidos (esperado objeto JSON)"

    if tool_name in PATH_TOOLS:
        if not args.get("path"):
            return False, "Erro: 'path' é obrigatório"

    if tool_name == "write_file" and "content" not in args:
        return False, "Erro: 'content' é obrigatório"

    if tool_name == "edit_file" and not args.get("instruction"):
        return False, "Erro: 'instruction' é obrigatório"

    if tool_name in {"http_get", "http_post"} and not args.get("url"):
        return False, "Erro: 'url' é obrigatório"

    if tool_name == "http_post" and "data" not in args:
        return False, "Erro: 'data' é obrigatório"

    if tool_name == "search_web" and not args.get("query"):
        return False, "Erro: 'query' é obrigatório"

    if tool_name == "run_python" and not args.get("code"):
        return False, "Erro: 'code' é obrigatório"

    if tool_name == "run_shell" and not args.get("command"):
        return False, "Erro: 'command' é obrigatório"

    if tool_name in {"grep_files", "find_files"} and not args.get("pattern"):
        return False, "Erro: 'pattern' é obrigatório"

    if tool_name in {"read_lines", "count_lines", "list_symbols", "file_info"}:
        if not args.get("path"):
            return False, "Erro: 'path' é obrigatório"

    if tool_name == "fetch_github_file":
        if not args.get("repo"):
            return False, "Erro: 'repo' é obrigatório (formato 'owner/name')"
        if not args.get("path"):
            return False, "Erro: 'path' é obrigatório"

    if tool_name == "search_github" and not args.get("query"):
        return False, "Erro: 'query' é obrigatória"

    if tool_name == "pypi_info" and not args.get("name"):
        return False, "Erro: 'name' é obrigatório"

    if tool_name in {"open_url", "browse", "browser_open"} and not args.get("url"):
        return False, "Erro: 'url' é obrigatória"

    if tool_name == "browser_click" and not args.get("selector"):
        return False, "Erro: 'selector' é obrigatório"

    if tool_name == "browser_fill":
        if not args.get("selector"):
            return False, "Erro: 'selector' é obrigatório"
        if "value" not in args:
            return False, "Erro: 'value' é obrigatório"

    if tool_name == "browser_press":
        if not args.get("selector"):
            return False, "Erro: 'selector' é obrigatório"
        if not args.get("key"):
            return False, "Erro: 'key' é obrigatório (ex: Enter, Tab, Escape)"

    # browser_extract, browser_inspect e browser_close não exigem args

    return True, None
