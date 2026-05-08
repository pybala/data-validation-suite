"""
metadata_validator.py
---------------------
Validates high-level metadata: file row count vs. BQ row count, and that
the file's column set is a subset of (or matches) the BigQuery table schema.
"""

import logging
import time
from typing import Any, Dict

from core.bigquery_client import BigQueryClient
from core.file_reader import FileReader

logger = logging.getLogger(__name__)


def validate(
    file_reader: FileReader,
    bq_client: BigQueryClient,
    config: Any,
) -> Dict[str, Any]:
    """
    Compare file metadata against BigQuery table metadata.

    Checks performed:
      1. Row count: file row count == BQ row count.
      2. Column alignment: every column in the file header exists in the
         BQ schema (extra BQ columns are allowed for load-time defaults).

    Args:
        file_reader: Loaded FileReader instance.
        bq_client:   BigQueryClient instance.
        config:      ValidationConfig (uses config.dataset, config.table).

    Returns:
        Result dict with keys: test_name, status, expected, actual,
        details, execution_time_ms.
    """
    start = time.perf_counter()
    test_name = "metadata_validation"

    try:
        # ── Row counts ──────────────────────────────────────────────────
        file_row_count = file_reader.row_count
        bq_row_count = bq_client.get_row_count(config.dataset, config.table)
        row_counts_match = file_row_count == bq_row_count

        # ── Column alignment ────────────────────────────────────────────
        schema = bq_client.get_table_schema(config.dataset, config.table)
        bq_columns = {field.name for field in schema}
        file_columns = set(file_reader.rows[0].keys()) if file_reader.rows else set()
        missing_in_bq = file_columns - bq_columns   # file has cols not in BQ
        extra_in_bq = bq_columns - file_columns     # BQ has extra cols (load defaults)

        columns_ok = len(missing_in_bq) == 0

        # ── Overall status ──────────────────────────────────────────────
        if row_counts_match and columns_ok:
            status = "PASS"
            message = (
                f"Row counts match ({file_row_count}) and all file columns "
                "are present in the BigQuery schema."
            )
        else:
            status = "FAIL"
            issues = []
            if not row_counts_match:
                issues.append(
                    f"Row count mismatch: file={file_row_count}, BQ={bq_row_count}"
                )
            if not columns_ok:
                issues.append(
                    f"File columns not found in BQ schema: {sorted(missing_in_bq)}"
                )
            message = "; ".join(issues)

        logger.info(
            "Metadata validation: file_rows=%d bq_rows=%d columns_ok=%s status=%s",
            file_row_count, bq_row_count, columns_ok, status,
        )

        elapsed_ms = (time.perf_counter() - start) * 1000
        return {
            "test_name": test_name,
            "status": status,
            "expected": str(file_row_count),
            "actual": str(bq_row_count),
            "details": {
                "file_row_count": file_row_count,
                "bq_row_count": bq_row_count,
                "row_counts_match": row_counts_match,
                "file_columns": sorted(file_columns),
                "bq_columns": sorted(bq_columns),
                "missing_in_bq": sorted(missing_in_bq),
                "extra_in_bq": sorted(extra_in_bq),
                "message": message,
            },
            "execution_time_ms": round(elapsed_ms, 3),
        }

    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.error("Metadata validation error: %s", exc, exc_info=True)
        return {
            "test_name": test_name,
            "status": "ERROR",
            "expected": None,
            "actual": None,
            "details": {"error": str(exc)},
            "execution_time_ms": round(elapsed_ms, 3),
        }