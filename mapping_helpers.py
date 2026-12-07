from collections import defaultdict
from typing import Literal, Any
from pydantic import BaseModel, Field

class FieldMappingItem(BaseModel):
    source_field: str = Field(
        description="Exact source field path from the input data"
    )
    target_field: str = Field(
        description="Existing canonical field name"
    )


class AdditionalFieldItem(BaseModel):
    source_field: str = Field(
        description="Exact source field path"
    )
    relevance: Literal["useful", "optional", "irrelevant"] = Field(
        description="Usefulness for incident investigation"
    )
    reason: str = Field(
        description="Reason for retaining this field"
    )


class UncertainFieldItem(BaseModel):
    source_field: str = Field(
        description="Exact source field path"
    )
    possible_targets: list[str] = Field(
        description="Possible canonical field names"
    )
    reason: str = Field(
        description="Why the mapping cannot be determined confidently"
    )

class FieldMappingResponse(BaseModel):

    field_mapping: list[FieldMappingItem] = Field(
        default_factory=list
    )

    additional_fields: list[AdditionalFieldItem] = Field(
        default_factory=list
    )

    uncertain_fields: list[UncertainFieldItem] = Field(
        default_factory=list
    )

# discovering source fields

def discover_fields(records: list[dict]) -> dict:
    """
    Discover every unique field across all records.

    Supports:
    - Normal dictionaries
    - Nested dictionaries
    - Lists of dictionaries
    - Lists of primitive values

    Returns a catalog containing field types, sample values,
    and the number of records containing each field.
    """

    field_data = defaultdict(
        lambda: {
            "types": set(),
            "element_types": set(),
            "examples": [],
            "present_in_records": 0
        }
    )

    def add_sample(path, value):

        if value is None or value == "":
            return

        example = repr(value)

        if len(example) > 200:
            example = example[:200] + "..."

        examples = field_data[path]["examples"]

        if example not in examples and len(examples) < 5:
            examples.append(example)

    def inspect(value: Any, path: str, record_fields: set):

        # Nested dictionary
        if isinstance(value, dict):

            for key, nested_value in value.items():

                nested_path = (
                    f"{path}.{key}" if path else str(key)
                )

                inspect(
                    nested_value,
                    nested_path,
                    record_fields
                )

        # List
        elif isinstance(value, list):

            # List containing dictionaries
            dict_items = [
                item for item in value
                if isinstance(item, dict)
            ]

            if dict_items:

                for item in dict_items:
                    inspect(
                        item,
                        f"{path}[]",
                        record_fields
                    )

            # List containing primitive values
            primitive_items = [
                item for item in value
                if not isinstance(item, (dict, list))
            ]

            if primitive_items:

                field_data[path]["types"].add("list")
                record_fields.add(path)

                for item in primitive_items:
                    if item is not None:
                        field_data[path]["element_types"].add(
                            type(item).__name__
                        )
                        add_sample(path, item)

            # Handle nested lists
            nested_lists = [
                item for item in value
                if isinstance(item, list)
            ]

            for item in nested_lists:
                inspect(item, path, record_fields)

        # Normal field value
        else:

            if not path:
                return

            field_data[path]["types"].add(
                type(value).__name__
            )

            if value is not None:
                add_sample(path, value)

            record_fields.add(path)

    # Scan every record
    for record in records:

        if not isinstance(record, dict):
            continue

        record_fields = set()

        inspect(
            record,
            "",
            record_fields
        )

        # Count each field only once per record
        for field in record_fields:
            field_data[field]["present_in_records"] += 1

    # Build final catalog
    catalog = {}

    for field, details in field_data.items():

        catalog[field] = {
            "data_types": sorted(details["types"]),
            "element_types": sorted(details["element_types"]),
            "sample_values": details["examples"],
            "present_in_records": details["present_in_records"],
            "total_records": len(records)
        }

    return catalog

# Validating mapping responses

def validate_mapping(
    result: FieldMappingResponse,
    source_catalog: dict,
    schema: dict
):

    source_fields = set(source_catalog.keys())
    canonical_fields = set(schema.keys())

    classified = []

    for item in result.field_mapping:

        if item.source_field not in source_fields:
            raise ValueError(
                f"Unknown source field: {item.source_field}"
            )

        if item.target_field not in canonical_fields:
            raise ValueError(
                f"Invalid canonical target: {item.target_field}"
            )

        classified.append(item.source_field)

    for item in result.additional_fields:

        if item.source_field not in source_fields:
            raise ValueError(
                f"Unknown additional field: {item.source_field}"
            )

        classified.append(item.source_field)

    for item in result.uncertain_fields:

        if item.source_field not in source_fields:
            raise ValueError(
                f"Unknown uncertain field: {item.source_field}"
            )

        for target in item.possible_targets:

            if target not in canonical_fields:
                raise ValueError(
                    f"Invalid uncertain target: {target}"
                )

        classified.append(item.source_field)

    # Check duplicate classifications.
    duplicates = {
        field for field in classified
        if classified.count(field) > 1
    }

    if duplicates:
        raise ValueError(
            f"Fields classified more than once: {duplicates}"
        )

    # Check missing classifications.
    missing = source_fields - set(classified)

    if missing:
        raise ValueError(
            f"Unclassified source fields: {missing}"
        )

    return True


# NESTED FIELD EXTRACTION


def get_nested_value(record: dict, field_path: str):
    """
    Extract values using dotted paths and [] array notation.

    Examples:
        http.status
        events[].message
    """

    parts = field_path.split(".")

    def extract(current, index):

        if index >= len(parts):
            return current

        part = parts[index]

        # Array of objects: events[]
        if part.endswith("[]"):

            key = part[:-2]

            if not isinstance(current, dict):
                return None

            values = current.get(key)

            if not isinstance(values, list):
                return None

            return [
                extract(item, index + 1)
                for item in values
            ]

        # Normal dictionary field
        if not isinstance(current, dict):
            return None

        if part not in current:
            return None

        return extract(
            current[part],
            index + 1
        )

    return extract(record, 0)

# Normalizing the Original file

def normalize_record(record, mapping, schema):

    normalized = {
        field: None for field in schema
    }

    additional_fields = {}
    uncertain_fields = {}

    # Apply confident mappings
    for item in mapping.field_mapping:

        source_field = item.source_field
        target_field = item.target_field

        value = get_nested_value(record, source_field)

        if value is None or value == "":
            continue

        if normalized[target_field] is None:
            normalized[target_field] = value

        elif normalized[target_field] != value:
            additional_fields.setdefault(
                "_mapping_conflicts", []
            ).append({
                "source_field": source_field,
                "target_field": target_field,
                "value": value
            })

    # Preserve additional fields
    for item in mapping.additional_fields:

        source_field = item.source_field
        value = get_nested_value(record, source_field)

        if value is not None:
            additional_fields[source_field] = {
                "value": value,
                "relevance": item.relevance,
                "reason": item.reason
            }

    # Preserve uncertain fields
    for item in mapping.uncertain_fields:

        source_field = item.source_field
        value = get_nested_value(record, source_field)

        if value is not None:
            uncertain_fields[source_field] = {
                "value": value,
                "possible_targets": item.possible_targets,
                "reason": item.reason
            }

    return {
        "normalized_record": normalized,
        "metadata": {
            "additional_fields": additional_fields,
            "uncertain_fields": uncertain_fields
        }
    }

def normalize_records(records, mapping, schema):

    normalized_records = []

    for record in records:

        result = normalize_record(
            record=record,
            mapping=mapping,
            schema=schema
        )

        normalized_records.append(result)

    return normalized_records