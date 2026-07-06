from __future__ import annotations

import json
import re
from src.core.contracts import Decision, Step, safe_parse_decision_payload


class Planner:
    TOOL_ARG_WHITELIST = {
        "read_file": {"path"},
        "write_file": {"path", "content"},
        "edit_file": {"path", "instruction"},
        "list_dir": {"path"},
        "http_get": {"url"},
        "http_post": {"url", "data"},
        "search_web": {"query"},
        "run_python": {"code"},
        "run_shell": {"command"},
        "grep_files": {"pattern", "path"},
        "find_files": {"pattern", "path"},
        "read_lines": {"path", "start", "end"},
        "count_lines": {"path"},
        "list_symbols": {"path"},
        "file_info": {"path"},
        "fetch_github_file": {"repo", "path", "ref"},
        "search_github": {"query"},
        "pypi_info": {"name"},
        "open_url": {"url"},
        "browse": {"url", "wait_for"},
        "browser_open": {"url"},
        "browser_inspect": set(),
        "browser_click": {"selector"},
        "browser_fill": {"selector", "value"},
        "browser_press": {"selector", "key"},
        "browser_extract": {"selector"},
        "browser_close": set(),
    }

    def __init__(self):
        self.last_error: str | None = None

    def parse_decision(self, decision_raw: str) -> Decision | None:
        self.last_error = None
        data = self._parse_json(decision_raw)
        if not isinstance(data, dict):
            self.last_error = "payload nao e um objeto JSON valido"
            return None

        action = data.get("action")
        if action == "response":
            decision_data = {"action": "response", "content": str(data.get("content", ""))}
            parsed, err = safe_parse_decision_payload(decision_data)
            self.last_error = err
            return parsed
        if action == "tool":
            decision_data = {
                "action": "tool",
                "tool": data.get("tool"),
                "args": data.get("args", {}) if isinstance(data.get("args", {}), dict) else {},
            }
            parsed, err = safe_parse_decision_payload(decision_data)
            self.last_error = err
            return parsed
        if action == "multi_tool":
            raw_steps = data.get("steps", [])
            if not isinstance(raw_steps, list):
                self.last_error = "steps deve ser uma lista"
                return None
            decision_data = {"action": "multi_tool", "steps": [self._normalize_step(s).model_dump() for s in raw_steps]}
            parsed, err = safe_parse_decision_payload(decision_data)
            self.last_error = err
            return parsed
        self.last_error = "action ausente ou invalida"
        return None

    def normalize_args(self, tool: str, args: dict, user_input: str) -> dict:
        if not isinstance(args, dict):
            args = {}

        normalized = dict(args)
        extracted_path = self.extract_path(user_input)

        def looks_like_path(value: str) -> bool:
            return bool(re.search(r"^[A-Za-z]:\\", value) or "/" in value or "\\" in value)

        if "path" not in normalized:
            for alias in ("file_path", "filepath", "file", "filename", "target", "value", "param"):
                if alias in normalized and normalized[alias]:
                    candidate = str(normalized[alias]).strip()
                    if candidate:
                        normalized["path"] = candidate
                    break

        if tool in {"read_file", "write_file", "edit_file", "list_dir"} and not normalized.get("path") and extracted_path:
            normalized["path"] = extracted_path

        if tool == "search_web" and not normalized.get("query"):
            normalized["query"] = user_input

        if tool in {"http_get", "http_post"} and not normalized.get("url"):
            match = re.search(r"(https?://\S+)", user_input)
            if match:
                normalized["url"] = match.group(1).rstrip(".,;:")

        allowed = self.TOOL_ARG_WHITELIST.get(tool)
        if allowed is not None:
            normalized = {k: v for k, v in normalized.items() if k in allowed}
        return normalized

    def extract_path(self, user_input: str) -> str | None:
        quoted = re.search(r'"([A-Za-z]:\\[^"]+|\/[^"]+)"', user_input)
        if quoted:
            return quoted.group(1).strip()
        win = re.search(r"([A-Za-z]:\\[^\n\r]+)", user_input)
        if win:
            return win.group(1).strip().rstrip(".,;:")
        unix = re.search(r"((?:\/|\.\/|\.\.\/)[^\s]+)", user_input)
        if unix:
            return unix.group(1).strip().rstrip(".,;:")
        return None

    def extract_new_content(self, user_input: str) -> str | None:
        quoted = re.search(r'altere\s+para\s+"([^"]+)"', user_input, flags=re.IGNORECASE)
        if quoted:
            return quoted.group(1).strip()
        single = re.search(r"altere\s+para\s+'([^']+)'", user_input, flags=re.IGNORECASE)
        if single:
            return single.group(1).strip()
        plain = re.search(r"altere\s+para\s+([^\n\r]+)", user_input, flags=re.IGNORECASE)
        if plain:
            return plain.group(1).strip().rstrip(".,;:")
        return None

    def replace_placeholders(self, text: str, last_result: str) -> str:
        if not isinstance(text, str):
            return ""
        return text.replace("${content}", last_result).replace("${last_result}", last_result)

    def _normalize_step(self, step: dict) -> Step:
        if not isinstance(step, dict):
            return Step(kind="invalid")

        action = step.get("action")
        tool = step.get("tool")
        if action == "response" or tool == "response":
            content = step.get("content")
            if content is None:
                content = (step.get("args") or {}).get("content", "")
            return Step(kind="response", content=str(content))
        if action == "tool" and tool:
            return Step(kind="tool", tool=tool, args=step.get("args", {}) if isinstance(step.get("args", {}), dict) else {})
        if tool:
            return Step(kind="tool", tool=tool, args=step.get("args", {}) if isinstance(step.get("args", {}), dict) else {})
        return Step(kind="invalid")

    def _parse_json(self, decision_raw: str):
        text = decision_raw.strip()

        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
        if fenced:
            try:
                return json.loads(fenced.group(1))
            except json.JSONDecodeError:
                pass

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
