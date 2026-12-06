
from pathlib import Path
import json
import random
import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent.parent


def find_file(filename, folders):
    for folder in folders:
        path = folder / filename
        if path.is_file():
            return path
    return None


def find_folder(name):
    for path in [
        BASE / "app" / name,
        BASE / "app" / "app" / name,
        BASE / name,
    ]:
        if path.is_dir():
            return path
    return None


STATIC = find_folder("static")
TEMPLATES = find_folder("templates")

if STATIC is None:
    raise RuntimeError("Static folder is missing")

app = FastAPI(title="SAKTHI AI")

app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

DATA_FOLDERS = [
    BASE,
    STATIC,
    BASE / "app",
    BASE / "app" / "app",
]

def load_data(filename):
    path = find_file(filename, DATA_FOLDERS)
    if path is None:
        raise RuntimeError(f"Missing data file: {filename}")
    with path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)
    if isinstance(data, dict):
        for key in ("lessons", "questions", "data"):
            if isinstance(data.get(key), list):
                return data[key]
    if not isinstance(data, list):
        raise RuntimeError(f"Invalid data format: {filename}")
    return data


LESSONS = load_data("lessons.json")
CODING = load_data("coding_sheet.json")
APTITUDE = load_data("aptitude.json")

DB = BASE / "sakthi.db"


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS completed_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_key TEXT UNIQUE NOT NULL,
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


class QuizSubmission(BaseModel):
    answers: dict
    category: str = "All"
    level: str = "All"


def html_file(*names):
    folders = []
    if TEMPLATES:
        folders.append(TEMPLATES)
    folders.extend([BASE, BASE / "app", BASE / "app" / "app"])

    for name in names:
        path = find_file(name, folders)
        if path:
            return HTMLResponse(path.read_text(encoding="utf-8-sig"))

    raise HTTPException(404, "Page file not found")


@app.get("/", response_class=HTMLResponse)
def home():
    return html_file("login.html", "index.html")


@app.get("/login", response_class=HTMLResponse)
def login():
    return html_file("login.html")


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return html_file("index.html")


@app.get("/health")
@app.get("/api/health")
def health():
    return {
        "status": "running",
        "app": "SAKTHI AI"
    }


@app.get("/api/status")
def status():
    return {
        "app": "SAKTHI AI",
        "status": "running",
        "static_folder_found": STATIC.is_dir(),
        "templates_folder_found": TEMPLATES is not None,
        "lessons_loaded": len(LESSONS),
        "coding_questions_loaded": len(CODING),
        "aptitude_questions_loaded": len(APTITUDE),
        "login_page_found": find_file(
            "login.html",
            [TEMPLATES, BASE, BASE / "app", BASE / "app" / "app"]
            if TEMPLATES else [BASE, BASE / "app", BASE / "app" / "app"]
        ) is not None
    }


@app.get("/api/lessons")
def get_lessons():
    return {"lessons": LESSONS}


@app.get("/api/coding")
def get_coding(topic: str = "All", search: str = ""):
    questions = CODING

    if topic != "All":
        questions = [
            q for q in questions
            if str(q.get("topic", "")).lower() == topic.lower()
        ]

    if search:
        questions = [
            q for q in questions
            if search.lower() in json.dumps(q, ensure_ascii=False).lower()
        ]

    return {"questions": questions}


@app.get("/api/aptitude")
def get_aptitude(
    category: str = "All",
    level: str = "All",
    limit: int = 15
):
    questions = APTITUDE

    if category != "All":
        questions = [
            q for q in questions
            if q.get("category") == category
        ]

    if level != "All":
        questions = [
            q for q in questions
            if q.get("level", q.get("difficulty", "")) == level
        ]

    questions = list(questions)
    random.shuffle(questions)
    questions = questions[:max(1, min(limit, 40))]

    return {
        "questions": [
            {k: v for k, v in q.items() if k != "answer"}
            for q in questions
        ]
    }


@app.post("/api/aptitude/submit")
def submit_quiz(payload: QuizSubmission):
    pool = [
        q for q in APTITUDE
        if (payload.category == "All" or q.get("category") == payload.category)
        and (
            payload.level == "All"
            or q.get("level", q.get("difficulty", "")) == payload.level
        )
    ]

    selected = payload.answers
    answered = [
        q for q in pool
        if str(q.get("id")) in selected
    ]

    if not answered:
        raise HTTPException(400, "No answers submitted")

    score = 0
    for q in answered:
        answer = selected[str(q.get("id"))]
        correct = q.get("answer")
        if str(answer) == str(correct):
            score += 1

    with connect() as db:
        db.execute(
            "INSERT INTO quiz_attempts(topic, score, total) VALUES (?, ?, ?)",
            (payload.category, score, len(answered))
        )

    return {
        "score": score,
        "total": len(answered),
        "percentage": round(score / len(answered) * 100, 1)
    }


@app.post("/api/coding/{qid}/complete")
def complete_coding(qid: int):
    question = next(
        (q for q in CODING if str(q.get("id")) == str(qid)),
        None
    )

    if question is None:
        raise HTTPException(404, "Question not found")

    with connect() as db:
        db.execute(
            """
            INSERT OR IGNORE INTO completed_activities
            (activity_key, activity_name)
            VALUES (?, ?)
            """,
            (f"coding:{qid}", question.get("title", f"Question {qid}"))
        )

    return {"ok": True}


@app.get("/api/progress")
def progress():
    with connect() as db:
        completed = [
            dict(row) for row in db.execute(
                "SELECT * FROM completed_activities ORDER BY id DESC"
            ).fetchall()
        ]

        attempts = [
            dict(row) for row in db.execute(
                "SELECT * FROM quiz_attempts ORDER BY id DESC LIMIT 10"
            ).fetchall()
        ]

    return {
        "completed": completed,
        "attempts": attempts
    }


@app.get("/api/summary")
def summary():
    return {
        "lessons": len(LESSONS),
        "coding": len(CODING),
        "aptitude": len(APTITUDE)
    }
