"""
bigquery_client.py
------------------
Wrapper around google-cloud-bigquery providing all query helpers needed
by the validation framework.  All heavy computation is pushed into SQL
to avoid pulling large result sets to the client.

Credential resolution order
---------------------------
1. GCP_SA_RO_CREDS_DATA_VALIDATOR (env var, JSON string)
   Used by testers — read-only access to GCS and BigQuery.
   Contains the JSON key for:
       data-validator-app@data-test-automation-489413.iam.gserviceaccount.com
2. GOOGLE_APPLICATION_CREDENTIALS (env var, file path)
   Used by builders — full access service account key file.
   Falls back to Application Default Credentials (ADC) if neither is set.
"""

import json
import logging
import os
from typing import Any, Dict, List, Optional

from google.cloud import bigquery
from google.cloud.bigquery import SchemaField

logger = logging.getLogger(__name__)


def _resolve_bq_credentials():
    """
    Resolve Google Cloud credentials using the project's priority order.

    Returns:
        google.oauth2.credentials.Credentials or None.
        If None, the BigQuery client will use Application Default Credentials.
    """
    ro_creds_json = os.environ.get("GCP_SA_RO_CREDS_DATA_VALIDATOR")
    if ro_creds_json:
        from google.oauth2 import service_account
        try:
            creds_info = json.loads(ro_creds_json)
            logger.info(
                "GCP auth: using GCP_SA_RO_CREDS_DATA_VALIDATOR "
                "(read-only SA: %s)",
                creds_info.get("client_email", "<unknown>"),
            )
            return service_account.Credentials.from_service_account_info(creds_info)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning(
                "GCP_SA_RO_CREDS_DATA_VALIDATOR is set but could not be parsed "
                "as JSON (%s). Falling back to GOOGLE_APPLICATION_CREDENTIALS.",
                exc,
            )

    # Fall back to GOOGLE_APPLICATION_CREDENTIALS / ADC (builder mode)
    gac = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if gac:
        logger.info("GCP auth: using GOOGLE_APPLICATION_CREDENTIALS (%s)", gac)
    else:
        logger.info("GCP auth: using Application Default Credentials (ADC).")
    return None  # Let the client library pick up ADC / GOOGLE_APPLICATION_CREDENTIALS


class BigQueryClient:
    """
    Thin, reusable wrapper around the google-cloud-bigquery client.

    All methods accept generic parameters (table ref, column names, etc.)
    so no table-specific logic lives here.
    """

    def __init__(self, project: Optional[str] = None):
        """
        Initialise the BigQuery client.

        Credential priority:
          1. GCP_SA_RO_CREDS_DATA_VALIDATOR  — tester SA (read-only, JSON string)
          2. GOOGLE_APPLICATION_CREDENTIALS  — builder SA / ADC (file path)

        Args:
            project: GCP project ID.  If None the library uses the
                     environment's application-default credentials project.
        """
        credentials = _resolve_bq_credentials()
        self.client = bigquery.Client(project=project, credentials=credentials)
        logger.info("BigQuery client initialised (project=%s)", project or "default")

    # ------------------------------------------------------------------
    # Schema helpers
    # ------------------------------------------------------------------

    def get_table_schema(self, dataset: str, table: str) -> List[SchemaField]:
        """
        Retrieve the schema (list of SchemaField) for a BigQuery table.

        Args:
            dataset: Dataset name.
            table:   Table name.

        Returns:
            List of google.cloud.bigquery.SchemaField objects.
        """
        table_ref = self.client.dataset(dataset).table(table)
        bq_table = self.client.get_table(table_ref)
        logger.debug("Fetched schema for %s.%s (%d fields)", dataset, table, len(bq_table.schema))
        return bq_table.schema

    # ------------------------------------------------------------------
    # Generic query execution
    # ------------------------------------------------------------------

    def run_query(self, sql: str, job_config: Optional[bigquery.QueryJobConfig] = None) -> bigquery.table.RowIterator:
        """
        Execute a SQL query and return the RowIterator result.

        Args:
            sql:        SQL string.
            job_config: Optional QueryJobConfig (e.g. parameterised queries).

        Returns:
            BigQuery RowIterator.
        """
        logger.debug("Running query:\n%s", sql)
        job = self.client.query(sql, job_config=job_config)
        return job.result()

    def run_query_to_dict_list(self, sql: str) -> List[Dict[str, Any]]:
        """
        Execute a SQL query and return results as a list of plain dicts.

        Args:
            sql: SQL string.

        Returns:
            List of row dicts.
        """
        rows = self.run_query(sql)
        return [dict(row) for row in rows]

    # ------------------------------------------------------------------
    # Row count
    # ------------------------------------------------------------------

    def get_row_count(self, dataset: str, table: str, where: str = "") -> int:
        """
        Return the number of rows in a BigQuery table.

        Args:
            dataset: Dataset name.
            table:   Table name.
            where:   Optional WHERE clause (without the WHERE keyword).

        Returns:
            Integer row count.
        """
        where_clause = f"WHERE {where}" if where else ""
        sql = f"SELECT COUNT(*) AS cnt FROM `{dataset}.{table}` {where_clause}"
        rows = self.run_query_to_dict_list(sql)
        return int(rows[0]["cnt"])

    # ------------------------------------------------------------------
    # Aggregate helpers
    # ------------------------------------------------------------------

    def get_aggregate_stats(
        self,
        dataset: str,
        table: str,
        column: str,
        functions: List[str],
    ) -> Dict[str, Any]:
        """
        Compute one or more aggregate functions on a single column.

        Supported functions: sum, min, max, avg, distinct_count.

        Args:
            dataset:   Dataset name.
            table:     Table name.
            column:    Column to aggregate.
            functions: List of function names.

        Returns:
            Dict mapping function_name → computed value.
        """
        func_map = {
            "sum":            f"SUM(CAST(`{column}` AS FLOAT64))",
            "min":            f"MIN(`{column}`)",
            "max":            f"MAX(`{column}`)",
            "avg":            f"AVG(CAST(`{column}` AS FLOAT64))",
            "distinct_count": f"COUNT(DISTINCT `{column}`)",
        }
        selects = []
        for fn in functions:
            if fn not in func_map:
                raise ValueError(f"Unsupported aggregate function: {fn}")
            selects.append(f"{func_map[fn]} AS {fn}")

        sql = f"SELECT {', '.join(selects)} FROM `{dataset}.{table}`"
        rows = self.run_query_to_dict_list(sql)
        return rows[0] if rows else {}

    # ------------------------------------------------------------------
    # Partition helpers
    # ------------------------------------------------------------------

    def get_partition_aggregates(
        self,
        dataset: str,
        table: str,
        partition_column: str,
        agg_column: str,
        agg_function: str = "COUNT(*)",
    ) -> List[Dict[str, Any]]:
        """
        Aggregate data grouped by partition column.

        Args:
            dataset:          Dataset name.
            table:            Table name.
            partition_column: Column used for grouping (partition key).
            agg_column:       Alias for the aggregated result column.
            agg_function:     SQL aggregate expression (default COUNT(*)).

        Returns:
            List of dicts with keys: partition_column value, agg_column value.
        """
        sql = (
            f"SELECT `{partition_column}`, {agg_function} AS {agg_column} "
            f"FROM `{dataset}.{table}` "
            f"GROUP BY `{partition_column}` "
            f"ORDER BY `{partition_column}`"
        )
        return self.run_query_to_dict_list(sql)

    # ------------------------------------------------------------------
    # Hash validation
    # ------------------------------------------------------------------

    def get_hash_aggregate(
        self,
        dataset: str,
        table: str,
        schema: Optional[List["SchemaField"]] = None,
    ) -> str:
        """
        Compute a deterministic hash aggregate over the entire table.

        Algorithm (mirrors ``FileReader.compute_row_hash()``):
          1. For each row, concatenate all column values (normalised by type)
             with the Unit Separator ``'\\x1f'`` as delimiter.
          2. Compute SHA-256 hex digest of that concatenated string.
          3. Collect all per-row digests, sort them lexicographically
             (row-order independent).
          4. Concatenate with ``','`` and compute MD5 of the result.

        Type normalisations (matching Python side):
          - NULL / missing  → ``''`` (empty string)
          - STRING          → value as-is
          - INT / INTEGER   → ``CAST(col AS STRING)``
          - FLOAT / NUMERIC → ``FORMAT('%.10f', col)``
          - BOOLEAN         → ``IF(col, 'true', 'false')``
          - TIMESTAMP       → ``FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6S%Ez', col)``
          - DATETIME        → ``FORMAT_DATETIME('%Y-%m-%dT%H:%M:%E6S', col)``
          - DATE            → ``FORMAT_DATE('%Y-%m-%d', col)``
          - TIME            → ``FORMAT_TIME('%H:%M:%E6S', col)``
          - RECORD / REPEATED / BYTES → ``TO_JSON_STRING(col)``

        Args:
            dataset: Dataset name.
            table:   Table name.
            schema:  BigQuery schema (list of SchemaField).  When provided,
                     per-column type-aware formatting is applied.

        Returns:
            32-character MD5 hex digest, or ``""`` if the table is empty.
        """
        if schema:
            row_hash_expr = self._build_row_hash_expr(schema)
        else:
            # Fallback: treat entire row as JSON (schema-agnostic)
            row_hash_expr = "TO_HEX(SHA256(TO_JSON_STRING(t)))"

        sql = (
            f"SELECT TO_HEX(MD5(STRING_AGG("
            f"    {row_hash_expr}, "
            f"    ',' ORDER BY {row_hash_expr}"
            f"))) AS hash_agg "
            f"FROM `{dataset}.{table}` AS t"
        )
        logger.debug("Hash aggregate SQL:\n%s", sql)
        rows = self.run_query_to_dict_list(sql)
        value = rows[0]["hash_agg"] if rows else None
        return value if value is not None else ""

    @staticmethod
    def _build_row_hash_expr(schema: List["SchemaField"]) -> str:
        """
        Build the BigQuery SQL expression that computes a per-row SHA-256 hash.

        Generates a ``TO_HEX(SHA256(CONCAT(...)))`` expression where each
        column value is normalised by its BQ type and delimited by ``'\\x1f'``
        (ASCII Unit Separator, matching the Python-side delimiter).

        Args:
            schema: List of SchemaField objects (defines column order + types).

        Returns:
            A SQL expression string suitable for use in SELECT or ORDER BY.
        """
        col_exprs: List[str] = []
        for field in schema:
            name = field.name
            col = f"`{name}`"
            ft = (field.field_type or "STRING").upper()
            mode = (field.mode or "NULLABLE").upper()

            if mode == "REPEATED" or ft in ("RECORD", "BYTES"):
                expr = f"COALESCE(TO_JSON_STRING({col}), '')"
            elif ft in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
                expr = f"COALESCE(FORMAT('%.10f', {col}), '')"
            elif ft in ("INTEGER", "INT64", "INT", "SMALLINT", "BIGINT"):
                expr = f"COALESCE(CAST({col} AS STRING), '')"
            elif ft == "BOOLEAN":
                expr = f"COALESCE(IF({col}, 'true', 'false'), '')"
            elif ft == "TIMESTAMP":
                expr = f"COALESCE(FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6S%Ez', {col}), '')"
            elif ft == "DATETIME":
                expr = f"COALESCE(FORMAT_DATETIME('%Y-%m-%dT%H:%M:%E6S', {col}), '')"
            elif ft == "DATE":
                expr = f"COALESCE(FORMAT_DATE('%Y-%m-%d', {col}), '')"
            elif ft == "TIME":
                expr = f"COALESCE(FORMAT_TIME('%H:%M:%E6S', {col}), '')"
            else:
                # STRING and anything else
                expr = f"COALESCE({col}, '')"

            col_exprs.append(expr)

        # Interleave column expressions with the unit-separator delimiter
        parts: List[str] = []
        for i, expr in enumerate(col_exprs):
            if i > 0:
                parts.append("'\\x1f'")
            parts.append(expr)

        concat_sql = "CONCAT(" + ", ".join(parts) + ")"
        return f"TO_HEX(SHA256({concat_sql}))"

    # ------------------------------------------------------------------
    # Random sampling helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _format_pk_value(value: Any) -> str:
        """
        Format a primary key value for an inline SQL literal.

        Numeric values (int/float) are emitted without quotes so they are
        compatible with INT64 / FLOAT64 / NUMERIC BigQuery columns.
        String values are single-quoted with internal single-quotes escaped.
        None is emitted as NULL.

        Args:
            value: The raw value read from the CSV (may be str, int, or float).

        Returns:
            A SQL literal string (e.g. "42", "3.14", "'hello'", "NULL").
        """
        if value is None:
            return "NULL"
        # Native Python numeric types (not bool, which is a subclass of int)
        if isinstance(value, bool):
            return f"'{value}'"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            return str(value)
        # String value from CSV — attempt numeric coercion before quoting
        str_val = str(value).strip()
        # Integer check: only if the parsed int round-trips exactly
        try:
            int_parsed = int(str_val)
            if str(int_parsed) == str_val:
                return str(int_parsed)
        except (ValueError, TypeError):
            pass
        # Float check
        try:
            float(str_val)
            return str_val
        except (ValueError, TypeError):
            pass
        # Plain string — escape embedded single quotes
        return "'" + str_val.replace("'", "''") + "'"

    def get_rows_by_primary_keys(
        self,
        dataset: str,
        table: str,
        primary_keys: List[str],
        key_values: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Fetch specific rows from BigQuery by their primary key values.

        PK values are formatted as typed SQL literals (numeric columns are not
        quoted) so the query is compatible with INT64, FLOAT64, NUMERIC, and
        STRING BigQuery column types.

        Args:
            dataset:      Dataset name.
            table:        Table name.
            primary_keys: List of PK column names.
            key_values:   List of dicts, each mapping PK column → value.

        Returns:
            List of row dicts from BigQuery.
        """
        if not key_values:
            return []

        fmt = self._format_pk_value

        if len(primary_keys) == 1:
            pk = primary_keys[0]
            values_sql = ", ".join([fmt(row[pk]) for row in key_values])
            where = f"`{pk}` IN ({values_sql})"
        else:
            # Composite key: STRUCT comparison
            struct_cols = ", ".join([f"`{k}`" for k in primary_keys])
            struct_literals = []
            for row in key_values:
                vals = ", ".join([fmt(row[k]) for k in primary_keys])
                struct_literals.append(f"({vals})")
            where = f"({struct_cols}) IN ({', '.join(struct_literals)})"

        sql = f"SELECT * FROM `{dataset}.{table}` WHERE {where}"
        return self.run_query_to_dict_list(sql)

    # ------------------------------------------------------------------
    # Column distribution
    # ------------------------------------------------------------------

    def get_column_distribution(
        self,
        dataset: str,
        table: str,
        column: str,
    ) -> Dict[str, Any]:
        """
        Compute distribution statistics for a single column.

        Statistics: min, max, avg, stddev, null_count, total_count.

        Args:
            dataset: Dataset name.
            table:   Table name.
            column:  Column name.

        Returns:
            Dict with keys: min, max, avg, stddev, null_count, total_count.
        """
        sql = (
            f"SELECT "
            f"  MIN(CAST(`{column}` AS FLOAT64))    AS min_val, "
            f"  MAX(CAST(`{column}` AS FLOAT64))    AS max_val, "
            f"  AVG(CAST(`{column}` AS FLOAT64))    AS avg_val, "
            f"  STDDEV(CAST(`{column}` AS FLOAT64)) AS stddev_val, "
            f"  COUNTIF(`{column}` IS NULL)         AS null_count, "
            f"  COUNT(*)                             AS total_count "
            f"FROM `{dataset}.{table}`"
        )
        rows = self.run_query_to_dict_list(sql)
        return rows[0] if rows else {}

    # ------------------------------------------------------------------
    # Primary key helpers
    # ------------------------------------------------------------------

    def get_duplicate_pk_count(
        self,
        dataset: str,
        table: str,
        primary_keys: List[str],
    ) -> int:
        """
        Count rows in BigQuery where the primary key combination is not unique.

        Args:
            dataset:      Dataset name.
            table:        Table name.
            primary_keys: List of PK column names.

        Returns:
            Number of duplicate PK occurrences (0 means fully unique).
        """
        pk_cols = ", ".join([f"`{k}`" for k in primary_keys])
        sql = (
            f"SELECT COUNT(*) AS dup_count FROM ("
            f"  SELECT {pk_cols}, COUNT(*) AS cnt "
            f"  FROM `{dataset}.{table}` "
            f"  GROUP BY {pk_cols} "
            f"  HAVING cnt > 1"
            f")"
        )
        rows = self.run_query_to_dict_list(sql)
        return int(rows[0]["dup_count"]) if rows else 0

    # ------------------------------------------------------------------
    # Null validation helpers
    # ------------------------------------------------------------------

    def get_column_null_counts(
        self,
        dataset: str,
        table: str,
        columns: List[str],
    ) -> Dict[str, int]:
        """
        Count NULL values per column in a BigQuery table.

        Uses a single query with one ``COUNTIF(col IS NULL)`` expression per
        column, so the table is scanned only once regardless of column count.

        Works for all column types including STRUCT (RECORD) and ARRAY
        (REPEATED) — BigQuery's ``IS NULL`` test applies to the top-level
        field in all cases.

        Args:
            dataset: Dataset name.
            table:   Table name.
            columns: Column names to check.

        Returns:
            Dict mapping column_name → null count (0 if no NULLs).
        """
        if not columns:
            return {}
        selects = [
            f"COUNTIF(`{col}` IS NULL) AS null_cnt_{i}"
            for i, col in enumerate(columns)
        ]
        sql = f"SELECT {', '.join(selects)} FROM `{dataset}.{table}`"
        rows = self.run_query_to_dict_list(sql)
        if not rows:
            return {col: 0 for col in columns}
        return {
            col: int(rows[0].get(f"null_cnt_{i}", 0) or 0)
            for i, col in enumerate(columns)
        }

    # ------------------------------------------------------------------
    # Column-level checksum helpers
    # ------------------------------------------------------------------

    def get_column_checksums(
        self,
        dataset: str,
        table: str,
        columns: List[str],
    ) -> Dict[str, int]:
        """
        Compute a deterministic per-column hash aggregate using
        ``BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(column)))``.

        A single query is issued for all columns so the table is scanned
        only once.  Returns 0 for any column that is entirely NULL (because
        ``FARM_FINGERPRINT(NULL) = NULL`` is excluded from BIT_XOR).

        Works for all column types including STRUCT and ARRAY.

        Args:
            dataset: Dataset name.
            table:   Table name.
            columns: Column names to hash.

        Returns:
            Dict mapping column_name → BIT_XOR hash (int64, 0 if all-null).
        """
        if not columns:
            return {}
        selects = [
            f"BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(`{col}`))) AS chk_{i}"
            for i, col in enumerate(columns)
        ]
        sql = f"SELECT {', '.join(selects)} FROM `{dataset}.{table}`"
        rows = self.run_query_to_dict_list(sql)
        if not rows:
            return {col: 0 for col in columns}
        return {
            col: int(rows[0].get(f"chk_{i}", 0) or 0)
            for i, col in enumerate(columns)
        }

