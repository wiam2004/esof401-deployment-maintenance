import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test_assignments.db"))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sample_assignment():
    return {
        "title": "Lab Report 3",
        "course": "ESOF401",
        "description": "Docker lab report",
        "due_date": "2026-12-20",
    }


@pytest.fixture
def created_assignment(client, sample_assignment):
    response = client.post("/assignments", json=sample_assignment)
    assert response.status_code == 201
    return response.json()
