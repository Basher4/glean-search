# syntax=docker/dockerfile:1.7

# Container image for the Glean MCP server. Designed to run with
#   docker run -i --rm -e OKTA_SAML_HOSTED_LOGIN_SESSION_STORE \
#     -e GLEAN_BACKEND_HOST glean-mcp:latest
# so the MCP host (Cursor, Claude Desktop, ...) can talk to it over stdio
# with zero Python or pip installed on the host.

FROM python:3.12-slim AS runtime

LABEL org.opencontainers.image.title="glean-mcp" \
      org.opencontainers.image.description="MCP server wrapping the Glean chat CLI" \
      org.opencontainers.image.licenses="MIT"

# PYTHONUNBUFFERED is REQUIRED: MCP uses stdio framing and any stdout
# buffering will break the protocol. PYTHONDONTWRITEBYTECODE keeps the
# image clean.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install deps first to maximize layer-cache reuse: this layer is only
# rebuilt when requirements.txt changes, not on every code edit.
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Copy only the source files the server actually needs at runtime.
COPY glean_chat.py glean_mcp_server.py ./

# Drop privileges. The MCP server doesn't need root. Let useradd pick a
# UID in the system range so we don't trigger SYS_UID_MAX warnings.
RUN useradd --system --create-home --home-dir /home/glean glean \
    && chown -R glean:glean /app
USER glean

# stdio MCP server: no port to expose, no healthcheck, just exec.
ENTRYPOINT ["python3", "/app/glean_mcp_server.py"]
