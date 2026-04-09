"""
distribution_validators.py
--------------------------
Distribution & Statistics:
  - column_distribution_validation
  - percentile_validation
  - histogram_validation
"""
import re
import time
import logging
from decimal import Decimal, InvalidOperation
from typing import Any, Dict


def _norm_key(v) -> str:
    """Normalise a histogram bucket key for cross-platform comparison.

    Converts numeric strings to a canonical form (strips trailing zeros) so
    that ``"300.10"`` from Snowflake and ``"300.1"`` from BigQuery match.
    Non-numeric strings are returned as-is.
    """
    s = str(v)
    try:
        return format(Decimal(s).normalize(), "f")
    except (InvalidOperation, ValueError):
        return s

logger = logging.getLogger(__name__)


def column_distribution_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare min, max, avg, stddev, null_count for a numeric column between source and target.
    Config keys: source_table, target_table, column, tolerance (default 0.01)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    tolerance = config.get("tolerance", 0.01)
    try:
        src_stats = source_connector.query_one(
            f"SELECT MIN({col}) AS min_val, MAX({col}) AS max_val, "
            f"AVG({col}) AS avg_val, STDDEV({col}) AS stddev_val, "
            f"COUNT(*) - COUNT({col}) AS null_count FROM {src_tbl}"
        )
        tgt_stats = target_connector.query_one(
            f"SELECT MIN({col}) AS min_val, MAX({col}) AS max_val, "
            f"AVG({col}) AS avg_val, STDDEV({col}) AS stddev_val, "
            f"COUNT(*) - COUNT({col}) AS null_count FROM {tgt_tbl}"
        )
        statistics = {}
        all_match = True
        for stat in ["min_val", "max_val", "avg_val", "stddev_val", "null_count"]:
            sv = float(src_stats.get(stat) or 0)
            tv = float(tgt_stats.get(stat) or 0)
            match = abs(sv - tv) <= tolerance * max(abs(sv), 1)
            statistics[stat] = {"source": sv, "target": tv, "match": match}
            if not match:
                all_match = False
        return {
            "test_name": f"column_distribution_validation:{col}",
            "status": "PASS" if all_match else "FAIL",
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"column": col, "statistics": statistics},
        }
    except Exception as exc:
        logger.exception("column_distribution_validation error")
        return {"test_name": f"column_distribution_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def percentile_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare approximate percentiles (p25, p50, p75, p90, p99) for a column.
    Config keys: source_table, target_table, column, tolerance (default 0.05)
    Note: Uses platform-specific percentile SQL; adjust per connector type if needed.
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    tolerance = config.get("tolerance", 0.05)
    try:
        src_type = type(source_connector).__name__.lower()
        tgt_type = type(target_connector).__name__.lower()

        def percentile_sql(table, db_type):
            if "bigquery" in db_type:
                # PERCENTILE_CONT is a window function in BigQuery; wrap in subquery.
                return (
                    f"SELECT p25, p50, p75, p90, p99 FROM ("
                    f"SELECT "
                    f"PERCENTILE_CONT({col}, 0.25) OVER () AS p25, "
                    f"PERCENTILE_CONT({col}, 0.50) OVER () AS p50, "
                    f"PERCENTILE_CONT({col}, 0.75) OVER () AS p75, "
                    f"PERCENTILE_CONT({col}, 0.90) OVER () AS p90, "
                    f"PERCENTILE_CONT({col}, 0.99) OVER () AS p99 "
                    f"FROM {table}"
                    f") LIMIT 1"
                )
            else:  # Snowflake
                return (
                    f"SELECT "
                    f"PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY {col}) AS p25, "
                    f"PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY {col}) AS p50, "
                    f"PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY {col}) AS p75, "
                    f"PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY {col}) AS p90, "
                    f"PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY {col}) AS p99 "
                    f"FROM {table}"
                )

        src_p = source_connector.query_one(percentile_sql(src_tbl, src_type))
        tgt_p = target_connector.query_one(percentile_sql(tgt_tbl, tgt_type))
        percentiles = {}
        all_match = True
        for pct in ["p25", "p50", "p75", "p90", "p99"]:
            sv = float(src_p.get(pct) or 0)
            tv = float(tgt_p.get(pct) or 0)
            match = abs(sv - tv) <= tolerance * max(abs(sv), 1)
            percentiles[pct] = {"source": sv, "target": tv, "match": match}
            if not match:
                all_match = False
        return {
            "test_name": f"percentile_validation:{col}",
            "status": "PASS" if all_match else "FAIL",
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {"column": col, "percentiles": percentiles},
        }
    except Exception as exc:
        logger.exception("percentile_validation error")
        return {"test_name": f"percentile_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def histogram_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare value-frequency distribution (histogram) of a categorical/low-cardinality column.
    Config keys: source_table, target_table, column, top_n (default 20)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    col = config["column"]
    top_n = config.get("top_n", 20)
    try:
        src_rows = source_connector.query_rows(
            f"SELECT {col} AS val, COUNT(*) AS cnt FROM {src_tbl} "
            f"GROUP BY {col} ORDER BY cnt DESC LIMIT {top_n}"
        )
        tgt_rows = target_connector.query_rows(
            f"SELECT {col} AS val, COUNT(*) AS cnt FROM {tgt_tbl} "
            f"GROUP BY {col} ORDER BY cnt DESC LIMIT {top_n}"
        )
        # Normalise bucket keys so numeric formatting differences
        # (e.g. "300.1" vs "300.10") don't create false mismatches.
        src_hist = {_norm_key(r["val"]): int(r["cnt"]) for r in src_rows}
        tgt_hist = {_norm_key(r["val"]): int(r["cnt"]) for r in tgt_rows}
        mismatches = []
        all_vals = set(src_hist) | set(tgt_hist)
        for val in all_vals:
            sc = src_hist.get(val, 0)
            tc = tgt_hist.get(val, 0)
            if sc != tc:
                mismatches.append({"value": val, "source_count": sc, "target_count": tc})
        status = "PASS" if not mismatches else "FAIL"
        return {
            "test_name": f"histogram_validation:{col}",
            "status": status,
            "expected": 0,
            "actual": len(mismatches),
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "column": col,
                "top_n": top_n,
                "source_histogram": src_hist,
                "target_histogram": tgt_hist,
                "mismatches": mismatches[:20],
            },
        }
    except Exception as exc:
        logger.exception("histogram_validation error")
        return {"test_name": f"histogram_validation:{col}", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}