"""
time_validators.py
------------------
Time-Based:
  - timestamp_precision_validation
  - timezone_alignment_validation
  - date_range_validation
"""
import re
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def timestamp_precision_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that timestamp column values on source and target have matching precision.
    Compares truncated (to the second) min/max timestamps between source and target.
    Config keys: source_table, target_table, column, precision (second|millisecond|microsecond)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    precision = config.get("precision", "second")
    try:
        def _trunc_expr(connector, col_name):
            cname = type(connector).__name__.lower()
            if "bigquery" in cname:
                trunc_map = {
                    "second": f"TIMESTAMP_TRUNC({col_name}, SECOND)",
                    "millisecond": f"TIMESTAMP_TRUNC({col_name}, MILLISECOND)",
                    "microsecond": f"TIMESTAMP_TRUNC({col_name}, MICROSECOND)",
                }
            else:
                trunc_map = {
                    "second": f"DATE_TRUNC('second', {col_name}::TIMESTAMP)",
                    "millisecond": f"DATE_TRUNC('millisecond', {col_name}::TIMESTAMP)",
                    "microsecond": f"DATE_TRUNC('microsecond', {col_name}::TIMESTAMP)",
                }
            return trunc_map.get(precision, trunc_map["second"])

        def _stats(connector, tbl):
            expr = _trunc_expr(connector, col)
            sql = (f"SELECT CAST(MIN({expr}) AS STRING) AS min_ts, "
                   f"CAST(MAX({expr}) AS STRING) AS max_ts FROM {tbl} WHERE {col} IS NOT NULL")
            return connector.query_one(sql)

        src_stats = _stats(source_connector, src_tbl)
        tgt_stats = _stats(target_connector, tgt_tbl)

        src_min, src_max = src_stats.get("min_ts"), src_stats.get("max_ts")
        tgt_min, tgt_max = tgt_stats.get("min_ts"), tgt_stats.get("max_ts")

        def _norm(v):
            """Normalise timestamp strings for cross-platform comparison.

            Strips any timezone offset (+00:00, +00, -0800, -08:00, Z) and
            trailing sub-second zeros (.000, .000000) so that semantically
            equal timestamps from BigQuery and Snowflake compare as equal.
            """
            if v is None:
                return None
            s = str(v).replace("T", " ").strip()
            # Remove any trailing timezone offset: +HH:MM, +HHMM, -HH:MM, -HHMM, Z
            s = re.sub(r"\s*[+-]\d{2}:?\d{2}\s*$", "", s).strip()
            s = s.rstrip("Z").strip()
            # Remove trailing sub-second zeros: .000 or .000000
            s = re.sub(r"\.0+$", "", s).strip()
            return s

        match = _norm(src_min) == _norm(tgt_min) and _norm(src_max) == _norm(tgt_max)
        status = "PASS" if match else "FAIL"
        return {
            "test_name": f"timestamp_precision_validation:{col}",
            "status": status,
            "expected": {"min": src_min, "max": src_max},
            "actual": {"min": tgt_min, "max": tgt_max},
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "precision": precision,
                "source_min": src_min,
                "source_max": src_max,
                "target_min": tgt_min,
                "target_max": tgt_max,
            },
        }
    except Exception as exc:
        logger.exception("timestamp_precision_validation error")
        return {"test_name": f"timestamp_precision_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def timezone_alignment_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Verify that timestamp values align when both are converted to UTC.
    Compares COUNT(*) of rows where source_ts (in UTC) matches target_ts (in UTC).
    Config keys: source_table, target_table, column,
                 source_timezone (default UTC), target_timezone (default UTC),
                 primary_keys (list)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    src_tz = config.get("source_timezone", "UTC")
    tgt_tz = config.get("target_timezone", "UTC")
    try:
        def _utc_expr(connector, col_name, tz):
            cname = type(connector).__name__.lower()
            if "bigquery" in cname:
                if tz == "UTC":
                    return f"CAST({col_name} AS TIMESTAMP)"
                return f"TIMESTAMP(DATETIME({col_name}, '{tz}'))"
            else:
                if tz == "UTC":
                    return f"TO_TIMESTAMP_TZ({col_name})"
                return f"CONVERT_TIMEZONE('{tz}', 'UTC', {col_name}::TIMESTAMP)"

        def _min_max(connector, tbl, tz):
            expr = _utc_expr(connector, col, tz)
            sql = (f"SELECT CAST(MIN({expr}) AS STRING) AS min_ts, "
                   f"CAST(MAX({expr}) AS STRING) AS max_ts, "
                   f"COUNT(*) AS row_count FROM {tbl} WHERE {col} IS NOT NULL")
            return connector.query_one(sql)

        src_stats = _min_max(source_connector, src_tbl, src_tz)
        tgt_stats = _min_max(target_connector, tgt_tbl, tgt_tz)

        def _norm(v):
            """Normalise timestamp strings for cross-platform comparison."""
            if v is None:
                return None
            s = str(v).replace("T", " ").strip()
            # Remove any trailing timezone offset: +HH:MM, +HHMM, -HH:MM, -HHMM, Z
            s = re.sub(r"\s*[+-]\d{2}:?\d{2}\s*$", "", s).strip()
            s = s.rstrip("Z").strip()
            # Remove trailing sub-second zeros
            s = re.sub(r"\.0+$", "", s).strip()
            return s

        min_match = _norm(src_stats.get("min_ts")) == _norm(tgt_stats.get("min_ts"))
        max_match = _norm(src_stats.get("max_ts")) == _norm(tgt_stats.get("max_ts"))
        count_match = int(src_stats.get("row_count", 0)) == int(tgt_stats.get("row_count", 0))
        status = "PASS" if min_match and max_match and count_match else "FAIL"
        return {
            "test_name": f"timezone_alignment_validation:{col}",
            "status": status,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "source_timezone": src_tz,
                "target_timezone": tgt_tz,
                "source_min_utc": src_stats.get("min_ts"),
                "source_max_utc": src_stats.get("max_ts"),
                "source_row_count": src_stats.get("row_count"),
                "target_min_utc": tgt_stats.get("min_ts"),
                "target_max_utc": tgt_stats.get("max_ts"),
                "target_row_count": tgt_stats.get("row_count"),
                "min_match": min_match,
                "max_match": max_match,
                "count_match": count_match,
            },
        }
    except Exception as exc:
        logger.exception("timezone_alignment_validation error")
        return {"test_name": f"timezone_alignment_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def date_range_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Verify that a date/timestamp column falls within an expected range on both systems.
    Config keys: source_table, target_table, column,
                 min_date (optional, YYYY-MM-DD), max_date (optional, YYYY-MM-DD)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    min_date = config.get("min_date")
    max_date = config.get("max_date")
    try:
        conditions = []
        if min_date:
            conditions.append(f"CAST({col} AS DATE) < '{min_date}'")
        if max_date:
            conditions.append(f"CAST({col} AS DATE) > '{max_date}'")
        if not conditions:
            return {"test_name": f"date_range_validation:{col}", "status": "SKIPPED",
                    "execution_time_ms": 0,
                    "details": {"reason": "Neither min_date nor max_date specified"}}
        where = " OR ".join(conditions)
        sql = f"SELECT COUNT(*) AS out_of_range FROM {{tbl}} WHERE {col} IS NOT NULL AND ({where})"

        src_row = source_connector.query_one(sql.format(tbl=src_tbl))
        tgt_row = target_connector.query_one(sql.format(tbl=tgt_tbl))
        src_oor = int(src_row.get("out_of_range", 0))
        tgt_oor = int(tgt_row.get("out_of_range", 0))
        status = "PASS" if src_oor == 0 and tgt_oor == 0 else "FAIL"
        return {
            "test_name": f"date_range_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_oor + tgt_oor,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "min_date": min_date,
                "max_date": max_date,
                "source_out_of_range": src_oor,
                "target_out_of_range": tgt_oor,
            },
        }
    except Exception as exc:
        logger.exception("date_range_validation error")
        return {"test_name": f"date_range_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}