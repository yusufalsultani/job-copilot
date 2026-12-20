"""Builds the resume HTML from portfolio_master.json + a tailoring request,
then prints it to a PDF with Playwright (Chromium)."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
DATA_FILE = BASE / "data" / "portfolio_master.json"
TEMPLATES = BASE / "app" / "templates"
OUTPUT = BASE / "output"

SKILL_LABELS = {
    "languages": "Languages",
    "databases": "Databases",
    "backend_and_tools": "Backend & Tools",
    "ml_and_ai": "ML & AI",
    "analytics": "Analytics",
}

env = Environment(
    loader=FileSystemLoader(str(TEMPLATES)),
    autoescape=select_autoescape(["html"]),
)


def _mdate(value):
    if not value or value == "Present":
        return value or ""
    try:
        return datetime.strptime(value, "%Y-%m").strftime("%b %Y")
    except ValueError:
        return value


env.filters["mdate"] = _mdate


def load_master() -> dict:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_") or "Company"


def build_context(master: dict, req: dict) -> dict:
    """Only facts from the master file are used. The request can swap the
    summary text and bullet wording, but never adds new projects/jobs."""
    projects_by_id = {p["id"]: p for p in master["projects"]}
    ids = req.get("project_ids") or [p["id"] for p in master["projects"][:3]]

    projects = []
    for pid in ids[:3]:
        if pid not in projects_by_id:
            raise ValueError(f"Unknown project id: {pid}")
        p = dict(projects_by_id[pid])
        override = (req.get("project_bullets") or {}).get(pid)
        if override:
            p["bullets"] = override
        projects.append(p)

    experience = []
    for x in master["experience"]:
        x = dict(x)
        override = (req.get("experience_bullets") or {}).get(x["id"])
        if override:
            x["bullets"] = override
        experience.append(x)

    skills = [
        (SKILL_LABELS.get(k, k), v) for k, v in master["skills"].items() if v
    ]

    return {
        "c": master["contact"],
        "summary": req.get("summary") or master["base_summary"],
        "education": master["education"],
        "experience": experience,
        "projects": projects,
        "skills": skills,
        "certs": master["certifications"],
    }


def render_html(ctx: dict) -> str:
    return env.get_template("resume_template.html").render(**ctx)


def count_pages(pdf_path: Path) -> int:
    data = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data))


def html_to_pdf(html: str, out_path: Path) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html, wait_until="load")
        page.pdf(path=str(out_path), prefer_css_page_size=True, print_background=True)
        browser.close()


def generate(req: dict) -> dict:
    OUTPUT.mkdir(exist_ok=True)
    master = load_master()
    ctx = build_context(master, req)
    html = render_html(ctx)

    owner = slugify(master["contact"].get("name", "Resume"))
    filename = f"{owner}_Resume_{slugify(req.get('company', 'Company'))}.pdf"
    out_path = OUTPUT / filename
    html_to_pdf(html, out_path)

    pages = count_pages(out_path)
    return {
        "filename": filename,
        "pdf_path": str(out_path),
        "pages": pages,
        "one_page": pages == 1,
        "projects_used": [p["id"] for p in ctx["projects"]],
    }


if __name__ == "__main__":
    # Standalone test (no server): python -m app.resume_render data/sample_request.json
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(generate(request), indent=2))