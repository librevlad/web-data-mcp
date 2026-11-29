FROM python:3.12-slim

LABEL io.modelcontextprotocol.server.name="io.github.librevlad/web-data-mcp"
LABEL org.opencontainers.image.source="https://github.com/librevlad/web-data-mcp"
LABEL org.opencontainers.image.description="MCP server for web data: page or site to Markdown, link previews, RSS to JSON, App Store data and Google Trends"
LABEL org.opencontainers.image.licenses="MIT"

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home mcp
USER mcp

# stdio transport; pass the key with: docker run -i --rm -e RAPIDAPI_KEY ghcr.io/librevlad/web-data-mcp
ENTRYPOINT ["web-data-mcp"]
