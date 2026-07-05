# CLAUDE.md

**Lead Agent MCP Server** — design alignment oracle for distributed agent teams.

## Purpose

Lets each developer's Claude Code agent query the project lead for design decisions.
- MCP SSE port (default 8765) — agents connect here
- Web UI port (default 8080) — lead reviews and answers pending questions

## Install & Run

```bash
pip install -e .
lead-agent --workspace /path/to/design-docs \
           --name "my-project-lead" \
           --mcp-port 8765 \
           --ui-port 8080
```

## Team agent config

Add to each developer's `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "lead-agent": {
      "url": "http://<lead-ip>:8765/sse"
    }
  }
}
```

## Components

| File | Responsibility |
|------|----------------|
| `lead_agent/store.py` | SQLite — questions & decisions |
| `lead_agent/workspace.py` | Reads and searches workspace files |
| `lead_agent/mcp_server.py` | MCP tools (FastMCP, factory pattern) |
| `lead_agent/web_ui.py` | Human review UI (FastAPI) |
| `lead_agent/main.py` | Entry point — runs both servers |

## MCP Tools (exposed to agents)

- `ask_lead(question, context, from_agent)` — query a design decision
- `check_answer(question_id)` — poll a pending answer
- `list_workspace_docs()` / `read_workspace_doc(path)` / `search_workspace(query)`
- `list_decisions()` — all standing decisions

## Collaboration

- `main` branch controlled by repo owner — no direct push
- Branch naming: `{name}/{type}_{description}`
- Push → open PR for review
