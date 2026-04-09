"""
enum_validators.py
------------------
Enum & Reference:
  - enum_validation
  - reference_data_validation
"""
import time
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def enum_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that column values belong to an allowed set on both source and target.
    Config keys: source_table, target_table, column, allowed_values (list)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    allowed: List[str] = [str(v) for v in config.get("allowed_values", [])]
    if not allowed:
        return {"test_name": f"enum_validation:{col}", "status": "SKIPPED",
                "execution_time_ms": 0,
                "details": {"reason": "No allowed_values specified"}}
    quoted = ", ".join(f"'{v}'" for v in allowed)
    try:
        src_row = source_connector.query_one(
            f"SELECT COUNT(*) AS invalid_count FROM {src_tbl} "
            f"WHERE {col} IS NOT NULL AND CAST({col} AS STRING) NOT IN ({quoted})"
        )
        tgt_row = target_connector.query_one(
            f"SELECT COUNT(*) AS invalid_count FROM {tgt_tbl} "
            f"WHERE {col} IS NOT NULL AND CAST({col} AS STRING) NOT IN ({quoted})"
        )
        src_invalid = int(src_row.get("invalid_count", 0))
        tgt_invalid = int(tgt_row.get("invalid_count", 0))
        status = "PASS" if src_invalid == 0 and tgt_invalid == 0 else "FAIL"
        return {
            "test_name": f"enum_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": src_invalid + tgt_invalid,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "allowed_values": allowed,
                "source_invalid_count": src_invalid,
                "target_invalid_count": tgt_invalid,
            },
        }
    except Exception as exc:
        logger.exception("enum_validation error")
        return {"test_name": f"enum_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def reference_data_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that values in a column exist in a reference table (FK-style check).
    Validates that all distinct values in the source column exist in the reference table,
    and all distinct values in the target column exist in the reference table.
    Config keys: source_table, target_table, column,
                 reference_connector (optional, defaults to source_connector),
                 reference_table, reference_column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    ref_tbl = config["reference_table"]
    ref_col = config.get("reference_column", col)
    # Use source connector for reference table by default
    ref_connector = source_connector
    try:
        # Get reference values
        ref_rows = ref_connector.query(
            f"SELECT DISTINCT CAST({ref_col} AS STRING) AS ref_val FROM {ref_tbl} WHERE {ref_col} IS NOT NULL"
        )
        ref_vals = {r.get("ref_val", "") for r in ref_rows}
        if not ref_vals:
            return {"test_name": f"reference_data_validation:{col}", "status": "WARN",
                    "execution_time_ms": round((time.time() - start) * 1000, 2),
                    "details": {"reason": "Reference table returned no values"}}

        # Get source distinct values
        src_rows = source_connector.query(
            f"SELECT DISTINCT CAST({col} AS STRING) AS val FROM {src_tbl} WHERE {col} IS NOT NULL"
        )
        src_vals = {r.get("val", "") for r in src_rows}
        src_missing = src_vals - ref_vals

        # Get target distinct values
        tgt_rows = target_connector.query(
            f"SELECT DISTINCT CAST({col} AS STRING) AS val FROM {tgt_tbl} WHERE {col} IS NOT NULL"
        )
        tgt_vals = {r.get("val", "") for r in tgt_rows}
        tgt_missing = tgt_vals - ref_vals

        status = "PASS" if not src_missing and not tgt_missing else "FAIL"
        return {
            "test_name": f"reference_data_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": len(src_missing) + len(tgt_missing),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "reference_table": ref_tbl,
                "reference_column": ref_col,
                "source_missing_from_reference": sorted(src_missing)[:10],
                "target_missing_from_reference": sorted(tgt_missing)[:10],
                "source_missing_count": len(src_missing),
                "target_missing_count": len(tgt_missing),
            },
        }
    except Exception as exc:
        logger.exception("reference_data_validation error")
        return {"test_name": f"reference_data_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}