"""
business_logic_validators.py
-----------------------------
Business Logic:
  - derived_column_validation
  - cross_column_validation
  - conditional_logic_validation
"""
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def derived_column_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate that a derived column in the target matches the expected expression from source.
    Config keys: source_table, target_table, source_expression (SQL), target_column,
                 tolerance (float, optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    src_expr = config["source_expression"]
    tgt_col = config["target_column"]
    tolerance = float(config.get("tolerance", 0.0))
    try:
        src_row = source_connector.query_one(
            f"SELECT SUM({src_expr}) AS derived_sum, COUNT(*) AS cnt FROM {src_tbl}"
        )
        tgt_row = target_connector.query_one(
            f"SELECT SUM({tgt_col}) AS derived_sum, COUNT(*) AS cnt FROM {tgt_tbl}"
        )
        src_val = float(src_row.get("derived_sum") or 0)
        tgt_val = float(tgt_row.get("derived_sum") or 0)
        diff = abs(src_val - tgt_val)
        match = diff <= tolerance if tolerance > 0 else src_val == tgt_val
        status = "PASS" if match else "FAIL"
        return {
            "test_name": f"derived_column_validation:{tgt_col}",
            "status": status,
            "expected": src_val,
            "actual": tgt_val,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "source_expression": src_expr,
                "target_column": tgt_col,
                "source_sum": src_val,
                "target_sum": tgt_val,
                "diff": diff,
                "tolerance": tolerance,
            },
        }
    except Exception as exc:
        logger.exception("derived_column_validation error")
        return {"test_name": f"derived_column_validation:{tgt_col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def cross_column_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate a cross-column relationship (e.g. col_a + col_b == col_c) on both source and target.
    Reports count of rows where the rule is violated.
    Config keys: source_table, target_table, rule_expression (SQL WHERE clause that identifies violations)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    rule_expr = config["rule_expression"]
    rule_name = config.get("rule_name", rule_expr[:40])
    try:
        src_violations = int(
            source_connector.query_one(
                f"SELECT COUNT(*) AS cnt FROM {src_tbl} WHERE NOT ({rule_expr})"
            ).get("cnt", 0)
        )
        tgt_violations = int(
            target_connector.query_one(
                f"SELECT COUNT(*) AS cnt FROM {tgt_tbl} WHERE NOT ({rule_expr})"
            ).get("cnt", 0)
        )
        total_violations = src_violations + tgt_violations
        status = "PASS" if total_violations == 0 else "FAIL"
        return {
            "test_name": f"cross_column_validation:{rule_name}",
            "status": status,
            "expected": 0,
            "actual": total_violations,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "rule_expression": rule_expr,
                "source_violations": src_violations,
                "target_violations": tgt_violations,
                "total_violations": total_violations,
            },
        }
    except Exception as exc:
        logger.exception("cross_column_validation error")
        return {"test_name": f"cross_column_validation:{rule_name}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def conditional_logic_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate a conditional business rule: when condition is true, assertion must also be true.
    Config keys: source_table, target_table, condition (SQL), assertion (SQL),
                 rule_name (optional label)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    condition = config["condition"]
    assertion = config["assertion"]
    rule_name = config.get("rule_name", f"when({condition[:30]})")
    try:
        sql = (
            "SELECT COUNT(*) AS violations FROM {tbl} "
            f"WHERE ({condition}) AND NOT ({assertion})"
        )
        src_violations = int(
            source_connector.query_one(sql.format(tbl=src_tbl)).get("violations", 0)
        )
        tgt_violations = int(
            target_connector.query_one(sql.format(tbl=tgt_tbl)).get("violations", 0)
        )
        total = src_violations + tgt_violations
        status = "PASS" if total == 0 else "FAIL"
        return {
            "test_name": f"conditional_logic_validation:{rule_name}",
            "status": status,
            "expected": 0,
            "actual": total,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "condition": condition,
                "assertion": assertion,
                "source_violations": src_violations,
                "target_violations": tgt_violations,
                "total_violations": total,
            },
        }
    except Exception as exc:
        logger.exception("conditional_logic_validation error")
        return {"test_name": f"conditional_logic_validation:{rule_name}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}