import os
import json
from pathlib import Path
from mapping_helpers import normalize_records
from mapping_helpers import discover_fields, normalize_records

# ===============================================================================
""" Parsing raw file and extracting best sample data"""

BASE_DIR = Path(__file__).resolve().parent


def load_and_process_data(file_path):
    """
    Load one JSON file, extract all records,
    discover every unique field, and collect samples.

    Returns:
        records: All original records.
        source_catalog: Complete field catalog.
    """

    # 1. Resolve file path
    file_path = Path(file_path)

    if not file_path.is_absolute():
        file_path = BASE_DIR / file_path

    if not file_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {file_path}"
        )

    # 2. Load JSON file
    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    # 3. Extract records
    if isinstance(data, list):

        records = data

    elif isinstance(data, dict):

        records = next(
            (
                value for value in data.values()
                if isinstance(value, list)
                and value
                and all(
                    isinstance(item, dict)
                    for item in value
                )
            ),
            None
        )

    else:
        records = None

    if not records:
        raise ValueError(
            "No valid records found in uploaded JSON file."
        )

    # 4. Discover all fields across all records
    source_catalog = discover_fields(records)

    # 5. Display summary
    print("\nDATA PROCESSING COMPLETED")
    print(f"Total records: {len(records)}")
    print(f"Unique fields discovered: {len(source_catalog)}")

    print("\nDISCOVERED FIELDS:")

    for field, details in source_catalog.items():

        print(
            f"{field} | "
            f"Types: {details['data_types']} | "
            f"Present: {details['present_in_records']}"
        )

    return records, source_catalog


# ================================================================================
def normalize_and_save_records(
    records,
    mapping,
    schema,
    filename="normalized_payment_logs.json"
):

    normalized_records = normalize_records(
        records=records,
        mapping=mapping,
        schema=schema
    )

    output_dir = BASE_DIR / "store" / "normalized_files"
    output_dir.mkdir(parents=True, exist_ok=True)

    file_path = output_dir / filename

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(
            normalized_records,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("\nNORMALIZATION COMPLETED")
    print(f"Total records: {len(normalized_records)}")
    print(f"Saved to: {file_path}")

    return normalized_records

# ================================================================================