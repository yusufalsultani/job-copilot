import asyncio
import re
import sys

# Playwright needs subprocess support, which on Windows requires the Proactor loop.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.autofill import ACTIVE_STATES, REFILL, STATUS, start_session
from app.resume_render import BASE, OUTPUT, generate, load_master

app = FastAPI(title="Job Copilot API")


# ---------- Phase 2: resume generation ----------
class ResumeRequest(BaseModel):
    company: str
    role: str | None = None
    summary: str | None = None
    project_ids: list[str] = Field(default_factory=list)  # up to 3, from portfolio_master.json
    project_bullets: dict[str, list[str]] = Field(default_factory=dict)
    experience_bullets: dict[str, list[str]] = Field(default_factory=dict)


@app.get("/health")
def health():
    return {"status": "ok"}


# Plain `def` (not async): FastAPI runs it in a worker thread, which is what
# Playwright's sync API needs.
@app.post("/generate-resume")
def generate_resume(req: ResumeRequest):
    try:
        result = generate(req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    result["download_url"] = f"/resumes/{result['filename']}"
    return result


@app.get("/resumes/{filename}")
def get_resume(filename: str):
    path = (OUTPUT / filename).resolve()
    if path.parent != OUTPUT.resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path, media_type="application/pdf", filename=filename)


# ---------- Phase 3: browser auto-fill ----------
class AutofillRequest(BaseModel):
    url: str
    filename: str | None = None   # a PDF already in output\
    pdf_path: str | None = None   # or a full path
    cover_note: str = ""
    # Optional screening answers: {"phrase in the question label": "answer"}
    answers: dict[str, str] = Field(default_factory=dict)


@app.post("/autofill")
def autofill(req: AutofillRequest):
    if not re.match(r"^https?://", req.url):
        raise HTTPException(status_code=400, detail="url must start with http:// or https://")
    if STATUS.get("state") in ACTIVE_STATES:
        raise HTTPException(
            status_code=409,
            detail="A browser session is already open. Close its window first.",
        )

    pdf = None
    if req.pdf_path:
        pdf = Path(req.pdf_path)
    elif req.filename:
        pdf = OUTPUT / Path(req.filename).name
    if pdf is None or not pdf.exists():
        raise HTTPException(status_code=400, detail="Resume PDF not found. Check filename/pdf_path.")

    start_session(req.url, pdf, req.cover_note, req.answers)
    return {
        "status": "started",
        "note": "A Chromium window will open. Review the form and click Submit yourself.",
    }


@app.get("/autofill/status")
def autofill_status():
    return STATUS


@app.post("/autofill/refill")
def autofill_refill():
    """Re-run the fill on the currently open tab (e.g. after you log in or go to the next step)."""
    if STATUS.get("state") != "waiting_for_user":
        raise HTTPException(status_code=409, detail="No open session waiting for you.")
    REFILL.set()
    return {"status": "refill requested"}


# Safe local practice form so you can test without applying anywhere.
@app.get("/test-form")
def test_form():
    return FileResponse(BASE / "data" / "test_form.html", media_type="text/html")

@app.get("/profile")
def profile():
    return load_master()