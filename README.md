# IncidentIQ — Application Incident Investigation

IncidentIQ is a file-based demo for analyzing application log data. It discovers source fields, maps them to a canonical schema, normalizes records, calculates Python-based insights, and optionally produces an AI-assisted investigation report.

## Current demo scope

- One JSON file per analysis run.
- JSON array of records, or a JSON object containing an array of record objects.
- Dynamic source-field discovery and Gemini schema mapping.
- Canonical normalization with additional and uncertain fields retained.
- Python analysis for errors, HTTP status, correlations, latency, time patterns, traces, and service failures.
- Dashboard widgets are generated only from available analysis results.
- AI investigation report is a separate stage. The dashboard remains available if the AI report fails.
- No database or authentication. Upload jobs and dataset metadata are held in memory and are cleared when the backend restarts.
- Continuous monitoring, integrations and live alerting are roadmap items, not implemented in this demo.

## 1. Backend setup

Use Python 3.10+ (Python 3.12 is suitable).

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file in this directory:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
CORS_ORIGINS=http://localhost:5173
```

Run the API from the `incidentiq` project directory:

```powershell
python -m uvicorn main:app --reload
```

API: http://127.0.0.1:8000  
Swagger: http://127.0.0.1:8000/docs

## 2. Frontend setup

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

If the backend is hosted elsewhere, create `frontend/.env` and set:

```env
VITE_API_URL=http://127.0.0.1:8000
```

## 3. Upload flow

1. The frontend sends one `.json` file to `POST /api/v1/uploads`.
2. FastAPI stores the original file in `store/raw_files/` and creates an in-memory job.
3. The existing `data_processing.py`, `mapping_agent.py`, `mapping_helpers.py`, and `schema.py` perform discovery, mapping and normalization.
4. Python analysis functions in `Tool_calling.py` calculate the evidence used by the dashboard.
5. The dashboard becomes available.
6. `investigating_agent.py` runs the AI investigation. If it fails, the dashboard remains available and the report endpoint returns the failure state.

## 4. Main API routes

- `POST /api/v1/uploads`
- `GET /api/v1/uploads/{job_id}`
- `GET /api/v1/datasets`
- `GET /api/v1/datasets/{dataset_id}`
- `GET /api/v1/datasets/{dataset_id}/mapping`
- `GET /api/v1/datasets/{dataset_id}/normalized`
- `GET /api/v1/datasets/{dataset_id}/dashboard`
- `GET /api/v1/datasets/{dataset_id}/insights`
- `GET /api/v1/datasets/{dataset_id}/report`

## 5. Important implementation notes

- `main.py` is now the FastAPI entry point and orchestration layer. `main2.py` remains as the previous CLI test script and is not used by the website.
- The current evidence tools use a module-level normalized-record collection. The API serializes processing runs with a lock to avoid cross-run data replacement in this single-process demo. For concurrent multi-user use, refactor evidence tools to accept a dataset context instead of relying on module-global state.
- The in-memory registry is intentionally simple for the capstone demo. Restarting the backend clears job and dataset metadata; uploaded files remain on disk.
- Never commit `.env`. If an API key was included in a shared archive or repository, revoke it and create a replacement.
