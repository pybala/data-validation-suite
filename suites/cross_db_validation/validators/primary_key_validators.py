"""
primary_key_validators.py
-------------------------
Primary Key validations:
  - primary_key_uniqueness_source
  - primary_key_uniqueness_target
  - primary_key_null_check
  - primary_key_match_between_systems
"""
import time
import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def _pk_uniqueness(connector, table: str, pk_cols: List[str], side: str) -> Dict[str, Any]:
    t0 = time.time()
    col_list = ", ".join(pk_cols)
    sql = f"SELECT {col_list}, COUNT(*) AS cnt FROM {table} GROUP BY {col_list} HAVING COUNT(*) > 1"
    try:
        dups = connector.query_rows(sql)
        status = "PASS" if not dups else "FAIL"
        return {
            "test_name": f"primary_key_uniqueness_{side}",
            "status": status,
            "expected": 0,
            "actual": len(dups),
            "execution_time_ms": round((time.time() - t0) * 1000, 2),
            "details": {"table": table, "primary_keys": pk_cols,
                        "duplicate_groups": len(dups), "sample": dups[:10]},
        }
    except Exception as exc:
        logger.exception("primary_key_uniqueness_%s error", side)
        return {"test_name": f"primary_key_uniqueness_{side}", "status": "ERROR",
                "execution_time_ms": round((time.time() - t0) * 1000, 2), "details": {"error": str(exc)}}


def primary_key_uniqueness_source(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _pk_uniqueness(source_connector, config["source_table"], config["primary_keys"], "source")


def primary_key_uniqueness_target(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    return _pk_uniqueness(target_connector, config["target_table"], config["primary_keys"], "target")


def primary_key_null_check(source_connector, target_connector, config: Dict[str, Any]) -> List[Dict[str, Any]]:
    results = []
    pk_cols = config["primary_keys"]
    for side, connector, table_key in [
        ("source", source_connector, "source_table"),
        ("target", target_connector, "target_table"),
    ]:
        table = config[table_key]
        t0 = time.time()
        try:
            null_conditions = " OR ".join(f"{c} IS NULL" for c in pk_cols)
            count = connector.query_value(f"SELECT COUNT(*) FROM {table} WHERE {null_conditions}")
            status = "PASS" if count == 0 else "FAIL"
            results.append({
                "test_name": f"primary_key_null_check:{side}",
                "status": status,
                "expected": 0,
                "actual": count,
                "execution_time_ms": round((time.time() - t0) * 1000, 2),
                "details": {"table": table, "primary_keys": pk_cols, "null_pk_rows": count},
            })
        except Exception as exc:
            logger.exception("primary_key_null_check error on %s", side)
            results.append({"test_name": f"primary_key_null_check:{side}", "status": "ERROR",
                            "execution_time_ms": round((time.time() - t0) * 1000, 2),
                            "details": {"error": str(exc)}})
    return results


def primary_key_match_between_systems(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Find PKs present in source but not in target and vice versa.
    Config keys: source_table, target_table, primary_keys (list[str])
    """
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

        only_in_source = sorted(src_keys - tgt_keys)
        only_in_target = sorted(tgt_keys - src_keys)
        status = "PASS" if not only_in_source and not only_in_target else "FAIL"
        return {
            "test_name": "primary_key_match_between_systems",
            "status": status,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "primary_keys": pk_cols,
                "only_in_source_count": len(only_in_source),
                "only_in_target_count": len(only_in_target),
                "only_in_source_sample": only_in_source[:10],
                "only_in_target_sample": only_in_target[:10],
            },
        }
    except Exception as exc:
        logger.exception("primary_key_match_between_systems error")
        return {"test_name": "primary_key_match_between_systems", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2), "details": {"error": str(exc)}}