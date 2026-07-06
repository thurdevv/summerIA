# Roadmap

Estado atual e próximos passos da Summer.

## ✅ Entregue

### Núcleo
- [x] Loop agentic real (decide → executa → vê → decide). Cap de 10 passos, scratch truncado pra economizar tokens.
- [x] Multi-provider com fallback automático. Cascade: Gemini 2.5-flash → flash-lite → flash-latest → Groq Llama 3.3 70B.
- [x] Validação automática de JSON em json_mode (modelo pequeno que ignora `response_format` cai pro próximo).
- [x] Memória de conversa multi-turno (`History`, deque com cap configurável).

### Personas
- [x] 3 personas built-in em YAML: code, mentor, **relax** (autônoma cowork-style — substituiu o `build` antigo combinando construção de projetos + automação de navegador).
- [x] Personas customizadas em `~/.summer/personas/*.yaml`.
- [x] Override de built-in pelo usuário sem mexer no código.
- [x] `/persona create <id>` — cria template editável.
- [x] `/persona reload` — recarrega do disco.
- [x] Adaptação de papel inline (sem precisar criar persona — basta dar instruções na conversa).

### Tools (27 total)
- [x] **Arquivos:** read_file, write_file, edit_file, list_dir
- [x] **Inspeção:** read_lines, count_lines, list_symbols, file_info
- [x] **Busca:** grep_files, find_files
- [x] **Execução real:** run_python (subprocess isolado), run_shell (com denylist)
- [x] **Web:** http_get, http_post, search_web (DuckDuckGo Lite, sem ads)
- [x] **Fontes externas:** fetch_github_file (raw do GitHub), search_github (top 5 por estrelas), pypi_info (metadata oficial via JSON API)
- [x] **Navegador (Playwright cowork-style):** open_url, browse (headless), browser_open, **browser_inspect** (lista elementos com selectors CSS exatos via JS evaluate), browser_click, browser_fill (com wait_for visible + fail-fast 7s), browser_press (Enter/Tab/Escape), browser_extract, browser_close. Sessão persistente em Edge.

### Segurança
- [x] Workspace roots configuráveis com workdir auto-registrado.
- [x] FORBIDDEN_PATHS (Windows, System32) bloqueadas.
- [x] Self-protection: Summer não acessa `src/`, `.env`, `.git/`.
- [x] ToolFilter: bloqueio de tools por nome ou prefixo via env (`IA_DENY_TOOLS`, `IA_DENY_TOOL_PREFIXES`).
- [x] Shell denylist com 14 padrões destrutivos (rm -rf, format, dd, fork bomb, curl|sh, etc).
- [x] Subprocess isolado com timeout (10s python, 30s shell) e env filtrado (sem chaves de API).
- [x] Validador de args (Pydantic + checks por tool).

### Memória / Logs
- [x] `ConversationLogger` — JSONL append-only em `~/.summer/conversations.jsonl` pra futuro fine-tuning.
- [x] `TranscriptStore` — buffer in-memory com cap 100 pra `/log`.

### Interfaces
- [x] CLI completo com slash commands (`/persona`, `/cd`, `/log`, `/reset`, `/history`, `/help`, `/exit`).
- [x] GUI desktop legacy (customtkinter, mantido como fallback).
- [x] **GUI web** com FastAPI + WebSocket + UI estática. Lança via Edge `--app` (janela sem barra de endereço).
- [x] Workdir adaptativo — paths relativos resolvem contra `~/Desktop` (configurável).
- [x] Step events visíveis no terminal (cada tool start/done).

### Documentação
- [x] README.md atualizado com estado real.
- [x] docs/ARCHITECTURE.md — fluxo interno, módulos, decisões de design.
- [x] docs/USAGE.md — CLI, slash commands, GUI, casos de uso.
- [x] docs/REFERENCE.md — referência de tools, personas, env vars, WebSocket API.

### Sistema de fontes priorizadas (originalmente Fase A — entregue)
- [x] `fetch_github_file(owner/repo, path, ref?)` — puxa arquivo raw do GitHub. Fallback automático main → master.
- [x] `search_github(query)` — top 5 por estrelas via API oficial. Suporte a `GITHUB_TOKEN` pra subir rate limit pra 5000/h.
- [x] `pypi_info(name)` — metadata oficial via JSON API: versão atual, deps, autor, licença, links. (Substituiu `search_pypi` porque PyPI bloqueia scraping; busca livre fica com `search_web`.)
- [x] Diretriz no prompt: "código local > GitHub > PyPI metadata > web search" — Summer prefere fontes verificadas.

---

## 🚧 Próximas frentes

### Fase B — UI web rica

Hoje a UI web é funcional mas básica. Pra bater com o design system completo:

- [ ] Painel direito com Monaco/CodeMirror mostrando arquivos editados em tempo real
- [ ] Card "Plano de execução" preenchendo conforme tool_starts chegam (precisa expor step events via WS)
- [ ] Card "Arquivos criados" rastreando write_file da sessão
- [ ] Sidebar funcional: Projetos, Arquivos, Execuções, Histórico, Fontes, Configurações

### Fase C — Step events via WebSocket

Hoje o `step_callback` só imprime no stdout. Pra GUI mostrar:

- [ ] Emitir `tool_start` e `tool_done` via WS
- [ ] Frontend renderiza no terminal panel da UI web

### Fase D — Memória persistente entre sessões

- [ ] `~/.summer/state.json` — última persona, último workdir, contexto curto
- [ ] Resumir conversas longas e armazenar como "fatos do usuário"
- [ ] Slash command `/remember <fato>` e `/forget`

### Fase E — Multi-conversa (multi-thread)

- [ ] Múltiplas conversas paralelas (sidebar com lista)
- [ ] Cada conversa = histórico próprio + persona própria
- [ ] Persistência em SQLite no `~/.summer/`

### Fase F — Coleta e fine-tuning

- [ ] Slash command pra marcar respostas boas/ruins (`/good`, `/bad`)
- [ ] Script de exportação do JSONL pra dataset de treinamento
- [ ] Pipeline LoRA com Unsloth (rodar em GPU alugada)
- [ ] Carregar modelo fine-tunado via Ollama como provider local

### Fase G — Multi-usuário (SaaS)

- [ ] Runtime per session (não singleton)
- [ ] Auth + sessões persistentes
- [ ] Banco relacional (Postgres) pra usuários/conversas
- [ ] Limites por plano

---

## Princípios

1. **Cada feature precisa rodar pra alguém usar agora.** Sem "infraestrutura pra futuro" sem caso real.
2. **Fail loud, recover automatic.** Erros explícitos no log; cascade absorve falhas transientes.
3. **Token-economy importa.** Loop agentic é caro em tokens; preferir tools de inspeção (`list_symbols`, `read_lines`) sobre `read_file` em arquivos grandes.
4. **Segurança em camadas, não em uma porta.** ToolFilter + Validator + Permissions + Shell denylist + Subprocess isolation.
5. **Documentação reflete realidade.** Se está nesse roadmap como "✅ Entregue", funciona.
