"""
range_validators.py
-------------------
Range & Numeric Rules:
  - range_validation
  - non_negative_validation
  - threshold_validation
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def range_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that a column's values on both source and target fall within [min_val, max_val].
    Config keys: source_table, target_table, column, min_val (optional), max_val (optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    min_val = config.get("min_val")
    max_val = config.get("max_val")
    conditions = []
    if min_val is not None:
        conditions.append(f"{col} < {min_val}")
    if max_val is not None:
        conditions.append(f"{col} > {max_val}")
    where = " OR ".join(conditions) if conditions else "1=0"
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS violation_count FROM {src_tbl} WHERE {where}"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS violation_count FROM {tgt_tbl} WHERE {where}"
        )
        src_violations = int(src_row.get("violation_count", 0))
        tgt_violations = int(tgt_row.get("violation_count", 0))
        status = "PASS" if src_violations == 0 and tgt_violations == 0 else "FAIL"
        return {
            "test_name": f"range_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_violations + tgt_violations,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "min_val": min_val,
                "max_val": max_val,
                "source_violations": src_violations,
                "target_violations": tgt_violations,
            },
        }
    except Exception as exc:
        logger.exception("range_validation error")
        return {"test_name": f"range_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def non_negative_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that a column has no negative values on both source and target.
    Config keys: source_table, target_table, column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS negative_count FROM {src_tbl} WHERE {col} < 0"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS negative_count FROM {tgt_tbl} WHERE {col} < 0"
        )
        src_neg = int(src_row.get("negative_count", 0))
        tgt_neg = int(tgt_row.get("negative_count", 0))
        status = "PASS" if src_neg == 0 and tgt_neg == 0 else "FAIL"
        return {
            "test_name": f"non_negative_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_neg + tgt_neg,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "source_negative_count": src_neg,
                "target_negative_count": tgt_neg,
            },
        }
    except Exception as exc:
        logger.exception("non_negative_validation error")
        return {"test_name": f"non_negative_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def threshold_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that an aggregate metric (e.g., SUM, AVG, COUNT) on a column stays within a threshold.
    Config keys: source_table, target_table, column, aggregate (default 'COUNT'),
                 threshold (max allowed difference), operator (default 'abs_diff')
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    aggregate = config.get("aggregate", "COUNT").upper()
    threshold = config.get("threshold", 0)
    try:
        src_row = source_connector.query_one(
            f"SELECT {aggregate}({col}) AS metric FROM {src_tbl}"
        )
        tgt_row = target_connector.query_one(
            f"SELECT {aggregate}({col}) AS metric FROM {tgt_tbl}"
        )
        src_metric = float(src_row.get("metric") or 0)
        tgt_metric = float(tgt_row.get("metric") or 0)
        diff = abs(src_metric - tgt_metric)
        status = "PASS" if diff <= threshold else "FAIL"
        return {
            "test_name": f"threshold_validation:{col}",
            "status": status,
            "expected": src_metric,
            "actual": tgt_metric,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "aggregate": aggregate,
                "source_metric": src_metric,
                "target_metric": tgt_metric,
                "abs_diff": diff,
                "threshold": threshold,
            },
        }
    except Exception as exc:
        logger.exception("threshold_validation error")
        return {"test_name": f"threshold_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}