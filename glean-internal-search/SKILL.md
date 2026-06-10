---
name: glean-internal-search
description: Query internal company documents through a local glean-chat command wrapper for Glean Enterprise Search. Use when the user asks for information that likely lives in company docs, wikis, tickets, or internal knowledge bases. If requests start returning 401 responses, ask the user to refresh/update the session cookie before retrying.
---

# Glean Internal Search Skill

## Purpose

Use this skill to retrieve answers from internal company knowledge using `glean-chat`. Glean DOT NOT HAVE ACCESS TO SOURCE CODE OR SOURCEGRAPH!
If you want to investigate a topic in more detail, use `glean-chat` multiple times.

## When To Use

Use this skill when the user asks about:
- Internal docs, runbooks, RFCs, policies, product decisions, or team processes
- "What does our company/documentation say about X?"
- Questions where web search is insufficient and internal context is required

## Prerequisites

- The command `glean-chat` is installed (symlinked to `glean_chat.py`).
- Authentication cookie is available via one of:
  - `--okta-session-store TOKEN`
  - `OKTA_SAML_HOSTED_LOGIN_SESSION_STORE` environment variable
  - `.env` file in working directory (or pass `--env-file`)

If auth is missing, ask the user to provide/login-refresh the cookie. Never echo secret values in chat output.

## Default Execution Pattern

Prefer non-streaming JSON for machine-readable output:

```bash
glean-chat --no-stream --json "USER_QUESTION"
```

This returns structured output that is easier to parse than streaming text.

## Mode Selection

Use `--mode` deliberately:
- `thinking` (default): best general mode for most internal knowledge questions
- `fast`: simple factual lookups where speed matters
- `auto`: let Glean choose based on complexity
- `deep_research`: long-form, multi-source report; can take much longer
- `gpt_no_web`: keep answers grounded to company knowledge only

Examples:

```bash
glean-chat --mode thinking --no-stream --json "Summarize our DR process for Prism Central."
glean-chat --mode fast --no-stream --json "Where is the PTO policy documented?"
glean-chat --mode gpt_no_web --no-stream --json "What does our internal SRE onboarding checklist include?"
```

## Follow-Up And Conversation Continuity

Use chat IDs to continue context:

1. List recent chats:
```bash
glean-chat --list-chats --json
```

2. Continue an existing thread:
```bash
glean-chat --chat-id CHAT_ID --no-stream --json "Follow-up question"
```

3. Optionally save chat only when the user asks:
```bash
glean-chat --save --no-stream --json "Question to store in Glean history"
```

## Agent Workflow

1. Detect that internal knowledge is needed.
2. Choose mode (`thinking` unless a different mode is clearly better).
3. Run `glean-chat` with `--no-stream --json`.
4. Extract the assistant answer text and any cited sources.
5. If the answer is incomplete, ask a focused follow-up using `--chat-id`.
6. Return a concise synthesis to the user, explicitly labeling uncertain points.

## Failure Handling

- If request fails due to missing cookie: ask for refreshed auth setup.
- If request returns HTTP 401 Unauthorized: session cookie is expired/invalid; ask user to refresh/update the cookie and retry.
- If HTTP/API request fails: report the error briefly and retry once with same mode.
- If output is low quality: retry with `--mode thinking` (or `deep_research` for complex analysis).

## Notes

- Glean is an enterprise search/work AI platform that retrieves permission-aware internal knowledge.
- Prefer internal grounding for company-specific questions; do not substitute public web guesses when internal answers are expected.
- If you want to investigate a topic in more detail, use `glean-chat` multiple times.
- Use deep research mode for complex analysis. This can take several minutes to complete.
