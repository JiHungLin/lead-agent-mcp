"""Entry point — starts MCP SSE server and web UI concurrently."""

import argparse
import asyncio
from pathlib import Path

import uvicorn

from .store import Store
from .workspace import Workspace
from . import mcp_server, web_ui


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Lead Agent MCP Server — design alignment oracle"
    )
    parser.add_argument(
        "--workspace", required=True, type=Path,
        help="Workspace folder to serve (design docs / project repo)",
    )
    parser.add_argument(
        "--name", default="lead-agent",
        help="MCP server name visible to connecting agents (default: lead-agent)",
    )
    parser.add_argument(
        "--description", default="Design alignment oracle",
        help="MCP server description (default: 'Design alignment oracle')",
    )
    parser.add_argument(
        "--data", type=Path, default=Path(".data"),
        help="Folder to store the SQLite DB (default: .data/)",
    )
    parser.add_argument(
        "--host", default="0.0.0.0",
        help="Host to bind MCP server (default: 0.0.0.0 — accessible on LAN)",
    )
    parser.add_argument(
        "--mcp-port", type=int, default=8765,
        help="Port for MCP SSE endpoint — agents connect here",
    )
    parser.add_argument(
        "--ui-port", type=int, default=8080,
        help="Port for web UI — lead review, localhost only",
    )
    args = parser.parse_args()

    workspace_path = args.workspace.resolve()
    if not workspace_path.exists():
        raise SystemExit(f"Workspace not found: {workspace_path}")

    args.data.mkdir(parents=True, exist_ok=True)

    store = Store(args.data / "lead_agent.db")
    workspace = Workspace(workspace_path)

    mcp = mcp_server.init(store, workspace, name=args.name, description=args.description)
    web_ui.init(store, title=args.name)

    print("─" * 56)
    print(f"  {args.name}")
    print("─" * 56)
    print(f"  Workspace : {workspace_path}")
    print(f"  MCP (SSE) : http://{args.host}:{args.mcp_port}/sse")
    print(f"  Web UI    : http://localhost:{args.ui_port}/")
    print("─" * 56)
    print()
    print("Claude Code config for team members:")
    print(f'  "url": "http://<your-ip>:{args.mcp_port}/sse"')
    print()

    asyncio.run(_serve(
        mcp_app=mcp.sse_app(),
        ui_app=web_ui.app,
        mcp_host=args.host,
        mcp_port=args.mcp_port,
        ui_port=args.ui_port,
    ))


async def _serve(mcp_app, ui_app, mcp_host: str, mcp_port: int, ui_port: int) -> None:
    mcp_cfg = uvicorn.Config(mcp_app, host=mcp_host, port=mcp_port, log_level="warning")
    ui_cfg  = uvicorn.Config(ui_app,  host="127.0.0.1", port=ui_port,  log_level="warning")
    await asyncio.gather(
        uvicorn.Server(mcp_cfg).serve(),
        uvicorn.Server(ui_cfg).serve(),
    )
