# Glean Chat CLI

Small Python CLI for chatting with Glean using session-cookie authentication.

It supports:
- Streaming and non-streaming responses
- JSON output for automation
- Multiple agent modes (`thinking`, `fast`, `auto`, `deep_research`, etc.)
- Chat history operations (list chats, resume chat, fetch chat details)
- Interactive REPL mode

## Requirements

- Python 3.10+
- `requests` Python package
- Valid `okta-saml-hosted-login-session-store` cookie for your Glean tenant
- Your tenant's Glean backend host (typically `<tenant>-be.glean.com`)

## Setup

1. Install Python dependencies:

```bash
python3 -m pip install -r requirements.txt
```

This installs `requests` (for the CLI) and `mcp[cli]` (only needed if you
also want to use the MCP server described below).

2. Configure authentication (choose one):

- Environment variable:

```bash
export OKTA_SAML_HOSTED_LOGIN_SESSION_STORE="YOUR_COOKIE_VALUE"
```

- `.env` file in this directory:

```bash
OKTA_SAML_HOSTED_LOGIN_SESSION_STORE=YOUR_COOKIE_VALUE
```

- CLI flag (one-off use):

```bash
python3 glean_chat.py --okta-session-store "YOUR_COOKIE_VALUE" "What is Glean?"
```

Cookie resolution order is (first match wins):
- `--okta-session-store`
- `OKTA_SAML_HOSTED_LOGIN_SESSION_STORE` environment variable
- `.env` file (or a custom path from `--env-file`)

3. Configure your Glean backend host (tenant-specific):

Each Glean tenant has its own backend host, typically `<tenant>-be.glean.com`.
For example, Nutanix's backend is `nutanix-be.glean.com`. There is no default,
so you must set it via one of (choose one):

- Environment variable:

```bash
export GLEAN_BACKEND_HOST="nutanix-be.glean.com"
```

- `.env` file in this directory:

```bash
GLEAN_BACKEND_HOST=nutanix-be.glean.com
```

- CLI flag (one-off use):

```bash
python3 glean_chat.py --backend-host nutanix-be.glean.com "What is Glean?"
```

Backend host resolution order is (first match wins):
- `--backend-host`
- `GLEAN_BACKEND_HOST` environment variable
- `.env` file (or a custom path from `--env-file`)

A full URL (for example `https://nutanix-be.glean.com`) is also accepted.

## Install as `glean-chat`

Use the included `Makefile`:

```bash
make install
```

This creates a symlink at `~/.local/bin/glean-chat` pointing to `glean_chat.py`.

If needed:
- `make uninstall`
- `make reinstall`
- `make where`

## Usage

### Ask one question (default: streaming, `thinking` mode)

```bash
python3 glean_chat.py "What is Glean?"
```

Or, if installed:

```bash
glean-chat "What is Glean?"
```

### Non-streaming + JSON output

```bash
glean-chat --no-stream --json "Summarize our DR process."
```

### Pick a mode

```bash
glean-chat --mode fast "Where is the PTO policy?"
glean-chat --mode thinking "Explain our production incident workflow."
glean-chat --mode deep_research "Analyze AHV GPU support tradeoffs."
```

Available modes:
- `thinking` (default)
- `fast`
- `auto`
- `deep_research`
- `default`
- `universal`
- `gpt_no_web`

### Work with saved chats

List recent chats:

```bash
glean-chat --list-chats
glean-chat --list-chats --json
```

Continue a chat:

```bash
glean-chat --chat-id <CHAT_ID> "Follow-up question"
```

Get full chat payload:

```bash
glean-chat --get-chat <CHAT_ID>
```

Save the current chat in Glean:

```bash
glean-chat --save "Question to store"
```

### Interactive mode (REPL)

Run without a question:

```bash
glean-chat
```

REPL commands:
- `quit` / `exit` / `q`: leave the REPL
- `new`: start a new conversation
- Any mode name (for example `fast`, `thinking`): switch mode

## Common Options

- `--chat-id ID` continue an existing chat
- `--list-chats` list recent chats
- `--get-chat ID` fetch full history of one chat
- `--save` store chat in Glean
- `--mode MODE` select agent mode
- `--no-stream` disable streaming and return one full response
- `--json` emit JSON output
- `--okta-session-store TOKEN` provide cookie explicitly
- `--backend-host HOST` set the tenant Glean backend host (e.g. `nutanix-be.glean.com`)
- `--env-file PATH` load cookie and backend host from specific env file

## Use as an MCP Server

`glean_mcp_server.py` exposes the same Glean chat functionality as a
[Model Context Protocol](https://modelcontextprotocol.io) server, so any
MCP-aware client (Cursor, Claude Desktop, etc.) can call Glean as a tool.

The server reuses the `GleanChat` client from `glean_chat.py`, so the
business logic is shared with the CLI — there is no separate
implementation to keep in sync, and the server does **not** require the
`glean-chat` CLI symlink to be installed.

### Tools exposed

| Tool | Purpose |
| ---- | ------- |
| `glean_chat` | Ask a question. Returns `{chat_id, answer, citations, follow_ups, messages}`. Supports `mode`, `chat_id`, and `save`. |
| `glean_list_chats` | List recent saved chats. Returns `[{id, name, updated}, ...]`. |
| `glean_get_chat` | Fetch the full message history of a saved chat by ID. |

### Recommended: run in Docker (no host dependencies)

The repo ships a `Dockerfile` that bundles Python, `requests`, and the
`mcp` SDK, so the MCP host doesn't need anything installed on the host
beyond Docker itself. The container speaks the MCP protocol over stdio,
exactly the same way the local-Python server does.

#### 1. Build the image (once, and after any code change)

```bash
make docker-build
# equivalent to: docker build -t glean-mcp:latest .
```

The build is layer-cached on `requirements.txt`, so subsequent rebuilds
after editing `glean_chat.py` or `glean_mcp_server.py` are very fast.
Use `make docker-rebuild` to force a no-cache rebuild.

#### 2. Smoke-test the container starts cleanly

```bash
make docker-run
```

You should see a Pydantic "Invalid JSON" message followed by `exit=0`.
That's the server starting its stdio loop, rejecting the empty line we
piped in, and exiting cleanly — exactly the expected behaviour.

#### 3. Register it in `mcp.json`

Cursor reads MCP servers from `~/.cursor/mcp.json` (Claude Desktop has
its own `mcp.json`). Add an entry under `mcpServers`. All configuration
— including the Glean session cookie and backend host — is passed
through the `env` block of this definition file. Docker forwards each
var listed in `-e` into the container.

```json
{
  "mcpServers": {
    "glean-chat": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "-e", "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE",
        "-e", "GLEAN_BACKEND_HOST",
        "glean-mcp:latest"
      ],
      "env": {
        "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE": "YOUR_COOKIE_VALUE",
        "GLEAN_BACKEND_HOST": "nutanix-be.glean.com"
      }
    }
  }
}
```

`make mcp-config` prints this snippet (with `YOUR_BACKEND_HOST` as a
placeholder for your tenant's host), pre-filled with the right image tag
and using your `DOCKER` binary. To use a different runtime
(e.g. Podman) or a custom tag:

```bash
make mcp-config DOCKER=podman IMAGE_NAME=glean-mcp IMAGE_TAG=v1
```

After editing `mcp.json`, restart Cursor (or reload its MCP servers) so
the new server is picked up. The first agent tool call will spawn a
fresh container; it exits as soon as the call completes (`--rm` cleans
it up).

#### Forwarding optional env vars

To override defaults from `mcp.json`, list each one under both `args`
(so Docker forwards it) and `env` (so it's set on the spawning shell):

```json
"args": [
  "run", "-i", "--rm",
  "-e", "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE",
  "-e", "GLEAN_BACKEND_HOST",
  "-e", "GLEAN_DEFAULT_MODE",
  "-e", "GLEAN_REQUEST_TIMEOUT",
  "glean-mcp:latest"
],
"env": {
  "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE": "...",
  "GLEAN_BACKEND_HOST": "nutanix-be.glean.com",
  "GLEAN_DEFAULT_MODE": "fast",
  "GLEAN_REQUEST_TIMEOUT": "1800"
}
```

If your Cursor install can't find `docker` on PATH (Cursor's child shell
sometimes has a slim PATH on macOS), use the absolute path:

```json
"command": "/Users/you/.rd/bin/docker"
```

### Alternative: run locally with the host Python interpreter

If you'd rather not use Docker (for example during development of the
server itself), the server is also a plain Python script.

```bash
make deps        # pip install -r requirements.txt
make mcp-run     # run the server over stdio (Ctrl+C to exit)
```

`mcp.json` snippet for the local-Python path (also printable via
`make mcp-config-local`):

```json
{
  "mcpServers": {
    "glean-chat": {
      "command": "python3",
      "args": ["/ABSOLUTE/PATH/TO/glean_mcp_server.py"],
      "env": {
        "OKTA_SAML_HOSTED_LOGIN_SESSION_STORE": "YOUR_COOKIE_VALUE",
        "GLEAN_BACKEND_HOST": "nutanix-be.glean.com"
      }
    }
  }
}
```

### Configuration reference

All variables are read from the process environment, which the MCP host
sets via the `env` block above. Only the cookie is required. With the
Docker setup, each variable you want overridden also needs a matching
`-e VAR_NAME` entry in `args` so Docker forwards it into the container.

| Variable | Required | Default | Purpose |
| -------- | -------- | ------- | ------- |
| `OKTA_SAML_HOSTED_LOGIN_SESSION_STORE` | yes | — | Glean session cookie. Same one the CLI uses. |
| `GLEAN_BACKEND_HOST` | yes | — | Tenant-specific Glean backend host, e.g. `nutanix-be.glean.com`. A full URL is also accepted. Same one the CLI uses. |
| `GLEAN_DEFAULT_MODE` | no | `thinking` | Default agent mode if the caller omits one. |
| `GLEAN_REQUEST_TIMEOUT` | no | `600` | HTTP timeout (seconds). Raise for `deep_research`. |
| `GLEAN_LIST_CHATS_DEFAULT_LIMIT` | no | `20` | Default page size for `glean_list_chats`. |
| `GLEAN_ENV_FILE` | no | `.env` | Fallback `KEY=VALUE` file consulted for the cookie. Local-Python path only — not useful inside the container. |
| `GLEAN_MCP_LOG_LEVEL` | no | `WARNING` | Server log level (logs go to stderr). |

### Example prompts to the agent

Once the server is registered, the agent can call the tools naturally:

- "Use Glean to summarize our DR process for Prism Central."
  → calls `glean_chat(question="...", mode="thinking")`
- "What recent Glean chats do I have?"
  → calls `glean_list_chats(limit=10)`
- "Continue the chat `abc123` and ask about the rollback plan."
  → calls `glean_chat(question="...", chat_id="abc123")`
- "Pull the full transcript of chat `abc123`."
  → calls `glean_get_chat(chat_id="abc123")`

### MCP-server troubleshooting

- **`No okta-saml-hosted-login-session-store cookie found`**
  - The `env` block in `mcp.json` is missing or has an empty value.
  - Docker path: also confirm `-e OKTA_SAML_HOSTED_LOGIN_SESSION_STORE`
    is in `args` so Docker forwards it.
  - Restart the MCP host after editing `mcp.json`.
- **`No Glean backend host configured`**
  - Set `GLEAN_BACKEND_HOST` (e.g. `nutanix-be.glean.com`) in the `env`
    block of `mcp.json`.
  - Docker path: also confirm `-e GLEAN_BACKEND_HOST` is in `args` so
    Docker forwards it.
- **Tool call fails with `401 Unauthorized`**
  - Cookie expired. Refresh it in the Glean web app and update
    `OKTA_SAML_HOSTED_LOGIN_SESSION_STORE` in `mcp.json`.
- **Tool call times out on `deep_research`**
  - Raise `GLEAN_REQUEST_TIMEOUT` (e.g. `"1800"` for 30 minutes) and
    add `"-e", "GLEAN_REQUEST_TIMEOUT"` to `args` if running in Docker.
- **`docker: command not found` from the MCP host**
  - Cursor's shell may not have `docker` on PATH. Use the absolute path
    in `command`, e.g. `/Users/you/.rd/bin/docker`.
- **Server fails with `ModuleNotFoundError: mcp` (local-Python path)**
  - Run `make deps` using the same `python3` interpreter referenced in
    `mcp.json`. Docker path users don't hit this.
- **Code edits don't seem to take effect (Docker path)**
  - Re-run `make docker-build`. The image is a snapshot, not a mount.

## Repository Notes

- `glean_chat.py`: main CLI and API client
- `glean_mcp_server.py`: MCP server wrapping the same client for MCP hosts
- `requirements.txt`: pinned dependencies for the CLI and MCP server
- `Dockerfile` / `.dockerignore`: container image for the MCP server (recommended way to run it)
- `GLEAN_INTERNAL_SEARCH_SKILL.md`: usage guidance for internal-search workflows
- `glean-fast-vs-thinking-investigator.js`: browser-console helper for investigating request differences
- `FAST-VS-THINKING-INVESTIGATION.md`: notes from mode-toggle investigation

## Use as a Cursor Skill

`GLEAN_INTERNAL_SEARCH_SKILL.md` is the project skill definition content. To install it in Cursor, place it in a `SKILL.md` file inside a skill directory.

Choose one location:

- Personal skill (available in all projects):

```bash
mkdir -p ~/.cursor/skills/glean-internal-search
cp GLEAN_INTERNAL_SEARCH_SKILL.md ~/.cursor/skills/glean-internal-search/SKILL.md
```

- Project skill (shared in this repository):

```bash
mkdir -p .cursor/skills/glean-internal-search
cp GLEAN_INTERNAL_SEARCH_SKILL.md .cursor/skills/glean-internal-search/SKILL.md
```

After copying, start a new Cursor agent/chat so the skill is picked up from `SKILL.md`.

## Troubleshooting

- **`No okta-saml-hosted-login-session-store cookie found`**
  - Set `OKTA_SAML_HOSTED_LOGIN_SESSION_STORE` in env or `.env`, or pass `--okta-session-store`.

- **`No Glean backend host configured`**
  - Set `GLEAN_BACKEND_HOST` (e.g. `nutanix-be.glean.com`) in env or `.env`, or pass `--backend-host`.

- **`Request failed` errors**
  - Verify cookie is still valid (session may have expired).
  - Confirm network access to your configured Glean backend.
  - If you see HTTP `401 Unauthorized`, refresh/update `OKTA_SAML_HOSTED_LOGIN_SESSION_STORE` and retry.

- **`glean-chat: command not found`**
  - Ensure `~/.local/bin` is on your `PATH`, or run with `python3 glean_chat.py`.

## Security

- Treat the session cookie like a password.
- Do not commit `.env` files with real credentials.
