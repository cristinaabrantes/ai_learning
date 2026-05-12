# Multi-stage build for Fabric Workspace MCP Server
FROM python:3.11-slim AS builder

WORKDIR /build

# Install dependencies in virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Final stage
FROM python:3.11-slim

WORKDIR /app

# Install Azure CLI for authentication
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gnupg lsb-release ca-certificates && \
    curl -sL https://aka.ms/InstallAzureCliDeb | bash && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv

# Set environment variables
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Copy MCP server and dependencies
COPY mcp_server.py .
COPY fabric_api.py .
COPY fabric_workspace_agent.py .
COPY config.json .

# Create non-root user for security
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app

USER appuser

# Health check - verify MCP server can start
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "from fastmcp import Server; print('OK')" || exit 1

# Run the MCP server via stdio
ENTRYPOINT ["python", "mcp_server.py"]
