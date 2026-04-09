"""
aggregate_validators.py
-----------------------
Aggregate validations:
  - aggregate_sum
  - aggregate_min
  - aggregate_max
  - aggregate_avg
  - aggregate_distinct_count
  - grouped_aggregate_validation
  - conditional_aggregate_validation
"""
import time
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def _compare(a, b, tol: float = 1e-6) -> bool:
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return str(a) == str(b)


def _agg(func: str, source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    start = time.time()
    col = config["column"]
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    sql_func = {"sum": "SUM", "min": "MIN", "max": "MAX", "avg": "AVG", "distinct_count": "COUNT(DISTINCT"}[func]
    closing = ")" if func == "distinct_count" else ""
    sql_agg = f"{sql_func}({col}{closing})" if func != "distinct_count" else f"COUNT(DISTINCT {col})"
    try:
        src_val = source_connector.query_value(f"SELECT {sql_agg} FROM {src_tbl}")
        tgt_val = target_connector.query_value(f"SELECT {sql_agg} FROM {tgt_tbl}")
        match = _compare(src_val, tgt_val)
        return {
            "test_name": f"aggregate_{func}:{col}",
            "status": "PASS" if match else "FAIL",
            "expected": src_val,
            "actual": tgt_val,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"column": col, "function": func, "source_value": src_val, "target_value": tgt_val},
        }
    except Exception as exc:
        logger.exception("aggregate_%s error", func)
        return {"test_name": f"aggregate_{func}:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def aggregate_sum(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _agg("sum", source_connector, target_connector, config)


def aggregate_min(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _agg("min", source_connector, target_connector, config)


def aggregate_max(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _agg("max", source_connector, target_connector, config)


def aggregate_avg(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _agg("avg", source_connector, target_connector, config)


def aggregate_distinct_count(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _agg("distinct_count", source_connector, target_connector, config)


def grouped_aggregate_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare aggregate per group between source and target.
    Config keys: source_table, target_table, column (agg col), group_by (list[str]), agg_func (sum/min/max/avg/count)
    """
    start = time.time()
    col = config["column"]
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    group_cols = config["group_by"]
    func = config.get("agg_func", "sum").upper()
    grp = ", ".join(group_cols)
    sql = f"SELECT {grp}, {func}({col}) AS agg_val FROM {{table}} GROUP BY {grp} ORDER BY {grp}"
    try:
        src_rows = {tuple(str(row[c]) for c in group_cols): row["agg_val"]
                    for row in source_connector.query_rows(sql.format(table=src_tbl))}
        tgt_rows = {tuple(str(row[c]) for c in group_cols): row["agg_val"]
                    for row in target_connector.query_rows(sql.format(table=tgt_tbl))}
        mismatches = []
        all_keys = set(src_rows) | set(tgt_rows)
        for key in sorted(all_keys):
            sv, tv = src_rows.get(key), tgt_rows.get(key)
            if not _compare(sv, tv):
                mismatches.append({"group": key, "source": sv, "target": tv})
        status = "PASS" if not mismatches else "FAIL"
        return {
            "test_name": f"grouped_aggregate_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": len(mismatches),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"column": col, "group_by": group_cols, "agg_func": func,
                        "mismatch_count": len(mismatches), "mismatches": mismatches[:10]},
        }
    except Exception as exc:
        logger.exception("grouped_aggregate_validation error")
        return {"test_name": f"grouped_aggregate_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}


def conditional_aggregate_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare aggregate under a WHERE condition.
    Config keys: source_table, target_table, column, agg_func, where_clause
    """
    start = time.time()
    col = config["column"]
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    func = config.get("agg_func", "SUM").upper()
    where = config.get("where_clause", "1=1")
    sql = f"SELECT {func}({col}) FROM {{table}} WHERE {where}"
    try:
        src_val = source_connector.query_value(sql.format(table=src_tbl))
        tgt_val = target_connector.query_value(sql.format(table=tgt_tbl))
        match = _compare(src_val, tgt_val)
        return {
            "test_name": f"conditional_aggregate_validation:{col}",
            "status": "PASS" if match else "FAIL",
            "expected": src_val,
            "actual": tgt_val,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"column": col, "agg_func": func, "where_clause": where,
                        "source_value": src_val, "target_value": tgt_val},
        }
    except Exception as exc:
        logger.exception("conditional_aggregate_validation error")
        return {"test_name": f"conditional_aggregate_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}