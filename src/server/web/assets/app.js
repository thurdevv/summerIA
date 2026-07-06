// Summer — Web client
(() => {
  const $ = (id) => document.getElementById(id);

  const messagesEl = $("messages");
  const inputEl = $("input");
  const sendBtn = $("send");
  const statusText = $("status-text");
  const changeWorkdirBtn = $("change-workdir");
  const newConvBtn = $("new-conversation");
  const terminalEl = $("terminal");

  let ws = null;
  let busy = false;
  let typingNode = null;
  let demoCleared = false;

  // ---------- Render line numbers ----------
  function annotateCodeWithLineNumbers() {
    document.querySelectorAll(".line-numbers-wrap code").forEach((code) => {
      // Prism já rodou; quebra por linhas e envolve cada uma num span com data-line
      const html = code.innerHTML;
      const lines = html.split(/\r?\n/);
      // remove última linha vazia (pre tem \n no final)
      if (lines.length && lines[lines.length - 1] === "") lines.pop();
      code.innerHTML = lines
        .map((line, i) => `<span class="code-line" data-line="${i + 1}">${line || " "}</span>`)
        .join("\n");
    });
  }

  // ---------- WebSocket ----------
  function connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws`);

    ws.onopen = () => {
      setStatus("Pronta");
      addTerminalLine("info", "Conectado ao runtime Summer");
    };
    ws.onmessage = (ev) => handleServer(JSON.parse(ev.data));
    ws.onclose = () => {
      setStatus("Desconectada");
      addTerminalLine("warn", "Conexão perdida — reconectando…");
      setTimeout(connect, 1500);
    };
    ws.onerror = () => {};
  }

  function handleServer(msg) {
    switch (msg.kind) {
      case "state":
        // poderíamos mostrar workdir em algum tooltip
        break;
      case "thinking":
        showTyping();
        break;
      case "response":
        hideTyping();
        appendSummerMessage(msg.text);
        setBusy(false);
        break;
      case "error":
        hideTyping();
        appendErrorMessage(msg.text || "Erro desconhecido");
        setBusy(false);
        break;
      case "reset_done":
        clearDemo();
        clearMessages();
        appendSystemNote("Conversa resetada.");
        break;
      case "workdir_changed":
        appendSystemNote(`Diretório alterado para ${msg.workdir}`);
        addTerminalLine("info", `Workdir: ${msg.workdir}`);
        break;
    }
  }

  function send(payload) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify(payload));
  }

  // ---------- UI helpers ----------
  function setStatus(text) {
    statusText.textContent = text;
  }

  function setBusy(b) {
    busy = b;
    sendBtn.disabled = b;
    setStatus(b ? "Pensando..." : "Pronta");
  }

  function clearDemo() {
    if (demoCleared) return;
    document.querySelectorAll("[data-demo]").forEach((el) => el.remove());
    demoCleared = true;
  }

  function clearMessages() {
    messagesEl.innerHTML = `
      <div class="flex items-center gap-3 text-[11px] text-mute">
        <div class="flex-1 h-px bg-border-soft"></div>
        <span class="uppercase tracking-wider">Hoje · ${nowTime()}</span>
        <div class="flex-1 h-px bg-border-soft"></div>
      </div>
    `;
  }

  function nowTime() {
    const d = new Date();
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  // ---------- Message renderers ----------
  function appendUserMessage(text) {
    const node = document.createElement("div");
    node.className = "flex gap-3 justify-end";
    node.innerHTML = `
      <div class="max-w-[78%]">
        <div class="text-xs text-mute mb-1.5 text-right">Você · ${nowTime()}</div>
        <div class="bubble-user"></div>
      </div>
    `;
    node.querySelector(".bubble-user").textContent = text;
    messagesEl.appendChild(node);
    scrollToBottom();
  }

  function appendSummerMessage(text) {
    const node = document.createElement("div");
    node.className = "flex gap-3";
    node.innerHTML = `
      <div class="avatar-summer">S</div>
      <div class="flex-1 min-w-0 max-w-[80%]">
        <div class="text-xs text-mute mb-1.5">Summer · ${nowTime()}</div>
        <div class="bubble-summer"></div>
      </div>
    `;
    node.querySelector(".bubble-summer").innerHTML = renderMarkdownLite(text);
    messagesEl.appendChild(node);
    scrollToBottom();
  }

  function appendErrorMessage(text) {
    const node = document.createElement("div");
    node.className = "flex gap-3";
    node.innerHTML = `
      <div class="w-8 h-8 rounded-lg bg-err/20 border border-err/40 flex items-center justify-center text-xs font-bold shrink-0 text-err">!</div>
      <div class="flex-1 min-w-0 max-w-[80%]">
        <div class="text-xs text-err mb-1.5">Erro · ${nowTime()}</div>
        <div class="bubble-error"></div>
      </div>
    `;
    node.querySelector(".bubble-error").textContent = text;
    messagesEl.appendChild(node);
    scrollToBottom();
  }

  function appendSystemNote(text) {
    const node = document.createElement("div");
    node.className = "text-[11px] text-mute italic text-center py-1";
    node.textContent = text;
    messagesEl.appendChild(node);
    scrollToBottom();
  }

  function showTyping() {
    if (typingNode) return;
    const node = document.createElement("div");
    node.className = "flex gap-3";
    node.id = "typing-indicator";
    node.innerHTML = `
      <div class="avatar-summer">S</div>
      <div class="flex-1 min-w-0">
        <div class="text-xs text-mute mb-1.5">Summer</div>
        <div class="bubble-summer inline-flex items-center gap-1.5 py-3 px-4">
          <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
        </div>
      </div>
    `;
    messagesEl.appendChild(node);
    typingNode = node;
    scrollToBottom();
  }
  function hideTyping() {
    if (typingNode) { typingNode.remove(); typingNode = null; }
  }

  // ---------- Markdown lite ----------
  function escapeHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function renderMarkdownLite(text) {
    const escaped = escapeHtml(text);
    const withFences = escaped.replace(/```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
      return `<pre><code>${code.replace(/\n$/, "")}</code></pre>`;
    });
    const withInline = withFences.replace(/`([^`\n]+)`/g, "<code>$1</code>");
    const withBold = withInline.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
    const parts = withBold.split(/(<pre>[\s\S]*?<\/pre>)/g);
    return parts.map((p) => (p.startsWith("<pre>") ? p : p.replace(/\n/g, "<br>"))).join("");
  }

  // ---------- Terminal ----------
  function addTerminalLine(kind, text) {
    const line = document.createElement("div");
    line.className = "term-line term-info";
    line.innerHTML = `
      <span class="term-arrow">&gt;</span>
      <span class="term-text"></span>
      <span></span>
    `;
    line.querySelector(".term-text").textContent = text;
    if (kind === "warn") line.querySelector(".term-text").style.color = "#FBBF24";
    if (kind === "err") line.querySelector(".term-text").style.color = "#FCA5A5";
    terminalEl.appendChild(line);
    terminalEl.scrollTop = terminalEl.scrollHeight;
  }

  // ---------- Send flow ----------
  function trySend() {
    if (busy) return;
    const text = inputEl.value.trim();
    if (!text) return;

    if (!demoCleared) {
      clearDemo();
      clearMessages();
    }

    appendUserMessage(text);
    addTerminalLine("info", `usuário: ${text}`);

    inputEl.value = "";
    autoResize();
    setBusy(true);
    send({ kind: "message", text });
  }

  // ---------- Input ----------
  function autoResize() {
    inputEl.style.height = "auto";
    inputEl.style.height = Math.min(inputEl.scrollHeight, 160) + "px";
  }

  inputEl.addEventListener("input", autoResize);
  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      trySend();
    }
  });
  sendBtn.addEventListener("click", trySend);

  newConvBtn.addEventListener("click", () => {
    if (busy) return;
    send({ kind: "reset" });
    addTerminalLine("info", "Nova conversa iniciada");
  });

  changeWorkdirBtn.addEventListener("click", () => {
    const path = prompt("Diretório de trabalho:");
    if (path && path.trim()) {
      send({ kind: "set_workdir", path: path.trim() });
    }
  });

  document.querySelectorAll("[data-nav]").forEach((el) => {
    el.addEventListener("click", (e) => {
      e.preventDefault();
      document.querySelectorAll("[data-nav]").forEach((a) => a.classList.remove("nav-active"));
      el.classList.add("nav-active");
      if (el.dataset.nav !== "chat") {
        appendSystemNote(`Painel "${el.textContent.trim()}" em breve.`);
      }
    });
  });

  // ---------- Boot ----------
  // Roda Prism manualmente, depois adiciona line numbers
  if (window.Prism && Prism.highlightAll) {
    Prism.highlightAll();
  }
  annotateCodeWithLineNumbers();
  inputEl.focus();
  connect();
})();
