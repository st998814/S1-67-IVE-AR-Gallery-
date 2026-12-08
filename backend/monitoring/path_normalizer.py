"""Normalize request paths to low-cardinality endpoint labels."""

from __future__ import annotations

import re
from typing import Optional

from flask import Request

# Collapse UUIDs, numeric IDs, and opaque path segments that look like resource keys.
_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_HEX_ID_RE = re.compile(r"\b[0-9a-fA-F]{16,}\b")
_NUMERIC_ID_RE = re.compile(r"(?<=/)\d+(?=/|$)")
_MULTI_SLASH_RE = re.compile(r"/{2,}")


def normalize_endpoint(request: Request, path_prefix: str = "/api/") -> str:
    """
    Prefer Flask's route template (already low-cardinality).
    Fall back to regex scrubbing of the raw path.
    """
    rule = getattr(request, "url_rule", None)
    if rule is not None and getattr(rule, "rule", None):
        endpoint = rule.rule
    else:
        endpoint = _scrub_path(request.path or "/")

    endpoint = endpoint.split("?", 1)[0]
    if not endpoint.startswith("/"):
        endpoint = "/" + endpoint

    if path_prefix and not endpoint.startswith(path_prefix) and endpoint != "/":
        # Still record non-API traffic under a single bucket if it somehow reaches us.
        return "_other"

    return endpoint[:200]


def _scrub_path(path: str) -> str:
    cleaned = _UUID_RE.sub(":id", path)
    cleaned = _HEX_ID_RE.sub(":id", cleaned)
    cleaned = _NUMERIC_ID_RE.sub(":id", cleaned)
    cleaned = _MULTI_SLASH_RE.sub("/", cleaned)
    return cleaned or "/"


def status_class(status_code: int) -> str:
    if status_code < 100:
        return "unknown"
    hundreds = status_code // 100
    return f"{hundreds}xx"


def safe_method(method: Optional[str]) -> str:
    value = (method or "UNKNOWN").upper()
    if value in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
        return value
    return "OTHER"
