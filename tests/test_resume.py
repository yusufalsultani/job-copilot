import json
from pathlib import Path

import pytest

from app import resume_render

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "data" / "portfolio_master.example.json"


def load_example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_slugify():
    assert resume_render.slugify("Acme AI, Inc.") == "Acme_AI_Inc"
    assert resume_render.slugify("") == "Company"


def test_build_context_uses_only_requested_projects():
    master = load_example()
    ids = [p["id"] for p in master["projects"][:3]]
    ctx = resume_render.build_context(master, {"company": "Acme", "project_ids": ids})
    assert [p["id"] for p in ctx["projects"]] == ids
    assert ctx["summary"] == master["base_summary"]


def test_build_context_rejects_unknown_project():
    with pytest.raises(ValueError, match="Unknown project id"):
        resume_render.build_context(load_example(), {"project_ids": ["missing"]})


def test_generate_writes_pdf_without_real_browser(tmp_path, monkeypatch):
    monkeypatch.setattr(resume_render, "DATA_FILE", EXAMPLE)
    monkeypatch.setattr(resume_render, "OUTPUT", tmp_path)

    def fake_pdf(html, out_path):
        assert "<html" in html.lower()
        out_path.write_bytes(b"%PDF-1.4\n/Type /Page\n")

    monkeypatch.setattr(resume_render, "html_to_pdf", fake_pdf)

    master = load_example()
    request = {
        "company": "Acme Demo Co.",
        "project_ids": [p["id"] for p in master["projects"][:3]],
    }
    result = resume_render.generate(request)

    assert result["one_page"] is True
    assert result["pages"] == 1
    assert result["filename"] == "Alex_Rivera_Resume_Acme_Demo_Co.pdf"
    assert (tmp_path / result["filename"]).exists()
