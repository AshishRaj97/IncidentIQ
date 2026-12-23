"""Python analysis and evidence-retrieval tools for IncidentIQ.

Initialize this module with set_normalized_records() before calling tools
or starting the investigating agent.
"""

from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from contextvars import ContextVar
from functools import wraps

from investigating_helpers import (
    parse_timestamp,
    is_error,
    get_severity_class,
    get_http_status,
    get_http_class,
    classify_record,
    get_valid_duration,
    get_percentile,
    event_preview,
    filter_by_time,
)


# Each execution context gets its own dataset records.
# No dataset is stored in a shared module-level list.
_NORMALIZED_RECORDS = ContextVar(
    "normalized_records",
    default=None
)


def _get_records():
    """Return records bound to the current analysis execution."""

    records = _NORMALIZED_RECORDS.get()

    if records is None:
        raise RuntimeError(
            "No dataset is bound to this analysis tool."
        )

    return records


def create_analysis_tools(records):
    """
    Create analysis tools bound to one specific dataset.

    Each tool temporarily receives its dataset through ContextVar.
    The context is reset after the tool finishes.
    """

    if not isinstance(records, list):
        raise TypeError("Normalized records must be a list.")

    if not all(isinstance(record, dict) for record in records):
        raise ValueError(
            "Every normalized record must be a dictionary."
        )

    def bind_tool(tool_function):

        @wraps(tool_function)
        def dataset_bound_tool(*args, **kwargs):

            token = _NORMALIZED_RECORDS.set(records)

            try:
                return tool_function(*args, **kwargs)

            finally:
                _NORMALIZED_RECORDS.reset(token)

        return dataset_bound_tool

    tool_functions = [
        get_dataset_overview,
        analyze_errors,
        analyze_http_status,
        analyze_error_correlations,
        analyze_latency,
        analyze_time_patterns,
        analyze_traces,
        analyze_service_failures,
        get_time_window_events,
        get_exception_details,
        get_trace_details,
        search_related_events,
    ]

    return {
        tool.__name__: bind_tool(tool)
        for tool in tool_functions
    }

def get_dataset_overview():
    """
    Get an overview of the payment application log dataset.

    Returns total records, time range, services, hosts,
    regions, environments and severity distribution.
    """

    records = _get_records()

    timestamps = [
        parse_timestamp(r.get("timestamp"))
        for r in records
    ]

    timestamps = [t for t in timestamps if t is not None]

    return {
        "total_records": len(records),

        "time_range": {
            "start": min(timestamps).isoformat() if timestamps else None,
            "end": max(timestamps).isoformat() if timestamps else None
        },

        "services": dict(
            Counter(
                r.get("service_name")
                for r in records
                if r.get("service_name")
            )
        ),

        "hosts": list({
            r["host_name"]
            for r in records
            if r.get("host_name")
        }),

        "regions": list({
            r["region"]
            for r in records
            if r.get("region")
        }),

        "environments": list({
            r["environment"]
            for r in records
            if r.get("environment")
        }),

        "severity_distribution": dict(
            Counter(
                str(r.get("severity")).upper()
                for r in records
                if r.get("severity")
            )
        )
    }

def analyze_errors():
    """
    Analyze error events, exception types and recurring messages.

    Returns error counts, exception frequencies,
    affected services and representative error samples.
    """

    records = _get_records()

    errors = [
        r for r in records
        if is_error(r)
    ]

    exception_counts = Counter(
        r.get("exception_type")
        for r in errors
        if r.get("exception_type")
    )

    service_counts = Counter(
        r.get("service_name")
        for r in errors
        if r.get("service_name")
    )

    message_counts = Counter(
        r.get("message")
        for r in errors
        if r.get("message")
    )

    return {
        "total_records": len(records),
        "total_errors": len(errors),

        "error_percentage": round(
            len(errors) / len(records) * 100, 2
        ) if records else 0,

        "top_exceptions": [
            {
                "exception_type": name,
                "count": count
            }
            for name, count in exception_counts.most_common(10)
        ],

        "errors_by_service": dict(service_counts),

        "recurring_messages": [
            {
                "message": message,
                "count": count
            }
            for message, count in message_counts.most_common(10)
        ],

        "error_samples": [
            event_preview(r)
            for r in errors[:5]
        ]
    }

def analyze_http_status():
    """
    Analyze HTTP status distribution and its relationship
    with application severity.

    Status codes and severity are classified independently.
    """

    status_counts = Counter()
    status_severity = Counter()

    records_with_status = 0

    for record in _get_records():
        status = get_http_status(record)

        if status is None:
            continue

        records_with_status += 1

        severity = get_severity_class(record)

        status_counts[status] += 1
        status_severity[(status, severity)] += 1

    total = sum(status_counts.values())

    client_errors = sum(
        count for status, count in status_counts.items()
        if 400 <= status < 500
    )

    server_errors = sum(
        count for status, count in status_counts.items()
        if 500 <= status < 600
    )

    return {
        "total_records": len(_get_records()),
        "records_with_http_status": records_with_status,
        "records_without_valid_http_status":
            len(_get_records()) - records_with_status,

        "status_distribution": dict(status_counts),

        "client_error_count": client_errors,
        "server_error_count": server_errors,

        "client_error_percentage": round(
            client_errors / total * 100, 2
        ) if total else 0,

        "server_error_percentage": round(
            server_errors / total * 100, 2
        ) if total else 0,

        "status_severity_combinations": [
            {
                "http_status_code": status,
                "severity_class": severity,
                "count": count
            }
            for (status, severity), count
            in status_severity.most_common(30)
        ],

        "classification_note": (
            "HTTP status and application severity are "
            "independent classifications. A 4xx response "
            "is not automatically an application error."
        )
    }

def analyze_error_correlations():
    """
    Analyze same-record associations between exceptions,
    HTTP statuses and services.

    Percentages use exception occurrence counts as their
    denominator. These are associations, not causation.
    """

    exception_counts = Counter()
    exception_status = Counter()
    exception_status_service = Counter()
    status_service = Counter()
    exception_service = Counter()

    records_with_exception = 0
    records_with_exception_and_status = 0

    error_records_with_exception_and_status = 0
    non_error_records_with_exception_and_status = 0

    for record in _get_records():

        exception = record.get("exception_type")
        status = get_http_status(record)
        service = record.get("service_name")

        if exception:
            records_with_exception += 1
            exception_counts[exception] += 1

            if service:
                exception_service[(exception, service)] += 1

        if status is not None and service:
            status_service[(status, service)] += 1

        if exception and status is not None:

            records_with_exception_and_status += 1

            exception_status[(exception, status)] += 1

            if service:
                exception_status_service[
                    (exception, status, service)
                ] += 1

            if is_error(record):
                error_records_with_exception_and_status += 1
            else:
                non_error_records_with_exception_and_status += 1

    exception_status_results = []

    for (exception, status), count in exception_status.most_common(20):

        exception_total = exception_counts[exception]

        exception_status_results.append({
            "exception_type": exception,
            "http_status_code": status,
            "same_record_count": count,
            "total_exception_records": exception_total,
            "percentage_of_exception_records": round(
                count / exception_total * 100, 2
            ) if exception_total else 0
        })

    return {
        "records_with_exception": records_with_exception,

        "records_with_exception_and_status":
            records_with_exception_and_status,

        "error_records_with_exception_and_status":
            error_records_with_exception_and_status,

        "non_error_records_with_exception_and_status":
            non_error_records_with_exception_and_status,

        "exception_http_status_combinations":
            exception_status_results,

        "exception_http_status_service_combinations": [
            {
                "exception_type": exception,
                "http_status_code": status,
                "service_name": service,
                "count": count
            }
            for (exception, status, service), count
            in exception_status_service.most_common(30)
        ],

        "exception_service_combinations": [
            {
                "exception_type": exception,
                "service_name": service,
                "count": count
            }
            for (exception, service), count
            in exception_service.most_common(20)
        ],

        "status_service_combinations": [
            {
                "http_status_code": status,
                "service_name": service,
                "count": count
            }
            for (status, service), count
            in status_service.most_common(20)
        ],

        "interpretation_note": (
            "A combination means the fields occurred in the "
            "same normalized record. It does not establish "
            "that the exception caused the HTTP response."
        )
    }

def analyze_latency():
    """
    Analyze latency across overall, error, severity and
    HTTP status classifications.
    """

    valid_records = []

    for record in _get_records():
        duration = get_valid_duration(record)

        if duration is not None:
            valid_records.append((duration, record))

    def calculate_latency_stats(values):
        if not values:
            return {
                "count": 0,
                "average_ms": None,
                "median_ms": None,
                "p95_ms": None,
                "p99_ms": None,
                "maximum_ms": None
            }

        return {
            "count": len(values),
            "average_ms": round(sum(values) / len(values), 2),
            "median_ms": get_percentile(values, 50),
            "p95_ms": get_percentile(values, 95),
            "p99_ms": get_percentile(values, 99),
            "maximum_ms": round(max(values), 2)
        }

    if not valid_records:
        return {
            "total_records_with_latency": 0,
            "message": "No valid latency data available."
        }

    all_values = [duration for duration, _ in valid_records]

    groups = {
        "investigation_errors": [],
        "non_errors": [],
        "application_errors": [],
        "http_client_errors": [],
        "http_server_errors": [],
        "warnings": []
    }

    exception_latency = defaultdict(list)
    status_latency = defaultdict(list)

    for duration, record in valid_records:

        classification = classify_record(record)

        if classification["investigation_error"]:
            groups["investigation_errors"].append(duration)
        else:
            groups["non_errors"].append(duration)

        if classification["severity_class"] == "application_error":
            groups["application_errors"].append(duration)

        elif classification["severity_class"] == "warning":
            groups["warnings"].append(duration)

        if classification["http_class"] == "http_client_error":
            groups["http_client_errors"].append(duration)

        elif classification["http_class"] == "http_server_error":
            groups["http_server_errors"].append(duration)

        if is_error(record):
            exception = record.get("exception_type")
            status = get_http_status(record)

            if exception:
                exception_latency[exception].append(duration)

            if status is not None:
                status_latency[status].append(duration)

    slowest_records = sorted(
        valid_records,
        key=lambda item: item[0],
        reverse=True
    )

    return {
        "total_records": len(_get_records()),
        "total_records_with_latency": len(valid_records),
        "records_without_valid_latency":
            len(_get_records()) - len(valid_records),

        "overall_latency": calculate_latency_stats(all_values),

        "investigation_error_latency": calculate_latency_stats(
            groups["investigation_errors"]
        ),

        "non_error_latency": calculate_latency_stats(
            groups["non_errors"]
        ),

        "application_severity_error_latency": calculate_latency_stats(
            groups["application_errors"]
        ),

        "http_client_error_latency": calculate_latency_stats(
            groups["http_client_errors"]
        ),

        "http_server_error_latency": calculate_latency_stats(
            groups["http_server_errors"]
        ),

        "warning_latency": calculate_latency_stats(
            groups["warnings"]
        ),

        "latency_by_exception": [
            {
                "exception_type": exception,
                **calculate_latency_stats(values)
            }
            for exception, values in sorted(
                exception_latency.items(),
                key=lambda item: len(item[1]),
                reverse=True
            )
        ],

        "latency_by_http_status": [
            {
                "http_status_code": status,
                **calculate_latency_stats(values)
            }
            for status, values in sorted(
                status_latency.items(),
                key=lambda item: len(item[1]),
                reverse=True
            )
        ],

        "slowest_requests": [
            {
                "duration_ms": round(duration, 2),
                **classify_record(record),
                **event_preview(record)
            }
            for duration, record in slowest_records[:10]
        ],

        "interpretation_note": (
            "Higher latency among error records is an association. "
            "It does not establish whether latency caused the error "
            "or the error condition increased latency."
        )
    }

def analyze_time_patterns():
    """
    Analyze 15-minute event and error patterns.

    Elevated periods are heuristic indicators, not statistically
    confirmed anomalies or proof of an outage.
    """

    bucket_minutes = 15
    minimum_events = 5
    minimum_rate_difference = 10
    low_volume_threshold = 20

    buckets = defaultdict(lambda: {
        "total_events": 0,
        "errors": 0,
        "services": Counter(),
        "exceptions": Counter()
    })

    invalid_timestamp_records = 0
    total_timed_events = 0
    total_timed_errors = 0

    for record in _get_records():

        timestamp = parse_timestamp(record.get("timestamp"))

        if timestamp is None:
            invalid_timestamp_records += 1
            continue

        minute_bucket = (
            timestamp.minute // bucket_minutes
        ) * bucket_minutes

        bucket_time = timestamp.replace(
            minute=minute_bucket,
            second=0,
            microsecond=0
        )

        key = bucket_time.isoformat()
        bucket = buckets[key]

        bucket["total_events"] += 1
        total_timed_events += 1

        if is_error(record):
            bucket["errors"] += 1
            total_timed_errors += 1

            exception = record.get("exception_type")
            service = record.get("service_name")

            if exception:
                bucket["exceptions"][exception] += 1

            if service:
                bucket["services"][service] += 1

    overall_error_rate = (
        total_timed_errors / total_timed_events * 100
        if total_timed_events else 0
    )

    result = []

    for key, bucket in sorted(buckets.items()):

        total = bucket["total_events"]
        errors = bucket["errors"]

        error_rate = errors / total * 100 if total else 0

        difference = error_rate - overall_error_rate

        is_elevated = (
            total >= minimum_events
            and difference >= minimum_rate_difference
        )

        result.append({
            "bucket_start": key,
            "bucket_end": (
                datetime.fromisoformat(key)
                + timedelta(minutes=bucket_minutes)
            ).isoformat(),

            "total_events": total,
            "errors": errors,
            "non_errors": total - errors,

            "error_rate_percentage": round(error_rate, 2),

            "difference_from_overall_rate_percentage_points":
                round(difference, 2),

            "is_low_volume": total < low_volume_threshold,
            "meets_elevated_period_rule": is_elevated,

            "top_services": dict(
                bucket["services"].most_common(5)
            ),

            "top_exceptions": dict(
                bucket["exceptions"].most_common(5)
            )
        })

    # Combine consecutive elevated buckets into continuous periods.
    elevated_periods = []

    for bucket in result:

        if not bucket["meets_elevated_period_rule"]:
            continue

        start = datetime.fromisoformat(bucket["bucket_start"])
        end = datetime.fromisoformat(bucket["bucket_end"])

        if (
            elevated_periods
            and datetime.fromisoformat(
                elevated_periods[-1]["end_time"]
            ) == start
        ):
            period = elevated_periods[-1]

            period["end_time"] = end.isoformat()
            period["total_events"] += bucket["total_events"]
            period["total_errors"] += bucket["errors"]

            period["services"].update(bucket["top_services"])
            period["exceptions"].update(bucket["top_exceptions"])

            period["bucket_count"] += 1

        else:
            elevated_periods.append({
                "start_time": start.isoformat(),
                "end_time": end.isoformat(),
                "total_events": bucket["total_events"],
                "total_errors": bucket["errors"],
                "bucket_count": 1,
                "services": Counter(bucket["top_services"]),
                "exceptions": Counter(bucket["top_exceptions"])
            })

    for period in elevated_periods:

        period["weighted_error_rate_percentage"] = round(
            period["total_errors"] / period["total_events"] * 100,
            2
        ) if period["total_events"] else 0

        period["average_events_per_bucket"] = round(
            period["total_events"] / period["bucket_count"], 2
        )

        period["services"] = dict(period["services"])
        period["exceptions"] = dict(period["exceptions"])

    return {
        "bucket_minutes": bucket_minutes,

        "total_records": len(_get_records()),
        "records_with_valid_timestamps": total_timed_events,
        "records_without_valid_timestamps": invalid_timestamp_records,

        "total_time_buckets": len(result),

        "overall_error_count": total_timed_errors,
        "overall_error_rate_percentage": round(
            overall_error_rate, 2
        ),

        "elevated_period_rule": {
            "minimum_events_per_bucket": minimum_events,
            "minimum_difference_from_overall_percentage_points":
                minimum_rate_difference,
            "low_volume_threshold": low_volume_threshold,
            "description": (
                "A bucket is flagged when it contains at least "
                "5 events and its error rate is at least 10 "
                "percentage points above the overall rate. "
                "This is a heuristic, not a statistical anomaly test."
            )
        },

        "elevated_periods": elevated_periods,

        "time_distribution": result
    }

def analyze_traces():
    """
    Analyze trace IDs, unique spans and distinct parent-child
    references represented in the uploaded records.

    A log record is not assumed to represent a unique span.
    """

    traces = defaultdict(list)

    records_with_trace_id = 0
    records_without_trace_id = 0
    records_with_span_id = 0
    records_with_parent_span_id = 0

    for record in _get_records():

        trace_id = record.get("trace_id")

        if not trace_id:
            records_without_trace_id += 1
            continue

        records_with_trace_id += 1
        traces[trace_id].append(record)

        if record.get("span_id"):
            records_with_span_id += 1

        if record.get("parent_span_id"):
            records_with_parent_span_id += 1

    result = []

    total_distinct_parent_edges = 0
    total_resolved_parent_edges = 0
    total_unresolved_parent_edges = 0

    for trace_id, events in traces.items():

        events.sort(
            key=lambda r: (
                parse_timestamp(r.get("timestamp"))
                or datetime.min.replace(tzinfo=timezone.utc)
            )
        )

        span_ids = {
            event.get("span_id")
            for event in events
            if event.get("span_id")
        }

        # Deduplicate repeated log records describing the same
        # child-span -> parent-span relationship.
        parent_edges = {
            (
                event.get("span_id"),
                event.get("parent_span_id")
            )
            for event in events
            if event.get("span_id") and event.get("parent_span_id")
        }

        resolved_edges = {
            edge for edge in parent_edges
            if edge[1] in span_ids
        }

        unresolved_edges = parent_edges - resolved_edges

        total_distinct_parent_edges += len(parent_edges)
        total_resolved_parent_edges += len(resolved_edges)
        total_unresolved_parent_edges += len(unresolved_edges)

        errors = [
            event for event in events
            if is_error(event)
        ]

        services = sorted({
            event.get("service_name")
            for event in events
            if event.get("service_name")
        })

        durations = [
            get_valid_duration(event)
            for event in events
        ]

        durations = [
            value for value in durations
            if value is not None
        ]

        result.append({
            "trace_id": trace_id,

            "log_event_count": len(events),
            "unique_span_count": len(span_ids),
            "error_log_event_count": len(errors),

            "affected_services": services,

            "distinct_parent_child_references": len(parent_edges),
            "resolved_parent_references_in_dataset":
                len(resolved_edges),
            "unresolved_parent_references_in_dataset":
                len(unresolved_edges),

            "maximum_recorded_event_duration_ms": (
                max(durations) if durations else None
            ),

            "events": [
                event_preview(event)
                for event in events[:20]
            ]
        })

    result.sort(
        key=lambda item: (
            item["error_log_event_count"],
            item["unique_span_count"]
        ),
        reverse=True
    )

    return {
        "total_records": len(_get_records()),

        "records_with_trace_id": records_with_trace_id,
        "records_without_trace_id": records_without_trace_id,
        "records_with_span_id": records_with_span_id,
        "records_with_parent_span_id": records_with_parent_span_id,

        "unique_trace_ids_represented_in_dataset": len(traces),

        "traces_with_error_log_events": sum(
            1 for trace in result
            if trace["error_log_event_count"] > 0
        ),

        "distinct_parent_child_references":
            total_distinct_parent_edges,

        "resolved_parent_references_in_dataset":
            total_resolved_parent_edges,

        "unresolved_parent_references_in_dataset":
            total_unresolved_parent_edges,

        "trace_samples": result[:10],

        "interpretation_note": (
            "These are trace and span identifiers represented in "
            "the uploaded log records, not necessarily complete "
            "distributed traces. An unresolved parent reference "
            "may mean that its parent span is absent from this "
            "dataset. It does not independently prove broken "
            "instrumentation."
        )
    }

def analyze_service_failures():
    """
    Compare failure patterns across services and time windows.

    All counts are calculated from individual normalized records.
    """

    services = defaultdict(list)

    for record in _get_records():
        service = record.get("service_name") or "unknown"
        services[service].append(record)

    service_results = []

    for service_name, records in services.items():

        errors = [
            record for record in records
            if is_error(record)
        ]

        exceptions = Counter(
            record.get("exception_type")
            for record in errors
            if record.get("exception_type")
        )

        statuses = Counter(
            get_http_status(record)
            for record in records
            if get_http_status(record) is not None
        )

        service_results.append({
            "service_name": service_name,

            "total_records": len(records),
            "error_count": len(errors),
            "non_error_count": len(records) - len(errors),

            "error_rate_percentage": round(
                len(errors) / len(records) * 100, 2
            ) if records else 0,

            "exception_distribution": dict(exceptions),

            "http_status_distribution": dict(statuses),

            "first_event": min(
                (
                    parse_timestamp(r.get("timestamp"))
                    for r in records
                    if parse_timestamp(r.get("timestamp"))
                ),
                default=None
            ),

            "last_event": max(
                (
                    parse_timestamp(r.get("timestamp"))
                    for r in records
                    if parse_timestamp(r.get("timestamp"))
                ),
                default=None
            )
        })

    service_results.sort(
        key=lambda item: item["error_rate_percentage"],
        reverse=True
    )

    return {
        "total_services": len(service_results),
        "service_comparison": service_results,
        "interpretation_note": (
            "Service error rates are based on log-record counts, "
            "not unique requests or transactions."
        )
    }

def get_time_window_events(
    start_time: str,
    end_time: str,
    service_name: str = None,
    severity: str = None,
    limit: int = 50
):
    """
    Retrieve events within a specific time window.

    Args:
        start_time: ISO timestamp marking the beginning.
        end_time: ISO timestamp marking the end.
        service_name: Optional service filter.
        severity: Optional severity filter.
        limit: Maximum number of events to return.
    """

    if limit < 1 or limit > 200:
        return {"error": "Limit must be between 1 and 200."}

    records = filter_by_time(
        _get_records(),
        start_time,
        end_time
    )

    if service_name:
        records = [
            r for r in records
            if r.get("service_name") == service_name
        ]

    if severity:
        records = [
            r for r in records
            if str(r.get("severity") or "").lower()
            == severity.lower()
        ]

    records.sort(
        key=lambda r: parse_timestamp(r.get("timestamp"))
    )

    return {
        "matched_events": len(records),
        "returned_events": min(len(records), limit),
        "events": [
            event_preview(r)
            for r in records[:limit]
        ]
    }

def get_exception_details(
    exception_type: str,
    service_name: str = None
):
    """
    Retrieve exception occurrences, associated HTTP statuses,
    affected services and representative stack traces.
    """

    records = [
        r for r in _get_records()
        if r.get("exception_type") == exception_type
    ]

    if service_name:
        records = [
            r for r in records
            if r.get("service_name") == service_name
        ]

    status_counts = Counter(
        get_http_status(r)
        for r in records
        if get_http_status(r) is not None
    )

    service_counts = Counter(
        r.get("service_name")
        for r in records
        if r.get("service_name")
    )

    return {

        "exception_type": exception_type,

        "occurrences": len(records),

        "affected_services": dict(service_counts),

        "http_status_distribution": dict(status_counts),

        "event_samples": [
            {
                **event_preview(r),
                "stack_trace": r.get("stack_trace")
            }
            for r in records[:5]
        ]
    }

def get_trace_details(trace_id: str):
    """
    Retrieve all available events belonging to a trace ID.
    """

    records = [
        r for r in _get_records()
        if r.get("trace_id") == trace_id
    ]

    records.sort(
        key=lambda r: (
            parse_timestamp(r.get("timestamp"))
            or datetime.min.replace(tzinfo=timezone.utc)
        )
    )

    return {
        "trace_id": trace_id,
        "total_events": len(records),
        "events": [
            event_preview(r)
            for r in records[:50]
        ]
    }

def search_related_events(
    event_id: str = None,
    trace_id: str = None,
    service_name: str = None,
    exception_type: str = None,
    start_time: str = None,
    end_time: str = None,
    limit: int = 50
):
    """
    Search for events related to a given event,
    trace, service, exception or time range.
    """

    if not any([
        event_id,
        trace_id,
        service_name,
        exception_type,
        start_time,
        end_time
    ]):
        return {
            "error": "At least one search condition is required."
        }

    if limit < 1 or limit > 200:
        return {"error": "Limit must be between 1 and 200."}

    records = _get_records()

    if start_time or end_time:
        records = filter_by_time(
            records,
            start_time,
            end_time
        )

    if event_id:
        records = [
            r for r in records
            if r.get("event_id") == event_id
        ]

    if trace_id:
        records = [
            r for r in records
            if r.get("trace_id") == trace_id
        ]

    if service_name:
        records = [
            r for r in records
            if r.get("service_name") == service_name
        ]

    if exception_type:
        records = [
            r for r in records
            if r.get("exception_type") == exception_type
        ]

    records.sort(
        key=lambda r: parse_timestamp(r.get("timestamp"))
        or datetime.min.replace(tzinfo=timezone.utc)
    )

    return {
        "matched_events": len(records),
        "events": [
            event_preview(r)
            for r in records[:limit]
        ]
    }
