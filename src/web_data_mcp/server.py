"""MCP server for six web data APIs on RapidAPI.

Tools: web page to Markdown, site crawl to Markdown, link preview, RSS/Atom feed to JSON,
feed discovery, App Store search / app details / reviews, and Google Trends.
Calls go through RapidAPI with the user's own key (RAPIDAPI_KEY); every API has a free plan.
"""
from __future__ import annotations

import os
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

__all__ = ["APIS", "WebDataClient", "build_server", "main"]

# RapidAPI host of each API (https://<host>/...)
APIS = {
    "markdown": "website-to-markdown-for-llm.p.rapidapi.com",
    "crawl": "website-crawler-to-markdown.p.rapidapi.com",
    "preview": "link-preview-and-url-metadata3.p.rapidapi.com",
    "feed": "rss-feed-to-json.p.rapidapi.com",
    "appstore": "app-store-search-apps-and-reviews.p.rapidapi.com",
    "trends": "google-trends-explore.p.rapidapi.com",
}
LISTINGS = {
    "markdown": "https://rapidapi.com/librevlad/api/website-to-markdown-for-llm",
    "crawl": "https://rapidapi.com/librevlad/api/website-crawler-to-markdown",
    "preview": "https://rapidapi.com/librevlad/api/link-preview-and-url-metadata3",
    "feed": "https://rapidapi.com/librevlad/api/rss-feed-to-json",
    "appstore": "https://rapidapi.com/librevlad/api/app-store-search-apps-and-reviews",
    "trends": "https://rapidapi.com/librevlad/api/google-trends-explore",
}
TIMEOUTS = {"crawl": 150.0, "trends": 60.0}


class WebDataError(ToolError):
    """Raised deliberately, so MCP passes the message (with the plan link) to the model."""


class WebDataClient:
    """Thin async client. `base_url` and `transport` exist for tests."""

    def __init__(self, key: str, *, base_url: str | None = None, transport: httpx.AsyncBaseTransport | None = None,
                 extra_headers: dict[str, str] | None = None):
        if not key:
            raise WebDataError("RAPIDAPI_KEY is not set. Get a free key at https://rapidapi.com and subscribe to the "
                               "free plan of each API you use (links in the README).")
        self._key = key
        self._base_url = base_url
        self._transport = transport
        self._extra = extra_headers or {}

    async def get(self, api: str, path: str, params: dict[str, Any]) -> dict[str, Any]:
        host = APIS[api]
        url = (self._base_url.rstrip("/") if self._base_url else f"https://{host}") + path
        headers = {"X-RapidAPI-Key": self._key, "X-RapidAPI-Host": host, **self._extra}
        clean = {k: v for k, v in params.items() if v is not None and v != ""}
        async with httpx.AsyncClient(transport=self._transport, timeout=TIMEOUTS.get(api, 30.0)) as client:
            try:
                r = await client.get(url, params=clean, headers=headers)
            except httpx.TimeoutException as e:
                raise WebDataError(f"Timed out calling {path}") from e
            except httpx.HTTPError as e:
                raise WebDataError(f"Network error calling {path}: {e}") from e
        if r.status_code == 200:
            return r.json()
        try:
            detail = r.json()
            message = detail.get("detail") or detail.get("message") or r.text
        except ValueError:
            message = r.text
        if r.status_code in (401, 403) and "subscribed" in str(message).lower():
            message = f"{message} Subscribe to the free plan: {LISTINGS[api]}"
        if r.status_code == 429:
            message = f"{message} (plan quota or rate limit reached; plans: {LISTINGS[api]})"
        raise WebDataError(f"HTTP {r.status_code}: {message}")


def _cut(text: str | None, limit: int) -> tuple[str | None, bool]:
    if text is None or limit <= 0 or len(text) <= limit:
        return text, False
    return text[:limit], True


READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True, idempotentHint=True)


def build_server(client: WebDataClient | None = None) -> MCPServer:
    server = MCPServer(
        name="web-data",
        title="Web Data Tools",
        instructions=(
            "Tools to read the public web as clean data: page or site to Markdown, link previews, RSS feeds, "
            "App Store data and Google Trends. They read only public pages and respect robots.txt."
        ),
        website_url="https://tools.leerio.app",
        version="0.1.0",
    )

    def c() -> WebDataClient:
        return client or WebDataClient(os.environ.get("RAPIDAPI_KEY", ""))

    @server.tool(annotations=READ_ONLY)
    async def page_to_markdown(url: str, max_chars: int = 20000) -> dict[str, Any]:
        """Fetch one public web page and return its main content as clean Markdown (menus, footers and
        cookie banners removed), with title and final URL. max_chars truncates the Markdown (0 = no limit)."""
        data = await c().get("markdown", "/v1/markdown", {"url": url})
        data.pop("text", None)
        data["markdown"], data["truncated"] = _cut(data.get("markdown"), max_chars)
        return data

    @server.tool(annotations=READ_ONLY)
    async def crawl_to_markdown(url: str, max_pages: int = 10, max_depth: int = 2,
                                max_chars_per_page: int = 8000) -> dict[str, Any]:
        """Crawl a site section (docs, help center, blog) starting at url and return up to 20 pages as
        Markdown. Stays under the start path, skips duplicates. max_depth: clicks away from the start (0-3)."""
        data = await c().get("crawl", "/v1/crawl", {"url": url, "maxPages": max_pages, "maxDepth": max_depth})
        for page in data.get("pages", []):
            page.pop("text", None)
            page["markdown"], page["truncated"] = _cut(page.get("markdown"), max_chars_per_page)
        return data

    @server.tool(annotations=READ_ONLY)
    async def link_preview(url: str) -> dict[str, Any]:
        """Link preview data for a page: title, description, image, icon, site name, author, publish dates,
        language, canonical URL and announced RSS/Atom feeds (Open Graph, Twitter cards, JSON-LD)."""
        return await c().get("preview", "/v1/preview", {"url": url})

    @server.tool(annotations=READ_ONLY)
    async def read_feed(url: str, limit: int = 20) -> dict[str, Any]:
        """Read an RSS, Atom or RDF feed (or a page that links one) as JSON: feed info and up to 100 items
        with ISO dates, plain-text summaries, categories and enclosures."""
        return await c().get("feed", "/v1/feed", {"url": url, "limit": limit})

    @server.tool(annotations=READ_ONLY)
    async def discover_feeds(url: str) -> dict[str, Any]:
        """List the RSS, Atom and JSON feeds a website announces in its <link rel="alternate"> tags."""
        return await c().get("feed", "/v1/feeds/discover", {"url": url})

    @server.tool(annotations=READ_ONLY)
    async def app_store_search(term: str, country: str = "us", limit: int = 25) -> dict[str, Any]:
        """Search the Apple App Store for a keyword in a country store; results come in ranking order with
        their position (useful for ASO keyword ranks and competitor lists)."""
        return await c().get("appstore", "/v1/appstore/search", {"term": term, "country": country, "limit": limit})

    @server.tool(annotations=READ_ONLY)
    async def app_store_apps(ids: list[str], country: str = "us") -> dict[str, Any]:
        """Full App Store records for up to 50 apps by numeric ID or App Store link: price, rating and count,
        version and release notes, size, languages, genres, description, screenshots."""
        return await c().get("appstore", "/v1/appstore/apps", {"id": ",".join(ids), "country": country})

    @server.tool(annotations=READ_ONLY)
    async def app_store_reviews(app: str, country: str = "us", page: int = 1,
                                sort: str = "mostrecent") -> dict[str, Any]:
        """One page (up to 50) of App Store customer reviews for an app ID or link: title, text, rating,
        version, author, date. page 1-10; sort: mostrecent or mosthelpful."""
        return await c().get("appstore", "/v1/appstore/reviews",
                             {"id": app, "country": country, "page": page, "sort": sort})

    @server.tool(annotations=READ_ONLY)
    async def google_trends(terms: list[str], geo: str = "", time: str = "today 12-m") -> dict[str, Any]:
        """Google Trends (unofficial) for 1-5 compared terms: interest over time, interest by region and
        related queries. geo: country/region code like US or US-CA (empty = worldwide); time: now 7-d,
        today 1-m, today 3-m, today 12-m, today 5-y. Takes 5-20 seconds."""
        return await c().get("trends", "/v1/trends", {"q": terms, "geo": geo, "time": time})

    return server


def main() -> None:
    build_server().run("stdio")


if __name__ == "__main__":
    main()
