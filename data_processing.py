
import csv
import io
import json
import os

from pathlib import Path
from openpyxl import load_workbook

from mapping_helpers import (
    discover_fields,
    normalize_records
)


BASE_DIR = Path(__file__).resolve().parent

SUPPORTED_EXTENSIONS = {
    ".json",
    ".jsonl",
    ".ndjson",
    ".csv",
    ".tsv",
    ".xlsx",
    ".log",
    ".txt",
}

MAX_RECORDS = int(
    os.getenv("MAX_RECORDS_PER_UPLOAD", "100000")
)


# ============================================================
# COMMON VALIDATION
# ============================================================

def _validate_records(records):

    if not isinstance(records, list) or not records:
        raise ValueError("No records found in the uploaded file.")

    if len(records) > MAX_RECORDS:
        raise ValueError(
            f"File contains {len(records)} records. "
            f"Maximum allowed: {MAX_RECORDS}."
        )

    invalid_rows = [
        index + 1
        for index, record in enumerate(records)
        if not isinstance(record, dict)
    ]

    if invalid_rows:
        raise ValueError(
            "Every record must be an object/dictionary. "
            f"Invalid positions: {invalid_rows[:10]}"
        )

    return records


# ============================================================
# FILE DECODING
# ============================================================

def _decode_file(file_path):

    raw = file_path.read_bytes()

    try:
        return raw.decode("utf-8-sig")

    except UnicodeDecodeError:

        try:
            return raw.decode("cp1252")

        except UnicodeDecodeError as exc:

            raise ValueError(
                "Unable to decode this file. "
                "Please upload UTF-8 or Windows-1252 encoded data."
            ) from exc


# ============================================================
# JSON PARSER
# ============================================================

def _find_record_arrays(data, path="$"):

    candidates = []

    if isinstance(data, dict):

        for key, value in data.items():

            current_path = f"{path}.{key}"

            if (
                isinstance(value, list)
                and value
                and all(isinstance(item, dict) for item in value)
            ):

                candidates.append((current_path, value))

            elif isinstance(value, dict):

                candidates.extend(
                    _find_record_arrays(value, current_path)
                )

    return candidates


def _parse_json(file_path):

    text = _decode_file(file_path)

    try:
        data = json.loads(text)

    except json.JSONDecodeError as exc:

        raise ValueError(
            f"Invalid JSON at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc

    if isinstance(data, list):

        records = data

    elif isinstance(data, dict):

        candidates = _find_record_arrays(data)

        if len(candidates) > 1:

            paths = [
                path for path, _ in candidates
            ]

            raise ValueError(
                "Multiple arrays of objects were found. "
                f"Cannot safely select records. Found: {paths}"
            )

        elif len(candidates) == 1:

            records = candidates[0][1]

        else:

            records = [data]

    else:

        raise ValueError(
            "JSON root must be an object or an array."
        )

    return _validate_records(records)


# ============================================================
# JSONL / NDJSON PARSER
# ============================================================

def _parse_jsonl(file_path):

    text = _decode_file(file_path)

    records = []

    for line_number, line in enumerate(
        text.splitlines(),
        start=1
    ):

        if not line.strip():
            continue

        try:
            record = json.loads(line)

        except json.JSONDecodeError as exc:

            raise ValueError(
                f"Invalid JSON on line {line_number}: {exc.msg}"
            ) from exc

        if not isinstance(record, dict):

            raise ValueError(
                f"Line {line_number} must contain a JSON object."
            )

        records.append(record)

    return _validate_records(records)


# ============================================================
# CSV / TSV PARSER
# ============================================================

def _parse_delimited(file_path, delimiter=None):

    text = _decode_file(file_path)

    if not text.strip():
        raise ValueError("The uploaded file is empty.")

    if delimiter is None:

        try:

            dialect = csv.Sniffer().sniff(
                text[:8192],
                delimiters=",;\t|"
            )

            delimiter = dialect.delimiter

        except csv.Error:

            delimiter = ","

    reader = csv.DictReader(
        io.StringIO(text, newline=""),
        delimiter=delimiter,
        strict=True
    )

    headers = reader.fieldnames

    if not headers:
        raise ValueError("CSV/TSV header row is missing.")

    headers = [
        header.strip() if header else ""
        for header in headers
    ]

    if any(not header for header in headers):
        raise ValueError("CSV/TSV contains an empty column name.")

    if len(headers) != len(set(headers)):
        raise ValueError("CSV/TSV contains duplicate column names.")

    # Use cleaned headers when creating dictionaries.
    reader.fieldnames = headers

    records = []

    try:

        for row_number, row in enumerate(reader, start=2):

            if None in row:

                raise ValueError(
                    f"Row {row_number} contains more values than the header."
                )

            if all(
                value is None or not str(value).strip()
                for value in row.values()
            ):
                continue

            records.append(row)

    except csv.Error as exc:

        raise ValueError(
            f"Malformed CSV/TSV data: {exc}"
        ) from exc

    return _validate_records(records)


# ============================================================
# PLAIN TEXT LOG PARSER
# ============================================================

def _parse_text_logs(file_path):

    text = _decode_file(file_path)

    records = []

    for line_number, line in enumerate(
        text.splitlines(),
        start=1
    ):

        if not line.strip():
            continue

        records.append({
            "raw_message": line,
            "line_number": line_number
        })

    return _validate_records(records)


# ============================================================
# EXCEL PARSER
# ============================================================

def _parse_excel(file_path):

    workbook = load_workbook(
        filename=file_path,
        read_only=True,
        data_only=True
    )

    try:

        non_empty_sheets = []

        for worksheet in workbook.worksheets:

            rows = worksheet.iter_rows(values_only=True)

            header = next(rows, None)

            if not header:
                continue

            # Ignore empty trailing columns.
            header = list(header)

            while header and header[-1] is None:
                header.pop()

            if not header or not any(
                value is not None for value in header
            ):
                continue

            headers = [
                str(value).strip() if value is not None else ""
                for value in header
            ]

            if any(not name for name in headers):

                raise ValueError(
                    f"Worksheet '{worksheet.title}' "
                    "has empty column names."
                )

            if len(headers) != len(set(headers)):

                raise ValueError(
                    f"Worksheet '{worksheet.title}' "
                    "has duplicate column names."
                )

            records = []

            for row_number, values in enumerate(rows, start=2):

                values = list(values)

                if not any(value is not None for value in values):
                    continue

                extra_values = values[len(headers):]

                if any(value is not None for value in extra_values):

                    raise ValueError(
                        f"Worksheet '{worksheet.title}', "
                        f"row {row_number} has values beyond its header."
                    )

                record = {
                    headers[index]: (
                        values[index]
                        if index < len(values)
                        else None
                    )
                    for index in range(len(headers))
                }

                records.append(record)

            if records:

                non_empty_sheets.append(
                    (worksheet.title, records)
                )

        if not non_empty_sheets:

            raise ValueError(
                "No records found in the Excel workbook."
            )

        if len(non_empty_sheets) > 1:

            names = [
                name for name, _ in non_empty_sheets
            ]

            raise ValueError(
                "Multiple non-empty worksheets found. "
                "Please upload one worksheet at a time. "
                f"Found: {names}"
            )

        return _validate_records(
            non_empty_sheets[0][1]
        )

    finally:

        workbook.close()


# ============================================================
# MAIN FILE PROCESSING FUNCTION
# ============================================================

def load_and_process_data(file_path):

    file_path = Path(file_path)

    if not file_path.is_absolute():
        file_path = BASE_DIR / file_path

    if not file_path.exists():

        raise FileNotFoundError(
            f"Input file not found: {file_path}"
        )

    extension = file_path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:

        raise ValueError(
            f"Unsupported file format: {extension}. "
            f"Supported formats: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    if extension == ".json":

        records = _parse_json(file_path)

    elif extension in {".jsonl", ".ndjson"}:

        records = _parse_jsonl(file_path)

    elif extension == ".csv":

        records = _parse_delimited(file_path)

    elif extension == ".tsv":

        records = _parse_delimited(
            file_path,
            delimiter="\t"
        )

    elif extension == ".xlsx":

        records = _parse_excel(file_path)

    elif extension in {".log", ".txt"}:

        records = _parse_text_logs(file_path)

    else:

        raise ValueError(
            f"No parser available for {extension}"
        )

    source_catalog = discover_fields(records)

    print("\nDATA PROCESSING COMPLETED")
    print(f"Format: {extension}")
    print(f"Total records: {len(records)}")
    print(f"Unique fields discovered: {len(source_catalog)}")

    return records, source_catalog


# ============================================================
# EXISTING NORMALIZATION AND SAVE HELPER
# ============================================================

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

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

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
