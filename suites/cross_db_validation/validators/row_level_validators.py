"""
row_level_validators.py
-----------------------
Row-Level Comparison:
  - full_outer_join_mismatch
  - column_value_mismatch_count
  - row_level_diff_sample
"""
import re
import time
import logging
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def _norm_val(v) -> str:
    """Normalise a value for cross-platform comparison.

    * Numbers  – strip trailing decimal zeros (``100.50`` → ``100.5``).
    * Timestamps – strip timezone offset and trailing sub-second zeros so that
      ``2025-01-01 10:00:00+00:00`` and ``2025-01-01 10:00:00`` compare equal.
    * Everything else – plain ``str()`` conversion.
    """
    s = str(v) if not isinstance(v, str) else v

    # Numeric normalisation (handles integers and decimals)
    try:
        return format(Decimal(s).normalize(), "f")
    except (InvalidOperation, ValueError):
        pass

    # Timestamp normalisation
    s = s.replace("T", " ")
    # Strip timezone offset: +HH:MM, +HHMM, -HH:MM, -HHMM, or trailing Z
    s = re.sub(r"\s*[+-]\d{2}:?\d{2}\s*$", "", s).strip()
    s = s.rstrip("Z").strip()
    # Strip trailing sub-second zeros: .000 or .000000
    s = re.sub(r"\.0+$", "", s).strip()
    return s


def full_outer_join_mismatch(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect rows that exist only in source, only in target, or have column value differences.
    Uses primary_keys to join; compares compare_columns (or all if omitted).
    Config keys: source_table, target_table, primary_keys (list), compare_columns (list, optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    pks = config["primary_keys"]
    compare_cols = config.get("compare_columns", [])
    try:
        src_rows = {
            tuple(str(r[k]) for k in pks): r
            for r in source_connector.query_rows(f"SELECT * FROM {src_tbl}")
        }
        tgt_rows = {
            tuple(str(r[k]) for k in pks): r
            for r in target_connector.query_rows(f"SELECT * FROM {tgt_tbl}")
        }
        only_src = sorted(set(src_rows) - set(tgt_rows))
        only_tgt = sorted(set(tgt_rows) - set(src_rows))
        value_mismatches = []
        for key in set(src_rows) & set(tgt_rows):
            sr, tr = src_rows[key], tgt_rows[key]
            cols = compare_cols or list(sr.keys())
            for col in cols:
                sv = _norm_val(sr.get(col, ""))
                tv = _norm_val(tr.get(col, ""))
                if sv != tv:
                    value_mismatches.append({"key": dict(zip(pks, key)), "column": col, "source": str(sr.get(col)), "target": str(tr.get(col))})
        total = len(only_src) + len(only_tgt) + len(value_mismatches)
        status = "PASS" if total == 0 else "FAIL"
        return {
            "test_name": "full_outer_join_mismatch",
            "status": status,
            "expected": 0,
            "actual": total,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "only_in_source": len(only_src),
                "only_in_target": len(only_tgt),
                "value_mismatches": len(value_mismatches),
                "sample_only_in_source": [dict(zip(pks, k)) for k in only_src[:5]],
                "sample_only_in_target": [dict(zip(pks, k)) for k in only_tgt[:5]],
                "sample_value_mismatches": value_mismatches[:10],
            },
        }
    except Exception as exc:
        logger.exception("full_outer_join_mismatch error")
        return {"test_name": "full_outer_join_mismatch", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def column_value_mismatch_count(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Count rows where a specific column value differs between source and target.
    Config keys: source_table, target_table, primary_keys (list), column
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    pks = config["primary_keys"]
    col = config["column"]
    try:
        src_rows = {
            tuple(str(r[k]) for k in pks): str(r.get(col, ""))
            for r in source_connector.query_rows(f"SELECT {', '.join(pks + [col])} FROM {src_tbl}")
        }
        tgt_rows = {
            tuple(str(r[k]) for k in pks): str(r.get(col, ""))
            for r in target_connector.query_rows(f"SELECT {', '.join(pks + [col])} FROM {tgt_tbl}")
        }
        mismatches = []
        for key in set(src_rows) & set(tgt_rows):
            if _norm_val(src_rows[key]) != _norm_val(tgt_rows[key]):
                mismatches.append({"key": dict(zip(pks, key)), "source": src_rows[key], "target": tgt_rows[key]})
        status = "PASS" if not mismatches else "FAIL"
        return {
            "test_name": f"column_value_mismatch_count:{col}",
            "status": status,
            "expected": 0,
            "actual": len(mismatches),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "mismatch_count": len(mismatches),
                "samples": mismatches[:10],
            },
        }
    except Exception as exc:
        logger.exception("column_value_mismatch_count error")
        return {"test_name": f"column_value_mismatch_count:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def row_level_diff_sample(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sample mismatched rows (all column diffs) for diagnostic purposes.
    Config keys: source_table, target_table, primary_keys, sample_size (default 20)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    pks = config["primary_keys"]
    sample_size = config.get("sample_size", 20)
    try:
        src_rows = {
            tuple(str(r[k]) for k in pks): r
            for r in source_connector.query_rows(f"SELECT * FROM {src_tbl}")
        }
        tgt_rows = {
            tuple(str(r[k]) for k in pks): r
            for r in target_connector.query_rows(f"SELECT * FROM {tgt_tbl}")
        }
        diff_samples = []
        for key in set(src_rows) & set(tgt_rows):
            sr, tr = src_rows[key], tgt_rows[key]
            diffs = {col: {"source": str(sr.get(col)), "target": str(tr.get(col))}
                     for col in set(list(sr.keys()) + list(tr.keys()))
                     if _norm_val(sr.get(col, "")) != _norm_val(tr.get(col, ""))}
            if diffs:
                diff_samples.append({"key": dict(zip(pks, key)), "diffs": diffs})
            if len(diff_samples) >= sample_size:
                break
        status = "PASS" if not diff_samples else "FAIL"
        return {
            "test_name": "row_level_diff_sample",
            "status": status,
            "expected": 0,
            "actual": len(diff_samples),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "sample_size_requested": sample_size,
                "diff_rows_found": len(diff_samples),
                "samples": diff_samples,
            },
        }
    except Exception as exc:
        logger.exception("row_level_diff_sample error")
        return {"test_name": "row_level_diff_sample", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}