import logging

from app import main


def test_health_returns_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_returns_503_when_database_unavailable(client, monkeypatch, caplog):
    monkeypatch.setattr(main, "check_database", lambda: False)

    with caplog.at_level(logging.ERROR):
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert any(record.event == "health_check_failed" for record in caplog.records)
