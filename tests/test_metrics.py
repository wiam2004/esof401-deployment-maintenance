from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app import main


def sample_value(name, labels):
    return REGISTRY.get_sample_value(name, labels) or 0.0


def test_metrics_endpoint_exposes_prometheus_format(client):
    client.get("/health")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds_bucket" in response.text
    assert "http_request_errors_total" in response.text


def test_successful_request_is_counted(client):
    labels = {"method": "GET", "path": "/assignments", "status_code": "200"}
    before = sample_value("http_requests_total", labels)
    duration_before = sample_value(
        "http_request_duration_seconds_count", {"method": "GET", "path": "/assignments"}
    )

    client.get("/assignments")

    assert sample_value("http_requests_total", labels) == before + 1
    assert (
        sample_value("http_request_duration_seconds_count", {"method": "GET", "path": "/assignments"})
        == duration_before + 1
    )


def test_error_request_is_counted_with_route_template(client):
    labels = {"method": "DELETE", "path": "/assignments/{assignment_id}", "status_code": "404"}
    errors_before = sample_value("http_request_errors_total", labels)
    requests_before = sample_value("http_requests_total", labels)

    client.delete("/assignments/12345")

    assert sample_value("http_request_errors_total", labels) == errors_before + 1
    assert sample_value("http_requests_total", labels) == requests_before + 1


def test_unexpected_error_is_counted_as_500(client, monkeypatch):
    def failing_list():
        raise RuntimeError("database exploded")

    monkeypatch.setattr(main.models, "list_assignments", failing_list)
    labels = {"method": "GET", "path": "/assignments", "status_code": "500"}
    before = sample_value("http_request_errors_total", labels)

    TestClient(main.app, raise_server_exceptions=False).get("/assignments")

    assert sample_value("http_request_errors_total", labels) == before + 1


def test_metrics_endpoint_is_not_counted(client):
    client.get("/metrics")
    client.get("/metrics")

    assert sample_value(
        "http_requests_total", {"method": "GET", "path": "/metrics", "status_code": "200"}
    ) == 0.0
