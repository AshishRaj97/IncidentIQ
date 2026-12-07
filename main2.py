"""Entry point for the IncidentIQ investigation stage."""

from pathlib import Path

from investigating_helpers import load_normalized_file
from Tool_calling import (
    set_normalized_records,
    get_dataset_overview,
    analyze_errors,
    analyze_http_status,
    analyze_error_correlations,
    analyze_latency,
    analyze_time_patterns,
    analyze_traces,
    analyze_service_failures,
)
from investigating_agent import run_investigation_agent


BASE_DIR = Path(__file__).resolve().parent
NORMALIZED_FILE = (
    BASE_DIR
    / "store"
    / "normalized_files"
    / "normalized_payment_logs.json"
)


def main():
    print("\n========== INCIDENTIQ INVESTIGATION STARTED ==========\n")

    # STEP 1: Load and unwrap normalized records from disk.
    print("[1/3] Loading normalized records...")
    normalized_records = load_normalized_file(NORMALIZED_FILE)

    if not normalized_records:
        raise ValueError("No normalized records were found in the input file.")

    print(f"Loaded normalized records: {len(normalized_records)}")

    # STEP 2: Initialize the shared dataset used by the Python tools.
    print("\n[2/3] Initializing investigation tools...")
    set_normalized_records(normalized_records)
    print("Investigation tools initialized.")

    # STEP 3: Run deterministic Python analysis first.
    print("\nRunning initial Python analysis...")
    investigation_insights = {
        "dataset_overview": get_dataset_overview(),
        "error_analysis": analyze_errors(),
        "http_analysis": analyze_http_status(),
        "error_correlations": analyze_error_correlations(),
        "latency_analysis": analyze_latency(),
        "time_analysis": analyze_time_patterns(),
        "trace_analysis": analyze_traces(),
        "service_failures": analyze_service_failures(),
    }
    print("Initial Python analysis completed.")

    # STEP 4: Give the insights and approved tools to Gemini.
    print("\n[3/3] Starting LLM investigation...\n")
    investigation_report = run_investigation_agent(investigation_insights)

    print("\n========== INCIDENTIQ INVESTIGATION REPORT ==========\n")
    print(investigation_report)
    print("\n========== INVESTIGATION COMPLETED ==========\n")

    return {
        "normalized_records": normalized_records,
        "investigation_insights": investigation_insights,
        "investigation_report": investigation_report,
    }


if __name__ == "__main__":
    results = main()
