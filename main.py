
from pathlib import Path
import json
import sqlite3
import random

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent.parent
STATIC = BASE / "app" / "static"
TEMPLATES = BASE / "app" / "templates"
DB = BASE / "sakthi.db"

app = FastAPI(
    title="SAKTHI AI | Placement Preparation",
    version="2.1.0",
    description="Free placement preparation platform"
)

app.mount("/static", StaticFiles(directory=STATIC), name="static")


def load(name):
    return json.loads((STATIC / name).read_text(encoding="utf-8"))


LESSONS = load("lessons.json")
CODING = load("coding_sheet.json")
APTITUDE = load("aptitude.json")


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS completed_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_key TEXT NOT NULL UNIQUE,
                activity_name TEXT NOT NULL,
                completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


init_db()


class Answers(BaseModel):
    answers: dict
    category: str = "All"
    level: str = "All"


# LOGIN PAGE
@app.get("/", response_class=HTMLResponse)
def login_page():
    return (TEMPLATES / "login.html").read_text(encoding="utf-8")


# DASHBOARD PAGE
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return (TEMPLATES / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": "SAKTHI AI",
        "mode": "free offline"
    }


@app.get("/api/summary")
def summary():
    with connect() as db:
        done = db.execute(
            "SELECT COUNT(*) n FROM completed_activities"
        ).fetchone()["n"]

        attempts = db.execute(
            "SELECT COUNT(*) n FROM quiz_attempts"
        ).fetchone()["n"]

        rows = db.execute(
            "SELECT score,total FROM quiz_attempts WHERE total>0"
        ).fetchall()

    avg = round(
        sum(r["score"] / r["total"] * 100 for r in rows) / len(rows), 1
    ) if rows else 0

    return {
        "lessons": len(LESSONS),
        "coding": len(CODING),
        "aptitude": len(APTITUDE),
        "completed": done,
        "attempts": attempts,
        "average": avg
    }


@app.get("/api/lessons")
def subjects():
    return {
        "subjects": sorted(set(x["subject"] for x in LESSONS)),
        "lessons": LESSONS
    }


@app.get("/api/coding")
def coding(topic: str = "All", search: str = ""):
    data = CODING

    if topic != "All":
        data = [
            x for x in data
            if x["topic"].lower() == topic.lower()
        ]

    if search:
        data = [
            x for x in data
            if search.lower() in x["title"].lower()
            or search.lower() in x["topic"].lower()
        ]

    return {
        "topics": sorted(set(x["topic"] for x in CODING)),
        "questions": data
    }


@app.post("/api/coding/{qid}/complete")
def coding_done(qid: int):
    q = next((x for x in CODING if x["id"] == qid), None)

    if not q:
        raise HTTPException(404, "Question not found")

    with connect() as db:
        db.execute(
            """
            INSERT OR IGNORE INTO completed_activities
            (activity_key, activity_name)
            VALUES (?, ?)
            """,
            (f"coding:{qid}", q["title"])
        )

    return {"ok": True}


@app.get("/api/aptitude")
def aptitude(
    category: str = "All",
    level: str = "All",
    limit: int = 15
):
    data = APTITUDE

    if category != "All":
        data = [q for q in data if q["category"] == category]

    if level != "All":
        data = [q for q in data if q["level"] == level]

    random.shuffle(data)
    data = data[:max(1, min(limit, 40))]

    return {
        "questions": [
            {k: v for k, v in q.items() if k != "answer"}
            for q in data
        ]
    }


@app.post("/api/aptitude/submit")
def submit(payload: Answers):
    selected = payload.answers

    pool = [
        q for q in APTITUDE
        if (payload.category == "All" or q["category"] == payload.category)
        and (payload.level == "All" or q["level"] == payload.level)
    ]

    qs = [
        q for q in pool
        if str(q["id"]) in selected
    ]

    if not qs:
        raise HTTPException(400, "No quiz answers received")

    score = sum(
        1 for q in qs
        if type(selected[str(q["id"])]) is int
        and selected[str(q["id"])] == q["answer"]
    )

    details = [
        {
            "id": q["id"],
            "correct": (
                type(selected[str(q["id"])]) is int
                and selected[str(q["id"])] == q["answer"]
            ),
            "correct_answer": q["options"][q["answer"]],
            "explanation": q["explanation"],
            "question": q["question"]
        }
        for q in qs
    ]

    with connect() as db:
        db.execute(
            """
            INSERT INTO quiz_attempts(topic, score, total)
            VALUES (?, ?, ?)
            """,
            (
                payload.category + " / " + payload.level,
                score,
                len(qs)
            )
        )

    return {
        "score": score,
        "total": len(qs),
        "percentage": round(score / len(qs) * 100, 1),
        "details": details
    }


@app.get("/api/progress")
def progress():
    with connect() as db:
        done = [
            dict(x) for x in db.execute(
                """
                SELECT activity_name, completed_at
                FROM completed_activities
                ORDER BY id DESC
                """
            )
        ]

        attempts = [
            dict(x) for x in db.execute(
                """
                SELECT topic, score, total, attempted_at
                FROM quiz_attempts
                ORDER BY id DESC LIMIT 10
                """
            )
        ]

    return {
        "completed": done,
        "attempts": attempts
    }
