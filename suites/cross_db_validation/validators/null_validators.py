"""
null_validators.py
------------------
Null & Data Quality:
  - null_validation
  - null_ratio_validation
  - empty_string_validation
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def null_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare null counts for a column between source and target.
    Config keys: source_table, target_table, column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS null_count FROM {src_tbl} WHERE {col} IS NULL"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS null_count FROM {tgt_tbl} WHERE {col} IS NULL"
        )
        src_nulls = int(src_row.get("null_count", 0))
        tgt_nulls = int(tgt_row.get("null_count", 0))
        status = "PASS" if src_nulls == tgt_nulls else "FAIL"
        return {
            "test_name": f"null_validation:{col}",
            "status": status,
            "expected": src_nulls,
            "actual": tgt_nulls,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "source_null_count": src_nulls,
                "target_null_count": tgt_nulls,
                "diff": tgt_nulls - src_nulls,
            },
        }
    except Exception as exc:
        logger.exception("null_validation error")
        return {"test_name": f"null_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def null_ratio_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare null ratio (null_count / total_count) between source and target.
    Config keys: source_table, target_table, column, tolerance (default 0.01)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    tolerance = config.get("tolerance", 0.01)
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS total, "
            f"SUM(CASE WHEN {col} IS NULL THEN 1 ELSE 0 END) AS null_count "
            f"FROM {src_tbl}"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS total, "
            f"SUM(CASE WHEN {col} IS NULL THEN 1 ELSE 0 END) AS null_count "
            f"FROM {tgt_tbl}"
        )
        src_total = int(src_row.get("total", 0)) or 1
        tgt_total = int(tgt_row.get("total", 0)) or 1
        src_ratio = int(src_row.get("null_count", 0)) / src_total
        tgt_ratio = int(tgt_row.get("null_count", 0)) / tgt_total
        match = abs(src_ratio - tgt_ratio) <= tolerance
        return {
            "test_name": f"null_ratio_validation:{col}",
            "status": "PASS" if match else "FAIL",
            "expected": round(src_ratio, 6),
            "actual": round(tgt_ratio, 6),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "source_null_ratio": round(src_ratio, 6),
                "target_null_ratio": round(tgt_ratio, 6),
                "tolerance": tolerance,
                "diff": round(abs(src_ratio - tgt_ratio), 6),
            },
        }
    except Exception as exc:
        logger.exception("null_ratio_validation error")
        return {"test_name": f"null_ratio_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def empty_string_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare count of empty string values for a column between source and target.
    Config keys: source_table, target_table, column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS empty_count FROM {src_tbl} "
            f"WHERE TRIM(CAST({col} AS STRING)) = ''"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS empty_count FROM {tgt_tbl} "
            f"WHERE TRIM(CAST({col} AS STRING)) = ''"
        )
        src_empty = int(src_row.get("empty_count", 0))
        tgt_empty = int(tgt_row.get("empty_count", 0))
        status = "PASS" if src_empty == tgt_empty else "FAIL"
        return {
            "test_name": f"empty_string_validation:{col}",
            "status": status,
            "expected": src_empty,
            "actual": tgt_empty,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "source_empty_count": src_empty,
                "target_empty_count": tgt_empty,
                "diff": tgt_empty - src_empty,
            },
        }
    except Exception as exc:
        logger.exception("empty_string_validation error")
        return {"test_name": f"empty_string_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}