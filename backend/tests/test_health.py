from fastapi.testclient import TestClient

from app.main import app
from app.workers.celery_app import celery_app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_celery_app_configured() -> None:
    assert celery_app.main == "travel_mate"
    assert celery_app.conf.broker_url.startswith("redis://")
    assert celery_app.conf.timezone == "UTC"
