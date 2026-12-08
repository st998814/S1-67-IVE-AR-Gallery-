"""Flask hooks that collect HTTP metrics without affecting request handling."""

from __future__ import annotations

import logging
import time
from typing import Optional

from flask import Flask, g, request

from monitoring.config import MetricsConfig, load_metrics_config
from monitoring.influx_writer import HttpMetricPoint, InfluxMetricsWriter, utc_now
from monitoring.path_normalizer import normalize_endpoint, safe_method, status_class

logger = logging.getLogger("argallery.metrics")

_writer: Optional[InfluxMetricsWriter] = None
_config: Optional[MetricsConfig] = None


def init_metrics_middleware(app: Flask, config: Optional[MetricsConfig] = None) -> None:
    """Register before/after request hooks. Safe to call when metrics are disabled."""
    global _writer, _config

    _config = config or load_metrics_config()
    if not _config.is_ready:
        logger.info("Application metrics disabled (METRICS_ENABLED=false or incomplete config)")
        return

    _writer = InfluxMetricsWriter(_config)
    _writer.start()

    @app.before_request
    def _metrics_before_request():
        if not _should_sample(request.path):
            return
        g._metrics_started_at = time.perf_counter()

    @app.after_request
    def _metrics_after_request(response):
        _record_metric(response.status_code)
        return response

    @app.teardown_request
    def _metrics_teardown_request(exc):
        # Capture unexpected failures that never reached after_request cleanly.
        if exc is not None and getattr(g, "_metrics_recorded", False) is False:
            _record_metric(500)

    logger.info("Application metrics middleware enabled")


def _should_sample(path: str) -> bool:
    if _config is None:
        return False
    prefix = _config.path_prefix or "/api/"
    return bool(path) and path.startswith(prefix)


def _record_metric(status_code: int) -> None:
    if _writer is None or _config is None:
        return
    if getattr(g, "_metrics_recorded", False):
        return
    if not _should_sample(request.path):
        return

    try:
        started_at = getattr(g, "_metrics_started_at", None)
        duration_ms = 0.0 if started_at is None else (time.perf_counter() - started_at) * 1000.0
        point = HttpMetricPoint(
            method=safe_method(request.method),
            endpoint=normalize_endpoint(request, _config.path_prefix),
            status_code=int(status_code),
            status_class=status_class(int(status_code)),
            duration_ms=max(0.0, float(duration_ms)),
            timestamp=utc_now(),
        )
        _writer.enqueue(point)
        g._metrics_recorded = True
    except Exception as exc:  # noqa: BLE001 — metrics must never break API responses
        logger.debug("Metrics collection skipped: %s", exc)
        g._metrics_recorded = True
