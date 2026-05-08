"""
schema_validators.py
--------------------
Schema & Metadata validations:
  - schema_validation
  - datatype_validation
"""
import time
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Normalized type groups
# ---------------------------------------------------------------------------
# Types within the same group are considered semantically equivalent across
# BigQuery, Snowflake, and other database platforms.
NORMALIZED_TYPE_GROUPS: Dict[str, List[str]] = {
    "INTEGER": ["INT64", "NUMBER", "INT", "INTEGER"],
    "FLOAT": ["FLOAT64", "FLOAT", "DOUBLE", "DOUBLE PRECISION"],
    "DECIMAL": ["NUMERIC", "BIGNUMERIC", "DECIMAL"],
    "STRING": ["STRING", "VARCHAR", "TEXT"],
    "BOOLEAN": ["BOOL", "BOOLEAN"],
    "BINARY": ["BYTES", "BINARY", "VARBINARY"],
    "DATE": ["DATE"],
    "TIME": ["TIME"],
    "TIMESTAMP": [
        "TIMESTAMP",
        "TIMESTAMP_NTZ",
        "TIMESTAMP_LTZ",
        "TIMESTAMP_TZ",
        "DATETIME",
    ],
    "JSON": ["JSON", "VARIANT"],
    "ARRAY": ["ARRAY"],
    "OBJECT": ["STRUCT", "OBJECT"],
}

# Reverse lookup: uppercased type string → normalized group name
_TYPE_TO_GROUP: Dict[str, str] = {
    member.upper(): group
    for group, members in NORMALIZED_TYPE_GROUPS.items()
    for member in members
}

# Snowflake's NUMBER type is a generic numeric type used to store integers,
# decimals, and (depending on DDL) floating-point values alike.  When a column
# is reported as NUMBER by Snowflake it should be considered compatible with any
# of the numeric groups below.
_SNOWFLAKE_NUMBER_ALIASES: frozenset = frozenset({"NUMBER"})
_NUMERIC_GROUPS: frozenset = frozenset({"INTEGER", "FLOAT", "DECIMAL"})


def normalize_type(type_str: str) -> str:
    """Return the normalized group name for *type_str*.

    Unknown types are returned uppercased as-is so they still appear
    clearly in mismatch reports.

    Examples::

        normalize_type("TEXT")          → "STRING"
        normalize_type("TIMESTAMP_NTZ") → "TIMESTAMP"
        normalize_type("NUMBER")        → "INTEGER"
        normalize_type("NUMERIC")       → "DECIMAL"
    """
    return _TYPE_TO_GROUP.get(type_str.upper().strip(), type_str.upper().strip())


def types_are_compatible(source_type: str, target_type: str) -> bool:
    """Return ``True`` when both types are semantically compatible.

    Two types are compatible when:

    1. They belong to the same normalized type group (e.g. STRING / TEXT), OR
    2. One of them is Snowflake's generic ``NUMBER`` type and the other belongs
       to any numeric group (INTEGER, FLOAT, or DECIMAL).  Snowflake reports
       integer, decimal, and floating-point columns alike as ``NUMBER``, so a
       strict group comparison would produce false-positive mismatches when
       comparing against BigQuery's more specific numeric types.
    """
    src_norm = source_type.upper().strip()
    tgt_norm = target_type.upper().strip()

    src_group = normalize_type(src_norm)
    tgt_group = normalize_type(tgt_norm)

    if src_group == tgt_group:
        return True

    # Snowflake NUMBER ↔ any numeric group
    if src_norm in _SNOWFLAKE_NUMBER_ALIASES and tgt_group in _NUMERIC_GROUPS:
        return True
    if tgt_norm in _SNOWFLAKE_NUMBER_ALIASES and src_group in _NUMERIC_GROUPS:
        return True

    return False


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------

def schema_validation(
    source_connector,
    target_connector,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compare column names and types between source and target tables.

    Config keys:
        source_table (str): fully-qualified source table
        target_table (str): fully-qualified target table
    """
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]

    try:
        # Normalize column names to lowercase so BQ (lowercase) and Snowflake
        # (UPPERCASE) schemas compare correctly.
        src_schema_raw = source_connector.get_schema(source_table)
        tgt_schema_raw = target_connector.get_schema(target_table)
        src_schema = {k.lower(): str(v).upper() for k, v in src_schema_raw.items()}
        tgt_schema = {k.lower(): str(v).upper() for k, v in tgt_schema_raw.items()}

        src_cols = set(src_schema.keys())
        tgt_cols = set(tgt_schema.keys())

        missing_in_target = sorted(src_cols - tgt_cols)
        extra_in_target = sorted(tgt_cols - src_cols)
        common = sorted(src_cols & tgt_cols)

        type_mismatches = []
        for col in common:
            if not types_are_compatible(src_schema[col], tgt_schema[col]):
                type_mismatches.append({
                    "column": col,
                    "source_type": src_schema[col],
                    "target_type": tgt_schema[col],
                })

        status = "PASS" if not missing_in_target and not extra_in_target and not type_mismatches else "FAIL"
        return {
            "test_name": "schema_validation",
            "status": status,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "source_table": source_table,
                "target_table": target_table,
                "source_column_count": len(src_cols),
                "target_column_count": len(tgt_cols),
                "common_columns": len(common),
                "missing_in_target": missing_in_target,
                "extra_in_target": extra_in_target,
                "type_mismatches": type_mismatches,
            },
        }
    except Exception as exc:
        logger.exception("schema_validation error")
        return {
            "test_name": "schema_validation",
            "status": "ERROR",
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"error": str(exc)},
        }


def datatype_validation(
    source_connector,
    target_connector,
    config: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Validate that specific columns match the expected data type on both source and target.

    Config keys:
        source_table (str)
        target_table (str)
        columns (list[dict]): [{column, expected_type}]
    """
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    columns = config.get("columns", [])
    results = []

    try:
        src_schema = source_connector.get_schema(source_table)
        tgt_schema = target_connector.get_schema(target_table)
    except Exception as exc:
        logger.exception("datatype_validation schema fetch error")
        return [{
            "test_name": "datatype_validation",
            "status": "ERROR",
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"error": str(exc)},
        }]

    for col_cfg in columns:
        col = col_cfg["column"]
        expected = col_cfg["expected_type"].upper()
        t0 = time.time()

        src_type = str(src_schema.get(col, "MISSING")).upper()
        tgt_type = str(tgt_schema.get(col, "MISSING")).upper()

        mismatches = []
        if src_type == "MISSING":
            mismatches.append(f"Column '{col}' not found in source")
        elif expected not in src_type:
            mismatches.append(f"Source type '{src_type}' does not contain expected '{expected}'")

        if tgt_type == "MISSING":
            mismatches.append(f"Column '{col}' not found in target")
        elif expected not in tgt_type:
            mismatches.append(f"Target type '{tgt_type}' does not contain expected '{expected}'")

        status = "PASS" if not mismatches else "FAIL"
        results.append({
            "test_name": f"datatype_validation:{col}",
            "status": status,
            "execution_time_ms": round((time.time() - t0) * 1000, 2),
            "details": {
                "column": col,
                "expected_type": expected,
                "source_type": src_type,
                "target_type": tgt_type,
                "mismatches": mismatches,
            },
        })

    return results