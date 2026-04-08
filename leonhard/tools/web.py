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
        title   — page title
        url     — page URL
        snippet — short description
    """
    params = {"q": query, "kl": "us-en"}
    headers = {
        # Browser-like UA required — DDG returns empty results for bot-identified strings
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }

    with httpx.Client(follow_redirects=True, timeout=15) as client:
        response = client.get(
            "https://html.duckduckgo.com/html/",
            params=params,
            headers=headers,
        )
    response.raise_for_status()

    return _parse_ddg_html(response.text, max_results=max_results)


def _parse_ddg_html(html: str, *, max_results: int) -> list[dict]:
    """Parse DuckDuckGo HTML results without a third-party HTML parser."""
    import re
    from urllib.parse import unquote

    results: list[dict] = []

    # Each result block contains result__title, result__url, result__snippet.
    # Split on the result__body class — DDG uses multi-class attributes so we
    # look for result__body anywhere in the class attribute value.
    result_blocks = re.split(r'class="[^"]*result__body[^"]*"', html)[1:]

    for block in result_blocks[:max_results]:
        # Title: <a class="result__a" ...>TITLE</a>
        title_m = re.search(
            r'class="result__a"[^>]*>(.*?)</a>', block, re.DOTALL
        )
        # URL from href on result__a (may be a DDG redirect)
        href_m = re.search(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"', block)
        if not href_m:
            href_m = re.search(r'href="([^"]+)"[^>]+class="result__a"', block)
        # Snippet
        snippet_m = re.search(
            r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|span|div)>',
            block,
            re.DOTALL,
        )

        url = ""
        if href_m:
            raw_url = href_m.group(1)
            # Unwrap DDG redirect /?uddg=<encoded-url>
            uddg_m = re.search(r"uddg=([^&]+)", raw_url)
            if uddg_m:
                url = unquote(uddg_m.group(1))
            else:
                url = raw_url

        title = ""
        if title_m:
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()

        snippet = ""
        if snippet_m:
            snippet = re.sub(r"<[^>]+>", "", snippet_m.group(1)).strip()

        if url or title:
            results.append({"title": title, "url": url, "snippet": snippet})

    return results
