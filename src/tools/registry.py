from src.tools.file_tools import read_file, write_file, edit_file, list_dir
from src.tools.web_tools import http_get, http_post, search_web
from src.tools.code_tools import run_python, run_shell
from src.tools.search_tools import grep_files, find_files
from src.tools.inspect_tools import read_lines, count_lines, list_symbols, file_info
from src.tools.source_tools import fetch_github_file, search_github, pypi_info
from src.tools.browser_tools import (
    open_url,
    browse,
    browser_open,
    browser_inspect,
    browser_click,
    browser_fill,
    browser_press,
    browser_extract,
    browser_close,
)

TOOL_REGISTRY = {
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "list_dir": list_dir,
    "http_get": http_get,
    "http_post": http_post,
    "search_web": search_web,
    "run_python": run_python,
    "run_shell": run_shell,
    "grep_files": grep_files,
    "find_files": find_files,
    "read_lines": read_lines,
    "count_lines": count_lines,
    "list_symbols": list_symbols,
    "file_info": file_info,
    "fetch_github_file": fetch_github_file,
    "search_github": search_github,
    "pypi_info": pypi_info,
    "open_url": open_url,
    "browse": browse,
    "browser_open": browser_open,
    "browser_inspect": browser_inspect,
    "browser_click": browser_click,
    "browser_fill": browser_fill,
    "browser_press": browser_press,
    "browser_extract": browser_extract,
    "browser_close": browser_close,
}
