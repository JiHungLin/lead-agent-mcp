"""MCP tools exposed to team agents."""

import json
from mcp.server.fastmcp import FastMCP

from .store import Store
from .workspace import Workspace

_store: Store | None = None
_workspace: Workspace | None = None
_mcp: FastMCP | None = None


def init(store: Store, workspace: Workspace, name: str, description: str) -> FastMCP:
    """Create and configure the MCP server. Must be called before sse_app()."""
    global _store, _workspace, _mcp
    _store = store
    _workspace = workspace
    _mcp = FastMCP(name, description=description)
    _register_tools(_mcp)
    return _mcp


def _register_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    def ask_lead(question: str, context: str = "", from_agent: str = "unknown") -> str:
        """Ask the project lead a design or architecture question.

        Returns an immediate answer if a matching standing decision exists.
        Otherwise queues the question for human review and returns a question_id
        — call check_answer(question_id) to poll until status becomes 'answered'.
        Stop work on the blocked decision until you receive the answer.
        """
        match = _store.match_decision(question)
        if match:
            return json.dumps({
                "status": "answered",
                "source": "decision",
                "decision_id": match.id,
                "topic": match.topic,
                "answer": match.decision,
                "rationale": match.rationale,
            })
        q = _store.create_question(from_agent=from_agent, question=question, context=context)
        return json.dumps({
            "status": "pending",
            "question_id": q.id,
            "message": "Queued for lead review. Call check_answer(question_id) to poll.",
        })

    @mcp.tool()
    def check_answer(question_id: str) -> str:
        """Poll for the answer to a pending question returned by ask_lead."""
        q = _store.get_question(question_id)
        if not q:
            return json.dumps({"status": "not_found"})
        if q.status == "answered":
            return json.dumps({"status": "answered", "answer": q.answer})
        return json.dumps({"status": "pending"})

    @mcp.tool()
    def list_workspace_docs() -> str:
        """List all files available in the lead's workspace."""
        return json.dumps(_workspace.list_docs())

    @mcp.tool()
    def read_workspace_doc(path: str) -> str:
        """Read a file from the lead's workspace by its relative path."""
        content = _workspace.read_doc(path)
        if content is None:
            return json.dumps({"error": f"Not found or not readable: {path}"})
        return content

    @mcp.tool()
    def search_workspace(query: str) -> str:
        """Full-text search across workspace files. Returns snippets from top matches."""
        return json.dumps(_workspace.search(query))

    @mcp.tool()
    def list_decisions() -> str:
        """List all standing design decisions recorded by the lead."""
        return json.dumps([
            {
                "id": d.id,
                "topic": d.topic,
                "decision": d.decision,
                "rationale": d.rationale,
                "source": d.source,
                "created_at": d.created_at,
            }
            for d in _store.list_decisions()
        ])
