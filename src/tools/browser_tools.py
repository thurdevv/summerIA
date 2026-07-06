"""Browser automation via Playwright.

Duas modalidades:
- `browse(url)` — fetch headless, one-shot. Retorna texto da página.
  Útil pra obter conteúdo de SPAs/sites com Cloudflare que `http_get` não pega.
- `browser_open` / `browser_click` / `browser_fill` / `browser_extract` / `browser_close`
  — controla um navegador VISÍVEL (Chromium) que persiste entre chamadas.
  O usuário vê em tempo real a Summer pilotando.

Singleton de browser/page guardado em variáveis de módulo. A primeira chamada
de `browser_open` lança o Chromium; demais ações reusam a mesma página até
`browser_close` ou fim do processo.

Selectors aceitam sintaxe Playwright completa:
- CSS: `button.primary`, `input[name='email']`
- Texto: `text=Login`, `button:has-text("Salvar")`
- ARIA: `role=button[name='Submit']`
"""
from __future__ import annotations

import os
import threading
import webbrowser
from typing import Any

# Lazy-import: playwright só carrega quando uma tool de browser é chamada
_pw = None              # módulo playwright.sync_api
_pw_instance: Any = None  # contexto retornado por sync_playwright().start()
_browser: Any = None
_context: Any = None
_page: Any = None
_lock = threading.Lock()


BROWSER_TIMEOUT_MS = int(os.getenv("IA_BROWSER_TIMEOUT_MS", "20000"))
EXTRACT_MAX_CHARS = 8000
HEADLESS_BROWSE_MAX_CHARS = 10000


def _import_playwright():
    global _pw
    if _pw is None:
        from playwright import sync_api  # type: ignore
        _pw = sync_api
    return _pw


def _launch_visible(pw_instance: Any) -> Any:
    """Lança o navegador visível usando o primeiro canal disponível.
    Ordem: Edge (sempre presente em Windows) -> Chrome -> Chromium bundled.
    """
    last_err: Exception | None = None
    for channel in ("msedge", "chrome", None):
        try:
            kwargs: dict = {"headless": False}
            if channel:
                kwargs["channel"] = channel
            return pw_instance.chromium.launch(**kwargs)
        except Exception as e:
            last_err = e
            continue
    raise RuntimeError(f"não foi possível lançar nenhum browser visível: {last_err}")


def _ensure_visible_browser() -> Any:
    """Garante que existe um browser visível e retorna a página ativa."""
    global _pw_instance, _browser, _context, _page
    pw = _import_playwright()
    with _lock:
        if _page is not None and not _page.is_closed():
            return _page
        if _pw_instance is None:
            _pw_instance = pw.sync_playwright().start()
        _browser = _launch_visible(_pw_instance)
        _context = _browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Summer-IA/1.0",
        )
        _page = _context.new_page()
        return _page


def _shutdown_visible_browser() -> None:
    global _pw_instance, _browser, _context, _page
    with _lock:
        try:
            if _context is not None:
                _context.close()
        except Exception:
            pass
        try:
            if _browser is not None:
                _browser.close()
        except Exception:
            pass
        try:
            if _pw_instance is not None:
                _pw_instance.stop()
        except Exception:
            pass
        _pw_instance = None
        _browser = None
        _context = None
        _page = None


# ============================ open_url (delegado ao OS) ============================

def open_url(url: str) -> str:
    """Abre uma URL no navegador padrão DO USUÁRIO (não controlado, sem automação).

    Use quando o usuário só quer 'abrir esse link', sem precisar interagir.
    Pra interagir, use browser_open + browser_click/fill/extract.
    """
    if not isinstance(url, str) or not url.strip():
        return "Erro: 'url' obrigatória"
    url = url.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return "Erro: URL deve começar com http:// ou https://"
    try:
        webbrowser.open(url)
        return f"Aberto no navegador padrão: {url}"
    except Exception as e:
        return f"Erro ao abrir URL: {e}"


# ============================ browse (headless one-shot) ============================

def browse(url: str, wait_for: str | None = None) -> str:
    """Fetch headless de uma URL via Chromium. Retorna o texto da página.

    Args:
        url: URL completa (http/https)
        wait_for: opcional. Selector que precisa aparecer antes de extrair
                  (ex: 'main', 'div.content'). Útil pra SPAs.

    Diferente de http_get: executa JavaScript, contorna proteções básicas,
    funciona em SPAs e em sites que bloqueiam plain HTTP.
    """
    if not isinstance(url, str) or not url.strip():
        return "Erro: 'url' obrigatória"
    url = url.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return "Erro: URL deve começar com http:// ou https://"

    pw = _import_playwright()
    try:
        with pw.sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Summer-IA/1.0",
                )
                page = context.new_page()
                page.goto(url, timeout=BROWSER_TIMEOUT_MS, wait_until="domcontentloaded")
                if wait_for:
                    try:
                        page.wait_for_selector(wait_for, timeout=10000)
                    except Exception:
                        pass  # selector não apareceu, segue com o que tem
                else:
                    try:
                        page.wait_for_load_state("networkidle", timeout=8000)
                    except Exception:
                        pass

                title = page.title()
                text = page.inner_text("body")
                if len(text) > HEADLESS_BROWSE_MAX_CHARS:
                    text = text[:HEADLESS_BROWSE_MAX_CHARS] + f"\n... (truncado em {HEADLESS_BROWSE_MAX_CHARS} chars)"

                return f"URL: {url}\nTítulo: {title}\n\n{text}"
            finally:
                browser.close()
    except Exception as e:
        return f"Erro ao navegar: {e}"


# ============================ browser_open (sessão visível) ============================

def browser_open(url: str) -> str:
    """Abre/reusa um navegador VISÍVEL (Chromium) e navega pra URL.

    A janela permanece aberta entre chamadas. Use as tools browser_click/fill/
    extract/close pra interagir. browser_open também serve pra navegar pra outra
    URL na mesma sessão.
    """
    if not isinstance(url, str) or not url.strip():
        return "Erro: 'url' obrigatória"
    url = url.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return "Erro: URL deve começar com http:// ou https://"

    try:
        page = _ensure_visible_browser()
        page.goto(url, timeout=BROWSER_TIMEOUT_MS, wait_until="domcontentloaded")
        return f"Navegador aberto em {url}\nTítulo: {page.title()}"
    except Exception as e:
        return f"Erro ao abrir navegador: {e}"


# ============================ browser_click ============================

def browser_click(selector: str) -> str:
    """Clica num elemento da página atual (CSS, text=, role=, etc)."""
    if not isinstance(selector, str) or not selector.strip():
        return "Erro: 'selector' obrigatório"
    if _page is None or _page.is_closed():
        return "Erro: nenhum navegador aberto. Chame browser_open primeiro."
    try:
        _page.click(selector, timeout=BROWSER_TIMEOUT_MS)
        # pequeno wait pra UI reagir
        try:
            _page.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            pass
        return f"Clicado: {selector}\nURL atual: {_page.url}"
    except Exception as e:
        return f"Erro ao clicar em '{selector}': {e}"


# ============================ browser_fill ============================

def browser_fill(selector: str, value: str) -> str:
    """Preenche um campo (input/textarea) com um valor.

    Estratégia em 3 níveis:
    1. wait_for(visible) + fill normal (rápido)
    2. Se visible falhar: scroll_into_view + click + fill (lida com elementos cobertos)
    3. Se ainda falhar: fill com force=True (último recurso pra elemento obstruído por overlay)
    """
    if not isinstance(selector, str) or not selector.strip():
        return "Erro: 'selector' obrigatório"
    if value is None:
        return "Erro: 'value' obrigatório"
    if _page is None or _page.is_closed():
        return "Erro: nenhum navegador aberto. Chame browser_open primeiro."

    locator = _page.locator(selector).first
    str_value = str(value)

    # Nível 1: visible + fill normal
    try:
        locator.wait_for(state="visible", timeout=5000)
        locator.fill(str_value, timeout=5000)
        return f"Preenchido '{selector}' com {len(str_value)} caracteres"
    except Exception:
        pass  # cai no fallback

    # Nível 2: scroll + click + fill (elemento existe mas pode estar fora da view)
    try:
        locator.wait_for(state="attached", timeout=3000)
        try:
            locator.scroll_into_view_if_needed(timeout=2000)
        except Exception:
            pass
        try:
            locator.click(timeout=3000)
        except Exception:
            pass
        locator.fill(str_value, timeout=3000)
        return f"Preenchido '{selector}' com {len(str_value)} caracteres (após scroll+click)"
    except Exception:
        pass

    # Nível 3: force=True (último recurso)
    try:
        locator.fill(str_value, timeout=3000, force=True)
        return f"Preenchido '{selector}' com {len(str_value)} caracteres (força aplicada — pode haver overlay/banner cobrindo)"
    except Exception as e:
        msg = str(e).split("\n")[0]
        return (
            f"Erro ao preencher '{selector}': {msg}\n"
            "Pode haver um banner/popup cobrindo a página. "
            "Use browser_inspect() pra ver botões tipo 'Aceitar', 'Fechar', 'Reject', "
            "e clique nele primeiro com browser_click."
        )


def browser_press(selector: str, key: str) -> str:
    """Pressiona uma tecla num elemento (útil pra Enter após preencher uma busca).
    Keys aceitas: Enter, Tab, Escape, ArrowDown, etc."""
    if not isinstance(selector, str) or not selector.strip():
        return "Erro: 'selector' obrigatório"
    if not isinstance(key, str) or not key.strip():
        return "Erro: 'key' obrigatório (ex: Enter, Tab, Escape)"
    if _page is None or _page.is_closed():
        return "Erro: nenhum navegador aberto. Chame browser_open primeiro."
    try:
        _page.press(selector, key, timeout=BROWSER_TIMEOUT_MS)
        try:
            _page.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            pass
        return f"Pressionado '{key}' em '{selector}'\nURL atual: {_page.url}"
    except Exception as e:
        return f"Erro ao pressionar '{key}' em '{selector}': {e}"


_INSPECT_JS = r"""
() => {
    function visible(el) {
        if (!el || el.offsetParent === null) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden') return false;
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    }
    function clean(s) { return (s || '').replace(/\s+/g, ' ').trim().slice(0, 80); }
    function escAttr(s) { return (s || '').replace(/\\/g, '\\\\').replace(/"/g, '\\"'); }

    const items = [];
    const seenSelectors = new Set();

    function pushItem(kind, label, selector, value) {
        if (!selector || seenSelectors.has(selector) || items.length >= 60) return;
        seenSelectors.add(selector);
        items.push({ kind, label: label || selector, selector, value: value || '' });
    }

    // Links: prioriza aria-label > innerText
    document.querySelectorAll('a[href]').forEach(el => {
        if (!visible(el)) return;
        const aria = el.getAttribute('aria-label');
        const text = clean(el.innerText);
        const label = clean(aria || text);
        if (!label) return;
        if (aria) {
            pushItem('link', label, `a[aria-label="${escAttr(aria)}"]`);
        } else {
            // text-based selector via Playwright sintaxe (mas em CSS-text)
            // CSS puro nao tem :has-text, mas Playwright suporta.
            pushItem('link', label, `a:has-text("${escAttr(text.slice(0, 40))}")`);
        }
    });

    // Buttons
    document.querySelectorAll('button, [role="button"], input[type="submit"], input[type="button"]').forEach(el => {
        if (!visible(el)) return;
        const aria = el.getAttribute('aria-label');
        const text = clean(el.innerText || el.value);
        const label = clean(aria || text);
        if (!label) return;
        if (aria) {
            pushItem('button', label, `[aria-label="${escAttr(aria)}"]`);
        } else if (el.id) {
            pushItem('button', label, `#${el.id}`);
        } else {
            pushItem('button', label, `button:has-text("${escAttr(text.slice(0, 40))}")`);
        }
    });

    // Inputs / textareas — selector CSS com base em name/id/placeholder/aria-label
    document.querySelectorAll('input, textarea, [contenteditable="true"]').forEach(el => {
        if (!visible(el)) return;
        const tag = el.tagName.toLowerCase();
        const type = (el.getAttribute('type') || '').toLowerCase();
        if (tag === 'input' && ['button', 'submit', 'reset', 'image', 'hidden'].includes(type)) return;
        const name = el.getAttribute('name');
        const id = el.id;
        const placeholder = el.getAttribute('placeholder');
        const aria = el.getAttribute('aria-label');
        const label = clean(aria || placeholder || name || id || `${tag} (sem label)`);

        let kind = 'input';
        if (type === 'checkbox') kind = 'checkbox';
        else if (type === 'radio') kind = 'radio';
        else if (type === 'password') kind = 'password';
        else if (type === 'search') kind = 'search-input';
        else if (tag === 'textarea') kind = 'textarea';
        else if (el.getAttribute('contenteditable') === 'true') kind = 'editable';

        // Constrói o selector CSS mais específico que existir
        let selector;
        if (id) selector = `#${id}`;
        else if (name) selector = `${tag}[name="${escAttr(name)}"]`;
        else if (aria) selector = `[aria-label="${escAttr(aria)}"]`;
        else if (placeholder) selector = `${tag}[placeholder="${escAttr(placeholder)}"]`;
        else selector = `${tag}${type ? `[type="${type}"]` : ''}`;

        const val = clean(el.value || el.textContent || '').slice(0, 50);
        pushItem(kind, label, selector, val);
    });

    // Selects
    document.querySelectorAll('select').forEach(el => {
        if (!visible(el)) return;
        const aria = el.getAttribute('aria-label');
        const name = el.getAttribute('name');
        const id = el.id;
        const label = clean(aria || name || id || 'select (sem label)');
        let selector;
        if (id) selector = `#${id}`;
        else if (name) selector = `select[name="${escAttr(name)}"]`;
        else if (aria) selector = `select[aria-label="${escAttr(aria)}"]`;
        else selector = 'select';
        pushItem('select', label, selector);
    });

    return {
        url: location.href,
        title: document.title,
        items: items
    };
}
"""


def browser_inspect() -> str:
    """Inspeciona a página atual e retorna lista de elementos interativos
    (links, botões, inputs, etc.) com selectors role= prontos pra usar
    em browser_click/fill/press.

    Use SEMPRE depois de browser_open antes de tentar interagir — evita
    chutar selectors errados.
    """
    if _page is None or _page.is_closed():
        return "Erro: nenhum navegador aberto. Chame browser_open primeiro."
    try:
        data = _page.evaluate(_INSPECT_JS)
    except Exception as e:
        return f"Erro ao inspecionar página: {e}"

    items = data.get("items") or []
    lines: list[str] = [
        f"URL: {data.get('url') or _page.url}",
        f"Título: {data.get('title') or _page.title()}",
        "",
    ]

    # Detecta possível cookie banner / dialog destacando botões com palavras suspeitas
    consent_keywords = (
        "aceit", "accept", "concordo", "agree", "allow", "permitir",
        "reject", "rejeit", "decline", "recusar",
        "fechar", "close", "dismiss", "got it", "entendi",
        "consent", "cookies",
    )
    consent_buttons = [
        it for it in items
        if it.get("kind") == "button"
        and any(kw in (it.get("label") or "").lower() for kw in consent_keywords)
    ]
    if consent_buttons:
        lines.append("⚠ POSSÍVEL BANNER/POPUP DETECTADO. Considere clicar pra fechar antes de interagir:")
        for b in consent_buttons[:5]:
            lines.append(f"   → {b.get('selector')}  ('{b.get('label')}')")
        lines.append("")

    if not items:
        lines.append("(nenhum elemento interativo identificado)")
        return "\n".join(lines)

    for it in items:
        kind = it.get("kind", "")
        label = it.get("label", "")
        selector = it.get("selector", "")
        value = it.get("value", "")
        suffix = f"  [valor: '{value}']" if value else ""
        lines.append(
            f"  {kind:13s} '{label}'{suffix}\n"
            f"             selector: {selector}"
        )
    if len(items) >= 60:
        lines.append("\n... (mostrando primeiros 60 elementos)")
    return "\n".join(lines)


# ============================ browser_extract ============================

def browser_extract(selector: str | None = None) -> str:
    """Extrai texto da página inteira (sem selector) ou de um elemento específico."""
    if _page is None or _page.is_closed():
        return "Erro: nenhum navegador aberto. Chame browser_open primeiro."
    try:
        if selector and selector.strip():
            text = _page.inner_text(selector.strip(), timeout=BROWSER_TIMEOUT_MS)
            label = f"Extraído de '{selector}'"
        else:
            text = _page.inner_text("body")
            label = "Extraído do <body>"
        if len(text) > EXTRACT_MAX_CHARS:
            text = text[:EXTRACT_MAX_CHARS] + f"\n... (truncado em {EXTRACT_MAX_CHARS} chars)"
        return f"{label} (URL: {_page.url})\n\n{text}"
    except Exception as e:
        return f"Erro ao extrair texto: {e}"


# ============================ browser_close ============================

def browser_close() -> str:
    """Fecha a janela do navegador controlado e libera o processo."""
    if _page is None and _browser is None:
        return "Nenhum navegador aberto."
    _shutdown_visible_browser()
    return "Navegador fechado."
