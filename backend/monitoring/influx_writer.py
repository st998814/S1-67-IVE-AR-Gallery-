"""Asynchronous batched writer for InfluxDB application metrics."""

from __future__ import annotations

import atexit
import logging
import queue
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

from monitoring.config import MetricsConfig

logger = logging.getLogger("argallery.metrics")


@dataclass(frozen=True)
class HttpMetricPoint:
    method: str
    endpoint: str
    status_code: int
    status_class: str
    duration_ms: float
    timestamp: datetime


class InfluxMetricsWriter:
    """Queue metrics in-process and flush them in a background thread."""

    def __init__(self, config: MetricsConfig) -> None:
        self._config = config
        self._queue: queue.Queue[Optional[HttpMetricPoint]] = queue.Queue(
            maxsize=config.queue_maxsize
        )
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._client = None
        self._write_api = None
        self._Point = None
        self._started = False

    def start(self) -> None:
        if self._started or not self._config.is_ready:
            return
        self._started = True
        self._thread = threading.Thread(
            target=self._run,
            name="influx-metrics-writer",
            daemon=True,
        )
        self._thread.start()
        atexit.register(self.shutdown)
        logger.info(
            "Metrics writer started (url=%s org=%s bucket=%s)",
            self._config.influx_url,
            self._config.influx_org,
            self._config.influx_bucket,
        )

    def enqueue(self, point: HttpMetricPoint) -> None:
        if not self._started:
            return
        try:
            self._queue.put_nowait(point)
        except queue.Full:
            # Drop rather than block the request path.
            logger.debug("Metrics queue full; dropping point")

    def shutdown(self, timeout: float = 3.0) -> None:
        if not self._started:
            return
        self._stop.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        self._close_client()
        self._started = False

    def _run(self) -> None:
        batch: List[HttpMetricPoint] = []
        last_flush = time.monotonic()

        while not self._stop.is_set():
            timeout = max(0.05, self._config.flush_interval_seconds - (time.monotonic() - last_flush))
            try:
                item = self._queue.get(timeout=timeout)
            except queue.Empty:
                item = None

            if item is None and self._stop.is_set():
                break
            if item is not None:
                batch.append(item)

            due = (time.monotonic() - last_flush) >= self._config.flush_interval_seconds
            full = len(batch) >= self._config.max_batch_size
            if batch and (due or full or self._stop.is_set()):
                self._flush(batch)
                batch = []
                last_flush = time.monotonic()

        if batch:
            self._flush(batch)

    def _ensure_client(self) -> bool:
        if self._write_api is not None:
            return True
        try:
            from influxdb_client import InfluxDBClient, Point
            from influxdb_client.client.write_api import SYNCHRONOUS

            self._Point = Point
            self._client = InfluxDBClient(
                url=self._config.influx_url,
                token=self._config.influx_token,
                org=self._config.influx_org,
                timeout=5_000,
            )
            self._write_api = self._client.write_api(write_options=SYNCHRONOUS)
            return True
        except Exception as exc:  # noqa: BLE001 — never break request path via writer thread
            logger.warning("Unable to connect to InfluxDB: %s", exc)
            self._close_client()
            return False

    def _flush(self, batch: List[HttpMetricPoint]) -> None:
        if not batch:
            return
        if not self._ensure_client():
            return

        try:
            points = [self._to_point(item) for item in batch]
            self._write_api.write(
                bucket=self._config.influx_bucket,
                org=self._config.influx_org,
                record=points,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to write %s metric point(s): %s", len(batch), exc)
            self._close_client()

    def _to_point(self, item: HttpMetricPoint):
        return (
            self._Point(self._config.measurement)
            .tag("method", item.method)
            .tag("endpoint", item.endpoint)
            .tag("status_code", str(item.status_code))
            .tag("status_class", item.status_class)
            .field("duration_ms", float(item.duration_ms))
            .field("count", 1)
            .time(item.timestamp)
        )

    def _close_client(self) -> None:
        try:
            if self._write_api is not None:
                self._write_api.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            if self._client is not None:
                self._client.close()
        except Exception:  # noqa: BLE001
            pass
        self._write_api = None
        self._client = None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
