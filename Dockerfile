# Multi-stage build for Onshape AI Agent
# Production-ready, minimal image

# ─── Builder stage ───────────────────────────────────────────────────────────
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder

WORKDIR /app

# Install dependencies into a virtual environment
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# Copy source and install
COPY onshape_mcp/ ./onshape_mcp/
COPY run_mcp_server.py ./
RUN uv sync --frozen

# ─── Production stage ────────────────────────────────────────────────────────
FROM python:3.13-slim-bookworm

WORKDIR /app

# Create non-root user
RUN groupadd -r appgroup && useradd -r -g appgroup appuser

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY onshape_mcp/ ./onshape_mcp/
COPY landing/ ./landing/
COPY run_mcp_server.py ./

# Ensure the virtual environment is used
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Default to SSE mode for containerized deployments
ENV MCP_TRANSPORT=sse
ENV MCP_PORT=8080

# Database path (mount a volume here in production)
ENV OSA_AUTH_DB=/data/onshape_ai_agent_auth.db

# Create data directory and set permissions
RUN mkdir -p /data && chown -R appuser:appgroup /data /app

USER appuser

# Expose the SSE port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# Run the MCP server
CMD ["python", "-m", "onshape_mcp.server"]
