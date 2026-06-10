#!/usr/bin/env python3
"""
MCP server that exposes the Glean chat CLI as Model Context Protocol tools.

The server reuses the ``GleanChat`` client from :mod:`glean_chat`, so the
business logic stays in one place and you get the same authentication,
mode handling, and response parsing as the standalone CLI.

Configuration is taken from environment variables, which the MCP host
(e.g. Cursor's ``mcp.json``) is expected to set via the server's ``env``
block:

    OKTA_SAML_HOSTED_LOGIN_SESSION_STORE  (required)
        Glean session cookie value. Same variable used by the CLI.
    GLEAN_BACKEND_HOST                    (required)
        Tenant-specific Glean backend host, e.g. nutanix-be.glean.com.
        A full URL is also accepted. Same variable used by the CLI.
    GLEAN_DEFAULT_MODE                    (optional, default: thinking)
        Default agent mode when the caller does not specify one.
        One of: thinking, fast, auto, deep_research, default,
        universal, gpt_no_web.
    GLEAN_ENV_FILE                        (optional, default: .env)
        Path to a KEY=VALUE file consulted as a fallback for the cookie.
    GLEAN_REQUEST_TIMEOUT                 (optional, default: 600)
        HTTP timeout in seconds. Increase for ``deep_research``.
    GLEAN_LIST_CHATS_DEFAULT_LIMIT        (optional, default: 20)
        Default page size for ``glean_list_chats``.
    GLEAN_MCP_LOG_LEVEL                   (optional, default: WARNING)
        Logging level for the server (logs go to stderr).

Run directly:

    python3 glean_mcp_server.py
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

# Ensure ``glean_chat`` resolves regardless of where the server is launched
# from (Cursor invokes it with cwd set to the user's home directory, not the
# repo).
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from glean_chat import (  # noqa: E402
    AgentMode,
    GleanChat,
    load_cookies,
    resolve_backend_url,
)

logger = logging.getLogger("glean-mcp")

mcp = FastMCP(name="glean-chat")

_DEFAULT_MODE_NAME = os.environ.get("GLEAN_DEFAULT_MODE", "thinking")
_ENV_FILE = Path(os.environ.get("GLEAN_ENV_FILE", ".env"))
_REQUEST_TIMEOUT = int(os.environ.get("GLEAN_REQUEST_TIMEOUT", "600"))
_LIST_CHATS_DEFAULT_LIMIT = int(
    os.environ.get("GLEAN_LIST_CHATS_DEFAULT_LIMIT", "20")
)

_VALID_MODES = ", ".join(m.name.lower() for m in AgentMode)

_client: GleanChat | None = None


def _get_client() -> GleanChat:
    """Lazy-construct the Glean client so server start does not require auth.

    Configuration is only resolved on the first tool call. This lets the
    server come up cleanly even if the cookie or backend host is missing,
    and surfaces a clear error to the caller instead of crashing on startup.
    """
    global _client
    if _client is None:
        cookies = load_cookies(env_file=_ENV_FILE)
        base_url = resolve_backend_url(env_file=_ENV_FILE)
        _client = GleanChat(
            cookies=cookies, base_url=base_url, timeout=_REQUEST_TIMEOUT
        )
    return _client


def _resolve_mode(mode: str | None) -> AgentMode:
    name = (mode or _DEFAULT_MODE_NAME).strip()
    try:
        return AgentMode.from_str(name)
    except ValueError as exc:
        raise ValueError(
            f"Invalid mode {name!r}. Valid modes: {_VALID_MODES}."
        ) from exc


def _format_citations(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten Glean citation fragments to the fields LLMs actually need."""
    formatted: list[dict[str, Any]] = []
    for c in raw:
        doc = c.get("sourceDocument", {}) or {}
        formatted.append(
            {
                "title": doc.get("title"),
                "url": doc.get("url"),
                "datasource": doc.get("datasource"),
                "doc_type": doc.get("docType"),
            }
        )
    return formatted


@mcp.tool()
def glean_chat(
    question: str,
    mode: str | None = None,
    chat_id: str | None = None,
    save: bool = False,
) -> dict[str, Any]:
    """Ask Glean an internal-knowledge question and return the assistant answer.

    Use this for questions that need company-internal context: docs, wikis,
    runbooks, RFCs, design docs, tickets, policies, etc. Glean is a
    permission-aware enterprise search/chat platform.

    Args:
        question: Natural-language question to ask Glean.
        mode: Agent mode. One of: thinking (default), fast, auto,
            deep_research, default, universal, gpt_no_web.
              - thinking: agentic reasoning loop, best for general questions.
              - fast: quick single-pass response.
              - auto: Glean picks based on complexity.
              - deep_research: long-form report; can take several minutes.
              - gpt_no_web: company knowledge only, no web search.
        chat_id: Optional ID of an existing chat to continue. Get IDs from
            ``glean_list_chats`` or from a previous ``glean_chat`` response.
        save: If true, persist the chat in Glean's chat history.

    Returns:
        Dict with:
          - chat_id: ID of the chat (use to follow up).
          - answer: Concatenated assistant response text.
          - citations: List of {title, url, datasource, doc_type}.
          - follow_ups: Suggested follow-up questions.
          - messages: Full message list for advanced inspection.
    """
    client = _get_client()
    agent_mode = _resolve_mode(mode)
    response = client.chat(question, chat_id=chat_id, save=save, mode=agent_mode)

    answer_parts: list[str] = []
    raw_citations: list[dict[str, Any]] = []
    for m in response.messages:
        if (
            m.message_type == "CONTENT"
            and m.author == "GLEAN_AI"
            and m.text
        ):
            answer_parts.append(m.text)
            raw_citations.extend(m.citations)

    return {
        "chat_id": response.chat_id,
        "answer": "\n".join(answer_parts).strip(),
        "citations": _format_citations(raw_citations),
        "follow_ups": response.follow_ups,
        "messages": [
            {
                "author": m.author,
                "type": m.message_type,
                "text": m.text,
                "message_id": m.message_id,
            }
            for m in response.messages
        ],
    }


@mcp.tool()
def glean_list_chats(limit: int | None = None) -> list[dict[str, Any]]:
    """List recent saved Glean chat sessions.

    Args:
        limit: Maximum number of chats to return. Defaults to the value of
            ``GLEAN_LIST_CHATS_DEFAULT_LIMIT`` (20 if unset).

    Returns:
        List of {id, name, updated} dicts, most recently updated first.
        ``updated`` is the raw Glean ``updateTime`` (currently a unix
        timestamp int) — left untyped to tolerate schema drift.
    """
    client = _get_client()
    return client.list_chats(limit=limit if limit is not None else _LIST_CHATS_DEFAULT_LIMIT)


@mcp.tool()
def glean_get_chat(chat_id: str) -> dict[str, Any]:
    """Fetch the full message history of a saved Glean chat.

    Args:
        chat_id: ID of the chat to retrieve. Use ``glean_list_chats`` to
            discover IDs.

    Returns:
        The raw chat payload from Glean (messages, metadata, etc.).
    """
    client = _get_client()
    return client.get_chat(chat_id)


def main() -> None:
    """Run the MCP server over stdio."""
    logging.basicConfig(
        level=os.environ.get("GLEAN_MCP_LOG_LEVEL", "WARNING"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    mcp.run()


if __name__ == "__main__":
    main()
