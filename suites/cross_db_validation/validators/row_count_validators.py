"""
row_count_validators.py
-----------------------
Row Count & Volume validations:
  - row_count_validation
  - filtered_row_count_validation
  - partition_row_count_validation
  - duplicate_row_validation
"""
import time
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def row_count_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    try:
        src_count = source_connector.query_value(f"SELECT COUNT(*) FROM {source_table}")
        tgt_count = target_connector.query_value(f"SELECT COUNT(*) FROM {target_table}")
        delta = tgt_count - src_count
        delta_pct = round((delta / src_count * 100) if src_count else 0, 4)
        status = "PASS" if src_count == tgt_count else "FAIL"
        return {
            "test_name": "row_count_validation",
            "status": status,
            "expected": src_count,
            "actual": tgt_count,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"source_count": src_count, "target_count": tgt_count, "delta": delta, "delta_pct": delta_pct},
        }
    except Exception as exc:
        logger.exception("row_count_validation error")
        return {"test_name": "row_count_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def filtered_row_count_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Config keys:
        source_table, target_table
        filter_condition (str): WHERE clause without the WHERE keyword e.g. "status = 'active'"
    """
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    condition = config.get("filter_condition", "1=1")
    try:
        src_count = source_connector.query_value(f"SELECT COUNT(*) FROM {source_table} WHERE {condition}")
        tgt_count = target_connector.query_value(f"SELECT COUNT(*) FROM {target_table} WHERE {condition}")
        delta = tgt_count - src_count
        status = "PASS" if src_count == tgt_count else "FAIL"
        return {
            "test_name": "filtered_row_count_validation",
            "status": status,
            "expected": src_count,
            "actual": tgt_count,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"filter_condition": condition, "source_count": src_count,
                        "target_count": tgt_count, "delta": delta},
        }
    except Exception as exc:
        logger.exception("filtered_row_count_validation error")
        return {"test_name": "filtered_row_count_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def partition_row_count_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Config keys:
        source_table, target_table
        partition_column (str): column to group by
    """
    start = time.time()
    source_table = config["source_table"]
    target_table = config["target_table"]
    partition_col = config["partition_column"]
    try:
        src_rows = source_connector.query_rows(
            f"SELECT {partition_col}, COUNT(*) AS cnt FROM {source_table} GROUP BY {partition_col}")
        tgt_rows = target_connector.query_rows(
            f"SELECT {partition_col}, COUNT(*) AS cnt FROM {target_table} GROUP BY {partition_col}")

        src_map = {str(r[partition_col]): r["cnt"] for r in src_rows}
        tgt_map = {str(r[partition_col]): r["cnt"] for r in tgt_rows}

        all_partitions = set(src_map) | set(tgt_map)
        mismatches = []
        for p in sorted(all_partitions):
            sc = src_map.get(p)
            tc = tgt_map.get(p)
            if sc != tc:
                mismatches.append({"partition": p, "source_count": sc, "target_count": tc})

        status = "PASS" if not mismatches else "FAIL"
        return {
            "test_name": "partition_row_count_validation",
            "status": status,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "partition_column": partition_col,
                "total_partitions": len(all_partitions),
                "mismatched_partitions": len(mismatches),
                "mismatches": mismatches,
            },
        }
    except Exception as exc:
        logger.exception("partition_row_count_validation error")
        return {"test_name": "partition_row_count_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def duplicate_row_validation(source_connector, target_connector, config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Config keys:
        source_table, target_table
        key_columns (list[str]): columns to group by to detect duplicates
    """
    start = time.time()
    results = []
    for side, connector, table_key in [
        ("source", source_connector, "source_table"),
        ("target", target_connector, "target_table"),
    ]:
        table = config[table_key]
        key_cols = config.get("key_columns", [])
        t0 = time.time()
        try:
            if key_cols:
                col_list = ", ".join(key_cols)
                sql = (f"SELECT {col_list}, COUNT(*) AS dup_count FROM {table} "
                       f"GROUP BY {col_list} HAVING COUNT(*) > 1")
            else:
                sql = f"SELECT * FROM {table}"  # fallback — connector handles full dup detection
            dup_rows = connector.query_rows(sql)
            dup_count = len(dup_rows)
            status = "PASS" if dup_count == 0 else "FAIL"
            results.append({
                "test_name": f"duplicate_row_validation:{side}",
                "status": status,
                "expected": 0,
                "actual": dup_count,
                "execution_time_ms": round((time.time() - t0) * 1000, 2),
                "details": {"table": table, "key_columns": key_cols,
                            "duplicate_groups": dup_count, "sample": dup_rows[:10]},
            })
        except Exception as exc:
            logger.exception("duplicate_row_validation error on %s", side)
            results.append({"test_name": f"duplicate_row_validation:{side}", "status": "ERROR",
                            "execution_time_ms": round((time.time() - t0) * 1000, 2),
                            "details": {"error": str(exc)}})
    return results