from __future__ import annotations

import ipaddress
import os
import re
import socket
import requests
from urllib.parse import quote_plus, unquote, urljoin, urlparse

REQUEST_TIMEOUT = 10
MAX_RESPONSE_CHARS = 5000
DDG_LITE_URL = "https://lite.duckduckgo.com/lite/"
DDG_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def _validate_url(url: str) -> str | None:
    """
    Guard anti-SSRF. Retorna uma mensagem de erro se a URL for insegura, ou None se ok.

    Bloqueia: esquemas != http/https e hosts que resolvem para IPs internos
    (privados, loopback, link-local incl. metadata 169.254.169.254, reservados).
    Escape para dev local: IA_ALLOW_PRIVATE_HTTP=1.

    Redirects são revalidados hop-a-hop por _safe_request. Limitação residual:
    DNS-rebinding — o IP resolvido aqui pode mudar no momento da conexão do requests.
    """
    if os.getenv("IA_ALLOW_PRIVATE_HTTP", "").strip().lower() in {"1", "true", "yes"}:
        return None

    try:
        parsed = urlparse(url.strip())
    except Exception:
        return "URL inválida"

    if parsed.scheme not in ("http", "https"):
        return f"esquema '{parsed.scheme or '?'}' não permitido (use http/https)"

    host = parsed.hostname
    if not host:
        return "URL sem host"

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except Exception as e:
        return f"não foi possível resolver o host '{host}': {e}"

    for info in infos:
        # Remove zone-id de IPv6 link-local (ex.: 'fe80::1%eth0') antes de parsear.
        ip_str = info[4][0].split("%")[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            # Endereço resolvido que não parseia: bloqueia (fail-closed), não pula.
            return f"endereço resolvido inválido ('{ip_str}') — bloqueado por precaução"
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return f"acesso bloqueado a IP interno/privado ({ip_str}) — possível SSRF"

    return None


MAX_REDIRECTS = 5


class _SSRFBlocked(Exception):
    """Request bloqueada pelo guard anti-SSRF (URL inicial ou algum redirect)."""


def _safe_request(method: str, url: str, **kwargs):
    """
    Executa a request seguindo redirects MANUALMENTE, revalidando cada hop contra
    o guard anti-SSRF. Fecha o vetor 'URL pública -> 302 -> IP interno', que passaria
    batido se deixássemos o requests seguir redirects sozinho.
    """
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        err = _validate_url(current)
        if err:
            raise _SSRFBlocked(err)
        resp = requests.request(method, current, allow_redirects=False, **kwargs)
        if resp.is_redirect:
            location = resp.headers.get("Location")
            if not location:
                return resp
            current = urljoin(current, location)
            # 301/302/303 viram GET e descartam o corpo (padrão HTTP);
            # 307/308 preservam método e corpo.
            if resp.status_code in (301, 302, 303):
                method = "GET"
                kwargs.pop("json", None)
                kwargs.pop("data", None)
            continue
        return resp
    raise _SSRFBlocked(f"excesso de redirects (> {MAX_REDIRECTS})")


def http_get(url: str) -> str:
    try:
        response = _safe_request("GET", url, timeout=REQUEST_TIMEOUT, headers=DDG_HEADERS)
        response.raise_for_status()
        return response.text[:MAX_RESPONSE_CHARS]
    except _SSRFBlocked as e:
        return f"Erro HTTP GET: {e}"
    except Exception as e:
        return f"Erro HTTP GET: {str(e)}"


def http_post(url: str, data: dict) -> str:
    try:
        response = _safe_request("POST", url, json=data, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.text[:MAX_RESPONSE_CHARS]
    except _SSRFBlocked as e:
        return f"Erro HTTP POST: {e}"
    except Exception as e:
        return f"Erro HTTP POST: {str(e)}"


def search_web(query: str) -> str:
    try:
        response = requests.get(
            DDG_LITE_URL,
            params={"q": query},
            headers=DDG_HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        html = response.text

        raw_links = re.findall(r"class='result-link'[^>]*>(.*?)</a>", html, re.DOTALL)
        raw_snippets = re.findall(r"class='result-snippet'[^>]*>(.*?)</td>", html, re.DOTALL)
        raw_urls = re.findall(r"class='link-text'[^>]*>(.*?)</span>", html, re.DOTALL)
        href_urls = re.findall(r"uddg=([^&'\"]+)", html)

        clean = lambda s: re.sub(r"<[^>]+>", "", s).strip()

        items: list[str] = []
        for i, title in enumerate(raw_links[:5]):
            title_clean = clean(title)
            snippet = clean(raw_snippets[i]) if i < len(raw_snippets) else ""
            url_display = clean(raw_urls[i]) if i < len(raw_urls) else ""

            try:
                url_real = unquote(href_urls[i]) if i < len(href_urls) else url_display
            except Exception:
                url_real = url_display

            if any(marker in url_real for marker in ("ad_domain=", "ad_provider=", "y.js?ad")):
                continue

            parts = [f"{len(items) + 1}. {title_clean}"]
            if snippet:
                parts.append(f"   {snippet}")
            if url_real:
                parts.append(f"   {url_real}")
            items.append("\n".join(parts))

        if not items:
            return "Nenhum resultado encontrado para a consulta."

        return "\n\n".join(items)

    except Exception as e:
        return f"Erro na busca web: {str(e)}"
