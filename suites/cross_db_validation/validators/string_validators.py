"""
string_validators.py
--------------------
String & Pattern:
  - regex_validation
  - length_validation
  - trim_whitespace_validation
  - case_sensitivity_validation
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def regex_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that non-null values in a column match a regex pattern on both source and target.
    Config keys: source_table, target_table, column, pattern
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    pattern = config["pattern"]
    try:
        # BigQuery uses REGEXP_CONTAINS; Snowflake uses REGEXP_LIKE
        # Detect connector type by class name
        def _count_sql(connector, tbl):
            cname = type(connector).__name__.lower()
            if "bigquery" in cname:
                return (f"SELECT COUNT(*) AS invalid_count FROM {tbl} "
                        f"WHERE {col} IS NOT NULL AND NOT REGEXP_CONTAINS(CAST({col} AS STRING), r'{pattern}')")
            else:
                return (f"SELECT COUNT(*) AS invalid_count FROM {tbl} "
                        f"WHERE {col} IS NOT NULL AND NOT REGEXP_LIKE(CAST({col} AS VARCHAR), '{pattern}')")

        src_row = source_connector.query_one(_count_sql(source_connector, src_tbl))
        tgt_row = target_connector.query_one(_count_sql(target_connector, tgt_tbl))
        src_invalid = int(src_row.get("invalid_count", 0))
        tgt_invalid = int(tgt_row.get("invalid_count", 0))
        status = "PASS" if src_invalid == 0 and tgt_invalid == 0 else "FAIL"
        return {
            "test_name": f"regex_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_invalid + tgt_invalid,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "pattern": pattern,
                "source_invalid_count": src_invalid,
                "target_invalid_count": tgt_invalid,
            },
        }
    except Exception as exc:
        logger.exception("regex_validation error")
        return {"test_name": f"regex_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def length_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that string column values have length within [min_length, max_length].
    Config keys: source_table, target_table, column, min_length (optional), max_length (optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    min_len = config.get("min_length")
    max_len = config.get("max_length")
    conditions = []
    if min_len is not None:
        conditions.append(f"LENGTH(CAST({col} AS STRING)) < {min_len}")
    if max_len is not None:
        conditions.append(f"LENGTH(CAST({col} AS STRING)) > {max_len}")
    where = " OR ".join(conditions) if conditions else "1=0"
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS violation_count FROM {src_tbl} "
            f"WHERE {col} IS NOT NULL AND ({where})"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS violation_count FROM {tgt_tbl} "
            f"WHERE {col} IS NOT NULL AND ({where})"
        )
        src_violations = int(src_row.get("violation_count", 0))
        tgt_violations = int(tgt_row.get("violation_count", 0))
        status = "PASS" if src_violations == 0 and tgt_violations == 0 else "FAIL"
        return {
            "test_name": f"length_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_violations + tgt_violations,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "min_length": min_len,
                "max_length": max_len,
                "source_violations": src_violations,
                "target_violations": tgt_violations,
            },
        }
    except Exception as exc:
        logger.exception("length_validation error")
        return {"test_name": f"length_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def trim_whitespace_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that no values have leading or trailing whitespace on both source and target.
    Config keys: source_table, target_table, column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS whitespace_count FROM {src_tbl} "
            f"WHERE {col} IS NOT NULL AND CAST({col} AS STRING) != TRIM(CAST({col} AS STRING))"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS whitespace_count FROM {tgt_tbl} "
            f"WHERE {col} IS NOT NULL AND CAST({col} AS STRING) != TRIM(CAST({col} AS STRING))"
        )
        src_ws = int(src_row.get("whitespace_count", 0))
        tgt_ws = int(tgt_row.get("whitespace_count", 0))
        status = "PASS" if src_ws == 0 and tgt_ws == 0 else "FAIL"
        return {
            "test_name": f"trim_whitespace_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_ws + tgt_ws,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "source_whitespace_count": src_ws,
                "target_whitespace_count": tgt_ws,
            },
        }
    except Exception as exc:
        logger.exception("trim_whitespace_validation error")
        return {"test_name": f"trim_whitespace_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def case_sensitivity_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare distinct values between source and target checking for case mismatches.
    Reports values that exist on one side with different casing than the other.
    Config keys: source_table, target_table, column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    try:
        src_rows = source_connector.query(
            f"SELECT DISTINCT CAST({col} AS STRING) AS val FROM {src_tbl} WHERE {col} IS NOT NULL"
        )
        tgt_rows = target_connector.query(
            f"SELECT DISTINCT CAST({col} AS STRING) AS val FROM {tgt_tbl} WHERE {col} IS NOT NULL"
        )
        src_vals = {r.get("val", "") for r in src_rows}
        tgt_vals = {r.get("val", "") for r in tgt_rows}
        src_lower = {v.lower(): v for v in src_vals}
        tgt_lower = {v.lower(): v for v in tgt_vals}
        case_mismatches = []
        for key in set(src_lower) & set(tgt_lower):
            if src_lower[key] != tgt_lower[key]:
                case_mismatches.append({"source_value": src_lower[key], "target_value": tgt_lower[key]})
        status = "PASS" if not case_mismatches else "FAIL"
        return {
            "test_name": f"case_sensitivity_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": len(case_mismatches),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "case_mismatch_count": len(case_mismatches),
                "case_mismatches": case_mismatches[:10],
            },
        }
    except Exception as exc:
        logger.exception("case_sensitivity_validation error")
        return {"test_name": f"case_sensitivity_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}