import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_check_returns_ok(client):
    response = client.get(reverse("health-check"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


@pytest.mark.django_db
def test_health_check_reports_degraded_when_db_unavailable(client, monkeypatch):
    from apps.common import views

    class BrokenConnection:
        def cursor(self):
            raise RuntimeError("db down")

    monkeypatch.setattr(views, "connection", BrokenConnection())
    response = client.get(reverse("health-check"))
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}


@pytest.mark.django_db
def test_openapi_schema_endpoint(client):
    response = client.get(reverse("schema"), {"format": "json"})
    assert response.status_code == 200
    assert "/api/v1/health/" in response.json()["paths"]
