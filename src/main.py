from pathlib import Path

from src.core.runtime import PortRuntime


HELP_TEXT = """Comandos disponíveis:
  /persona                 - lista as personas disponíveis
  /persona <id>            - troca de persona (limpa histórico)
  /persona create <id>     - cria template em ~/.summer/personas/<id>.yaml
  /persona reload          - recarrega personas do disco (após editar YAML)
  /reset                   - limpa o histórico da conversa
  /history                 - mostra o histórico atual
  /pwd                     - mostra o diretório de trabalho atual
  /cd <caminho>            - muda o diretório de trabalho
  /log                     - mostra atividade recente da sessão
  /logfile                 - caminho e contagem do arquivo de logs persistente
  /help                    - exibe esta ajuda
  /exit, /quit, /q         - encerra (também aceita 'exit' ou 'sair')"""


def _short_workdir(workdir: Path) -> str:
    try:
        home = Path.home()
        if workdir == home or home in workdir.parents:
            return "~/" + str(workdir.relative_to(home)).replace("\\", "/")
    except ValueError:
        pass
    return str(workdir)


def _cli_approval(tool: str, args: dict) -> bool:
    """Pede confirmação interativa antes de rodar código/comando arbitrário."""
    payload = args.get("code") or args.get("command") or ""
    preview = str(payload).strip().replace("\n", "\n    ")
    print(f"\n  ⚠ A IA quer executar '{tool}':")
    print(f"    {preview[:800]}")
    try:
        answer = input("  Permitir? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in {"y", "yes", "s", "sim"}


def _print_personas(runtime: PortRuntime) -> None:
    current = runtime.current_persona().id
    print("\nPersonas disponíveis:")
    for p in runtime.available_personas():
        marker = "*" if p.id == current else " "
        print(f"  {marker} {p.id:8s} — {p.name:18s} [{p.model}]")
        print(f"    {p.description}")
    print()


def chat():
    runtime = PortRuntime(approval_callback=_cli_approval)
    persona = runtime.current_persona()
    print(f"Summer pronta — persona ativa: {persona.name} ({persona.id}). Digite /help para comandos.")
    print(f"Diretório de trabalho: {_short_workdir(runtime.workdir)}\n")

    while True:
        persona = runtime.current_persona()
        prompt = f">>> [{persona.id}|{_short_workdir(runtime.workdir)}] "
        user = input(prompt).strip()

        if not user:
            continue

        if user.lower() in {"exit", "sair", "/exit", "/quit", "/q", "/sair"}:
            break

        if user.lower() == "/help":
            print(HELP_TEXT)
            continue

        if user.lower() == "/reset":
            runtime.reset_history()
            print("Histórico limpo.")
            continue

        if user.lower() == "/history":
            messages = runtime.history.messages()
            if not messages:
                print("(histórico vazio)")
            else:
                for msg in messages:
                    role = "Você" if msg["role"] == "user" else "Summer"
                    print(f"{role}: {msg['content']}")
            continue

        if user.lower() == "/pwd":
            print(runtime.current_workdir())
            continue

        if user.lower().startswith("/cd"):
            parts = user.split(maxsplit=1)
            if len(parts) < 2 or not parts[1].strip():
                print("Uso: /cd <caminho>")
                continue
            try:
                new = runtime.set_workdir(parts[1].strip())
                print(f"Diretório de trabalho: {new}")
            except Exception as e:
                print(f"Erro ao mudar diretório: {e}")
            continue

        if user.lower() == "/log":
            entries = runtime.transcript.recent(20)
            if not entries:
                print("(nenhum evento na sessão)")
            else:
                for e in entries:
                    print(e.short())
            continue

        if user.lower() == "/logfile":
            path = runtime.logger.log_path
            if runtime.logger.disabled:
                print("Logging desabilitado (IA_DISABLE_LOGGING=1)")
            else:
                count = runtime.logger.count()
                print(f"Arquivo: {path}")
                print(f"Turnos registrados: {count}")
            continue

        if user.lower() == "/persona":
            _print_personas(runtime)
            continue

        if user.lower() == "/persona reload":
            try:
                count = runtime.reload_personas()
                print(f"{count} personas carregadas. Persona ativa: {runtime.current_persona().name}")
            except Exception as e:
                print(f"Erro ao recarregar: {e}")
            continue

        # Match exato OU com espaço — evita casar "/persona createx"
        if user.lower() == "/persona create" or user.lower().startswith("/persona create "):
            parts = user.split(maxsplit=2)
            if len(parts) < 3 or not parts[2].strip():
                print("Uso: /persona create <id>  (ex: /persona create tecnico)")
                continue
            new_id = parts[2].strip()
            try:
                path = runtime.create_persona_template(new_id)
                print(f"Template criado: {path}")
                print("Edite o arquivo, depois rode /persona reload e use /persona <id> pra ativar.")
            except FileExistsError as e:
                print(f"{e}")
            except ValueError as e:
                print(f"id inválido: {e}")
            except Exception as e:
                print(f"Erro: {e}")
            continue

        if user.lower().startswith("/persona "):
            parts = user.split(maxsplit=1)
            if len(parts) < 2 or not parts[1].strip():
                _print_personas(runtime)
                continue
            target = parts[1].strip().lower()
            valid_ids = {p.id for p in runtime.available_personas()}
            if target not in valid_ids:
                print(f"Persona '{target}' não existe. Disponíveis: {', '.join(sorted(valid_ids))}")
                continue
            new = runtime.set_persona(target)
            print(f"Persona ativa: {new.name} ({new.id}) — modelo {new.model}. Histórico limpo.")
            continue

        response = runtime.run(user)
        print(response)


if __name__ == "__main__":
    chat()
