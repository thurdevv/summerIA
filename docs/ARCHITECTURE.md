# Arquitetura

Como a Summer funciona por dentro. Este documento é pra quem vai modificar o código.

## Fluxo de uma mensagem

```
USUÁRIO digita "leia config.txt e mude a porta pra 9000"
   │
   ▼
┌──────────────────────────────────────────────────────┐
│ Runtime.run(user_input)                              │
│                                                      │
│  ┌─ Loop agentic (max 10 passos) ─────────────────┐  │
│  │                                                │  │
│  │  Agent.decide_with_scratch(persona, history,   │  │
│  │                            scratch)            │  │
│  │       │                                        │  │
│  │       ▼  (HTTP POST → Gemini ou fallback)      │  │
│  │  decisão JSON: {action: "tool", tool: ...}     │  │
│  │       │                                        │  │
│  │       ▼                                        │  │
│  │  Planner.parse_decision()                      │  │
│  │       │                                        │  │
│  │       ▼                                        │  │
│  │  Orchestrator.execute_tool()                   │  │
│  │       │                                        │  │
│  │       ├─→ ToolFilter.is_blocked()              │  │
│  │       ├─→ Planner.normalize_args()             │  │
│  │       ├─→ _resolve_against_workdir()           │  │
│  │       ├─→ validator.validate()                 │  │
│  │       ├─→ permissions.check_permission()       │  │
│  │       ├─→ approval.check_approval()            │  │
│  │       └─→ Executor.execute() → tool real       │  │
│  │       │                                        │  │
│  │       ▼                                        │  │
│  │  scratch += [decisão, <RESULTADO>...]          │  │
│  │       │                                        │  │
│  │       ▼ se decisão = "response": EXIT loop     │  │
│  └────────────────────────────────────────────────┘  │
│                                                      │
│  History.add(user_input, final_response)             │
│  ConversationLogger.log_turn(...)                    │
│                                                      │
└──────────────────────────────────────────────────────┘
   │
   ▼
USUÁRIO recebe "Pronto, porta alterada para 9000."
```

## Módulos principais

### `src/core/`

| Módulo | Responsabilidade |
|---|---|
| `agent.py` | Constrói o cascade de providers por persona e chama o LLM. Stateful só no cache de providers. |
| `llm.py` | `LLMProvider` (cliente HTTP OpenAI-compatible) + `MultiProvider` (cascade com fallback). Builders pra Gemini e Groq. |
| `runtime.py` | Loop agentic. Mantém History, persona ativa, workdir, transcript, logger. |
| `orchestrator.py` | Executa uma tool: filter → registry → normalize → workdir → validate → permission → approval → executor. |
| `planner.py` | Parse do JSON de decisão. Normaliza args (aliases tipo `file` → `path`, extrai paths do user input). Whitelist de args. |
| `personas.py` | Loader YAML de personas (built-ins + `~/.summer/personas/`). `Persona` dataclass. `SHARED_OPERATIONAL` (prompt comum). |
| `personas_builtin/` | YAMLs das 3 personas: code, mentor, relax. |
| `contracts.py` | Pydantic models: `Decision`, `Step`, `ToolResult`, `ToolExecutionRequest`, `RuntimeErrorMessage`. |

### `src/tools/`

27 tools no total, expostas via `TOOL_REGISTRY` (dict).

| Arquivo | Tools |
|---|---|
| `file_tools.py` | `read_file`, `write_file`, `edit_file`, `list_dir` |
| `inspect_tools.py` | `read_lines`, `count_lines`, `list_symbols`, `file_info` |
| `search_tools.py` | `grep_files`, `find_files` |
| `code_tools.py` | `run_python`, `run_shell` |
| `web_tools.py` | `http_get`, `http_post`, `search_web` |
| `source_tools.py` | `fetch_github_file`, `search_github`, `pypi_info` |
| `browser_tools.py` | `open_url`, `browse`, `browser_open`, `browser_inspect`, `browser_click`, `browser_fill`, `browser_press`, `browser_extract`, `browser_close` |
| `registry.py` | `TOOL_REGISTRY` — dict {nome: callable} |

**Sobre browser_tools.py — singleton de sessão:** ao contrário de outras tools que são puras (sem estado), as tools `browser_*` mantêm um **singleton de página** (`_page`) em variáveis de módulo. A primeira chamada de `browser_open` lança o navegador (com `_lock` pra thread-safety); chamadas subsequentes reusam a mesma página até `browser_close` ser chamado ou o processo terminar. Isso permite ao loop agentic encadear **abrir → inspecionar → preencher → clicar → extrair** mantendo a sessão (cookies, JS state) entre passos.

**Lançamento do browser visível:** o `_launch_visible` tenta `msedge` → `chrome` → `chromium` bundled, em ordem. Existe esse fallback porque o Chromium baixado pelo Playwright pode falhar em Python 3.14 (erro `spawn UNKNOWN`); o Edge instalado nativamente em Windows é a opção mais confiável.

**Cowork-style com `browser_inspect`:** essa é a tool-chave pra autonomia. Ela executa um JavaScript no contexto da página (`page.evaluate(_INSPECT_JS)`) que percorre o DOM e retorna uma lista de elementos interativos visíveis (links, botões, inputs, selects) com **selectors CSS reais** baseados em atributos HTML — não em palpites ARIA. A ordem de preferência pra construir o selector: `#id` > `tag[name="..."]` > `[aria-label="..."]` > `[placeholder="..."]` > `:has-text("...")`. O agent inspeciona, vê o selector exato, e usa direto em `browser_fill` / `browser_click` sem chutar.

**Distinção importante:** tools que aceitam `path` se dividem em duas categorias:

- **Local path tools** (`PATH_TOOLS` em `permissions.py`): operam em arquivos locais. Passam por `_resolve_against_workdir` e `check_permission`. Inclui `read_file`, `write_file`, `edit_file`, `list_dir`, `grep_files`, `find_files`, `read_lines`, `count_lines`, `list_symbols`, `file_info`.
- **Remote path tools**: `fetch_github_file` aceita `path` mas é dentro do repo remoto. NÃO passa por resolução de workdir nem por permission check de paths locais.

O Orchestrator decide qual fluxo aplicar consultando `LOCAL_PATH_TOOLS`.

### `src/safety/`

| Módulo | Responsabilidade |
|---|---|
| `permissions.py` | Workspace roots, FORBIDDEN_PATHS (`C:\Windows`), self-protection (`src/`, `.env`, `.git/`). Aplica em tools que recebem `path`. |
| `approval.py` | Gate para tools de execução arbitrária (`run_python`, `run_shell`). Exige aprovação humana (callback) ou opt-in (`IA_ALLOW_UNATTENDED_EXEC`); default nega. |
| `tool_filter.py` | Bloqueia tools por nome ou prefixo. Configurável via env. |
| `validator.py` | Valida que args obrigatórios estão presentes (path, content, code, etc). |

### `src/memory/`

| Módulo | Responsabilidade |
|---|---|
| `history.py` | `History` — deque com cap de 20 mensagens. Conversa multi-turno. |
| `session_store.py` | `ConversationLogger` — JSONL append-only em `~/.summer/conversations.jsonl`. Pra futuro fine-tuning. |
| `transcript.py` | `TranscriptStore` — buffer de 100 eventos da sessão (tool starts/dones, persona changes). Pra `/log`. |

### `src/execution/`

| Módulo | Responsabilidade |
|---|---|
| `executor.py` | `Executor.execute(tool_name, args)` — chama a função do `TOOL_REGISTRY`. |

### `src/server/`

| Módulo | Responsabilidade |
|---|---|
| `app.py` | FastAPI + WebSocket `/ws`. Singleton `runtime` com `asyncio.Lock` pra concorrência. |
| `web/index.html` | UI estática (Tailwind via CDN). |
| `web/assets/app.js` | Cliente WebSocket vanilla JS. |
| `web/assets/style.css` | Estilos custom (bolhas, animações). |

### `src/`

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | CLI. Loop input → `runtime.run()` → print. Slash commands. |
| `gui.py` | GUI desktop antigo com customtkinter (mantido como fallback). |
| `gui_web.py` | Launcher: sobe uvicorn em thread, abre Edge `--app`. |

## Decisões de design importantes

### 1. Loop agentic ao invés de planejamento fixo

**Antes:** `multi_tool` — agent decidia uma sequência de N steps upfront, executava blindly.

**Agora:** loop iterativo — 1 step por vez. Agent vê resultado, decide próximo. Permite recuperar de erros, tomar decisões baseadas em conteúdo real.

**Trade-off:** mais chamadas ao LLM (1 por step). Mitigação: cap de 10 steps + scratch truncado a 600 chars por result preview.

### 2. Cascade de providers com validação JSON

`MultiProvider.chat()` tenta providers em ordem. Casos de fallback:

- **HTTP 429** (rate limit) → próximo
- **HTTP 401** (key inválida) → próximo
- **HTTP 5xx** → retry com backoff, depois próximo
- **Resposta não-JSON em `json_mode`** → próximo (modelos pequenos como flash-lite às vezes ignoram `response_format`)

Cascade default: `gemini-2.5-flash` → `gemini-2.5-flash-lite` → `gemini-flash-latest` → `groq llama-3.3-70b`.

### 3. Personas como YAML files

Built-ins em `src/core/personas_builtin/*.yaml`. Customizadas em `~/.summer/personas/*.yaml`. Customizadas com mesmo `id` **sobrescrevem** built-ins.

Cada persona tem: `id`, `name`, `description`, `model`, `temperature`, `identity` (system prompt).

`SHARED_OPERATIONAL` (em `personas.py`) é o bloco de regras técnicas comum a todas (loop agentic, formato JSON, lista de tools, regras de adaptação a papel inline).

### 4. Workdir + path resolution

Toda chamada de tool com `path` relativo é resolvida contra `IA_CURRENT_WORKDIR` (default `~/Desktop`).

Acontece no `Orchestrator._resolve_against_workdir()` ANTES da permission check.

Workdir é registrado em `IA_WORKSPACE_ROOTS` automaticamente — então o permission check aceita ele como root válido.

### 5. Self-protection da Summer

`safety/permissions.py:_is_self_protected()` bloqueia paths dentro de:
- `src/` (código fonte)
- `.git/` (histórico)
- `archive/` (legado — só protege se existir sob a raiz do projeto `summer-ia/`; o `archive/` real fica na pasta-mãe `ia/` e não é coberto)
- `.env*` (qualquer variação na raiz do projeto)

Aplica em todas as path-tools (read/write/edit/list_dir/grep_files/find_files/etc).

Escape hatch: `IA_ALLOW_SELF_MODIFY=1` no `.env`.

### 6. Logging em duas camadas

**TranscriptStore** (memória): buffer FIFO 100 eventos da sessão atual. Acessível via `/log`. Reseta no boot.

**ConversationLogger** (disco): JSONL append-only em `~/.summer/conversations.jsonl`. Cada turno bem-sucedido vira uma linha. Pra futuro fine-tuning.

### 7. Singleton de runtime no servidor web

`server/app.py` instancia 1 `PortRuntime` no module load. Todas as conexões WebSocket compartilham o mesmo runtime (= mesmo histórico, mesma persona).

Concorrência protegida por `asyncio.Lock` ao redor de `runtime.run()`, `set_persona()`, `reset_history()`, `set_workdir()`.

Pra deploy multi-usuário real, esse singleton precisaria virar `runtime per session` — isso é Fase 4 do roadmap.

### 8. Gate de aprovação para execução arbitrária

`run_python` e `run_shell` executam código/comando arbitrário e, por design, **não passam** por `check_permission` (que só confina path-tools). Pra fechar esse buraco existe `safety/approval.py`, chamado pelo Orchestrator logo após a permission check, só pra tools em `DANGEROUS_TOOLS`.

Ordem de decisão em `check_approval`:

1. `IA_ALLOW_UNATTENDED_EXEC=1` (ou `IA_FULL_ACCESS=1`) → aprova automaticamente (modo autônomo, opt-in explícito).
2. `approval_callback` registrado → pergunta ao humano. A CLI (`main.py`) passa um callback que faz `input("Permitir? [y/N] ")`.
3. Nenhum dos dois (GUI/web sem prompt interativo) → **nega** (`TOOL_APPROVAL_DENIED`). Default seguro: sem humano no loop, não roda código.

O callback é injetado via `PortRuntime(approval_callback=...)` → `Orchestrator(approval_callback=...)`. GUI e servidor web não passam callback, então lá as tools de execução ficam bloqueadas até o usuário setar `IA_ALLOW_UNATTENDED_EXEC=1`.

Complementos na mesma camada: `http_get`/`http_post` têm guard anti-SSRF em `web_tools.py` (bloqueia IPs internos/privados e esquemas não-http), e `run_python` agora bloqueia leitura de `.env`/chaves SSH (paridade com o denylist do `run_shell`).

## Pontos de extensão

### Adicionar uma tool nova

1. Criar função em `src/tools/<categoria>_tools.py`:
   ```python
   def minha_tool(arg1: str, arg2: int = 0) -> str:
       ...
       return "resultado em string"
   ```

2. Registrar em `src/tools/registry.py`:
   ```python
   from src.tools.minha_categoria import minha_tool
   TOOL_REGISTRY["minha_tool"] = minha_tool
   ```

3. Validar args em `src/safety/validator.py`:
   ```python
   if tool_name == "minha_tool" and not args.get("arg1"):
       return False, "Erro: 'arg1' é obrigatório"
   ```

4. Whitelist de args em `src/core/planner.py`:
   ```python
   "minha_tool": {"arg1", "arg2"},
   ```

5. Se aceita `path`, adicione em `safety/permissions.py:PATH_TOOLS`.

6. Atualize `SHARED_OPERATIONAL` em `personas.py` mencionando a nova tool.

### Adicionar um provider LLM novo

1. Criar builder em `src/core/llm.py`:
   ```python
   def _meu_provider() -> LLMProvider | None:
       key = os.getenv("MEU_API_KEY", "").strip()
       if not key:
           return None
       return LLMProvider(name="meu", url=..., api_key=key, model=...)
   ```

2. Registrar em `_BUILDERS`:
   ```python
   _BUILDERS["meu"] = _meu_provider
   ```

3. Adicionar em `IA_LLM_PROVIDERS` no `.env`:
   ```
   IA_LLM_PROVIDERS=meu,gemini,groq
   ```

### Adicionar uma persona nova

Veja [REFERENCE.md → Personas customizadas](REFERENCE.md#personas-customizadas).

## Diagrama de dependências entre módulos

```
main.py / gui.py / gui_web.py
   └──→ core/runtime.py
          ├──→ core/agent.py
          │      └──→ core/llm.py
          │      └──→ core/personas.py
          ├──→ core/orchestrator.py
          │      ├──→ core/planner.py
          │      │      └──→ core/contracts.py
          │      ├──→ safety/tool_filter.py
          │      ├──→ safety/validator.py
          │      ├──→ safety/permissions.py
          │      ├──→ tools/registry.py
          │      │      └──→ tools/{file,web,code,search,inspect}_tools.py
          │      └──→ execution/executor.py
          ├──→ memory/history.py
          ├──→ memory/transcript.py
          └──→ memory/session_store.py
```

Sem ciclos. `core/contracts.py` é folha (não importa nada do projeto).
