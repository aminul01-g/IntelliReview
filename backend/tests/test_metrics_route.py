"""Regression test: frontend /metrics-dashboard must not collide with the
Prometheus /metrics scrape endpoint (found live 2026-12-10: a refresh on
the Metrics page served raw Prometheus text instead of the dashboard)."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent


def test_prometheus_endpoint_still_at_metrics(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "python_gc_objects_collected_total" in response.text or "# TYPE" in response.text


def test_metrics_dashboard_route_serves_spa(client):
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        pytest.skip("frontend/dist not built in this environment")
    response = client.get("/metrics-dashboard")
    assert response.status_code == 200
    assert "<html" in response.text.lower()
    assert "python_gc_objects_collected_total" not in response.text
