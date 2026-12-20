"""Verify that application composition exposes the agricultural workflow."""

from backend.entrypoints.api.app import app
from backend.entrypoints.workers.celery_app import celery_app


def test_scheduled_tasks_are_registered() -> None:
    scheduled = {entry["task"] for entry in celery_app.conf.beat_schedule.values()}
    assert scheduled <= set(celery_app.tasks)


def test_agriculture_journey_routes_are_mounted() -> None:
    paths = app.openapi()["paths"]
    assert {
        "/agriculture/fields/overview",
        "/agriculture/flights/plans",
        "/agriculture/flights/plans/{plan_id}/preflight",
        "/agriculture/analysis-runs/{run_id}/observations",
        "/agriculture/analysis-runs/{run_id}/report",
    } <= paths.keys()
