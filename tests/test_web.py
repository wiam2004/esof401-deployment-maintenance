import pytest
from prometheus_client import REGISTRY


def test_web_page_is_served(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "University Assignment Tracker" in response.text


@pytest.mark.parametrize("filename", ["style.css", "app.js", "icon.svg"])
def test_static_files_are_served(client, filename):
    assert client.get(f"/static/{filename}").status_code == 200


def test_missing_static_file_returns_404(client):
    assert client.get("/static/missing.js").status_code == 404


def test_static_files_share_one_metric_path(client):
    labels = {"method": "GET", "path": "/static", "status_code": "200"}
    before = REGISTRY.get_sample_value("http_requests_total", labels) or 0.0

    client.get("/static/app.js")
    client.get("/static/style.css")

    assert REGISTRY.get_sample_value("http_requests_total", labels) == before + 2
