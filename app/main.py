
from pathlib import Path
import json
import sqlite3

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent.parent

def find_folder(name):
    possible = [
        BASE_DIR / "app" / name,
        BASE_DIR / "app" / "app" / name,
        BASE_DIR / name,
    ]
    for folder in possible:
        if folder.is_dir():
            return folder
    return None

STATIC_DIR = find_folder("static")
TEMPLATES_DIR = find_folder("templates")

app = FastAPI(title="SAKTHI AI")

if STATIC_DIR is not None:
    app.mount(
        "/static",
        StaticFiles(directory=str(STATIC_DIR)),
        name="static"
    )

templates = (
    Jinja2Templates(directory=str(TEMPLATES_DIR))
    if TEMPLATES_DIR else None
)

@app.get("/health")
def health():
    return {"status": "running", "app": "SAKTHI AI"}

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    if templates and (TEMPLATES_DIR / "login.html").exists():
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={}
        )

    if templates and (TEMPLATES_DIR / "index.html").exists():
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={}
        )

    return HTMLResponse(
        "<h1>SAKTHI AI</h1><p>Application is running.</p>"
    )

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    if templates and (TEMPLATES_DIR / "index.html").exists():
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={}
        )
    return HTMLResponse("<h1>SAKTHI AI Dashboard</h1>")

@app.get("/api/questions/{filename}")
def questions(filename: str):
    allowed = ["aptitude.json", "coding_sheet.json", "lessons.json"]

    if filename not in allowed or STATIC_DIR is None:
        return {"error": "File not found"}

    file_path = STATIC_DIR / filename

    if not file_path.is_file():
        return {"error": "Questions file not found"}

    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"error": "Unable to read questions"}

@app.get("/api/status")
def status():
    return {
        "app": "SAKTHI AI",
        "status": "running",
        "static_folder_found": STATIC_DIR is not None,
        "templates_folder_found": TEMPLATES_DIR is not None
    }
