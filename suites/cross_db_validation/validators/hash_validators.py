"""
hash_validators.py
------------------
Hash Validation (cross-platform compatible):
  - table_hash_validation
  - column_hash_validation
  - partition_hash_validation

BigQuery:  MD5(TO_JSON_STRING(row))
Snowflake: MD5(TO_JSON(OBJECT_CONSTRUCT(*)))
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def _hash_sql(connector, table: str, columns: str = "*", where: str = "") -> str:
    """Return platform-specific hash SQL."""
    dialect = getattr(connector, "dialect", "bigquery")
    where_clause = f"WHERE {where}" if where else ""
    if dialect == "bigquery":
        if columns == "*":
            return f"SELECT MD5(TO_JSON_STRING(t)) AS row_hash FROM {table} t {where_clause}"
        else:
            return (
                f"SELECT MD5(TO_JSON_STRING(STRUCT({columns}))) AS row_hash "
                f"FROM {table} {where_clause}"
            )
    else:  # snowflake
        if columns == "*":
            return (
                f"SELECT MD5(TO_JSON(OBJECT_CONSTRUCT(*))) AS row_hash "
                f"FROM {table} {where_clause}"
            )
        else:
            col_list = ", ".join(
                f"'{c}', {c}" for c in [c.strip() for c in columns.split(",")]
            )
            return (
                f"SELECT MD5(TO_JSON(OBJECT_CONSTRUCT({col_list}))) AS row_hash "
                f"FROM {table} {where_clause}"
            )


def _collect_hashes(connector, sql: str):
    rows = connector.query_rows(sql)
    result = []
    for r in rows:
        h = r.get("row_hash")
        if h is None:
            continue
        # BigQuery returns MD5() as bytes; Snowflake returns a hex string.
        # Normalise to lowercase hex so cross-platform sets compare correctly.
        if isinstance(h, (bytes, bytearray)):
            h = h.hex()
        result.append(str(h).lower())
    return sorted(result)


def table_hash_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """Compare sorted MD5 hash set for all rows in both tables."""
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    try:
        src_sql = _hash_sql(source_connector, src_tbl)
        tgt_sql = _hash_sql(target_connector, tgt_tbl)
        src_hashes = _collect_hashes(source_connector, src_sql)
        tgt_hashes = _collect_hashes(target_connector, tgt_sql)
        src_set = set(src_hashes)
        tgt_set = set(tgt_hashes)
        only_src = sorted(src_set - tgt_set)
        only_tgt = sorted(tgt_set - src_set)
        total_diff = len(only_src) + len(only_tgt)
        status = "PASS" if total_diff == 0 else "FAIL"
        return {
            "test_name": "table_hash_validation",
            "status": status,
            "expected": 0,
            "actual": total_diff,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "source_row_count": len(src_hashes),
                "target_row_count": len(tgt_hashes),
                "hashes_only_in_source": len(only_src),
                "hashes_only_in_target": len(only_tgt),
                "sample_only_in_source": only_src[:5],
                "sample_only_in_target": only_tgt[:5],
            },
        }
    except Exception as exc:
        logger.exception("table_hash_validation error")
        return {"test_name": "table_hash_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def column_hash_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare MD5 hash set for specific columns.
    Config keys: source_table, target_table, columns (list[str])
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    # Runner may pass "column" (singular str) or "columns" (list); handle both.
    columns = config.get("columns") or []
    if not columns:
        col_val = config.get("column")
        if col_val:
            columns = [col_val] if isinstance(col_val, str) else list(col_val)
    col_str = ", ".join(columns) if columns else "*"
    try:
        src_sql = _hash_sql(source_connector, src_tbl, columns=col_str)
        tgt_sql = _hash_sql(target_connector, tgt_tbl, columns=col_str)
        src_hashes = set(_collect_hashes(source_connector, src_sql))
        tgt_hashes = set(_collect_hashes(target_connector, tgt_sql))
        only_src = sorted(src_hashes - tgt_hashes)
        only_tgt = sorted(tgt_hashes - src_hashes)
        total_diff = len(only_src) + len(only_tgt)
        status = "PASS" if total_diff == 0 else "FAIL"
        return {
            "test_name": "column_hash_validation",
            "status": status,
            "expected": 0,
            "actual": total_diff,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "columns": columns,
                "hashes_only_in_source": len(only_src),
                "hashes_only_in_target": len(only_tgt),
                "sample_only_in_source": only_src[:5],
                "sample_only_in_target": only_tgt[:5],
            },
        }
    except Exception as exc:
        logger.exception("column_hash_validation error")
        return {"test_name": "column_hash_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def partition_hash_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare MD5 hash set per partition value.
    Config keys: source_table, target_table, partition_column, partition_values (list, optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    part_col = config["partition_column"]
    part_values = config.get("partition_values")
    try:
        # Discover partition values if not provided
        if not part_values:
            rows = source_connector.query_rows(
                f"SELECT DISTINCT {part_col} FROM {src_tbl} ORDER BY {part_col}"
            )
            part_values = [str(r[part_col]) for r in rows]

        mismatches = []
        for pval in part_values:
            where = f"{part_col} = '{pval}'"
            src_sql = _hash_sql(source_connector, src_tbl, where=where)
            tgt_sql = _hash_sql(target_connector, tgt_tbl, where=where)
            src_hashes = set(_collect_hashes(source_connector, src_sql))
            tgt_hashes = set(_collect_hashes(target_connector, tgt_sql))
            only_src = sorted(src_hashes - tgt_hashes)
            only_tgt = sorted(tgt_hashes - src_hashes)
            if only_src or only_tgt:
                mismatches.append({
                    "partition": pval,
                    "only_in_source": len(only_src),
                    "only_in_target": len(only_tgt),
                })

        status = "PASS" if not mismatches else "FAIL"
        return {
            "test_name": "partition_hash_validation",
            "status": status,
            "expected": 0,
            "actual": len(mismatches),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "partition_column": part_col,
                "partitions_checked": len(part_values),
                "mismatched_partitions": len(mismatches),
                "mismatches": mismatches[:10],
            },
        }
    except Exception as exc:
        logger.exception("partition_hash_validation error")
        return {"test_name": "partition_hash_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}