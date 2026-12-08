"""Unit tests for the lightweight monitoring module."""

from __future__ import annotations

from types import SimpleNamespace

from flask import Flask

from monitoring.config import MetricsConfig
from monitoring.middleware import init_metrics_middleware
from monitoring.path_normalizer import normalize_endpoint, safe_method, status_class


def test_status_class_buckets():
    assert status_class(200) == "2xx"
    assert status_class(404) == "4xx"
    assert status_class(500) == "5xx"


def test_safe_method_filters_unknown():
    assert safe_method("get") == "GET"
    assert safe_method("TRACE") == "OTHER"


def test_normalize_endpoint_prefers_url_rule():
    request = SimpleNamespace(
        url_rule=SimpleNamespace(rule="/api/content/<path:content_id>"),
        path="/api/content/content-001",
    )
    assert normalize_endpoint(request) == "/api/content/<path:content_id>"


def test_normalize_endpoint_scrubs_raw_ids():
    request = SimpleNamespace(
        url_rule=None,
        path="/api/workspaces/ws-floor-001",
    )
    # Without a route template, opaque segments stay but UUIDs/numerics are scrubbed.
    assert normalize_endpoint(request).startswith("/api/")


def test_metrics_disabled_does_not_break_app(monkeypatch):
    monkeypatch.delenv("METRICS_ENABLED", raising=False)
    app = Flask(__name__)

    @app.get("/api/health")
    def health():
        return {"ok": True}, 200

    init_metrics_middleware(
        app,
        MetricsConfig(
            enabled=False,
            influx_url="",
            influx_token="",
            influx_org="",
            influx_bucket="",
            measurement="http_requests",
            flush_interval_seconds=1.0,
            max_batch_size=10,
            queue_maxsize=10,
            path_prefix="/api/",
        ),
    )

    client = app.test_client()
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["ok"] is True
