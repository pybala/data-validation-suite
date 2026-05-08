"""
hash_validator.py
-----------------
Validates data integrity by comparing a deterministic hash aggregate
computed over the source file against the same aggregate computed inside
BigQuery.

Algorithm (both sides — identical, uses only stdlib hashlib)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Per-row hash:
  1. For each column, normalise the value by its BigQuery type:
       - NULL / NaN        → ``""``
       - FLOAT / NUMERIC   → ``f"{v:.10f}"``    (10 decimal places)
       - INTEGER           → ``str(int(v))``
       - BOOLEAN           → ``"true"`` / ``"false"``
       - TIMESTAMP         → ``"%Y-%m-%dT%H:%M:%S.%f+00:00"``  (UTC)
       - DATETIME          → ``"%Y-%m-%dT%H:%M:%S.%f"``
       - DATE              → ``"%Y-%m-%d"``
       - TIME              → ``"%H:%M:%S.%f"``
       - STRING / other    → ``str(v)``
  2. Join normalised values with ASCII Unit Separator ``'\\x1f'``.
  3. SHA-256 hex digest of the concatenated UTF-8 bytes.

Table aggregate:
  4. Sort all per-row hex digests lexicographically (row-order independent).
  5. Concatenate with ``','`` and compute MD5 → 32-char hex string.

BigQuery SQL equivalent:
  ``SELECT TO_HEX(MD5(STRING_AGG(
      TO_HEX(SHA256(CONCAT(
          COALESCE(CAST(col1 AS STRING), ''), '\\x1f',
          COALESCE(FORMAT('%.10f', col2), ''), '\\x1f', ...
      ))),
      ',' ORDER BY TO_HEX(SHA256(CONCAT(...)))
  ))) FROM table``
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
    Compute and compare SHA-256+MD5 hash aggregates for the file and BigQuery table.

    Args:
        file_reader: Loaded FileReader instance.
        bq_client:   BigQueryClient instance.
        config:      ValidationConfig — uses config.dataset, config.table.

    Returns:
        Result dict with keys: test_name, status, expected, actual,
        details, execution_time_ms.
    """
    start = time.perf_counter()
    test_name = "hash_validation"

    try:
        # ---------------------------------------------------------------
        # 1. Fetch BQ schema to get the canonical column order.
        #    Both sides must serialise rows in this order so the JSON
        #    strings — and therefore the hash values — are identical.
        # ---------------------------------------------------------------
        schema = bq_client.get_table_schema(config.dataset, config.table)
        columns = [col.name for col in schema]
        logger.info("BQ schema column order for hashing: %s", columns)

        # ---------------------------------------------------------------
        # 2. Compute file-side hash aggregate (SHA-256 per row + MD5)
        #    Pass schema so each column is normalised by its BQ type,
        #    matching the delimiter-based BigQuery SQL expression exactly.
        # ---------------------------------------------------------------
        file_hash = file_reader.compute_row_hash(columns=columns, schema=schema)
        logger.info("File hash aggregate (SHA-256+MD5): %s", file_hash)

        # ---------------------------------------------------------------
        # 3. Compute BQ-side hash aggregate (SHA-256 per row + MD5)
        #    Pass schema to generate per-column type-aware CONCAT SQL.
        # ---------------------------------------------------------------
        bq_hash = bq_client.get_hash_aggregate(config.dataset, config.table, schema=schema)
        logger.info("BQ hash aggregate (SHA-256+MD5): %s", bq_hash)

        # ---------------------------------------------------------------
        # 4. Evaluate — both sides use the same algorithm so an exact
        #    string match is required for a PASS.
        # ---------------------------------------------------------------
        passed = file_hash == bq_hash

        if passed:
            status = "PASS"
            note = None
        elif not file_hash:
            status = "WARN"
            note = "File hash is empty — source file may be empty."
        elif not bq_hash:
            status = "WARN"
            note = "BQ hash is empty — BigQuery table may be empty."
        else:
            status = "FAIL"
            note = (
                "Hash mismatch: file and BQ produced different hash aggregates. "
                "Both sides use the same SHA-256+MD5 algorithm, so this indicates "
                "a data difference between the source file and the BigQuery table."
            )

        logger.info("Hash validation status: %s", status)

        details: Dict[str, Any] = {
            "hash_algorithm": (
                "SHA256(\x1f-delimited typed columns) per row, "
                "then MD5(STRING_AGG(... ORDER BY ...)) across all rows"
            ),
            "columns_hashed": columns,
            "file_hash": file_hash,
            "bq_hash": bq_hash,
            "file_row_count": file_reader.row_count,
        }
        if note:
            details["note"] = note

        elapsed_ms = (time.perf_counter() - start) * 1000
        return {
            "test_name": test_name,
            "status": status,
            "expected": str(file_hash),
            "actual": str(bq_hash),
            "details": details,
            "execution_time_ms": round(elapsed_ms, 3),
        }

    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.error("Hash validation error: %s", exc, exc_info=True)
        return {
            "test_name": test_name,
            "status": "ERROR",
            "expected": None,
            "actual": None,
            "details": {"error": str(exc)},
            "execution_time_ms": round(elapsed_ms, 3),
        }