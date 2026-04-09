"""
sampling_validators.py
----------------------
Sampling:
  - random_sampling_validation
  - stratified_sampling
"""
import re
import time
import random
import logging
from decimal import Decimal, InvalidOperation
from typing import Any, Dict

logger = logging.getLogger(__name__)


def _norm_val(v) -> str:
    """Normalise a value for cross-platform comparison.

    * Numbers  – strip trailing decimal zeros (``100.50`` → ``100.5``).
    * Timestamps – strip timezone offset and trailing sub-second zeros.
    * Everything else – plain ``str()`` conversion.
    """
    s = str(v) if not isinstance(v, str) else v
    try:
        return format(Decimal(s).normalize(), "f")
    except (InvalidOperation, ValueError):
        pass
    s = s.replace("T", " ")
    s = re.sub(r"\s*[+-]\d{2}:?\d{2}\s*$", "", s).strip()
    s = s.rstrip("Z").strip()
    s = re.sub(r"\.0+$", "", s).strip()
    return s


def random_sampling_validation(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Randomly sample rows from source and verify they exist with matching values in target.
    Config keys: source_table, target_table, primary_keys (list), sample_size (default 100),
                 compare_columns (list, optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    pks = config["primary_keys"]
    sample_size = config.get("sample_size", 100)
    compare_cols = config.get("compare_columns", [])
    try:
        all_src = source_connector.query_rows(f"SELECT * FROM {src_tbl}")
        sample = random.sample(all_src, min(sample_size, len(all_src)))
        tgt_all = {
            tuple(str(r[k]) for k in pks): r
            for r in target_connector.query_rows(f"SELECT * FROM {tgt_tbl}")
        }
        missing, mismatches = [], []
        for sr in sample:
            key = tuple(str(sr[k]) for k in pks)
            if key not in tgt_all:
                missing.append(dict(zip(pks, key)))
            else:
                tr = tgt_all[key]
                cols = compare_cols or list(sr.keys())
                for col in cols:
                    if _norm_val(sr.get(col, "")) != _norm_val(tr.get(col, "")):
                        mismatches.append({"key": dict(zip(pks, key)), "column": col,
                                           "source": str(sr.get(col)), "target": str(tr.get(col))})
        total_issues = len(missing) + len(mismatches)
        status = "PASS" if total_issues == 0 else "FAIL"
        return {
            "test_name": "random_sampling_validation",
            "status": status,
            "expected": 0,
            "actual": total_issues,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "sample_size": len(sample),
                "missing_in_target": len(missing),
                "value_mismatches": len(mismatches),
                "sample_missing": missing[:5],
                "sample_mismatches": mismatches[:10],
            },
        }
    except Exception as exc:
        logger.exception("random_sampling_validation error")
        return {"test_name": "random_sampling_validation", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}


def stratified_sampling(source_connector, target_connector, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sample rows per stratum (group) and compare to target.
    Config keys: source_table, target_table, primary_keys, strata_column,
                 sample_per_stratum (default 10), compare_columns (optional)
    """
    start = time.time()
    src_tbl = config["source_table"]
    tgt_tbl = config["target_table"]
    pks = config["primary_keys"]
    strata_col = config["strata_column"]
    sample_per_stratum = config.get("sample_per_stratum", 10)
    compare_cols = config.get("compare_columns", [])
    try:
        all_src = source_connector.query_rows(f"SELECT * FROM {src_tbl}")
        # Group by strata
        strata: Dict[str, list] = {}
        for row in all_src:
            sv = str(row.get(strata_col, ""))
            strata.setdefault(sv, []).append(row)
        tgt_all = {
            tuple(str(r[k]) for k in pks): r
            for r in target_connector.query_rows(f"SELECT * FROM {tgt_tbl}")
        }
        missing, mismatches, strata_summary = [], [], []
        for stratum_val, rows in strata.items():
            sample = random.sample(rows, min(sample_per_stratum, len(rows)))
            stratum_missing, stratum_mismatch = 0, 0
            for sr in sample:
                key = tuple(str(sr[k]) for k in pks)
                if key not in tgt_all:
                    missing.append(dict(zip(pks, key)))
                    stratum_missing += 1
                else:
                    tr = tgt_all[key]
                    cols = compare_cols or list(sr.keys())
                    for col in cols:
                        if _norm_val(sr.get(col, "")) != _norm_val(tr.get(col, "")):
                            mismatches.append({"key": dict(zip(pks, key)), "column": col,
                                               "source": str(sr.get(col)), "target": str(tr.get(col))})
                            stratum_mismatch += 1
            strata_summary.append({
                "stratum": stratum_val,
                "sampled": len(sample),
                "missing": stratum_missing,
                "mismatches": stratum_mismatch,
            })
        total_issues = len(missing) + len(mismatches)
        status = "PASS" if total_issues == 0 else "FAIL"
        return {
            "test_name": "stratified_sampling",
            "status": status,
            "expected": 0,
            "actual": total_issues,
            "execution_time_ms": round((time.time() - start) * 1000, 2),
            "details": {
                "strata_column": strata_col,
                "strata_count": len(strata),
                "total_sampled": sum(s["sampled"] for s in strata_summary),
                "total_missing": len(missing),
                "total_mismatches": len(mismatches),
                "strata_summary": strata_summary,
                "sample_missing": missing[:5],
                "sample_mismatches": mismatches[:10],
            },
        }
    except Exception as exc:
        logger.exception("stratified_sampling error")
        return {"test_name": "stratified_sampling", "status": "ERROR",
                "execution_time_ms": round((time.time() - start) * 1000, 2),
                "details": {"error": str(exc)}}
