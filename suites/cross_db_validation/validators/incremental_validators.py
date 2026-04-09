"""
incremental_validators.py
-------------------------
Incremental Validation:
  - incremental_row_count_validation
  - watermark_validation
  - late_arrival_detection
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def incremental_row_count_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare row counts in an incremental window (e.g. last N days or a date range).
    Config keys: source_table, target_table, timestamp_column,
                 start_time (ISO string), end_time (ISO string)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    ts_col = config["timestamp_column"]
    start_time = config.get("start_time")
    end_time = config.get("end_time")
    try:
        where_parts = []
        if start_time:
            where_parts.append(f"CAST({ts_col} AS TIMESTAMP) >= CAST('{start_time}' AS TIMESTAMP)")
        if end_time:
            where_parts.append(f"CAST({ts_col} AS TIMESTAMP) < CAST('{end_time}' AS TIMESTAMP)")
        where = " AND ".join(where_parts) if where_parts else "1=1"

        src_count = source_connector.query_one(
            f"SELECT COUNT(*) AS cnt FROM {src_tbl} WHERE {where}"
        ).get("cnt", 0)
        tgt_count = target_connector.query_one(
            f"SELECT COUNT(*) AS cnt FROM {tgt_tbl} WHERE {where}"
        ).get("cnt", 0)

        src_count = int(src_count)
        tgt_count = int(tgt_count)
        delta = tgt_count - src_count
        status = "PASS" if src_count == tgt_count else "FAIL"
        return {
            "test_name": "incremental_row_count_validation",
            "status": status,
            "expected": src_count,
            "actual": tgt_count,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "timestamp_column": ts_col,
                "start_time": start_time,
                "end_time": end_time,
                "source_count": src_count,
                "target_count": tgt_count,
                "delta": delta,
            },
        }
    except Exception as exc:
        logger.exception("incremental_row_count_validation error")
        return {"test_name": "incremental_row_count_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def watermark_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Verify that the MAX watermark (timestamp/sequence) on target >= source watermark.
    Config keys: source_table, target_table, watermark_column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    wm_col = config["watermark_column"]
    try:
        src_row = source_connector.query_one(
            f"SELECT CAST(MAX({wm_col}) AS STRING) AS max_wm FROM {src_tbl}"
        )
        tgt_row = target_connector.query_one(
            f"SELECT CAST(MAX({wm_col}) AS STRING) AS max_wm FROM {tgt_tbl}"
        )
        src_wm = src_row.get("max_wm")
        tgt_wm = tgt_row.get("max_wm")

        # String comparison works for ISO timestamps and numeric sequences
        try:
            match = float(tgt_wm or 0) >= float(src_wm or 0)
        except (TypeError, ValueError):
            match = str(tgt_wm or "") >= str(src_wm or "")

        status = "PASS" if match else "FAIL"
        return {
            "test_name": "watermark_validation",
            "status": status,
            "expected": src_wm,
            "actual": tgt_wm,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "watermark_column": wm_col,
                "source_max_watermark": src_wm,
                "target_max_watermark": tgt_wm,
                "target_gte_source": match,
            },
        }
    except Exception as exc:
        logger.exception("watermark_validation error")
        return {"test_name": "watermark_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def late_arrival_detection(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect rows in source that arrived after the expected cutoff but are missing in target.
    Config keys: source_table, target_table, timestamp_column, primary_keys (list),
                 cutoff_time (ISO string), late_window_hours (int, default 24)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    ts_col = config["timestamp_column"]
    primary_keys = config.get("primary_keys", [])
    cutoff_time = config.get("cutoff_time")
    late_window_hours = config.get("late_window_hours", 24)

    if not primary_keys or not cutoff_time:
        return {
            "test_name": "late_arrival_detection",
            "status": "SKIPPED",
            "execution_time_ms": 0,
            "details": {"reason": "primary_keys and cutoff_time are required"},
        }
    try:
        # Find rows in source that arrived after cutoff (late arrivals)
        src_sql = (
            f"SELECT COUNT(*) AS late_count FROM {src_tbl} "
            f"WHERE CAST({ts_col} AS TIMESTAMP) > CAST('{cutoff_time}' AS TIMESTAMP)"
        )
        src_row = source_connector.query_one(src_sql)
        late_in_source = int(src_row.get("late_count", 0))

        # Find how many of those late rows exist in target
        pk_cols = ", ".join(primary_keys)
        src_late_sql = (
            f"SELECT {pk_cols} FROM {src_tbl} "
            f"WHERE CAST({ts_col} AS TIMESTAMP) > CAST('{cutoff_time}' AS TIMESTAMP) "
            f"LIMIT 1000"
        )
        late_rows = source_connector.query(src_late_sql)

        missing_in_target = 0
        if late_rows:
            for row in late_rows:
                pk_conditions = " AND ".join(
                    [f"{pk} = '{row.get(pk)}'" for pk in primary_keys]
                )
                tgt_check = target_connector.query_one(
                    f"SELECT COUNT(*) AS cnt FROM {tgt_tbl} WHERE {pk_conditions}"
                )
                if int(tgt_check.get("cnt", 0)) == 0:
                    missing_in_target += 1

        status = "PASS" if missing_in_target == 0 else "FAIL"
        return {
            "test_name": "late_arrival_detection",
            "status": status,
            "expected": 0,
            "actual": missing_in_target,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "timestamp_column": ts_col,
                "cutoff_time": cutoff_time,
                "late_window_hours": late_window_hours,
                "late_rows_in_source": late_in_source,
                "late_rows_missing_in_target": missing_in_target,
                "primary_keys": primary_keys,
            },
        }
    except Exception as exc:
        logger.exception("late_arrival_detection error")
        return {"test_name": "late_arrival_detection", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}