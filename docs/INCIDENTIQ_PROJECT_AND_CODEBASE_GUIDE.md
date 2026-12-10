# IncidentIQ — Project and Codebase Guide

> **Repository:** `AshishRaj97/IncidentIQ`  
> **Branch documented:** `main`  
> **Purpose of this document:** Explain the product, the capabilities implemented in the current repository, the end-to-end workflow, and the responsibility of every tracked project file.  
> **Scope note:** This guide describes the code currently present on `main`. It separates implemented functionality from planned product direction.

---

## 1. What is IncidentIQ?

**IncidentIQ is an application incident investigation platform that turns uploaded application log data into normalized records, operational evidence, a data-driven dashboard, and an AI-assisted investigation report.**

Different applications and logging systems often use different field names and structures for similar information. One source may use `service`, another may use `service_name`; one may store an HTTP status inside a nested object, while another may use a flat field. IncidentIQ is designed to accept these varying JSON structures and organize their information into a shared canonical structure before analysis.

The current implementation is a **file-based demonstration**. A user uploads one JSON file for an analysis run. The backend discovers its fields, uses Gemini to map source fields to the canonical schema, normalizes the records, calculates evidence with Python, builds dashboard widget specifications, and then asks a Gemini investigation agent to interpret the evidence and produce a report.

## 2. Main goal

The main goal of IncidentIQ is to help an engineering team move from raw application events to a more structured understanding of an incident.

The current implementation focuses on five outcomes:

1. **Understand different input schemas.** Discover field names, nested paths, data types, sample values, and field frequency from uploaded JSON records.
2. **Create a consistent data structure.** Map source fields to a separately maintained canonical schema and preserve fields that are additional or uncertain instead of silently discarding them.
3. **Calculate evidence deterministically.** Use Python to calculate error, HTTP, latency, time, trace, and service-level analysis.
4. **Present the available evidence.** Build dashboard widgets from the analysis results and only show widgets for which the input data provides usable signals.
5. **Explain findings.** Use an AI investigation agent to examine the Python-generated insights, call approved evidence-retrieval tools where needed, and produce a technical report.

IncidentIQ is intended to support investigation, not to make unsupported claims. The investigation logic distinguishes directly observed facts, same-record associations, hypotheses, and verified causes. A correlation or repeated error is not automatically proof of a root cause.

## 3. What is available right now?

### 3.1 User-facing application

The React frontend currently provides these pages:

| Page | Current purpose |
|---|---|
| **Overview / Home** | Introduces IncidentIQ and links to the upload and platform pages. |
| **Platform** | Explains the current workflow, input expectations, canonical mapping idea, and planned direction. |
| **Upload** | Accepts one `.json` file, submits it to the API, and polls the processing job for progress. |
| **Dashboard** | Displays dataset context, metrics, charts, tables, and limitations returned by the backend. |
| **Report** | Retrieves and renders the AI-generated investigation report, or displays an error if the report is unavailable. |

### 3.2 Current input support

- One JSON file is uploaded per analysis run.
- The JSON root can be an array of record objects, or an object containing a non-empty property whose value is an array of record objects.
- The parser discovers fields from nested dictionaries and arrays as well as ordinary fields.
- The current interface accepts JSON files only.
- The current workflow is upload-based; it does not continuously ingest telemetry.

### 3.3 Mapping and normalization

- Source fields are discovered before mapping.
- Gemini is used by `mapping_agent.py` to compare the discovered source catalog with `canonical_schema` from `schema.py`.
- The mapping response classifies discovered fields into:
  - `field_mapping`: a confident source-to-canonical mapping.
  - `additional_fields`: retained fields that do not map to a canonical field.
  - `uncertain_fields`: retained fields for which a confident target cannot be chosen.
- The mapping is validated before normalization.
- Normalized records use the canonical field names and retain additional and uncertain values in metadata.
- Conflicting source values that map to the same canonical field are retained in an `_mapping_conflicts` metadata entry.

**Important runtime detail:** Gemini field mapping is part of the main upload pipeline. If the mapping request fails, the current pipeline marks the upload as failed; it does not currently fall back to a complete deterministic mapping. This is different from the later AI investigation-report stage.

### 3.4 Python analysis currently implemented

The analysis tools in `Tool_calling.py` currently provide:

- Dataset overview: record count, time range, services, hosts, regions, environments, and severity distribution.
- Error analysis: error counts and percentage, frequent exception types, affected services, recurring messages, and sample events.
- HTTP analysis: status-code distribution, client/server error counts, and status/severity combinations.
- Error associations: same-record combinations of exceptions, HTTP statuses, and services. These are associations, not proof of causation.
- Latency analysis: count, average, median, p95, p99, maximum, comparisons across error/severity/HTTP groups, and slow event samples.
- Time-pattern analysis: 15-minute buckets, event/error counts, error rates, and heuristic elevated periods.
- Trace analysis: represented trace IDs, unique span IDs, parent-child references, unresolved parent references, and trace samples.
- Service comparison: event counts, error counts, error rates, exception distributions, HTTP status distributions, and first/last event times.
- Evidence retrieval: events in a time window, exception details, trace details, and related-event searches.

Time-period flags are heuristic indicators, not a statistical anomaly detector. Trace results describe identifiers and relationships represented in the uploaded records; they do not guarantee that a complete distributed trace has been uploaded. Counts are log-record counts, not automatically unique requests, customers, or transactions.

### 3.5 Dashboard currently implemented

The backend constructs dashboard widget specifications from the Python analysis results. Depending on available data, the current dashboard can show:

- Metric cards for log events, error events, error rate, and p95 latency.
- Severity distribution.
- HTTP status distribution.
- Error events by service.
- Most frequent exceptions.
- Error rate by service.
- A table of heuristic elevated-error periods.

Widgets are created only when the corresponding analysis data exists. The dashboard also shows dataset time range, detected services, environments, regions, and interpretation limitations.

### 3.6 AI investigation report

After the Python insights and dashboard data have been prepared, `investigating_agent.py` sends the initial insights to Gemini with an investigation system instruction and a set of Python evidence tools.

The agent can request additional evidence through tools such as error analysis, time-window retrieval, exception details, trace details, and related-event search. The current automatic function-calling configuration allows up to eight remote tool calls per agent run.

The report instructions require the agent to distinguish observed evidence, associations, hypotheses, and verified causes; state confidence and missing evidence; avoid treating correlations as causation; and separate observed application errors from potential or confirmed customer impact.

**The dashboard and report are separate stages:** the dashboard is saved before the AI report is run. If the report stage fails, the API is designed to keep the dashboard available and mark the job as completed with warnings.

---

## 4. Current architecture and processing flow

```text
User
  |
  v
React + Vite frontend
  |
  | POST /api/v1/uploads
  v
FastAPI application (main.py)
  |
  +--> Save original JSON under store/raw_files/
  |
  +--> data_processing.py
  |      Load JSON and discover source fields
  |
  +--> mapping_agent.py
  |      Gemini maps discovered fields to canonical schema
  |      schema.py supplies canonical_schema
  |
  +--> mapping_helpers.py
  |      Validate mapping and normalize each record
  |      Preserve additional and uncertain source fields
  |
  +--> Save normalized JSON under store/normalized_files/
  |
  +--> Tool_calling.py
  |      Run deterministic Python analysis
  |
  +--> main.py / build_dashboard()
  |      Build data-driven dashboard widget specifications
  |
  +--> Save dataset, insights, mapping, and dashboard
  |
  +--> investigating_agent.py
         Gemini interprets insights and can call Python tools
         |
         v
      Investigation report (when successful)

Frontend polls job status, then retrieves dashboard and report data.
```

### 4.1 Important implementation boundaries

- **No database is currently configured.** Job and dataset registries are Python in-memory dictionaries in `main.py`.
- **Restart behavior:** restarting the backend clears the in-memory job and dataset metadata. Uploaded files are written to the backend filesystem, but the repository does not configure a persistent storage volume for deployment.
- **Single-process analysis state:** `Tool_calling.py` stores the active normalized dataset in the module-level `NORMALIZED_RECORDS` variable. `main.py` uses `PIPELINE_LOCK` to serialize upload processing and avoid one run replacing the evidence for another run while analysis is active. This is a demo-oriented arrangement, not a scalable multi-worker or concurrent multi-user design.
- **Authentication is not implemented.** The current demo does not include user login or account-based access control.
- **Continuous monitoring is not implemented.** The current workflow starts when a user uploads a JSON file.
- **Gemini availability affects AI steps.** Field mapping is required by the current upload pipeline. The investigation report is a later optional stage from the dashboard's perspective.

---

## 5. Backend files

### 5.1 `main.py` — FastAPI entry point and orchestration

**Responsibility:** Creates the FastAPI application, configures CORS, receives uploads, coordinates the processing pipeline, tracks job/dataset state, and exposes the API routes consumed by the frontend.

**Module-level state and setup:**
- `app`: FastAPI application instance.
- `JOBS`: in-memory upload-job registry.
- `DATASETS`: in-memory dataset registry containing mapping, normalized preview, insights, dashboard, and report state.
- `PIPELINE_LOCK`: serializes the current dataset-analysis pipeline because the evidence tools share module-level record state.
- `RAW_DIR` and `NORMALIZED_DIR`: local storage directories created under `store/`.

**Functions:**

| Function | Description |
|---|---|
| `utc_now()` | Returns the current UTC timestamp as an ISO-formatted string. Used for job and dataset timestamps. |
| `safe_json(value)` | Converts values through JSON serialization/deserialization, using string conversion for otherwise non-serializable values. Used to make stored API data JSON-safe. |
| `build_dashboard(insights)` | Converts Python analysis results into the dataset metadata and widget specifications returned by the dashboard API. It only adds widgets when supporting data is present. |
| `add_metric(...)` *(nested helper)* | Adds a metric-card widget when its value is not `None`. Defined inside `build_dashboard`. |
| `update_job(job_id, **changes)` | Updates an in-memory job and refreshes its `updated_at` timestamp. |
| `process_upload(job_id)` | Runs the main upload pipeline: load and discover fields, Gemini mapping, normalization, save normalized data, run Python analysis, build/store the dashboard, and run the AI report stage. It updates progress and failure/warning states. |

**API route handlers:**

| HTTP route | Handler | Description |
|---|---|---|
| `GET /api/v1/health` | `health()` | Returns a basic API health response. |
| `POST /api/v1/uploads` | `upload_json(...)` | Validates and stores a JSON upload, creates a job, schedules background processing, and returns the job ID. |
| `GET /api/v1/uploads/{job_id}` | `get_upload_status(job_id)` | Returns the current processing status and progress for a job. |
| `GET /api/v1/datasets` | `list_datasets()` | Lists datasets currently held in memory. |
| `GET /api/v1/datasets/{dataset_id}` | `get_dataset(dataset_id)` | Returns summary metadata for one dataset. |
| `GET /api/v1/datasets/{dataset_id}/mapping` | `get_mapping(dataset_id)` | Returns the discovered source catalog and mapping result. |
| `GET /api/v1/datasets/{dataset_id}/normalized` | `get_normalized_preview(dataset_id)` | Returns a preview of normalized records and the total record count. |
| `GET /api/v1/datasets/{dataset_id}/dashboard` | `get_dashboard(dataset_id)` | Returns the dashboard dataset context, widgets, and limitations. |
| `GET /api/v1/datasets/{dataset_id}/insights` | `get_insights(dataset_id)` | Returns the complete Python-generated insight object. |
| `GET /api/v1/datasets/{dataset_id}/report` | `get_report(dataset_id)` | Returns the AI report, a processing response, or a report-failure response. |
| `GET /api/v1/datasets/{dataset_id}/normalized-file` | `get_normalized_file(dataset_id)` | Returns the full normalized JSON file for the dataset. |

### 5.2 `data_processing.py` — Raw JSON loading and field-discovery entry point

**Responsibility:** Reads an uploaded JSON file, extracts its list of record objects, and calls the field-discovery logic.

| Function | Description |
|---|---|
| `load_and_process_data(file_path)` | Resolves and opens the input path, parses JSON, accepts a root list or an object containing a qualifying list of record dictionaries, discovers the source catalog, and returns `(records, source_catalog)`. |
| `normalize_and_save_records(records, mapping, schema, filename=...)` | Supporting utility that normalizes records and writes them under `store/normalized_files/`. The current FastAPI orchestration in `main.py` performs normalization and saving directly rather than calling this helper. |

### 5.3 `schema.py` — Canonical schema definition

**Responsibility:** Defines `canonical_schema`, the shared target structure used by the mapping and normalization stages. It is a Python dictionary whose keys represent canonical fields and whose values describe their meaning.

The current schema covers event identity and time, application/service information, severity and message, infrastructure details, distributed tracing identifiers, HTTP request details, exceptions and stack traces, metrics, incident identifiers, and data source information.

Keeping this schema outside the Gemini system instruction allows the target structure to be updated independently of the agent's general mapping rules.

### 5.4 `mapping_agent.py` — Gemini field-mapping agent

**Responsibility:** Uses the discovered source catalog and canonical schema to request a structured mapping from Gemini.

| Function | Description |
|---|---|
| `run_mapping_agent(source_catalog, schema)` | Creates the Gemini client from environment configuration, sends the canonical schema and source catalog with the mapping instructions, requests a structured `FieldMappingResponse`, checks that a parsed response exists, validates it, and returns the mapping result. |

This module defines the mapping agent's system instructions. It does not define the canonical schema itself; that is provided by `schema.py`.

### 5.5 `mapping_helpers.py` — Mapping models, discovery, validation, and normalization

**Responsibility:** Contains the Pydantic response models and deterministic helper logic used around Gemini mapping.

**Pydantic models:**

| Model | Description |
|---|---|
| `FieldMappingItem` | One confident mapping from an exact source field path to a canonical target field. |
| `AdditionalFieldItem` | A source field retained outside the canonical mapping, with usefulness classification and a reason. |
| `UncertainFieldItem` | A source field whose target is uncertain, with possible targets and an explanation. |
| `FieldMappingResponse` | The complete structured result containing mapped, additional, and uncertain field lists. |

**Functions:**

| Function | Description |
|---|---|
| `discover_fields(records)` | Scans all input records and builds a source catalog containing field paths, data types, list element types, sample values, and presence counts. Supports nested dictionaries and arrays. |
| `add_sample(path, value)` *(nested helper)* | Adds a bounded, de-duplicated sample representation for a discovered field. Defined inside `discover_fields`. |
| `inspect(value, path, record_fields)` *(nested helper)* | Recursively traverses dictionaries and lists to discover nested source paths. Defined inside `discover_fields`. |
| `validate_mapping(result, source_catalog, schema)` | Checks that each source field is known, each target belongs to the canonical schema, and every discovered source field is classified exactly once without duplicate classifications. |
| `get_nested_value(record, field_path)` | Extracts a source value using dotted paths and the `[]` notation for arrays, such as `http.status` or `events[].message`. |
| `extract(current, index)` *(nested helper)* | Recursively follows path components during nested field extraction. Defined inside `get_nested_value`. |
| `normalize_record(record, mapping, schema)` | Creates a canonical record, applies confident mappings, and preserves additional and uncertain values in metadata. It also records conflicting values when multiple source fields map to the same target. |
| `normalize_records(records, mapping, schema)` | Applies `normalize_record` to every input record and returns the normalized list. |

### 5.6 `investigating_helpers.py` — Shared investigation utilities

**Responsibility:** Provides reusable functions for parsing timestamps, classifying events, validating values, creating event previews, and loading/filtering normalized records. These helpers are used by the analysis tools and the older CLI workflow.

| Function | Description |
|---|---|
| `parse_timestamp(value)` | Parses an ISO-style timestamp and returns a timezone-aware datetime, or `None` when it cannot be parsed. |
| `is_error(record)` | Treats critical/error/fatal severity or an HTTP status of 500 or higher as an investigation error. |
| `get_severity_class(record)` | Classifies application severity independently of HTTP status. |
| `get_http_status(record)` | Safely converts the normalized HTTP status to an integer. |
| `get_http_class(record)` | Classifies the HTTP status into success, redirect, client error, server error, unknown, or other. |
| `classify_record(record)` | Returns the severity class, HTTP class, and investigation-error flag for one record. |
| `get_valid_duration(record)` | Returns a finite, non-negative duration in milliseconds, or `None` if invalid. |
| `get_percentile(values, percentile)` | Calculates a percentile using linear interpolation. |
| `event_preview(record)` | Selects a concise set of canonical event fields for evidence and tool output. |
| `filter_by_time(records, start_time, end_time)` | Filters records using optional timestamp boundaries. Records without a valid timestamp are excluded from this time-filtered result. |
| `extract_normalized_records(data)` | Extracts normalized records from supported list or dictionary structures and unwraps the current `normalized_record` object when present. |
| `load_normalized_file(file_path)` | Loads a JSON file and returns the extracted normalized records. |

### 5.7 `Tool_calling.py` — Python analysis and evidence-retrieval tools

**Responsibility:** Contains deterministic analysis functions and focused retrieval functions that are made available to the Gemini investigation agent.

The module stores the active normalized dataset in the module-level `NORMALIZED_RECORDS` list. Call `set_normalized_records()` before using the analysis or retrieval tools.

| Function | Description |
|---|---|
| `set_normalized_records(records)` | Validates and sets the active normalized record list used by the tools. |
| `get_normalized_records_count()` | Returns the number of records currently loaded. |
| `_require_records()` | Internal guard that raises an error when no normalized records are loaded. |
| `get_dataset_overview()` | Returns total records, time range, service counts, hosts, regions, environments, and severity distribution. |
| `analyze_errors()` | Calculates error counts and rate, top exception types, errors by service, recurring messages, and representative error samples. |
| `analyze_http_status()` | Calculates status-code distribution, client/server error counts and percentages, and status/severity combinations. |
| `analyze_error_correlations()` | Measures same-record associations among exception types, HTTP statuses, and services. Its output explicitly does not establish causation. |
| `analyze_latency()` | Calculates latency statistics overall and across error/severity/HTTP groups, including percentiles, exception/status breakdowns, and slowest samples. |
| `calculate_latency_stats(values)` *(nested helper)* | Calculates count, average, median, p95, p99, and maximum for a list of durations. Defined inside `analyze_latency`. |
| `analyze_time_patterns()` | Groups timestamped events into 15-minute buckets and flags heuristic elevated periods using event-count and error-rate-difference thresholds. |
| `analyze_traces()` | Summarizes trace IDs, unique spans, represented parent-child references, unresolved parent references, affected services, and sample events. |
| `analyze_service_failures()` | Compares services by record count, error count/rate, exception distribution, HTTP statuses, and observed time range. |
| `get_time_window_events(start_time, end_time, service_name=None, severity=None, limit=50)` | Retrieves a bounded set of events inside a time window, optionally filtered by service and severity. |
| `get_exception_details(exception_type, service_name=None)` | Retrieves occurrences of an exception, affected services, HTTP status distribution, and sample records with stack traces. |
| `get_trace_details(trace_id)` | Retrieves events represented in a particular trace ID, ordered by timestamp. |
| `search_related_events(...)` | Searches records using one or more event ID, trace ID, service, exception, or time-range conditions. |

### 5.8 `investigating_agent.py` — Gemini investigation agent

**Responsibility:** Runs the second Gemini stage after Python has calculated the initial insights.

| Function | Description |
|---|---|
| `run_investigation_agent(insights)` | Creates the Gemini client, builds the investigation prompt from the Python insights, supplies the investigation system instruction and approved Python tools, enables automatic function calling with a maximum of eight remote calls, and returns the generated report text. |

The system instruction sets evidence-handling rules and a structured technical report outline. The agent is instructed not to treat event counts as unique transactions, not to infer unavailable infrastructure facts, and not to present correlation as causation.

### 5.9 `main2.py` — Previous command-line investigation runner

**Responsibility:** Retains an earlier local/CLI way to run the investigation stage from an already-normalized JSON file. It is not the FastAPI entry point used by the deployed website.

| Function | Description |
|---|---|
| `main()` | Loads the configured normalized file, initializes `Tool_calling.py` with those records, calculates the initial Python insights, runs the Gemini investigation agent, prints the report, and returns the records, insights, and report. |

The script currently points to `store/normalized_files/normalized_payment_logs.json`. The website pipeline is orchestrated by `main.py`.

---

## 6. Frontend files

### 6.1 `frontend/src/App.tsx` — Pages and UI components

**Responsibility:** Defines the routes, shared layout, home/platform/upload pages, dashboard, and report page.

| Component / function | Description |
|---|---|
| `Brand()` | Renders the IncidentIQ brand mark and wordmark. |
| `Header()` | Renders the top navigation and upload call-to-action. |
| `Footer()` | Renders the footer brand and demo status text. |
| `Shell({ children })` | Wraps a page with the shared header and footer. |
| `Eyebrow({ children })` | Renders the small section-label treatment used across pages. |
| `SectionTitle({ eyebrow, title, body })` | Renders a reusable section heading and optional body text. |
| `Home()` | Renders the overview/landing page and product workflow introduction. |
| `Platform()` | Explains the current platform workflow, JSON input shape, canonical field concepts, implemented capabilities, and roadmap. |
| `Upload()` | Handles file selection, drag-and-drop, JSON extension checking, upload submission, job polling, progress display, and navigation when the dashboard is ready. Its local `choose()` helper validates the selected filename; `submit()` sends the file through `uploadFile()`. |
| `MetricCard({ widget })` | Displays a metric widget returned by the backend. |
| `ChartWidget({ widget })` | Displays bar or donut chart widgets using Recharts. |
| `TableWidget({ widget })` | Displays tabular widgets such as elevated time periods. |
| `Dashboard()` | Loads dataset metadata and dashboard data, renders metric/chart/table widgets, and displays data limitations. |
| `Report()` | Loads the dataset and report status, polls while the report is processing, and renders the completed Markdown report or an error state. |
| `App()` | Defines the React Router routes for home, platform, upload, dashboard, and report pages. |

### 6.2 `frontend/src/api.ts` — Frontend API client

**Responsibility:** Centralizes HTTP requests from the React application to the FastAPI backend. The API base URL comes from `VITE_API_URL`, with a localhost fallback for development.

| Function / export | Description |
|---|---|
| `request<T>(path, init?)) | Sends a fetch request to the configured API base, parses JSON, and raises a readable error when the response is not successful. |
| `uploadFile(file)` | Sends the selected file as multipart form data to `POST /api/v1/uploads`. |
| `getJob(id)` | Retrieves processing progress for an upload job. |
| `getDashboard(id)` | Retrieves dashboard data for a dataset. |
| `getReport(id)` | Retrieves report status and report content/error. |
| `getDataset(id)` | Retrieves dataset summary metadata. |
| `API_BASE` | Exposes the selected API base URL. |

### 6.3 `frontend/src/types.ts` — Shared TypeScript data contracts

Defines the frontend types used for API responses and dashboard rendering:

- `Job`: upload job identity, file name, status, stage, progress, message, dashboard/report readiness, and optional warning/error fields.
- `Widget`: metric, donut, bar, or table widget structure, including title, value, suffix, note, data, and columns.
- `DashboardData`: dataset context, widget list, generation timestamp, and limitations.

### 6.4 `frontend/src/main.tsx` — React application bootstrap

Imports React, React DOM, BrowserRouter, the root `App` component, and global CSS. It mounts the application into the `root` element and wraps it in React Strict Mode and BrowserRouter.

### 6.5 `frontend/src/styles.css` — Application styles

Contains the frontend's global styling, page layout, navigation, buttons, upload states, dashboard cards/charts/tables, report presentation, responsive behavior, and visual theme. It does not define application logic functions.

### 6.6 `frontend/src/vite-env.d.ts` — Vite TypeScript declarations

Provides Vite client type declarations so TypeScript understands Vite-specific environment and module types.

### 6.7 `frontend/index.html` — HTML entry document

Defines the browser document metadata, page title, theme color, description, root mount element, and module script that loads `src/main.tsx`.

---

## 7. Frontend and deployment configuration files

| File | Responsibility |
|---|---|
| `frontend/package.json` | Defines the frontend package name, React/Vite/TypeScript/UI dependencies, and scripts such as `npm run dev`, `npm run build`, and `npm run preview`. |
| `frontend/package-lock.json` | Locks the resolved npm dependency tree for repeatable installs. It is generated dependency metadata and does not contain application functions. |
| `frontend/vite.config.ts` | Configures Vite with the React plugin and local development server port 5173. |
| `frontend/tsconfig.json` | Configures TypeScript compilation for the frontend source, including ES2021, DOM libraries, strict checking, and React JSX. |
| `frontend/tsconfig.node.json` | TypeScript configuration for Node-side Vite configuration files. |
| `frontend/tailwind.config.js` | Configures Tailwind's source-file scanning and theme extension point. |
| `frontend/postcss.config.js` | Registers Tailwind CSS and Autoprefixer with PostCSS. |
| `render.yaml` | Declares the Render web service: Python runtime, service name, deployment region/plan, build command, Uvicorn start command, health-check route, Python version, Gemini model, and environment variables that must be supplied. |
| `requirements.txt` | Lists backend Python dependencies: FastAPI, Uvicorn, multipart upload support, Google GenAI SDK, Pydantic, and python-dotenv. |
| `.gitignore` | Excludes environment files/secrets, Python virtual environments/cache, Node dependencies/build output, local IDE files, logs, and generated upload/normalized data. It retains the `.gitkeep` placeholders. |

### 7.1 Runtime environment variables

**Backend (Render or local backend environment):**

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Secret API key used by the Gemini mapping and investigation agents. Keep it out of source control and frontend code. |
| `GEMINI_MODEL` | Gemini model identifier. The repository's Render blueprint defaults to `gemini-2.5-flash`. |
| `CORS_ORIGINS` | Comma-separated frontend origins allowed by FastAPI CORS middleware. |
| `PYTHON_VERSION` | Python version requested by the Render blueprint. |

**Frontend (Vercel or local frontend environment):**

| Variable | Purpose |
|---|---|
| `VITE_API_URL` | Base URL used by `frontend/src/api.ts` for backend requests. The frontend has a localhost fallback for development. |

Do not place `GEMINI_API_KEY` in a `VITE_...` variable. Vite-exposed variables are available to browser-side code and must not contain secrets.

---

## 8. Storage folders

| Path | Purpose |
|---|---|
| `store/raw_files/.gitkeep` | Keeps the raw upload directory in the repository while generated upload files remain ignored by Git. |
| `store/normalized_files/.gitkeep` | Keeps the normalized-output directory in the repository while generated normalized files remain ignored by Git. |

The actual uploaded and normalized JSON files are created at runtime; they are not committed as part of the source repository.

---

## 9. API route reference

The following routes are currently defined by `main.py`:

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Health check. |
| POST | `/api/v1/uploads` | Upload a JSON file and create a processing job. |
| GET | `/api/v1/uploads/{job_id}` | Read job status and progress. |
| GET | `/api/v1/datasets` | List in-memory datasets. |
| GET | `/api/v1/datasets/{dataset_id}` | Read dataset metadata. |
| GET | `/api/v1/datasets/{dataset_id}/mapping` | Read discovered fields and mapping output. |
| GET | `/api/v1/datasets/{dataset_id}/normalized` | Read a normalized-record preview. |
| GET | `/api/v1/datasets/{dataset_id}/dashboard` | Read dashboard widget data. |
| GET | `/api/v1/datasets/{dataset_id}/insights` | Read Python-generated analysis results. |
| GET | `/api/v1/datasets/{dataset_id}/report` | Read AI report status/content. |
| GET | `/api/v1/datasets/{dataset_id}/normalized-file` | Download/read the full normalized JSON response. |

FastAPI's interactive API documentation is available at `/docs` when the backend is running.

---

## 10. Planned direction — not currently implemented

The following capabilities are product direction or possible future work. They are **not active features in the current repository**:

- Continuous or streaming application monitoring.
- Direct Prometheus, Sentry, or OpenTelemetry integrations.
- Webhook-based telemetry ingestion.
- Live alerting and notifications.
- Automated incident lifecycle management.
- Persistent database storage and durable job history.
- User authentication, organizations, and access control.
- Production-grade multi-worker concurrency and isolated dataset context for every job.
- Dashboard customization such as user-controlled widget positioning and resizing.

These items should be treated as future enhancements rather than current demo capabilities.

---

## 11. Quick local development reference

### Backend

From the repository root:

```bash
python -m venv .venv
# Activate the virtual environment for your operating system.
pip install -r requirements.txt
```

Create a local `.env` file with the backend variables, then run:

```bash
python -m uvicorn main:app --reload
```

The backend is normally available at `http://127.0.0.1:8000`, with interactive documentation at `http://127.0.0.1:8000/docs`.

### Frontend

From the `frontend/` directory:

```bash
npm install
npm run dev
```

The Vite development server is configured for `http://localhost:5173`. Set `VITE_API_URL` when the backend is running at a different address.

### Production entry points

- **Backend:** `main.py`, started by Uvicorn using the Render service configuration.
- **Frontend:** `frontend/`, built with Vite and served by Vercel using the frontend directory as the project root.

---

## 12. Summary

IncidentIQ currently implements a complete **single-file, upload-driven application-log analysis demonstration**:

- Discover variable JSON source fields.
- Use Gemini to map source fields to a separate canonical schema.
- Normalize records and preserve additional/uncertain data.
- Calculate deterministic Python evidence.
- Generate dashboard widgets from the available data.
- Use a Gemini agent and Python evidence tools to create an investigation report.

The current strengths are flexible field discovery, separation of schema from mapping instructions, deterministic evidence calculations, evidence-aware report instructions, and a dashboard that adapts to available analysis results.

The current limitations are equally important: the app is not a continuous monitoring platform yet; it has no database or authentication; job/dataset metadata is held in memory; the analysis tools share module-level dataset state; and Gemini availability is required for field mapping and for the AI report.

This document should be updated whenever the implementation changes so that the project description and code reference remain aligned with the repository.
