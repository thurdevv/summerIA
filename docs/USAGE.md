# Uso

Como interagir com a Summer no dia-a-dia.

## Como rodar

### CLI (terminal)

```powershell
.\run_summer.bat
```

Ou direto:

```powershell
cd summer-ia
python -m src.main
```

Ao iniciar você vê:

```
Summer pronta — persona ativa: Summer Code (code). Digite /help para comandos.
Diretório de trabalho: ~/Desktop

>>> [code|~/Desktop]
```

Onde `[code|~/Desktop]` mostra **persona ativa | diretório de trabalho**.

### GUI Web (Edge em modo --app)

```powershell
.\run_summer_web.bat
```

Sobe FastAPI em `127.0.0.1:<porta>` e abre uma janela Edge sem barra de endereço (parece app desktop nativo). Se Edge não estiver disponível, abre no navegador padrão.

> Na GUI web não há prompt interativo, então `run_python`/`run_shell` ficam **bloqueados por padrão**. Pra permitir execução autônoma nela, defina `IA_ALLOW_UNATTENDED_EXEC=1` no `.env`.

### GUI desktop legacy (customtkinter)

Mantida como fallback se o web não rodar:

```powershell
python -m src.gui
```

## Slash commands (CLI)

### Personas

| Comando | O que faz |
|---|---|
| `/persona` | Lista personas disponíveis (built-ins + customizadas) |
| `/persona <id>` | Troca pra persona com esse id (limpa histórico) |
| `/persona create <id>` | Cria template em `~/.summer/personas/<id>.yaml` |
| `/persona reload` | Recarrega YAMLs do disco (depois de editar) |

### Conversa

| Comando | O que faz |
|---|---|
| `/reset` | Limpa o histórico da conversa atual |
| `/history` | Mostra o histórico atual (mensagens user/Summer) |

### Diretório de trabalho

| Comando | O que faz |
|---|---|
| `/pwd` | Mostra o workdir atual |
| `/cd <caminho>` | Muda o workdir |

Quando você diz "crie hello.py", ela cria em `<workdir>/hello.py`.

### Logs

| Comando | O que faz |
|---|---|
| `/log` | Atividade da sessão atual (user inputs, tool starts/dones, persona changes) |
| `/logfile` | Caminho e contagem do log persistente em disco |

### Outros

| Comando | O que faz |
|---|---|
| `/help` | Lista todos os comandos |
| `/exit`, `/quit`, `/q`, `exit`, `sair` | Encerra |

## Casos de uso comuns

### "Crie um script Python que faz X"

```
>>> [code|~/Desktop] crie um script que conta de 1 a 10 e printa só os pares
  [step 1] write_file({"path": "pares.py", "content": "for i in range(1, 11):\n    if i % 2 == 0:\n        print(i)"})
             -> ok: Arquivo escrito com sucesso
  [step 2] run_python({"code": "exec(open('pares.py').read())"})
             -> ok: stdout: 2 4 6 8 10
Pronto. Script criado e executado — saída: 2, 4, 6, 8, 10.
```

### "Onde está a função X no projeto?"

```
>>> [code|~/projetos/api] onde uso a função authenticate?
  [step 1] grep_files({"pattern": "authenticate", "path": "."})
             -> ok: routes/auth.py:42: ...
                    middleware/jwt.py:18: ...
A função `authenticate` é usada em:
- `routes/auth.py` linha 42 (declaração)
- `middleware/jwt.py` linha 18 (chamada)
```

### "Leia o config e mude a porta"

```
>>> [code|~/projetos/api] leia config.json e mude a porta pra 9000
  [step 1] read_file({"path": "config.json"})
             -> ok: {"porta": 8080, "host": "localhost"}
  [step 2] edit_file({"path": "config.json", "instruction": "replace:8080=>9000"})
             -> ok: Arquivo modificado com sucesso
Porta alterada de 8080 para 9000 em config.json.
```

### "Como funciona um for em Python?" (Mentor)

```
>>> [code|~/Desktop] /persona mentor
Persona ativa: Summer Mentor (mentor) — modelo gemini-2.5-flash-lite.

>>> [mentor|~/Desktop] como funciona um for em python?
  [step 1] run_python({"code": "for i in range(3): print(f'iteração {i}')"})
             -> ok: stdout: iteração 0 iteração 1 iteração 2
Um `for` em Python é uma estrutura de repetição que itera sobre uma sequência
(lista, range, string, etc).

Sintaxe: `for <variável> in <sequência>:`

Exemplo prático que acabei de rodar:
```python
for i in range(3):
    print(f'iteração {i}')
```
Saída:
```
iteração 0
iteração 1
iteração 2
```

A cada iteração, `i` recebe o próximo valor da sequência. `range(3)` gera 0, 1, 2.
```

### "Como o Flask implementa rotas?" (Mentor / Code)

```
>>> [code|~/Desktop] como o flask implementa rotas internamente?

  [step 1] fetch_github_file({"repo": "pallets/flask", "path": "src/flask/app.py"})
             -> ok: GitHub: pallets/flask@main/src/flask/app.py ...
  [step 2] response

O Flask implementa rotas via decorator `@app.route(rule)`, que internamente registra
a função no objeto `Map` do Werkzeug (linha 470-490 em `app.py`).

Quando uma request chega, `Flask.dispatch_request` (linha ~880) consulta o `Map`,
extrai variáveis da URL e chama o view function correspondente...

[explicação baseada em código real, não memória]
```

### "Qual a versão atual e dependências do requests?" 

```
>>> [code|~/Desktop] versao e dependencias do requests no pypi?

  [step 1] pypi_info({"name": "requests"})
             -> ok: Pacote: requests Versão atual: 2.33.1...

requests 2.33.1 (Apache-2.0). 
Dependências: charset_normalizer, idna, urllib3, certifi.
Python >=3.10.
Repositório: https://github.com/psf/requests
```

### "Quais os melhores repos pra estudar arquitetura de microserviços?"

```
>>> [code|~/Desktop] melhores repos github para estudar microservicos em python

  [step 1] search_github({"query": "microservices python architecture"})
             -> ok: 1. dotnet/eShop ... 2. dapr/dapr ...
[lista comentada com top 5 repos por estrelas]
```

### "Acesse meu navegador e faça uma busca" (cowork-style com Summer Relax)

```
>>> /persona relax
Persona ativa: Summer Relax (relax) — modelo gemini-2.5-flash. Histórico limpo.

>>> [relax|~/Desktop] acesse meu navegador e busque por 'flask documentation'

  [step 1] browser_open({"url": "https://duckduckgo.com/"})
             -> ok: Navegador aberto em https://duckduckgo.com/
  [step 2] browser_inspect({})
             -> ok: URL: https://duckduckgo.com/...
                    input         'q'  selector: input[name="q"]
                    button        'Pesquisar'  selector: button:has-text("Pesquisar")
                    ...
  [step 3] browser_fill({"selector": "input[name=\"q\"]", "value": "flask documentation"})
             -> ok: Preenchido 'input[name="q"]' com 19 caracteres
  [step 4] browser_press({"selector": "input[name=\"q\"]", "key": "Enter"})
             -> ok: Pressionado 'Enter'  URL atual: https://duckduckgo.com/?q=...
  [step 5] browser_extract({})
             -> ok: [resultados]
  [step 6] browser_close({})
             -> ok: Navegador fechado.

Busquei 'flask documentation' no DuckDuckGo. Os primeiros resultados são:
1. Welcome to Flask — Flask Documentation (3.1.x)
2. Quickstart — Flask Documentation
3. ...
```

A janela do **Edge** abre visível pra você acompanhar a Summer pilotando. Note o passo 2 — `browser_inspect()` — que retorna selectors CSS exatos da página. Isso evita o agent chutar selectors errados.

### "Leia um site que tem proteção anti-bot"

Sites com Cloudflare/Client Challenge bloqueiam `http_get`. O `browse` headless contorna:

```
>>> leia https://pypi.org/project/numpy/ e me diga a versão atual

  [step 1] browse({"url": "https://pypi.org/project/numpy/"})
             -> ok: Título: numpy · PyPI...
A versão atual do numpy no PyPI é 2.3.4.
```

### "Só abra esse link no meu navegador"

Se você só quer abrir, sem interagir nem ler:

```
>>> abre o github.com/pallets/flask no meu navegador

  [step 1] open_url({"url": "https://github.com/pallets/flask"})
             -> ok: Aberto no navegador padrão
Pronto, abri o repo do Flask no seu navegador padrão.
```

### "Construa uma API simples" (Relax)

```
>>> /persona relax
>>> [relax|~/Desktop] crie uma API Flask com rota /hello

  [step 1] write_file({"path": "app.py", "content": "from flask import Flask..."})
  [step 2] write_file({"path": "requirements.txt", "content": "flask==3.0"})
  [step 3] run_shell({"command": "pip install flask"})
             ⚠ A IA quer executar 'run_shell':
               pip install flask
             Permitir? [y/N] y
  [step 4] run_python({"code": "exec(open('app.py').read())"})
             Permitir? [y/N] y
Criei `app.py` e `requirements.txt`. Flask instalado. Rode com:
  python app.py
Acesse http://localhost:5000/hello
```

Note os passos 3 e 4: como `run_shell` e `run_python` executam código no sistema, a Summer pede **confirmação `[y/N]`** antes de cada um (na CLI). Pra rodar sem perguntar — ex.: modo autônomo da persona Relax — defina `IA_ALLOW_UNATTENDED_EXEC=1` no `.env`.

## Personas customizadas (sem mexer em código)

Crie um papel específico via slash command:

```
>>> /persona create suporte
Template criado: C:\Users\PC\.summer\personas\suporte.yaml
Edite o arquivo, depois rode /persona reload e use /persona <id> pra ativar.
```

Edite o arquivo:

```yaml
id: suporte
name: Summer Suporte
description: Suporte técnico de TI para usuários finais
model: gemini-2.5-flash
temperature: 0.3

identity: |
  Você é a Summer Suporte — um técnico de TI especialista que ajuda usuários
  finais com problemas comuns de informática.

  Tom: profissional, paciente, didático sem ser condescendente.

  Regras especiais:
  - Sempre comece confirmando que entendeu o problema antes de propor solução.
  - Quando a dúvida for sobre programação, sugira o canal do Gustavo Guanabara.
  - Para Windows, prefira soluções via PowerShell sobre cmd.exe.
```

Aplicar:

```
>>> /persona reload
4 personas carregadas. Persona ativa: Summer Code

>>> /persona suporte
Persona ativa: Summer Suporte (suporte) — modelo gemini-2.5-flash. Histórico limpo.

>>> [suporte|~/Desktop] meu computador está lento
[Summer Suporte responde no tom técnico-didático]
```

## Adaptação inline (sem criar persona)

Pra um papel temporário você pode dar instruções direto na conversa:

```
>>> [code|~/Desktop] você é um especialista em SQL focado em otimização de consultas. 
    Sempre que possível, mostre EXPLAIN ANALYZE. 

Entendido. Pode mandar suas dúvidas sobre SQL.

>>> [code|~/Desktop] como otimizar SELECT * FROM users WHERE created_at > '2024-01-01'?
[Summer responde no papel definido]
```

Quando você quer voltar ao normal: `/reset` ou `/persona <id>` (qualquer um).

Como detectar quando funciona: se a Summer responde com **"Entendido. Pode mandar..."**, ela pegou as instruções. Se ela responde com a resposta normal sem pegar o papel, sua mensagem provavelmente foi entendida como pergunta.

## Workdir — cuidados

A Summer cria arquivos no workdir atual. Default: `~/Desktop`.

```
>>> [code|~/Desktop] /pwd
C:\Users\PC\Desktop

>>> [code|~/Desktop] /cd C:\projetos\meu-app
Diretório de trabalho: C:\projetos\meu-app

>>> [code|C:\projetos\meu-app] crie helpers.py com def hello(): pass
[ela cria em C:\projetos\meu-app\helpers.py]
```

Path absoluto sempre é respeitado:

```
>>> [code|~/Desktop] crie C:/temp/teste.txt com 'oi'
[cria em C:\temp\teste.txt mesmo com workdir sendo Desktop]
```

## Logs e auditoria

Toda conversa é salva em JSONL persistente. Pra ver o caminho:

```
>>> /logfile
Arquivo: C:\Users\PC\.summer\conversations.jsonl
Turnos registrados: 142
```

Cada linha do arquivo é um turno completo:

```json
{"timestamp": 1777478074.5, "persona_id": "code", "user_input": "crie hello.py", "final_response": "Pronto, arquivo salvo...", "success": true, "tools_used": ["write_file"], "workdir": "C:\\Users\\PC\\Desktop", "history_len": 0}
```

Pra desativar (privacidade):

```ini
# .env
IA_DISABLE_LOGGING=1
```

Pra mover pra outro caminho:

```ini
IA_LOG_FILE=C:\meu-projeto\summer-log.jsonl
```

## Modos restritos

Pra demos públicas ou ambientes de risco, você pode bloquear tools por nome:

```ini
# .env

# Modo "read-only" (não pode modificar nada):
IA_DENY_TOOLS=write_file,edit_file,run_shell,run_python,http_post

# Modo "kids/safe" (sem shell e sem internet):
IA_DENY_TOOL_PREFIXES=run_,http_

# Modo "ofensivo" — bloqueia apenas o crítico:
IA_DENY_TOOLS=run_shell
```

Aplicado no boot. Reinicie a Summer depois de mudar `.env`.

## Atalhos no CLI

- **Enter** — envia mensagem
- **Ctrl+C** — interrompe a Summer no meio (sai do programa)

## Troubleshooting

### "Erro ao consultar modelo (MODEL_REQUEST_FAILED) - Todos os providers falharam"

Cota do Gemini E Groq estourada. Espere ~1 minuto (rate limit por minuto) ou ~24h (limite diário).

Diagnóstico:

```
>>> /log
[14:32] tool_done    run_python -> ok: 5050
... (essa é a última atividade da sessão antes do erro)
```

### "Resposta invalida da IA (DECISION_SCHEMA_INVALID)"

Modelo retornou texto sem JSON válido. O fallback automático já tenta outro modelo, mas se TODOS falharem você vê esse erro. Reduzir tamanho da pergunta ou simplificar costuma resolver.

### Persona não trocou direito

Use `/persona reload` antes de `/persona <id>` se você editou o YAML manualmente.

### Workdir bloqueado

Se `/cd C:\foo` falhar com permission denied, é porque está dentro de paths protegidos do sistema (`C:\Windows`) ou do código da Summer (`src/`).
