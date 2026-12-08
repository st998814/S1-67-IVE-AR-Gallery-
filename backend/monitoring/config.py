"""Environment-driven configuration for the monitoring module."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class MetricsConfig:
    enabled: bool
    influx_url: str
    influx_token: str
    influx_org: str
    influx_bucket: str
    measurement: str
    flush_interval_seconds: float
    max_batch_size: int
    queue_maxsize: int
    path_prefix: str

    @property
    def is_ready(self) -> bool:
        return bool(
            self.enabled
            and self.influx_url
            and self.influx_token
            and self.influx_org
            and self.influx_bucket
        )


def load_metrics_config() -> MetricsConfig:
    return MetricsConfig(
        enabled=_env_bool("METRICS_ENABLED", False),
        influx_url=os.environ.get("INFLUXDB_URL", "http://influxdb:8086").rstrip("/"),
        influx_token=os.environ.get("INFLUXDB_TOKEN", ""),
        influx_org=os.environ.get("INFLUXDB_ORG", "ar-gallery"),
        influx_bucket=os.environ.get("INFLUXDB_BUCKET", "app_monitoring"),
        measurement=os.environ.get("METRICS_MEASUREMENT", "http_requests"),
        flush_interval_seconds=max(0.2, _env_float("METRICS_FLUSH_INTERVAL_SECONDS", 2.0)),
        max_batch_size=max(1, _env_int("METRICS_MAX_BATCH_SIZE", 50)),
        queue_maxsize=max(10, _env_int("METRICS_QUEUE_MAXSIZE", 1000)),
        path_prefix=os.environ.get("METRICS_PATH_PREFIX", "/api/"),
    )
