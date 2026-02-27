FROM python:3.13-trixie AS base

LABEL org.opencontainers.image.title="oarx-docs-mcp"
LABEL org.opencontainers.image.description="MCP server for ObjectARX 2026 documentation semantic search"
LABEL org.opencontainers.image.version="0.1.0"
LABEL org.opencontainers.image.licenses="MIT"
LABEL org.opencontainers.image.source="https://github.com/user/CAD-2"
LABEL org.opencontainers.image.base.name="docker.io/library/python:3.13-trixie"

# 7z for CHM extraction
RUN apt-get update \
    && apt-get install -y --no-install-recommends p7zip-full \
    && rm -rf /var/lib/apt/lists/*

# uv package manager
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Install dependencies first (cache layer)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy source
COPY src/ src/

ENTRYPOINT ["uv", "run", "python", "-m"]
CMD ["oarx_docs_mcp"]
