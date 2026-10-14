"""Bounded incident evidence, independent of classifier routing decisions."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

_ASSIGNMENT = re.compile(
    r"(?i)((?:password|token|secret|api[_-]?key|authorization)[\"']?\s*[:=]\s*)"
    r"(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_URI_AUTH = re.compile(r"(://)[^\s/@:]+:[^\s/@]+@")
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_BEARER = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+")


def safe_text(value: Any, limit: int = 512) -> str:
    if not isinstance(value, (str, int, float)):
        return ""
    text = str(value)[:8192]
    if not text:
        return ""
    if "\x1b" in text:
        text = _ANSI.sub("", text)
    if "://" in text and "@" in text:
        text = _URI_AUTH.sub(r"\1[REDACTED]@", text)
    lower = text.lower()
    if any(marker in lower for marker in
           ("password", "token", "secret", "api_key", "api-key", "apikey", "authorization")):
        text = _ASSIGNMENT.sub(r"\1[REDACTED]", text)
    if "bearer" in lower:
        text = _BEARER.sub("Bearer [REDACTED]", text)
    return " ".join(text.split()).encode("utf-8")[:limit].decode("utf-8", errors="ignore")


def event_time(value: Any) -> str:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return ""
    else:
        return ""
    return parsed.astimezone(timezone.utc).isoformat() if parsed.tzinfo else ""


def sanitize_envelope(value: Any) -> dict:
    if not isinstance(value, dict):
        return {}
    result = {"schema_version": 1}
    for key, limit in (
        ("signal_id", 128), ("resource", 256), ("cluster", 128),
        ("namespace", 256), ("job_id", 64), ("event_id", 64),
        ("error_summary", 512), ("summary", 512),
        ("classification_backend", 128), ("decision_agent", 128),
        ("classification_status", 32),
    ):
        if key in value:
            result[key] = safe_text(value[key], limit)
    for key in ("original_event_time", "observed_at", "classified_at"):
        if value.get(key):
            result[key] = event_time(value[key])
    return result


def evidence_envelope(signal, provenance: dict = None) -> dict:
    content = signal.content
    return sanitize_envelope({
        "signal_id": str(signal.signal_id), "resource": signal.source,
        "cluster": signal.cluster, "namespace": signal.namespace,
        "job_id": content.get("job_id", ""),
        "event_id": content.get("event_id", ""),
        "original_event_time": content.get("original_event_time", ""),
        "observed_at": content.get("observed_at", ""),
        "summary": content.get("message", ""),
        "error_summary": content.get("error_summary") or content.get("stdout", ""),
        **(provenance or {}),
    })
