from src.tools.registry import TOOL_REGISTRY

class Executor:

    def execute(self, tool_name: str, args: dict):
        if tool_name not in TOOL_REGISTRY:
            return f"Erro: tool '{tool_name}' não encontrada"

        try:
            func = TOOL_REGISTRY[tool_name]
            result = func(**args)
            return result
        except Exception as e:
            return f"Erro ao executar {tool_name}: {str(e)}"