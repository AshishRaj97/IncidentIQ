canonical_schema = {

    # Event identification
    "event_id": "Unique identifier of the event or record",
    "timestamp": "Time when the event occurred in ISO-8601 format",
    "event_type": "Type of record: log, metric, trace, or event",

    # Application information
    "service_name": "Name of the application, service, or component",
    "service_version": "Application or service build/deployment version",
    "environment": "Deployment environment such as production, staging, or development",

    # Event details
    "severity": "Severity such as critical, high, medium, low, info, warning, or error",
    "message": "Human-readable description of the event or log",

    # Infrastructure
    "resource_id": "Identifier of the infrastructure resource",
    "resource_type": "Type of resource such as host, container, pod, or virtual machine",
    "host_name": "Hostname or machine name that generated the event",
    "region": "Geographical or cloud deployment region",

    # Distributed tracing
    "trace_id": "Identifier of the distributed trace",
    "span_id": "Identifier of the current trace span",
    "parent_span_id": "Identifier of the parent span",
    "request_id": "Identifier of the application request",

    # HTTP
    "http_method": "HTTP request method such as GET, POST, PUT, or DELETE",
    "http_status_code": "HTTP response status code",
    "duration_ms": "Request or operation duration in milliseconds",

    # Exceptions
    "exception_type": "Exception or error class name",
    "exception_message": "Description of the exception",
    "stack_trace": "Stack trace associated with the exception",

    # Metrics
    "metric_name": "Name of the measured metric",
    "metric_value": "Numeric value of the measured metric",
    "metric_unit": "Unit of measurement such as percent, bytes, or milliseconds",
    "metric_type": "Metric type such as counter, gauge, or histogram",

    # Incident
    "incident_id": "Identifier of an associated incident",

    # Source
    "source": "Origin of the uploaded data, such as application or monitoring tool"
}