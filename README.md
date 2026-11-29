# web-data-mcp

[![tests](https://github.com/librevlad/web-data-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/librevlad/web-data-mcp/actions/workflows/tests.yml)

An MCP server that gives AI assistants and agents (Claude, Cursor, VS Code, any MCP client) nine read-only tools for public web data:

| Tool | What it returns |
|---|---|
| `page_to_markdown` | One web page as clean Markdown: main content only, with menus, footers and cookie banners removed |
| `crawl_to_markdown` | Up to 20 pages of a docs section, help center or blog as Markdown, without duplicates |
| `link_preview` | Title, description, image, icon, site name, author, dates, canonical URL and feeds of a page |
| `read_feed` | An RSS, Atom or RDF feed as JSON with ISO dates and plain-text summaries |
| `discover_feeds` | The feeds a website announces |
| `app_store_search` | App Store search results for a keyword and country, with ranking positions |
| `app_store_apps` | Full App Store records for up to 50 apps |
| `app_store_reviews` | App Store customer reviews, up to 50 per page |
| `google_trends` | Interest over time, interest by region and related queries for 1–5 terms (unofficial) |

The server is a thin client: the work runs in six HTTP APIs on RapidAPI, which you call with your own RapidAPI key. They read only public pages and respect robots.txt.

## Setup

1. Get a free RapidAPI key. Sign up at [rapidapi.com](https://rapidapi.com) and copy the key from any API's playground.
2. Subscribe to the free plan of each API you want. Tools of an API you haven't subscribed to return an error with the subscription link.

   | API | Free plan | Tools |
   |---|---|---|
   | [Website to Markdown for LLM](https://rapidapi.com/librevlad/api/website-to-markdown-for-llm) | 100 requests/month | `page_to_markdown` |
   | [Website Crawler to Markdown](https://rapidapi.com/librevlad/api/website-crawler-to-markdown) | 20 calls/month | `crawl_to_markdown` |
   | [Link Preview and URL Metadata](https://rapidapi.com/librevlad/api/link-preview-and-url-metadata3) | 200 requests/month | `link_preview` |
   | [RSS Feed to JSON](https://rapidapi.com/librevlad/api/rss-feed-to-json) | 200 requests/month | `read_feed`, `discover_feeds` |
   | [App Store Search, Apps and Reviews](https://rapidapi.com/librevlad/api/app-store-search-apps-and-reviews) | 100 requests/month | `app_store_*` |
   | [Google Trends Explore](https://rapidapi.com/librevlad/api/google-trends-explore) | 50 requests/month | `google_trends` |

3. Add the server to your MCP client. It runs with [uv](https://docs.astral.sh/uv/), straight from GitHub.

**Claude Code**

```bash
claude mcp add web-data -e RAPIDAPI_KEY=your-key -- uvx --from git+https://github.com/librevlad/web-data-mcp web-data-mcp
```

**Claude Desktop, Cursor and other clients** (`mcpServers` in their JSON config):

```json
{
  "mcpServers": {
    "web-data": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/librevlad/web-data-mcp", "web-data-mcp"],
      "env": { "RAPIDAPI_KEY": "your-key" }
    }
  }
}
```

**Docker** (no Python needed):

```json
{
  "mcpServers": {
    "web-data": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "-e", "RAPIDAPI_KEY", "ghcr.io/librevlad/web-data-mcp"],
      "env": { "RAPIDAPI_KEY": "your-key" }
    }
  }
}
```

The server is listed in the [MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.librevlad/web-data-mcp`.

<!-- mcp-name: io.github.librevlad/web-data-mcp -->

## Examples

- "Read https://docs.python.org/3/tutorial/venv.html and summarize how to create a virtual environment."
- "Crawl the FastAPI tutorial (max 10 pages) and list the topics it covers."
- "What are people complaining about in the latest App Store reviews of app 284882215?"
- "Compare Google Trends for 'cursor' and 'windsurf' in the US over the last 3 months."
- "Find the RSS feed of theverge.com and show the 5 latest headlines."

Long pages are trimmed for the model's context: `page_to_markdown` keeps 20,000 characters by default, and `crawl_to_markdown` keeps 8,000 characters per page. A `truncated` flag tells the model when text was cut.

## Development

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[test]"
pytest -q
```

The tests use a mocked HTTP transport and need no network or key.

## About

The APIs and this server are mine, built with a lot of help from an AI coding assistant. More tools: [tools.leerio.app](https://tools.leerio.app). Issues and requests: [GitHub issues](https://github.com/librevlad/web-data-mcp/issues).

MIT license.
