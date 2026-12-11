import json
import logging

import pytest
from fastapi.testclient import TestClient

from app import main
from app.logging_config import JsonFormatter


def test_create_assignment(client, sample_assignment):
    response = client.post("/assignments", json=sample_assignment)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["title"] == sample_assignment["title"]
    assert body["course"] == sample_assignment["course"]
    assert body["description"] == sample_assignment["description"]
    assert body["due_date"] == sample_assignment["due_date"]
    assert body["status"] == "pending"
    assert body["created_at"]


def test_create_assignment_with_status(client, sample_assignment):
    sample_assignment["status"] = "in_progress"

    response = client.post("/assignments", json=sample_assignment)

    assert response.status_code == 201
    assert response.json()["status"] == "in_progress"


def test_list_assignments_empty(client):
    response = client.get("/assignments")

    assert response.status_code == 200
    assert response.json() == []


def test_list_assignments_sorted_by_due_date(client, sample_assignment):
    client.post("/assignments", json={**sample_assignment, "title": "Later", "due_date": "2027-01-10"})
    client.post("/assignments", json={**sample_assignment, "title": "Sooner", "due_date": "2026-12-15"})

    response = client.get("/assignments")

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Sooner", "Later"]


def test_update_assignment_fields(client, created_assignment):
    assignment_id = created_assignment["id"]

    response = client.patch(
        f"/assignments/{assignment_id}",
        json={"title": "Lab Report 3 Final", "due_date": "2026-12-22"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Lab Report 3 Final"
    assert body["due_date"] == "2026-12-22"
    assert body["course"] == created_assignment["course"]
    assert body["created_at"] == created_assignment["created_at"]


def test_update_assignment_status(client, created_assignment):
    response = client.patch(
        f"/assignments/{created_assignment['id']}", json={"status": "completed"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_update_missing_assignment_returns_404(client):
    response = client.patch("/assignments/999", json={"title": "Ghost"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Assignment 999 not found"


def test_update_without_fields_returns_400(client, created_assignment):
    response = client.patch(f"/assignments/{created_assignment['id']}", json={})

    assert response.status_code == 400


def test_update_with_invalid_status_returns_422(client, created_assignment):
    response = client.patch(
        f"/assignments/{created_assignment['id']}", json={"status": "done"}
    )

    assert response.status_code == 422


def test_delete_assignment(client, created_assignment):
    assignment_id = created_assignment["id"]

    response = client.delete(f"/assignments/{assignment_id}")

    assert response.status_code == 204
    assert client.get("/assignments").json() == []


def test_delete_missing_assignment_returns_404(client):
    response = client.delete("/assignments/999")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"course": "ESOF401", "due_date": "2026-12-20"},
        {"title": "", "course": "ESOF401", "due_date": "2026-12-20"},
        {"title": "Essay", "course": "ESOF401", "due_date": "not-a-date"},
        {"title": "Essay", "course": "ESOF401", "due_date": "2026-12-20", "status": "done"},
        {"title": "Essay", "course": "ESOF401", "due_date": "2026-12-20", "priority": "high"},
    ],
    ids=["missing_title", "empty_title", "invalid_date", "invalid_status", "unknown_field"],
)
def test_create_assignment_with_invalid_input_returns_422(client, payload):
    response = client.post("/assignments", json=payload)

    assert response.status_code == 422


def test_non_numeric_id_returns_422(client):
    response = client.delete("/assignments/abc")

    assert response.status_code == 422


def test_unexpected_error_returns_500_and_logs_error(client, monkeypatch, caplog):
    def failing_list():
        raise RuntimeError("database exploded")

    monkeypatch.setattr(main.models, "list_assignments", failing_list)
    error_client = TestClient(main.app, raise_server_exceptions=False)

    with caplog.at_level(logging.ERROR):
        response = error_client.get("/assignments")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert any(
        record.levelname == "ERROR" and record.event == "unhandled_exception"
        for record in caplog.records
    )


def test_logs_use_expected_levels(client, sample_assignment, caplog):
    with caplog.at_level(logging.INFO):
        created = client.post("/assignments", json=sample_assignment).json()
        client.delete("/assignments/999")
        client.post("/assignments", json={"title": ""})

    events = {record.event: record.levelname for record in caplog.records if hasattr(record, "event")}
    assert events["assignment_created"] == "INFO"
    assert events["request_completed"] == "INFO"
    assert events["assignment_not_found"] == "WARNING"
    assert events["validation_failed"] == "WARNING"
    assert all(sample_assignment["title"] not in record.getMessage() for record in caplog.records)
    assert created["id"] == 1


def test_json_formatter_outputs_valid_json():
    record = logging.makeLogRecord(
        {"name": "assignment_tracker", "levelname": "INFO", "msg": "Assignment created",
         "event": "assignment_created", "assignment_id": 7}
    )

    entry = json.loads(JsonFormatter().format(record))

    assert entry["level"] == "INFO"
    assert entry["message"] == "Assignment created"
    assert entry["event"] == "assignment_created"
    assert entry["assignment_id"] == 7
    assert "timestamp" in entry
