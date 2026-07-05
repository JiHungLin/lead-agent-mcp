"""FastAPI web UI for the lead to review pending questions."""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from .store import Store

_store: Store | None = None
_title: str = "Lead Agent"

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

app = FastAPI(title="Lead Agent — Design Alignment")


def init(store: Store, title: str = "Lead Agent") -> None:
    global _store, _title
    _store = store
    _title = title


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return TEMPLATES.TemplateResponse("dashboard.html", {
        "request": request,
        "site_title": _title,
        "pending": _store.list_questions(status="pending"),
        "recent": _store.list_questions(status="answered")[:15],
    })


@app.get("/question/{qid}", response_class=HTMLResponse)
def question_detail(request: Request, qid: str):
    q = _store.get_question(qid)
    if not q:
        return HTMLResponse("Not found", status_code=404)
    return TEMPLATES.TemplateResponse("question.html", {
        "request": request,
        "site_title": _title,
        "q": q,
    })


@app.post("/question/{qid}/answer")
def submit_answer(
    qid: str,
    answer: Annotated[str, Form()],
    save_as_decision: Annotated[str, Form()] = "",
    decision_topic: Annotated[str, Form()] = "",
):
    _store.answer_question(
        qid,
        answer,
        save_as_decision=bool(save_as_decision),
        topic=decision_topic,
    )
    return RedirectResponse("/", status_code=303)


@app.get("/decisions", response_class=HTMLResponse)
def decisions_page(request: Request):
    return TEMPLATES.TemplateResponse("decisions.html", {
        "request": request,
        "site_title": _title,
        "decisions": _store.list_decisions(),
    })


@app.post("/decisions")
def add_decision(
    topic: Annotated[str, Form()],
    decision: Annotated[str, Form()],
    rationale: Annotated[str, Form()] = "",
):
    _store.create_decision(topic=topic, decision=decision, rationale=rationale)
    return RedirectResponse("/decisions", status_code=303)
