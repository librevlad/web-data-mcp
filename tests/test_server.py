import json

import httpx
import pytest

from web_data_mcp.server import APIS, WebDataClient, WebDataError, build_server

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def make(handler):
    return WebDataClient("test-key", transport=httpx.MockTransport(handler))


def tool_result(result):
    """MCPServer.call_tool returns structured content; take the dict."""
    if isinstance(result, dict):
        return result
    if isinstance(result, tuple):
        return result[1] if isinstance(result[1], dict) else json.loads(result[0][0].text)
    if hasattr(result, "structured_content") and result.structured_content is not None:
        return result.structured_content
    if hasattr(result, "structuredContent") and result.structuredContent is not None:
        return result.structuredContent
    return json.loads(result.content[0].text)


async def test_tools_are_listed():
    server = build_server(make(lambda r: httpx.Response(200, json={})))
    names = {t.name for t in await server.list_tools()}
    assert names == {"page_to_markdown", "crawl_to_markdown", "link_preview", "read_feed", "discover_feeds",
                     "app_store_search", "app_store_apps", "app_store_reviews", "google_trends"}


async def test_markdown_sends_rapidapi_headers_and_trims():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        return httpx.Response(200, json={"url": "https://e.com/", "title": "T", "markdown": "x" * 50, "text": "x" * 50})

    server = build_server(make(handler))
    data = tool_result(await server.call_tool("page_to_markdown", {"url": "https://e.com/", "max_chars": 10}))
    assert seen["url"].startswith(f"https://{APIS['markdown']}/v1/markdown?url=https")
    assert seen["headers"]["x-rapidapi-key"] == "test-key"
    assert seen["headers"]["x-rapidapi-host"] == APIS["markdown"]
    assert data["markdown"] == "x" * 10 and data["truncated"] is True and "text" not in data


async def test_trends_repeats_q_and_drops_empty_geo():
    seen = {}

    def handler(request):
        seen["params"] = request.url.params
        return httpx.Response(200, json={"interestOverTime": []})

    server = build_server(make(handler))
    await server.call_tool("google_trends", {"terms": ["coffee", "tea"]})
    assert seen["params"].get_list("q") == ["coffee", "tea"]
    assert "geo" not in seen["params"] and seen["params"]["time"] == "today 12-m"


async def test_crawl_maps_params_and_trims_pages():
    seen = {}

    def handler(request):
        seen["params"] = request.url.params
        return httpx.Response(200, json={"pages": [{"url": "u", "markdown": "y" * 30, "text": "y"}], "count": 1})

    server = build_server(make(handler))
    data = tool_result(await server.call_tool("crawl_to_markdown", {"url": "https://d.com/docs/", "max_pages": 3,
                                                                    "max_chars_per_page": 5}))
    assert seen["params"]["maxPages"] == "3" and seen["params"]["maxDepth"] == "2"
    assert data["pages"][0]["markdown"] == "yyyyy" and data["pages"][0]["truncated"] is True


async def test_app_ids_are_joined():
    seen = {}

    def handler(request):
        seen["params"] = request.url.params
        return httpx.Response(200, json={"results": []})

    server = build_server(make(handler))
    await server.call_tool("app_store_apps", {"ids": ["284882215", "389801252"], "country": "de"})
    assert seen["params"]["id"] == "284882215,389801252" and seen["params"]["country"] == "de"


async def test_error_message_points_to_plan():
    client = make(lambda r: httpx.Response(403, json={"message": "You are not subscribed to this API."}))
    with pytest.raises(WebDataError, match="rapidapi.com/librevlad/api/rss-feed-to-json"):
        await client.get("feed", "/v1/feed", {"url": "https://e.com/feed"})


def test_missing_key_is_explained():
    with pytest.raises(WebDataError, match="RAPIDAPI_KEY"):
        WebDataClient("")
