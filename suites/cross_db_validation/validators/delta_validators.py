"""
delta_validators.py
-------------------
Delta Detection validations:
  - source_minus_target
  - target_minus_source
  - symmetric_difference
  - missing_row_detection
"""
import time
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def source_minus_target(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """Rows in source PK set that are NOT in target."""
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    pk_cols = config["primary_keys"]
    col_list = ", ".join(pk_cols)
    try:
        src_keys = {tuple(str(v) for v in row.values()) for row in
                    source_connector.query_rows(f"SELECT {col_list} FROM {source_table}")}
        tgt_keys = {tuple(str(v) for v in row.values()) for row in
                    target_connector.query_rows(f"SELECT {col_list} FROM {target_table}")}
        missing = sorted(src_keys - tgt_keys)
        status = "PASS" if not missing else "FAIL"
        return {
            "test_name": "source_minus_target",
            "status": status,
            "expected": 0,
            "actual": len(missing),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"missing_in_target_count": len(missing), "sample": missing[:10]},
        }
    except Exception as exc:
        logger.exception("source_minus_target error")
        return {"test_name": "source_minus_target", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def target_minus_source(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """Rows in target PK set that are NOT in source."""
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    pk_cols = config["primary_keys"]
    col_list = ", ".join(pk_cols)
    try:
        src_keys = {tuple(str(v) for v in row.values()) for row in
                    source_connector.query_rows(f"SELECT {col_list} FROM {source_table}")}
        tgt_keys = {tuple(str(v) for v in row.values()) for row in
                    target_connector.query_rows(f"SELECT {col_list} FROM {target_table}")}
        extra = sorted(tgt_keys - src_keys)
        status = "PASS" if not extra else "FAIL"
        return {
            "test_name": "target_minus_source",
            "status": status,
            "expected": 0,
            "actual": len(extra),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"extra_in_target_count": len(extra), "sample": extra[:10]},
        }
    except Exception as exc:
        logger.exception("target_minus_source error")
        return {"test_name": "target_minus_source", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def symmetric_difference(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """Union of source_minus_target and target_minus_source."""
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    pk_cols = config["primary_keys"]
    col_list = ", ".join(pk_cols)
    try:
        src_keys = {tuple(str(v) for v in row.values()) for row in
                    source_connector.query_rows(f"SELECT {col_list} FROM {source_table}")}
        tgt_keys = {tuple(str(v) for v in row.values()) for row in
                    target_connector.query_rows(f"SELECT {col_list} FROM {target_table}")}
        only_src = sorted(src_keys - tgt_keys)
        only_tgt = sorted(tgt_keys - src_keys)
        total_diff = len(only_src) + len(only_tgt)
        status = "PASS" if total_diff == 0 else "FAIL"
        return {
            "test_name": "symmetric_difference",
            "status": status,
            "expected": 0,
            "actual": total_diff,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "only_in_source_count": len(only_src),
                "only_in_target_count": len(only_tgt),
                "only_in_source_sample": only_src[:10],
                "only_in_target_sample": only_tgt[:10],
            },
        }
    except Exception as exc:
        logger.exception("symmetric_difference error")
        return {"test_name": "symmetric_difference", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def missing_row_detection(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fetch full rows for PKs in source that are missing from target.
    Config keys: source_table, target_table, primary_keys, columns (optional list of cols to fetch)
    """
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    pk_cols = config["primary_keys"]
    fetch_cols = config.get("columns", ["*"])
    col_list = ", ".join(pk_cols)
    select_cols = ", ".join(fetch_cols)
    try:
        src_keys = {tuple(str(v) for v in row.values()) for row in
                    source_connector.query_rows(f"SELECT {col_list} FROM {source_table}")}
        tgt_keys = {tuple(str(v) for v in row.values()) for row in
                    target_connector.query_rows(f"SELECT {col_list} FROM {target_table}")}
        missing_keys = src_keys - tgt_keys
        missing_rows: List[Dict] = []
        if missing_keys:
            # Fetch full rows for missing keys (sample up to 20)
            for key_tuple in list(missing_keys)[:20]:
                conditions = " AND ".join(
                    f"{c} = '{v}'" for c, v in zip(pk_cols, key_tuple)
                )
                rows = source_connector.query_rows(
                    f"SELECT {select_cols} FROM {source_table} WHERE {conditions}"
                )
                missing_rows.extend(rows)
        status = "PASS" if not missing_keys else "FAIL"
        return {
            "test_name": "missing_row_detection",
            "status": status,
            "expected": 0,
            "actual": len(missing_keys),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "missing_count": len(missing_keys),
                "sample_rows": missing_rows[:10],
            },
        }
    except Exception as exc:
        logger.exception("missing_row_detection error")
        return {"test_name": "missing_row_detection", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}