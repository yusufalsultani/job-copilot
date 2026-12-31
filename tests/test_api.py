import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import resume_render
from app.main import app

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "data" / "portfolio_master.example.json"


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_profile_returns_master_file(monkeypatch):
    monkeypatch.setattr(resume_render, "DATA_FILE", EXAMPLE)
    with TestClient(app) as client:
        response = client.get("/profile")
    assert response.status_code == 200
    assert response.json()["contact"]["email"] == "alex.rivera@example.com"


def test_missing_resume_returns_404():
    with TestClient(app) as client:
        response = client.get("/resumes/does_not_exist.pdf")
    assert response.status_code == 404


def test_example_profile_contains_only_fake_data():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert data["contact"]["email"].endswith("@example.com")
    assert data["contact"]["phone"].startswith("+1-555-")
