"""Web tools: http_request and web_search (DuckDuckGo Lite, no API key)."""

from __future__ import annotations

import httpx


def http_request(
    url: str,
    method: str = "GET",
    *,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    timeout: int = 30,
) -> dict:
    """Make an HTTP request and return status, headers, and body.

    Returns a dict with keys:
        status_code — int
        headers     — dict[str, str]
        text        — response body as a string
    """
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        response = client.request(
            method=method.upper(),
            url=url,
            headers=headers or {},
            content=body.encode() if body else None,
        )
    return {
        "status_code": response.status_code,
        "headers": dict(response.headers),
        "text": response.text,
    }


def web_search(query: str, *, max_results: int = 10) -> list[dict]:
    """Search the web using DuckDuckGo's HTML interface (no API key required).

    Returns a list of dicts with keys:
        title — page title
        url   — page URL
        snippet — short description
    """
    params = {"q": query, "kl": "us-en"}
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; Leonhard/1.0; +https://github.com/prd000/leonhard)"
        )
    }

    with httpx.Client(follow_redirects=True, timeout=15) as client:
        response = client.get(
            "https://html.duckduckgo.com/html/",
            params=params,
            headers=headers,
        )
    response.raise_for_status()

    results = _parse_ddg_html(response.text, max_results=max_results)
    return results


def _parse_ddg_html(html: str, *, max_results: int) -> list[dict]:
    """Parse DuckDuckGo HTML results without a third-party HTML parser."""
    import re

    results: list[dict] = []

    # Each result block starts with class="result__body"
    result_blocks = re.split(r'class="result__body"', html)[1:]

    for block in result_blocks[:max_results]:
        # Extract URL from result__url or result__a href
        url_m = re.search(r'class="result__url"[^>]*>\s*(.*?)\s*<', block)
        href_m = re.search(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"', block)
        title_m = re.search(r'<a[^>]+class="result__a"[^>]*>(.*?)</a>', block, re.DOTALL)
        snippet_m = re.search(
            r'class="result__snippet"[^>]*>(.*?)</(?:a|span)>', block, re.DOTALL
        )

        url = ""
        if href_m:
            url = href_m.group(1)
            # DuckDuckGo wraps URLs in a redirect; unwrap if needed
            uddg_m = re.search(r"uddg=([^&]+)", url)
            if uddg_m:
                from urllib.parse import unquote
                url = unquote(uddg_m.group(1))
        elif url_m:
            url = url_m.group(1).strip()

        title = ""
        if title_m:
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()

        snippet = ""
        if snippet_m:
            snippet = re.sub(r"<[^>]+>", "", snippet_m.group(1)).strip()

        if url or title:
            results.append({"title": title, "url": url, "snippet": snippet})

    return results
