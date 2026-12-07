"""Reusable helper functions for IncidentIQ investigation."""

import json
import math
from datetime import datetime, timezone

def parse_timestamp(value):
    """Convert an ISO timestamp into a timezone-aware datetime."""

    if not value:
        return None

    try:
        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        return timestamp

    except (ValueError, TypeError):
        return None

def is_error(record):
    """Identify error records using severity and HTTP status."""

    severity = str(record.get("severity") or "").lower()

    status = record.get("http_status_code")

    try:
        status = int(status) if status is not None else None
    except (ValueError, TypeError):
        status = None

    return (
        severity in {"error", "critical", "fatal"}
        or (status is not None and status >= 500)
    )

def get_severity_class(record):
    """Classify the severity independently of HTTP status."""
    severity = str(record.get("severity") or "").strip().lower()

    if severity in {"critical", "fatal", "error"}:
        return "application_error"
    if severity in {"warning", "warn"}:
        return "warning"
    if severity in {"info", "informational"}:
        return "informational"
    if not severity:
        return "unknown"
    return "other"

def get_http_status(record):
    """Safely extract an HTTP status code."""

    try:
        value = record.get("http_status_code")

        if value is None:
            return None

        return int(value)

    except (ValueError, TypeError):
        return None

def get_http_class(record):
    """Classify HTTP status independently of application severity."""
    status = get_http_status(record)

    if status is None:
        return "unknown"
    if 200 <= status < 300:
        return "success"
    if 300 <= status < 400:
        return "redirect"
    if 400 <= status < 500:
        return "http_client_error"
    if 500 <= status < 600:
        return "http_server_error"

    return "other"

def classify_record(record):
    """Return independent classifications for one normalized record."""
    return {
        "severity_class": get_severity_class(record),
        "http_class": get_http_class(record),
        "investigation_error": is_error(record)
    }

def get_valid_duration(record):
    """Safely extract a valid request duration."""

    try:
        value = float(record.get("duration_ms"))

        if math.isfinite(value) and value >= 0:
            return value

    except (ValueError, TypeError):
        pass

    return None

def get_percentile(values, percentile):
    """Calculate a percentile using linear interpolation."""

    values = sorted(values)

    if not values:
        return None

    position = (len(values) - 1) * percentile / 100

    lower = math.floor(position)
    upper = math.ceil(position)

    if lower == upper:
        return round(values[lower], 2)

    result = (
        values[lower] * (upper - position)
        + values[upper] * (position - lower)
    )

    return round(result, 2)

def event_preview(record):

    fields = [
        "event_id",
        "timestamp",
        "event_type",
        "service_name",
        "service_version",
        "environment",
        "severity",
        "message",
        "host_name",
        "region",
        "trace_id",
        "span_id",
        "parent_span_id",
        "http_method",
        "http_status_code",
        "duration_ms",
        "exception_type",
        "exception_message"
    ]

    return {
        field: record.get(field)
        for field in fields
        if record.get(field) is not None
    }

def filter_by_time(records, start_time=None, end_time=None):
    """Filter records using an optional time range."""

    start = parse_timestamp(start_time)
    end = parse_timestamp(end_time)

    filtered = []

    for record in records:

        event_time = parse_timestamp(record.get("timestamp"))

        if event_time is None:
            continue

        if start and event_time < start:
            continue

        if end and event_time > end:
            continue

        filtered.append(record)

    return filtered

def extract_normalized_records(data):
    """
    Support either:
    1. A list of normalized output objects.
    2. A dictionary containing a records list.
    3. A list of direct canonical records.
    """

    if isinstance(data, dict):

        if isinstance(data.get("records"), list):
            data = data["records"]

        elif isinstance(data.get("normalized_records"), list):
            data = data["normalized_records"]

        else:
            raise ValueError(
                "Could not locate the normalized records list."
            )

    if not isinstance(data, list):
        raise ValueError("Expected a list of normalized records.")

    records = []

    for item in data:

        if not isinstance(item, dict):
            continue

        # Current normalized output structure
        if isinstance(item.get("normalized_record"), dict):
            record = item["normalized_record"]

        # Also supports direct canonical records
        else:
            record = item

        # Do not accidentally process original records.
        records.append(record)

    return records

def load_normalized_file(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return extract_normalized_records(data)
