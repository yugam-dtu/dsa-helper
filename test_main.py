from fastapi.testclient import TestClient

from main import app


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_public_tour():
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert 'id="watch"' in page.text and 'id="access"' in page.text
        assert "/static/recall.mp4" in page.text
        movie = client.get("/static/recall.mp4", headers={"Range": "bytes=0-31"})
        assert movie.status_code == 206
        assert movie.headers["content-type"] == "video/mp4"
        assert b"ftyp" in movie.content
