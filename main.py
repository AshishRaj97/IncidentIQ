"""IncidentIQ FastAPI application and upload-to-investigation orchestration."""
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from data_processing import load_and_process_data
from mapping_agent import run_mapping_agent
from mapping_helpers import normalize_records
from schema import canonical_schema
from Tool_calling import create_analysis_tools
from investigating_agent import run_investigation_agent

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "store" / "raw_files"
NORMALIZED_DIR = BASE_DIR / "store" / "normalized_files"
RAW_DIR.mkdir(parents=True, exist_ok=True)
NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_SIZE_MB = int(
    os.getenv("MAX_UPLOAD_SIZE_MB", "25")
)

MAX_UPLOAD_SIZE_BYTES = (
    MAX_UPLOAD_SIZE_MB * 1024 * 1024
)

ALLOWED_EXTENSIONS = {
    ".json",
    ".jsonl",
    ".ndjson",
    ".csv",
    ".tsv",
    ".xlsx",
    ".log",
    ".txt",
}

app = FastAPI(
    title="IncidentIQ API",
    version="1.0.0",
    description="File-based application log analysis and incident investigation.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

JOBS: dict[str, dict[str, Any]] = {}
DATASETS: dict[str, dict[str, Any]] = {}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_json(value):
    return json.loads(json.dumps(value, default=str, ensure_ascii=False))


def build_dashboard(insights: dict) -> dict:
    """Build chart specifications only from fields returned by Python analysis."""
    overview = insights.get("dataset_overview", {})
    errors = insights.get("error_analysis", {})
    http = insights.get("http_analysis", {})
    latency = insights.get("latency_analysis", {})
    time_data = insights.get("time_analysis", {})
    services = insights.get("service_failures", {}).get("service_comparison", [])
    widgets = []

    def add_metric(key, title, value, suffix="", note=""):
        if value is not None:
            widgets.append({"id": key, "type": "metric", "title": title,
                            "value": value, "suffix": suffix, "note": note})

    add_metric("total-events", "Log events", overview.get("total_records"), note="Records in uploaded dataset")
    add_metric("error-events", "Error events", errors.get("total_errors"), note="Based on severity and HTTP server errors")
    add_metric("error-rate", "Error rate", errors.get("error_percentage"), "%", "Error events / all records")
    overall = latency.get("overall_latency", {})
    add_metric("p95-latency", "P95 latency", overall.get("p95_ms"), " ms",
               f"Based on {overall.get('count', 0)} records with valid latency")

    severity = overview.get("severity_distribution") or {}
    if severity:
        widgets.append({"id":"severity-distribution","type":"donut","title":"Severity distribution",
                        "data":[{"name":str(k),"value":v} for k,v in severity.items()]})
    status = http.get("status_distribution") or {}
    if status:
        widgets.append({"id":"http-status","type":"bar","title":"HTTP status distribution",
                        "data":[{"name":str(k),"value":v} for k,v in sorted(status.items(), key=lambda x:int(x[0]))]})
    by_service = errors.get("errors_by_service") or {}
    if by_service:
        widgets.append({"id":"service-errors","type":"bar","title":"Error events by service",
                        "data":[{"name":str(k),"value":v} for k,v in by_service.items()]})
    exceptions = errors.get("top_exceptions") or []
    if exceptions:
        widgets.append({"id":"top-exceptions","type":"bar","title":"Most frequent exceptions",
                        "data":[{"name":x.get("exception_type","Unknown"),"value":x.get("count",0)} for x in exceptions]})
    if services:
        widgets.append({"id":"service-error-rate","type":"bar","title":"Error rate by service",
                        "data":[{"name":x.get("service_name","Unknown"),"value":x.get("error_rate_percentage",0)} for x in services],
                        "suffix":"%"})
    elevated = time_data.get("elevated_periods") or []
    if elevated:
        widgets.append({"id":"elevated-periods","type":"table","title":"Elevated error periods",
                        "columns":["start_time","total_events","total_errors","weighted_error_rate_percentage"],
                        "data":[{"start_time":x.get("start_time"),"total_events":x.get("total_events"),
                                 "total_errors":x.get("total_errors"),
                                 "weighted_error_rate_percentage":x.get("weighted_error_rate_percentage")} for x in elevated[:12]]})
    return {
        "dataset": {
            "total_records": overview.get("total_records"),
            "time_range": overview.get("time_range"),
            "services": overview.get("services", {}),
            "environments": overview.get("environments", []),
            "regions": overview.get("regions", []),
        },
        "widgets": widgets,
        "generated_at": utc_now(),
        "limitations": ["Charts are generated only when the uploaded data contains the required fields.",
                        "Event counts represent log records, not unique customer transactions."],
    }


def update_job(job_id: str, **changes):
    JOBS[job_id].update(changes)
    JOBS[job_id]["updated_at"] = utc_now()



def process_upload(job_id: str):
    job = JOBS[job_id]

    raw_path = Path(job["raw_path"])
    normalized_path = NORMALIZED_DIR / f"{job_id}_normalized.json"

    try:
        update_job(
            job_id,
            status="processing",
            stage="discovering_fields",
            progress=10,
            message="Reading uploaded file and discovering source fields"
        )

        records, source_catalog = load_and_process_data(raw_path)

        update_job(
            job_id,
            stage="mapping_fields",
            progress=25,
            message="Mapping source fields to the canonical schema"
        )

        mapping = run_mapping_agent(
            source_catalog=source_catalog,
            schema=canonical_schema
        )

        update_job(
            job_id,
            stage="normalizing",
            progress=45,
            message="Normalizing records and preserving unmapped fields"
        )

        normalized = normalize_records(
            records=records,
            mapping=mapping,
            schema=canonical_schema
        )

        with normalized_path.open("w", encoding="utf-8") as f:
            json.dump(
                normalized,
                f,
                indent=2,
                ensure_ascii=False,
                default=str
            )

        canonical_records = [
            item["normalized_record"]
            for item in normalized
        ]

        # Create analysis tools bound exclusively to this dataset.
        analysis_tools = create_analysis_tools(canonical_records)

        update_job(
            job_id,
            stage="python_analysis",
            progress=60,
            message="Calculating dataset metrics and evidence"
        )

        # Run initial Python analysis using this dataset's tools.
        insights = {
            "dataset_overview":
                analysis_tools["get_dataset_overview"](),

            "error_analysis":
                analysis_tools["analyze_errors"](),

            "http_analysis":
                analysis_tools["analyze_http_status"](),

            "error_correlations":
                analysis_tools["analyze_error_correlations"](),

            "latency_analysis":
                analysis_tools["analyze_latency"](),

            "time_analysis":
                analysis_tools["analyze_time_patterns"](),

            "trace_analysis":
                analysis_tools["analyze_traces"](),

            "service_failures":
                analysis_tools["analyze_service_failures"](),
        }

        dashboard = build_dashboard(insights)

        dataset_id = job_id

        DATASETS[dataset_id] = {
            "id": dataset_id,
            "name": job["filename"],
            "created_at": utc_now(),
            "raw_path": str(raw_path),
            "normalized_path": str(normalized_path),
            "record_count": len(canonical_records),
            "source_field_count": len(source_catalog),
            "source_catalog": source_catalog,
            "mapping": safe_json(mapping.model_dump()),
            "insights": safe_json(insights),
            "dashboard": safe_json(dashboard),
            "normalized_preview": safe_json(normalized[:10]),
            "report": None,
            "report_status": "processing",
        }

        update_job(
            job_id,
            status="processing",
            stage="ai_investigation",
            progress=78,
            dashboard_ready=True,
            dataset_id=dataset_id,
            message="Python analysis is ready; AI investigation is running"
        )

        try:
            report = run_investigation_agent(
                safe_json(insights),
                analysis_tools=analysis_tools
            )

            DATASETS[dataset_id]["report"] = report
            DATASETS[dataset_id]["report_status"] = "completed"

            update_job(
                job_id,
                status="completed",
                stage="completed",
                progress=100,
                report_ready=True,
                message="Analysis and investigation completed"
            )

        except Exception as exc:
            DATASETS[dataset_id]["report_status"] = "failed"
            DATASETS[dataset_id]["report_error"] = str(exc)

            update_job(
                job_id,
                status="completed_with_warnings",
                stage="report_unavailable",
                progress=100,
                report_ready=False,
                message="Dashboard is ready, but AI investigation could not complete",
                warning=str(exc)
            )

    except Exception as exc:
        update_job(
            job_id,
            status="failed",
            stage="failed",
            progress=100,
            message="Processing failed",
            error=str(exc)
        )

@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "IncidentIQ API"}



@app.post("/api/v1/uploads")
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="A filename is required."
        )

    original_name = file.filename.replace("\\", "/")
    safe_filename = Path(original_name).name
    extension = Path(safe_filename).suffix.lower()

    if extension not in {
        ".json", ".jsonl", ".ndjson",
        ".csv", ".tsv", ".xlsx",
        ".log", ".txt"
    }:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported file format. "
                "Supported: JSON, JSONL, NDJSON, CSV, TSV, "
                "XLSX, LOG and TXT."
            )
        )

    content = await file.read(
        MAX_UPLOAD_SIZE_BYTES + 1
    )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File exceeds the maximum upload size "
                f"of {MAX_UPLOAD_SIZE_MB} MB."
            )
        )

    job_id = uuid.uuid4().hex[:12]

    raw_path = RAW_DIR / f"{job_id}_{safe_filename}"
    raw_path.write_bytes(content)

    JOBS[job_id] = {
        "id": job_id,
        "filename": safe_filename,
        "status": "queued",
        "stage": "queued",
        "progress": 0,
        "message": "Upload received",
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "raw_path": str(raw_path),
        "dashboard_ready": False,
        "report_ready": False,
    }

    background_tasks.add_task(
        process_upload,
        job_id
    )

    return {
        "job_id": job_id,
        "status": "queued",
        "filename": safe_filename
    }

@app.get("/api/v1/uploads/{job_id}")
async def get_upload_status(job_id: str):
    job = JOBS.get(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail=f"Upload job '{job_id}' not found."
        )

    return job


@app.get("/api/v1/datasets")
def list_datasets():
    return [{"id": d["id"], "name": d["name"], "created_at": d["created_at"],
             "record_count": d["record_count"], "report_status": d["report_status"]}
            for d in DATASETS.values()]


@app.get("/api/v1/datasets/{dataset_id}")
def get_dataset(dataset_id: str):
    if dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    d = DATASETS[dataset_id]
    return {k:d[k] for k in ("id","name","created_at","record_count","source_field_count","report_status")}


@app.get("/api/v1/datasets/{dataset_id}/mapping")
def get_mapping(dataset_id: str):
    if dataset_id not in DATASETS: raise HTTPException(status_code=404, detail="Dataset not found.")
    return {"source_catalog": DATASETS[dataset_id]["source_catalog"], "mapping": DATASETS[dataset_id]["mapping"]}


@app.get("/api/v1/datasets/{dataset_id}/normalized")
def get_normalized_preview(dataset_id: str):
    if dataset_id not in DATASETS: raise HTTPException(status_code=404, detail="Dataset not found.")
    return {"preview": DATASETS[dataset_id]["normalized_preview"], "total_records": DATASETS[dataset_id]["record_count"]}


@app.get("/api/v1/datasets/{dataset_id}/dashboard")
def get_dashboard(dataset_id: str):
    if dataset_id not in DATASETS: raise HTTPException(status_code=404, detail="Dataset not found.")
    return DATASETS[dataset_id]["dashboard"]


@app.get("/api/v1/datasets/{dataset_id}/insights")
def get_insights(dataset_id: str):
    if dataset_id not in DATASETS: raise HTTPException(status_code=404, detail="Dataset not found.")
    return DATASETS[dataset_id]["insights"]


@app.get("/api/v1/datasets/{dataset_id}/report")
def get_report(dataset_id: str):
    if dataset_id not in DATASETS: raise HTTPException(status_code=404, detail="Dataset not found.")
    d = DATASETS[dataset_id]
    if d["report_status"] == "processing":
        return JSONResponse(status_code=202, content={"status":"processing","report":None})
    if d["report_status"] == "failed":
        return JSONResponse(status_code=503, content={"status":"failed","error":d.get("report_error"),
                                                       "message":"Dashboard remains available."})
    return {"status":"completed","report":d["report"]}


@app.get("/api/v1/datasets/{dataset_id}/normalized-file")
def get_normalized_file(dataset_id: str):
    if dataset_id not in DATASETS: raise HTTPException(status_code=404, detail="Dataset not found.")
    return JSONResponse(content=json.loads(Path(DATASETS[dataset_id]["normalized_path"]).read_text(encoding="utf-8")))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
