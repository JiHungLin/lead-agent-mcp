"""SQLite-backed store for questions and standing decisions."""

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class Question:
    id: str
    from_agent: str
    question: str
    context: str
    status: str          # pending | answered
    answer: Optional[str]
    created_at: str
    answered_at: Optional[str]


@dataclass
class Decision:
    id: str
    topic: str
    decision: str
    rationale: str
    source: str          # manual | from_question
    created_at: str


class Store:
    def __init__(self, db_path: Path) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init()

    def _init(self) -> None:
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS questions (
                id          TEXT PRIMARY KEY,
                from_agent  TEXT NOT NULL,
                question    TEXT NOT NULL,
                context     TEXT DEFAULT '',
                status      TEXT DEFAULT 'pending',
                answer      TEXT,
                created_at  TEXT NOT NULL,
                answered_at TEXT
            );
            CREATE TABLE IF NOT EXISTS decisions (
                id          TEXT PRIMARY KEY,
                topic       TEXT NOT NULL,
                decision    TEXT NOT NULL,
                rationale   TEXT DEFAULT '',
                source      TEXT DEFAULT 'manual',
                created_at  TEXT NOT NULL
            );
        """)

    # ── Questions ────────────────────────────────────────────────────────

    def create_question(self, from_agent: str, question: str, context: str) -> Question:
        q = Question(
            id=uuid.uuid4().hex[:8],
            from_agent=from_agent,
            question=question,
            context=context,
            status="pending",
            answer=None,
            created_at=_now(),
            answered_at=None,
        )
        self._conn.execute(
            "INSERT INTO questions VALUES (?,?,?,?,?,?,?,?)",
            (q.id, q.from_agent, q.question, q.context, q.status, q.answer, q.created_at, q.answered_at),
        )
        self._conn.commit()
        return q

    def get_question(self, qid: str) -> Optional[Question]:
        row = self._conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
        return _row_to_question(row) if row else None

    def list_questions(self, status: Optional[str] = None) -> list[Question]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM questions WHERE status=? ORDER BY created_at DESC", (status,)
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM questions ORDER BY created_at DESC"
            ).fetchall()
        return [_row_to_question(r) for r in rows]

    def answer_question(
        self,
        qid: str,
        answer: str,
        save_as_decision: bool = False,
        topic: str = "",
    ) -> bool:
        cur = self._conn.execute(
            "UPDATE questions SET status='answered', answer=?, answered_at=? WHERE id=?",
            (answer, _now(), qid),
        )
        self._conn.commit()
        if cur.rowcount == 0:
            return False
        if save_as_decision:
            q = self.get_question(qid)
            self.create_decision(
                topic=topic or q.question[:80],
                decision=answer,
                rationale=f"Answered question from {q.from_agent}",
                source="from_question",
            )
        return True

    # ── Decisions ────────────────────────────────────────────────────────

    def create_decision(
        self, topic: str, decision: str, rationale: str = "", source: str = "manual"
    ) -> Decision:
        d = Decision(
            id=uuid.uuid4().hex[:8],
            topic=topic,
            decision=decision,
            rationale=rationale,
            source=source,
            created_at=_now(),
        )
        self._conn.execute(
            "INSERT INTO decisions VALUES (?,?,?,?,?,?)",
            (d.id, d.topic, d.decision, d.rationale, d.source, d.created_at),
        )
        self._conn.commit()
        return d

    def list_decisions(self) -> list[Decision]:
        rows = self._conn.execute(
            "SELECT * FROM decisions ORDER BY created_at DESC"
        ).fetchall()
        return [_row_to_decision(r) for r in rows]

    def match_decision(self, question: str) -> Optional[Decision]:
        """Keyword-match incoming question against stored decision topics."""
        words = {w.lower() for w in question.split() if len(w) > 2}
        if not words:
            return None
        rows = self._conn.execute(
            "SELECT * FROM decisions ORDER BY created_at DESC"
        ).fetchall()
        best: Optional[Decision] = None
        best_score = 0
        for row in rows:
            d = _row_to_decision(row)
            topic_words = {w.lower() for w in d.topic.split() if len(w) > 2}
            score = len(words & topic_words)
            if score > best_score:
                best_score, best = score, d
        return best if best_score >= 2 else None


# ── helpers ──────────────────────────────────────────────────────────────

def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _row_to_question(row: sqlite3.Row) -> Question:
    return Question(*tuple(row))


def _row_to_decision(row: sqlite3.Row) -> Decision:
    return Decision(*tuple(row))
