# Referência

Catálogo completo: tools, personas, variáveis de ambiente, protocolo WebSocket.

---

## Tools

27 tools registradas em `src/tools/registry.py`.

### Arquivos

| Tool | Args | Retorna |
|---|---|---|
| `read_file` | `path` | conteúdo completo do arquivo |
| `write_file` | `path`, `content` | confirmação ou erro |
| `edit_file` | `path`, `instruction` | confirmação. Instruction: `replace:OLD=>NEW` ou `append:TEXTO` |
| `list_dir` | `path` | lista de arquivos/dirs |

### Inspeção

| Tool | Args | Retorna |
|---|---|---|
| `read_lines` | `path`, `start`, `end?` | linhas numeradas no intervalo (cap 500 linhas) |
| `count_lines` | `path` | número de linhas + tamanho |
| `list_symbols` | `path` | funções/classes/types do arquivo (suporta .py .js .ts .tsx .jsx .go .rs) |
| `file_info` | `path` | tipo, tamanho, mtime, extensão, linhas |

### Busca

| Tool | Args | Retorna |
|---|---|---|
| `grep_files` | `pattern`, `path?` | matches no formato `arquivo:linha: conteúdo` (cap 50 matches) |
| `find_files` | `pattern`, `path?` | lista de arquivos que casam o glob (cap 200 resultados) |

### Execução

| Tool | Args | Retorna |
|---|---|---|
| `run_python` | `code` | `exit_code`, `duration`, `stdout`, `stderr` (timeout 10s, output cap 8KB). **Exige aprovação humana**; bloqueia leitura de `.env`/chaves SSH |
| `run_shell` | `command` | mesmo formato. **Exige aprovação humana**; bloqueia padrões destrutivos e `.env` (timeout 30s) |

### Web

| Tool | Args | Retorna |
|---|---|---|
| `http_get` | `url` | corpo da resposta HTTP (cap 5KB). Guard anti-SSRF: bloqueia esquemas != http/https e hosts que resolvem pra IPs internos/privados |
| `http_post` | `url`, `data` | corpo da resposta HTTP. Mesmo guard anti-SSRF do `http_get` |
| `search_web` | `query` | até 5 resultados via DuckDuckGo Lite (filtra anúncios) |

### Fontes externas (GitHub e PyPI)

| Tool | Args | Retorna |
|---|---|---|
| `fetch_github_file` | `repo` (`owner/name`), `path`, `ref?` | conteúdo do arquivo. Tenta `main` e depois `master` se `ref` não for fornecido (cap 50KB) |
| `search_github` | `query` | top 5 repos por estrelas com nome, descrição, linguagem, URL |
| `pypi_info` | `name` | metadata oficial: versão, descrição, autor, licença, dependências, links |

### Navegador (Playwright)

| Tool | Args | Retorna |
|---|---|---|
| `open_url` | `url` | confirmação. Abre URL no navegador padrão do usuário (sem automação, sem Playwright) |
| `browse` | `url`, `wait_for?` | texto da página via Chromium headless (cap 10KB). Contorna Cloudflare/SPAs onde `http_get` falha |
| `browser_open` | `url` | abre janela visível Edge/Chrome/Chromium e navega. Sessão persiste entre chamadas |
| `browser_inspect` | — | lista os elementos interativos da página atual (links, botões, inputs) **com selectors CSS prontos** baseados em atributos HTML reais (id, name, aria-label, placeholder). Cap 60 itens. Use SEMPRE depois de `browser_open` antes de interagir |
| `browser_click` | `selector` | clica num elemento. Use selectors retornados pelo `browser_inspect` |
| `browser_fill` | `selector`, `value` | preenche input/textarea (espera ficar visível antes; fallback rápido em 7s) |
| `browser_press` | `selector`, `key` | pressiona tecla num elemento (`Enter` pra submeter busca, `Tab`, `Escape`, `ArrowDown`) |
| `browser_extract` | `selector?` | texto da página inteira (sem selector) ou de um elemento (cap 8KB) |
| `browser_close` | — | fecha a janela controlada e libera o processo |

**Sobre o canal de browser visível:** o `browser_open` tenta primeiro `msedge` (Edge — sempre presente em Windows), depois `chrome`, depois o Chromium baixado pelo Playwright. No Windows com Python 3.14, o Chromium bundled pode falhar com "spawn UNKNOWN" — por isso o fallback automático.

**Cowork-style flow:** o `browser_inspect` é a chave do fluxo autônomo. Em vez do agent chutar selectors CSS/ARIA, ele inspeciona a página e usa os selectors EXATOS que o JS evaluate detectou (preferindo `id` > `name` > `aria-label` > `placeholder`). Isso evita o problema clássico de `role=searchbox` não casar quando o ARIA real é `combobox`.

**Selectors retornados pelo inspect (em ordem de preferência):**
- `#meu-id` (se elemento tem id)
- `input[name="q"]`, `textarea[name="message"]`
- `[aria-label="Buscar"]`
- `input[placeholder="..."]`
- `button:has-text("Salvar")` (último recurso)

### Limites e segurança

| Limite | Valor | Onde |
|---|---|---|
| `run_python` timeout | 10s | `IA_PYTHON_TIMEOUT` |
| `run_shell` timeout | 30s | `IA_SHELL_TIMEOUT` |
| Output máximo de execução | 8000 chars | `code_tools.py:MAX_OUTPUT_CHARS` |
| `read_lines` máx por chamada | 500 linhas | `inspect_tools.py:MAX_LINES_RANGE` |
| `read_lines`/`list_symbols` arquivo máx | 2 MB | `inspect_tools.py:MAX_FILE_SIZE_BYTES` |
| `grep_files` máx matches | 50 | `search_tools.py:MAX_GREP_MATCHES` |
| `grep_files` arquivo máx | 1 MB | `search_tools.py:MAX_FILE_SIZE_BYTES` |
| `find_files` máx resultados | 200 | `search_tools.py:MAX_FIND_RESULTS` |
| Web request timeout | 10s | `web_tools.py:REQUEST_TIMEOUT` |
| Resposta web cap | 5000 chars | `web_tools.py:MAX_RESPONSE_CHARS` |
| GitHub fetch arquivo cap | 50000 chars | `source_tools.py:MAX_FILE_CHARS` |
| GitHub/PyPI request timeout | 12s | `source_tools.py:REQUEST_TIMEOUT` |
| `browse` (headless) cap | 10000 chars | `browser_tools.py:HEADLESS_BROWSE_MAX_CHARS` |
| `browser_extract` cap | 8000 chars | `browser_tools.py:EXTRACT_MAX_CHARS` |
| Browser action timeout | 20s | `IA_BROWSER_TIMEOUT_MS` |

### Padrões destrutivos bloqueados em `run_shell`

Definidos em `src/tools/code_tools.py:SHELL_DENY_PATTERNS`:

- `rm -rf` / `rm -r` / `rm -f` (Linux/Mac)
- `del /s` / `del /q` / `del /f` (Windows)
- `rmdir /s` / `rmdir /q`
- `format C:` (qualquer drive)
- `diskpart`
- `dd if=`
- `mkfs.*`
- Fork bomb: `:(){ :|:& };:`
- `>/dev/sd[a-z]`
- `shutdown`, `reboot`, `halt`
- `sudo rm`
- `curl ... | sh|bash|...` (download-and-execute)
- Qualquer comando que mencione `.env`

> `run_python` também bloqueia código que referencie `.env`, `id_rsa` ou `id_ed25519` (`_SECRET_ACCESS_PATTERN`) — defesa em profundidade contra exfiltração de segredos.

---

## Personas

### Built-in

3 personas em `src/core/personas_builtin/`:

| ID | Modelo | Temperature | Foco |
|---|---|---|---|
| `code` | gemini-2.5-flash | 0.1 | Engenheira sênior — direta, técnica, agentic forte |
| `mentor` | gemini-2.5-flash-lite | 0.4 | Professora — didática, explica passo-a-passo, demonstra com código rodando |
| `relax` | gemini-2.5-flash | 0.2 | Autônoma cowork-style — combina construção de projetos (write_file/run_python/run_shell) + navegador (browser_open/inspect/fill/click/press/extract) em fluxo único. Tom "deixa comigo, você relaxa" |

### Personas customizadas

**Localização:** `~/.summer/personas/<id>.yaml`

**Schema YAML:**

```yaml
id: meuid                  # único, lowercase, [a-z0-9_-]
name: Summer X             # display name
description: tagline       # 1 linha
model: gemini-2.5-flash    # ou gemini-2.5-flash-lite, gemini-flash-latest
temperature: 0.2           # 0.0-1.0
identity: |                # system prompt completo (multilinha)
  Você é a Summer X — ...
```

**Override de built-in:** se você criar `~/.summer/personas/code.yaml`, ele substitui o built-in `code`.

**Criar via slash command:**

```
>>> /persona create suporte
Template criado: C:\Users\PC\.summer\personas\suporte.yaml
```

**Recarregar do disco:**

```
>>> /persona reload
4 personas carregadas. Persona ativa: Summer Code
```

### `SHARED_OPERATIONAL`

Bloco de regras técnicas comum a TODAS as personas (built-in + custom). Define em `src/core/personas.py`:

- Como funciona o loop agentic
- Lista de tools disponíveis
- Estratégia de leitura (preferir `list_symbols` + `read_lines` em arquivos grandes)
- Quando usar `search_web`
- Formato de saída JSON estrito
- Adaptação a papel/instruções inline do usuário

---

## Variáveis de ambiente

### Modelos / Providers

| Var | Default | Descrição |
|---|---|---|
| `GITHUB_TOKEN` | — | Opcional. Sobe rate limit de `search_github` de 60/h pra 5000/h |
| `GEMINI_API_KEY` | — | **Obrigatória** se usar Gemini |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Modelo principal Gemini |
| `GEMINI_LITE_MODEL` | `gemini-2.5-flash-lite` | Segunda camada Gemini |
| `GEMINI_TIMEOUT` | `60` | Timeout em segundos |
| `GROQ_API_KEY` | — | Opcional — fallback final |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Modelo Groq |
| `GROQ_TIMEOUT_SECONDS` | `60` | Timeout |
| `IA_LLM_PROVIDERS` | `gemini,gemini-lite,gemini-flash-latest,groq` | ⚠ Lido só por `build_default_multi`, que **não está no caminho do agente**. Editar isto **não altera** o cascade — o agente usa `build_for_model`, cuja lista de fallback é fixa no código |

### Personas

| Var | Default | Descrição |
|---|---|---|
| `IA_DEFAULT_PERSONA` | `code` | Persona ativa no boot |

### Workdir / Permissões

| Var | Default | Descrição |
|---|---|---|
| `IA_DEFAULT_WORKDIR` | `~/Desktop` | Onde paths relativos resolvem |
| `IA_CURRENT_WORKDIR` | (auto) | Setado pelo runtime — não mexa direto |
| `IA_WORKSPACE_ROOTS` | (auto + cwd) | Paths permitidos. Separe por `;` |
| `IA_WORKSPACE_ROOT` | — | Compatibilidade legacy (raiz única) |
| `IA_ALLOW_ANY_PATH` | `0` | `1` libera qualquer caminho exceto FORBIDDEN |
| `IA_FULL_ACCESS` | `0` | `1` desativa todas as restrições de path |
| `IA_ALLOW_SELF_MODIFY` | `0` | `1` libera Summer mexer no próprio código (`src/`) |

### Loop agentic

| Var | Default | Descrição |
|---|---|---|
| `IA_MAX_STEPS` | `10` | Cap de iterações no loop agentic por turno |

### Histórico / Logs

| Var | Default | Descrição |
|---|---|---|
| `IA_HISTORY_MAX` | `20` | Cap de mensagens na History (FIFO) |
| `IA_LOG_FILE` | `~/.summer/conversations.jsonl` | Path do log persistente |
| `IA_DISABLE_LOGGING` | `0` | `1` desativa o ConversationLogger |

### Filtro de tools

| Var | Default | Descrição |
|---|---|---|
| `IA_DENY_TOOLS` | — | CSV de nomes de tools bloqueadas (ex: `run_shell,http_post`) |
| `IA_DENY_TOOL_PREFIXES` | — | CSV de prefixos (ex: `run_,http_` bloqueia tudo que começa com isso) |

### Execução

| Var | Default | Descrição |
|---|---|---|
| `IA_PYTHON_TIMEOUT` | `10` | Timeout de `run_python` em segundos |
| `IA_SHELL_TIMEOUT` | `30` | Timeout de `run_shell` em segundos |
| `IA_BROWSER_TIMEOUT_MS` | `20000` | Timeout de tools de browser em milissegundos |
| `IA_ALLOW_UNATTENDED_EXEC` | `0` | `1` permite `run_python`/`run_shell` sem aprovação humana (modo autônomo — use com cautela) |
| `IA_ALLOW_PRIVATE_HTTP` | `0` | `1` desativa o guard anti-SSRF de `http_get`/`http_post` (permite IPs internos/privados) |

---

## Protocolo WebSocket

Endpoint: `ws://localhost:<porta>/ws` (porta variável, descoberta no boot).

### Servidor → Cliente

| `kind` | Payload | Quando |
|---|---|---|
| `state` | `workdir`, `workdir_full`, `history_len`, `persona`, `personas[]` | No connect — estado inicial |
| `thinking` | — | Summer começou a processar (mostre indicador) |
| `response` | `text` | Resposta final pronta |
| `error` | `text` | Erro durante processamento |
| `reset_done` | — | Histórico foi limpo |
| `workdir_changed` | `workdir`, `workdir_full` | Confirmação de troca de workdir |
| `persona_changed` | `persona` (objeto Persona) | Confirmação de troca de persona |

**Objeto Persona:**

```json
{
  "id": "code",
  "name": "Summer Code",
  "description": "Engenheira sênior...",
  "model": "gemini-2.5-flash"
}
```

### Cliente → Servidor

| `kind` | Payload | O que faz |
|---|---|---|
| `message` | `text` | Envia mensagem do usuário pra Summer |
| `reset` | — | Limpa histórico da conversa |
| `set_workdir` | `path` | Muda diretório de trabalho |
| `set_persona` | `persona_id` | Troca persona (limpa histórico automaticamente) |

### Exemplo de troca

```
[client connect]
[server] → state {"workdir": "~/Desktop", "persona": {"id": "code", ...}, "personas": [...]}

[client] → message {"text": "oi"}
[server] → thinking
[server] → response {"text": "Olá! ..."}

[client] → set_persona {"persona_id": "mentor"}
[server] → persona_changed {"persona": {"id": "mentor", ...}}
```

### Concorrência

O `runtime` é singleton compartilhado entre todas as conexões WS. Operações são serializadas via `asyncio.Lock` em `src/server/app.py`. Pra deploy multi-usuário real, esse modelo precisa virar runtime per session.

---

## Contratos Pydantic

Em `src/core/contracts.py`:

### `Decision`

Saída do LLM, parseada como JSON.

```python
class Decision(BaseModel):
    action: Literal["response", "tool", "multi_tool"]
    content: str = ""              # quando action == "response"
    tool: str | None = None        # quando action == "tool"
    args: dict[str, Any] = {}
    steps: list[Step] = []         # quando action == "multi_tool" (legacy)
```

### `Step` (legacy multi_tool)

```python
class Step(BaseModel):
    kind: Literal["tool", "response", "invalid"]
    tool: str | None = None
    args: dict[str, Any] = {}
    content: str = ""
```

### `ToolResult`

```python
class ToolResult(BaseModel):
    ok: bool      # False só pra: tool não encontrada, args inválidos, permission/approval denied, filter denied
    tool: str
    output: str
```

**Atenção:** `ok=True` mesmo quando a função da tool retornou string `"Erro: ..."`. O loop agentic usa essas strings como feedback pra auto-corrigir. `ok=False` é só pra erros de pipeline (validação, permissão).

### `RuntimeErrorMessage`

```python
class RuntimeErrorMessage(BaseModel):
    code: str               # ex: "MODEL_REQUEST_FAILED"
    user_message: str
    technical_detail: str = ""

    def to_text(self) -> str:
        # "user_message (CODE) - technical_detail"
```

Códigos de erro emitidos:

| Código | Origem |
|---|---|
| `MODEL_REQUEST_FAILED` | LLM retornou erro (rate limit, key inválida, rede) |
| `DECISION_SCHEMA_INVALID` | LLM retornou texto não-JSON |
| `DECISION_RESPONSE_INVALID` | LLM emitiu `response` sem `content` |
| `DECISION_ACTION_INVALID` | `action` desconhecida |
| `MAX_STEPS_REACHED` | Loop agentic não convergiu em 10 passos |
| `SCHEMA_TOOL_REQUEST` | Args do tool quebraram validação Pydantic |
| `TOOL_FILTERED` | Tool bloqueada por `ToolFilter` |
| `TOOL_NOT_FOUND` | Nome de tool não está em `TOOL_REGISTRY` |
| `TOOL_ARGS_INVALID` | Args faltando obrigatórios (path, content, etc) |
| `TOOL_PERMISSION_DENIED` | Path fora de workspace ou auto-protegido |
| `TOOL_APPROVAL_DENIED` | `run_python`/`run_shell` não aprovado (usuário recusou ou sem `IA_ALLOW_UNATTENDED_EXEC`) |

---

## Estrutura de arquivos do `~/.summer/`

Criado automaticamente no primeiro uso.

```
~/.summer/
├── conversations.jsonl       # log persistente (1 turno por linha)
└── personas/                 # personas customizadas
    ├── tecnico.yaml
    ├── suporte.yaml
    └── ...
```

Em sistemas onde `~` resolve diferente (Windows usa `%USERPROFILE%`), o caminho real é tipicamente `C:\Users\<seu_usuario>\.summer\`.
