# Summer IA

Summer é uma IA agentic focada em **ensino de programação** e **execução real de tarefas** no sistema. Não é um chatbot — é um agente que lê arquivos, escreve código, instala pacotes, navega projetos e roda Python pra demonstrar conceitos.

```
>>> [code|~/Desktop] crie um script que soma 1 a 100 e me mostre o resultado
  [step 1] write_file({"path": "soma.py", "content": "..."})
             -> ok: Arquivo escrito com sucesso
  [step 2] run_python({"code": "exec(open('soma.py').read())"})
             -> ok: stdout: 5050
Pronto. O script soma.py foi criado e executado — resultado: 5050.
```

## Características

- **Loop agentic real** — decide → executa → vê resultado → decide próximo passo. Não é planejamento cego.
- **3 personas built-in**: `code` (engenheira sênior), `mentor` (didática), `relax` (autônoma — combina construção de projetos + navegação cowork-style). Cada uma usa um modelo diferente.
- **Personas customizadas** — crie YAMLs em `~/.summer/personas/` pra papéis específicos.
- **Multi-provider com fallback automático** — Gemini primário (free tier), Groq como backup. Se um cair, ela tenta o próximo sem você perceber.
- **27 tools** distribuídas em 7 categorias: arquivos, busca em código, inspeção, execução real (Python/shell), web, fontes externas (GitHub/PyPI) e **navegador autônomo** (Playwright + cowork-style com `browser_inspect`).
- **Memória de conversa** — multi-turno funcional. Pergunte "altere a linha 3 dele" depois de ler um arquivo e ela entende.
- **Workdir** — todos paths relativos resolvem contra `~/Desktop` (configurável). Você diz "crie hello.py" e ela cria onde faz sentido.
- **Self-protection** — Summer NÃO pode ler/modificar o próprio código (`src/`, `.env`, `.git/`).
- **Filtro de tools por nome** — desativar `run_shell`, `http_post` etc via env var.
- **Logging persistente** — todo turno é salvo em `~/.summer/conversations.jsonl` pra futuro fine-tuning.
- **Duas interfaces**: CLI no terminal e GUI web (FastAPI + WebSocket + Edge `--app`).

## Instalação

Requer **Python 3.10+** (testado com 3.14).

```powershell
git clone https://github.com/thurdevv/summerIA
cd summerIA
pip install -r requirements.txt
python -m playwright install chromium    # ~150MB, uma vez só (pra browser tools)
```

Configure o `.env` (já vem com keys de exemplo, mas você deve trocar pelas suas):

```ini
GEMINI_API_KEY=sua_chave_aqui
GROQ_API_KEY=sua_chave_aqui_opcional

# Cascade de fallback (default funciona)
IA_LLM_PROVIDERS=gemini,gemini-lite,gemini-flash-latest,groq
```

Get free Gemini key: https://aistudio.google.com/apikey

## Uso

**CLI** (recomendado pra dev) — dê duplo-clique em `run_summer.bat` na raiz do projeto, ou:
```powershell
.\run_summer.bat
```

**GUI web** (janela desktop usando Edge `--app`):
```powershell
.\run_summer_web.bat
```

Os `.bat` resolvem o próprio caminho (`%~dp0`), então funcionam de qualquer pasta.

Comandos do CLI:
- `/persona` — lista personas
- `/persona mentor` — troca pra Mentor
- `/persona create tecnico` — cria template customizado
- `/cd <path>` — muda diretório de trabalho
- `/log` — atividade da sessão
- `/help` — todos os comandos
- `/exit` ou `exit` — sai

## Documentação

| Doc | Pra quem |
|---|---|
| [docs/USAGE.md](docs/USAGE.md) | Como usar — CLI, GUI, slash commands, exemplos |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Como funciona por dentro — módulos, fluxo, decisões |
| [docs/REFERENCE.md](docs/REFERENCE.md) | Referência completa — tools, personas, env vars, WebSocket API |
| [ROADMAP.md](ROADMAP.md) | O que vem por aí |

## Estrutura

```
summer-ia/
├── src/
│   ├── core/          agent, runtime, planner, llm, personas
│   ├── execution/     executor de tools
│   ├── memory/        history, session log, transcript
│   ├── safety/        permissions, approval, validator, tool filter
│   ├── server/        FastAPI + WebSocket + UI web
│   ├── tools/         27 tools em 7 categorias (file, search, inspect, code, web, source, browser)
│   ├── gui.py         GUI desktop com customtkinter (legacy)
│   ├── gui_web.py     launcher do GUI web
│   └── main.py        CLI
├── docs/              documentação
├── run_summer.bat     launcher CLI
├── run_summer_web.bat launcher GUI web
├── .env               chaves de API e config (não versionado)
└── requirements.txt
```

## Stack

- **Python 3.10+**
- **Gemini 2.5** (primário) / **Groq Llama 3.3 70B** (fallback)
- **FastAPI + uvicorn** (backend web)
- **Tailwind CSS via CDN + vanilla JS** (frontend)
- **Pydantic** (contratos)
- **PyYAML** (config de personas)
- **python-dotenv** (env vars)
- **Playwright + Edge** (automação de navegador)

## Segurança

Camadas em ordem de execução:

1. **ToolFilter** — bloqueia tools por nome (configurável via `IA_DENY_TOOLS`)
2. **Validator** — schema dos args (path obrigatório, etc.)
3. **Permissions** — paths protegidos do sistema (`C:\Windows`) + workspace roots + self-protection (`src/`, `.env`, `.git/`). Aplica só a tools que recebem `path`.
4. **Gate de aprovação** — `run_python` e `run_shell` (execução arbitrária) exigem aprovação humana: na CLI a Summer pergunta `Permitir? [y/N]`; em GUI/web são **negadas por padrão** (defina `IA_ALLOW_UNATTENDED_EXEC=1` pra execução autônoma).
5. **Shell denylist + bloqueio de segredos** — `rm -rf`, `format`, `dd`, `shutdown`, fork bomb, etc. nunca executam; leitura de `.env`/chaves SSH é bloqueada em `run_shell` **e** `run_python`.
6. **Guard anti-SSRF** — `http_get`/`http_post` bloqueiam esquemas não-http e hosts que resolvem pra IPs internos/privados (loopback, metadata cloud `169.254.169.254`). Escape: `IA_ALLOW_PRIVATE_HTTP=1`.
7. **Subprocess isolado** — `run_python`/`run_shell` rodam em processo separado com timeout (10s/30s) e env filtrado (sem `GEMINI_*`, `GROQ_*`, `GITHUB_*`, etc.)

## Licença

Todos os direitos reservados ao autor.
