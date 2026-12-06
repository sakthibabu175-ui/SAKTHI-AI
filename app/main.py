
from pathlib import Path
import json
import random
import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

BASE = Path(__file__).resolve().parent.parent

def find_folder(name):
    possible_paths = [
        BASE / "app" / name,
        BASE / "app" / "app" / name,
        BASE / name,
    ]

    for path in possible_paths:
        if path.is_dir():
            return path

    raise FileNotFoundError(
        f"Cannot find the {name} folder in the project."
    )


STATIC = find_folder("static")
TEMPLATES = find_folder("templates")
DB = BASE / "sakthi.db"


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="SAKTHI AI | Programming and Placement Preparation",
    version="3.0.0",
    description="Free programming and placement preparation platform"
)

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC)),
    name="static"
)


# --------------------------------------------------
# ORIGINAL DATA FILE LOADER
# --------------------------------------------------

def load_data(filename):
    possible_paths = [
        BASE / filename,
        STATIC / filename,
        BASE / "app" / filename,
        BASE / "app" / "app" / filename,
    ]

    for file_path in possible_paths:
        if file_path.is_file():
            try:
                with file_path.open("r", encoding="utf-8-sig") as file:
                    data = json.load(file)

                if isinstance(data, dict):
                    for key in ("lessons", "questions", "data"):
                        if isinstance(data.get(key), list):
                            return data[key]

                if isinstance(data, list):
                    return data

                raise ValueError(
                    f"{filename} must contain a JSON list."
                )

            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON in {file_path}: {error}"
                ) from error

    raise FileNotFoundError(
        f"Original data file not found: {filename}"
    )


# Load your original question banks.
LESSONS = load_data("lessons.json")
CODING = load_data("coding_sheet.json")
APTITUDE = load_data("aptitude.json")


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def connect():
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    return connection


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


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class Answers(BaseModel):
    answers: dict
    category: str = "All"
    level: str = "All"


# --------------------------------------------------
# WEB PAGES
# --------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def login_page():
    file_path = TEMPLATES / "login.html"

    if not file_path.is_file():
        raise HTTPException(404, "Login page not found")

    return file_path.read_text(encoding="utf-8")


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    file_path = TEMPLATES / "index.html"

    if not file_path.is_file():
        raise HTTPException(404, "Dashboard page not found")

    return file_path.read_text(encoding="utf-8")


# --------------------------------------------------
# HEALTH AND DATA COUNTS
# --------------------------------------------------

@app.get("/health")
@app.get("/api/health")
def health():
    return {
        "status": "running",
        "app": "SAKTHI AI",
        "lessons": len(LESSONS),
        "coding_questions": len(CODING),
        "aptitude_questions": len(APTITUDE),
        "static_folder_found": STATIC.is_dir(),
        "templates_folder_found": TEMPLATES.is_dir()
    }


@app.get("/api/status")
def status():
    return {
        "app": "SAKTHI AI",
        "status": "running",
        "static_folder_found": STATIC.is_dir(),
        "templates_folder_found": TEMPLATES.is_dir(),
        "lessons_loaded": len(LESSONS),
        "coding_questions_loaded": len(CODING),
        "aptitude_questions_loaded": len(APTITUDE)
    }


@app.get("/api/summary")
def summary():
    with connect() as db:
        completed = db.execute(
            "SELECT COUNT(*) AS n FROM completed_activities"
        ).fetchone()["n"]

        attempts = db.execute(
            "SELECT COUNT(*) AS n FROM quiz_attempts"
        ).fetchone()["n"]

        scores = db.execute(
            "SELECT score, total FROM quiz_attempts WHERE total > 0"
        ).fetchall()

    average = (
        round(
            sum(row["score"] / row["total"] * 100 for row in scores)
            / len(scores),
            1
        )
        if scores else 0
    )

    return {
        "lessons": len(LESSONS),
        "coding": len(CODING),
        "aptitude": len(APTITUDE),
        "completed": completed,
        "attempts": attempts,
        "average": average
    }


# --------------------------------------------------
# LESSONS
# --------------------------------------------------

@app.get("/api/lessons")
def get_lessons():
    subjects = sorted({
        item.get("subject", "General")
        for item in LESSONS
    })

    return {
        "subjects": subjects,
        "lessons": LESSONS
    }


# --------------------------------------------------
# CODING PRACTICE
# --------------------------------------------------

@app.get("/api/coding")
def get_coding(topic: str = "All", search: str = ""):
    questions = CODING

    if topic != "All":
        questions = [
            item for item in questions
            if item.get("topic", "").lower() == topic.lower()
        ]

    if search:
        questions = [
            item for item in questions
            if search.lower() in item.get("title", "").lower()
            or search.lower() in item.get("topic", "").lower()
        ]

    topics = sorted({
        item.get("topic", "General")
        for item in CODING
    })

    return {
        "topics": topics,
        "questions": questions
    }


@app.post("/api/coding/{qid}/complete")
def complete_coding(qid: int):
    question = next(
        (
            item for item in CODING
            if item.get("id") == qid
        ),
        None
    )

    if question is None:
        raise HTTPException(404, "Coding question not found")

    with connect() as db:
        db.execute(
            """
            INSERT OR IGNORE INTO completed_activities
            (activity_key, activity_name)
            VALUES (?, ?)
            """,
            (
                f"coding:{qid}",
                question.get("title", f"Question {qid}")
            )
        )

    return {"ok": True, "message": "Activity completed"}


# --------------------------------------------------
# APTITUDE TESTS
# --------------------------------------------------

@app.get("/api/aptitude")
def get_aptitude(
    category: str = "All",
    level: str = "All",
    limit: int = 15
):
    questions = APTITUDE

    if category != "All":
        questions = [
            item for item in questions
            if item.get("category") == category
        ]

    if level != "All":
        questions = [
            item for item in questions
            if item.get("level") == level
        ]

    questions = list(questions)
    random.shuffle(questions)
    questions = questions[:max(1, min(limit, 40))]

    public_questions = [
        {
            key: value
            for key, value in item.items()
            if key != "answer"
        }
        for item in questions
    ]

    return {"questions": public_questions}


@app.post("/api/aptitude/submit")
def submit_aptitude(payload: Answers):
    selected = payload.answers

    pool = [
        item for item in APTITUDE
        if (
            payload.category == "All"
            or item.get("category") == payload.category
        )
        and (
            payload.level == "All"
            or item.get("level") == payload.level
        )
    ]

    answered = [
        item for item in pool
        if str(item.get("id")) in selected
    ]

    if not answered:
        raise HTTPException(400, "No quiz answers received")

    score = sum(
        1 for item in answered
        if (
            type(selected[str(item["id"])]) is int
            and selected[str(item["id"])] == item["answer"]
        )
    )

    details = []

    for item in answered:
        answer = selected[str(item["id"])]
        correct = (
            type(answer) is int
            and answer == item["answer"]
        )

        options = item.get("options", [])
        correct_index = item.get("answer")

        details.append({
            "id": item.get("id"),
            "question": item.get("question", ""),
            "correct": correct,
            "correct_answer": (
                options[correct_index]
                if isinstance(correct_index, int)
                and 0 <= correct_index < len(options)
                else ""
            ),
            "explanation": item.get("explanation", "")
        })

    with connect() as db:
        db.execute(
            """
            INSERT INTO quiz_attempts(topic, score, total)
            VALUES (?, ?, ?)
            """,
            (
                payload.category + " / " + payload.level,
                score,
                len(answered)
            )
        )

    return {
        "score": score,
        "total": len(answered),
        "percentage": round(score / len(answered) * 100, 1),
        "details": details
    }


# --------------------------------------------------
# PROGRESS
# --------------------------------------------------

@app.get("/api/progress")
def get_progress():
    with connect() as db:
        completed = [
            dict(row)
            for row in db.execute(
                """
                SELECT activity_name, completed_at
                FROM completed_activities
                ORDER BY id DESC
                """
            ).fetchall()
        ]

        attempts = [
            dict(row)
            for row in db.execute(
                """
                SELECT topic, score, total, attempted_at
                FROM quiz_attempts
                ORDER BY id DESC
                LIMIT 10
                """
            ).fetchall()
        ]

    return {
        "completed": completed,
        "attempts": attempts
    }
