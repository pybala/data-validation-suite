"""
json_validators.py
------------------
JSON & Complex:
  - json_schema_validation
  - array_length_validation
  - nested_field_validation
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def json_schema_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that JSON column values contain required keys on both source and target.
    Config keys: source_table, target_table, column, required_keys (list of str)

    BigQuery: JSON_VALUE() / JSON_QUERY()
    Snowflake: GET_PATH() / PARSE_JSON()
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    required_keys = config.get("required_keys", [])
    if not required_keys:
        return {"test_name": f"json_schema_validation:{col}", "status": "SKIPPED",
                "execution_time_ms": 0,
                "details": {"reason": "No required_keys specified"}}
    try:
        def _missing_key_count(connector, tbl, key):
            cname = type(connector).__name__.lower()
            if "bigquery" in cname:
                sql = (f"SELECT COUNT(*) AS missing_count FROM {tbl} "
                       f"WHERE {col} IS NOT NULL AND JSON_VALUE({col}, '$.{key}') IS NULL")
            else:
                sql = (f"SELECT COUNT(*) AS missing_count FROM {tbl} "
                       f"WHERE {col} IS NOT NULL AND GET_PATH(PARSE_JSON({col}), '{key}') IS NULL")
            row = connector.query_one(sql)
            return int(row.get("missing_count", 0))

        src_violations = {}
        tgt_violations = {}
        for key in required_keys:
            src_violations[key] = _missing_key_count(source_connector, src_tbl, key)
            tgt_violations[key] = _missing_key_count(target_connector, tgt_tbl, key)

        total_src = sum(src_violations.values())
        total_tgt = sum(tgt_violations.values())
        status = "PASS" if total_src == 0 and total_tgt == 0 else "FAIL"
        return {
            "test_name": f"json_schema_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": total_src + total_tgt,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "required_keys": required_keys,
                "source_missing_per_key": src_violations,
                "target_missing_per_key": tgt_violations,
            },
        }
    except Exception as exc:
        logger.exception("json_schema_validation error")
        return {"test_name": f"json_schema_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def array_length_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check that array/repeated column values have length within [min_length, max_length].
    Config keys: source_table, target_table, column, min_length (optional), max_length (optional)

    BigQuery: ARRAY_LENGTH()
    Snowflake: ARRAY_SIZE()
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    min_len = config.get("min_length")
    max_len = config.get("max_length")
    try:
        def _violation_count(connector, tbl):
            cname = type(connector).__name__.lower()
            if "bigquery" in cname:
                arr_len = f"ARRAY_LENGTH({col})"
            else:
                arr_len = f"ARRAY_SIZE(PARSE_JSON({col}))"
            conditions = []
            if min_len is not None:
                conditions.append(f"{arr_len} < {min_len}")
            if max_len is not None:
                conditions.append(f"{arr_len} > {max_len}")
            where = " OR ".join(conditions) if conditions else "1=0"
            sql = (f"SELECT COUNT(*) AS violation_count FROM {tbl} "
                   f"WHERE {col} IS NOT NULL AND ({where})")
            row = connector.query_one(sql)
            return int(row.get("violation_count", 0))

        src_violations = _violation_count(source_connector, src_tbl)
        tgt_violations = _violation_count(target_connector, tgt_tbl)
        status = "PASS" if src_violations == 0 and tgt_violations == 0 else "FAIL"
        return {
            "test_name": f"array_length_validation:{col}",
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
        logger.exception("array_length_validation error")
        return {"test_name": f"array_length_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def nested_field_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare aggregated values of a nested/JSON field between source and target.
    Config keys: source_table, target_table, column, nested_path (dot-notation),
                 aggregate (count|sum|min|max), expected_value (optional)

    BigQuery: JSON_VALUE(col, '$.path')
    Snowflake: GET_PATH(PARSE_JSON(col), 'path')
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    nested_path = config.get("nested_path", "")
    aggregate = config.get("aggregate", "count").lower()
    try:
        def _extract_expr(connector):
            cname = type(connector).__name__.lower()
            if "bigquery" in cname:
                return f"JSON_VALUE({col}, '$.{nested_path}')"
            else:
                return f"GET_PATH(PARSE_JSON({col}), '{nested_path}')"

        def _agg_query(connector, tbl):
            expr = _extract_expr(connector)
            agg_map = {
                "count": f"COUNT({expr})",
                "sum": f"SUM(CAST({expr} AS FLOAT64))" if "bigquery" in type(connector).__name__.lower()
                       else f"SUM(CAST({expr} AS FLOAT))",
                "min": f"MIN({expr})",
                "max": f"MAX({expr})",
            }
            agg_func = agg_map.get(aggregate, f"COUNT({expr})")
            sql = f"SELECT {agg_func} AS agg_val FROM {tbl} WHERE {col} IS NOT NULL"
            row = connector.query_one(sql)
            return row.get("agg_val")

        src_val = _agg_query(source_connector, src_tbl)
        tgt_val = _agg_query(target_connector, tgt_tbl)

        try:
            match = float(src_val or 0) == float(tgt_val or 0)
        except (TypeError, ValueError):
            match = str(src_val) == str(tgt_val)

        status = "PASS" if match else "FAIL"
        return {
            "test_name": f"nested_field_validation:{col}.{nested_path}",
            "status": status,
            "expected": src_val,
            "actual": tgt_val,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "nested_path": nested_path,
                "aggregate": aggregate,
                "source_value": src_val,
                "target_value": tgt_val,
            },
        }
    except Exception as exc:
        logger.exception("nested_field_validation error")
        return {"test_name": f"nested_field_validation:{col}.{nested_path}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}