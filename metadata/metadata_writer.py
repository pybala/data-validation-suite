"""
metadata_writer.py
------------------
Writes validation metadata to PostgreSQL tracking tables:

  validation_configs  -- one row per unique config (upsert via INSERT ON CONFLICT)
  validation_runs     -- one row per validation execution
  validation_tests    -- one row per individual test result

Tables are expected to already exist (DDL in pg_setup.sql).

Connection is configured via environment variables:
  METADATA_PG_HOST      default: localhost
  METADATA_PG_PORT      default: 5433
  METADATA_PG_DB        default: validation_db
  METADATA_PG_USER      default: validator
  METADATA_PG_PASSWORD  default: validator

All write operations are best-effort: failures are logged as warnings but
never raise exceptions so they never block or fail a validation run.
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Connection defaults -- override via environment variables
# ---------------------------------------------------------------------------
_DEFAULT_PG_HOST = "localhost"
_DEFAULT_PG_PORT = 5433
_DEFAULT_PG_DB = "validation_db"
_DEFAULT_PG_USER = "validator"
_DEFAULT_PG_PASSWORD = "validator"


def _now_dt() -> datetime:
    """Current UTC datetime."""
    return datetime.now(tz=timezone.utc)


def _stable_config_id(config_path: Optional[str]) -> str:
    """
    Return a stable config_id for use in validation_configs.

    - If config_path is already a valid UUID (e.g. the UUID returned by POST /configs),
      use it directly so there is a 1-to-1 mapping between the API id and the Postgres row.
    - If config_path is a file path or other opaque string, derive a deterministic
      UUID-shaped hash so the same path always maps to the same row.
    - If config_path is None, generate a fresh random UUID (best-effort, no dedup).
    """
    if not config_path:
        return str(uuid.uuid4())
    # Use the value directly if it is already a well-formed UUID
    try:
        return str(uuid.UUID(config_path))
    except (ValueError, AttributeError):
        pass
    # For file paths / other strings, derive a stable hash
    digest = hashlib.sha256(config_path.encode()).hexdigest()
    return f"{digest[0:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:32]}"


def _parse_timestamp(value: Any) -> Optional[datetime]:
    """
    Convert a timestamp value to a datetime object.

    Accepts datetime instances, ISO-8601 strings, or None.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            try:
                from dateutil import parser as dp
                return dp.parse(value)
            except Exception:
                logger.warning("Could not parse timestamp: %r", value)
                return None
    return None


class MetadataWriter:
    """
    Writes validation run metadata to the three PostgreSQL tracking tables.

    Usage::

        writer = MetadataWriter()
        writer.write_all(config, output, config_path="path/to/cfg.yaml")

    Individual methods (write_config, write_run, write_tests) are also
    available if finer control is needed.
    """

    def __init__(
        self,
        metadata_project: Optional[str] = None,  # kept for API compatibility, unused
        metadata_dataset: Optional[str] = None,   # kept for API compatibility, unused
        pg_host: Optional[str] = None,
        pg_port: Optional[int] = None,
        pg_db: Optional[str] = None,
        pg_user: Optional[str] = None,
        pg_password: Optional[str] = None,
    ):
        self.pg_host = pg_host or os.environ.get("METADATA_PG_HOST", _DEFAULT_PG_HOST)
        self.pg_port = int(
            pg_port or os.environ.get("METADATA_PG_PORT", _DEFAULT_PG_PORT)
        )
        self.pg_db = pg_db or os.environ.get("METADATA_PG_DB", _DEFAULT_PG_DB)
        self.pg_user = pg_user or os.environ.get("METADATA_PG_USER", _DEFAULT_PG_USER)
        self.pg_password = pg_password or os.environ.get(
            "METADATA_PG_PASSWORD", _DEFAULT_PG_PASSWORD
        )
        self._conn = None

        logger.info(
            "MetadataWriter (Postgres) initialised -- host=%s  port=%d  db=%s",
            self.pg_host,
            self.pg_port,
            self.pg_db,
        )

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def write_all(
        self,
        config: Any,
        output: Dict[str, Any],
        *,
        config_path: Optional[str] = None,
        gcs_result_path: Optional[str] = None,
    ) -> None:
        """Convenience wrapper: upsert config, insert run and all test rows."""
        config_id = self.write_config(config, config_path=config_path)
        self.write_run(config, output, config_id=config_id, gcs_result_path=gcs_result_path)
        self.write_tests(config, output)

    def write_config(
        self,
        config: Any,
        *,
        config_path: Optional[str] = None,
        config_name: Optional[str] = None,
    ) -> str:
        """
        Upsert a row in validation_configs using INSERT ON CONFLICT DO UPDATE.

        The config_id is derived deterministically from config_path so repeated
        runs against the same config file update the existing row rather than
        creating duplicates.

        Returns:
            The config_id string used for this config row.
        """
        config_id = _stable_config_id(config_path)
        friendly_name = config_name or config_path or (
            f"{getattr(config, 'dataset', '')}."
            f"{getattr(config, 'table', getattr(config, 'table_name', ''))}"
        )
        now = _now_dt()

        # Build validation_layers dict
        vl = getattr(config, "validation_layers", None)
        if vl is None:
            layers_dict = {}
        elif hasattr(vl, "model_dump"):
            layers_dict = vl.model_dump()
        elif hasattr(vl, "__dict__"):
            layers_dict = vars(vl)
        else:
            layers_dict = dict(vl)

        # Build aggregate_columns list
        agg_cols = []
        for ac in (getattr(config, "aggregate_columns", None) or []):
            if hasattr(ac, "model_dump"):
                agg_cols.append(ac.model_dump())
            elif isinstance(ac, dict):
                agg_cols.append(ac)
            else:
                agg_cols.append({"column": str(ac)})

        # Partition fields
        partition = getattr(config, "partition", None)
        if partition is not None:
            partition_enabled = getattr(partition, "enabled", False)
            partition_column = getattr(partition, "column", None)
            partition_type = getattr(partition, "type", None)
        else:
            partition_enabled = getattr(config, "partition_enabled", False)
            partition_column = getattr(config, "partition_column", None)
            partition_type = getattr(config, "partition_type", None)

        config_yaml_text = getattr(config, "config_yaml", None)

        sql = """
            INSERT INTO validation_configs (
                config_id, config_name, project_id, dataset, table_name,
                file_path, primary_keys, partition_enabled, partition_column,
                partition_type, random_sample_size, validation_layers,
                aggregate_columns, distribution_columns, null_check_columns,
                column_checksum_columns, config_yaml, is_active,
                created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s
            )
            ON CONFLICT (config_id) DO UPDATE SET
                config_name             = EXCLUDED.config_name,
                project_id              = EXCLUDED.project_id,
                dataset                 = EXCLUDED.dataset,
                table_name              = EXCLUDED.table_name,
                file_path               = EXCLUDED.file_path,
                primary_keys            = EXCLUDED.primary_keys,
                partition_enabled       = EXCLUDED.partition_enabled,
                partition_column        = EXCLUDED.partition_column,
                partition_type          = EXCLUDED.partition_type,
                random_sample_size      = EXCLUDED.random_sample_size,
                validation_layers       = EXCLUDED.validation_layers,
                aggregate_columns       = EXCLUDED.aggregate_columns,
                distribution_columns    = EXCLUDED.distribution_columns,
                null_check_columns      = EXCLUDED.null_check_columns,
                column_checksum_columns = EXCLUDED.column_checksum_columns,
                config_yaml             = EXCLUDED.config_yaml,
                is_active               = EXCLUDED.is_active,
                updated_at              = EXCLUDED.updated_at
        """

        params = (
            config_id,
            friendly_name,
            getattr(config, "project", None),
            getattr(config, "dataset", None),
            getattr(config, "table", getattr(config, "table_name", None)),
            getattr(config, "file_path", None),
            list(getattr(config, "primary_keys", None) or []),
            partition_enabled,
            partition_column,
            partition_type,
            getattr(config, "random_sample_size", None),
            json.dumps(layers_dict),
            json.dumps(agg_cols),
            list(getattr(config, "distribution_columns", None) or []),
            list(getattr(config, "null_check_columns", None) or []),
            list(getattr(config, "column_checksum_columns", None) or []),
            config_yaml_text,
            True,
            now,
            now,
        )

        self._execute(sql, params)
        logger.info("validation_configs row upserted -- config_id=%s", config_id)
        return config_id

    def write_run(
        self,
        config: Any,
        output: Dict[str, Any],
        *,
        config_id: Optional[str] = None,
        config_name: Optional[str] = None,
        gcs_result_path: Optional[str] = None,
    ) -> None:
        """Insert a row into validation_runs."""
        summary = output.get("summary", {})
        config_path = getattr(config, "config_path", None)
        config_name = config_name or config_path or (
            f"{getattr(config, 'dataset', '')}."
            f"{getattr(config, 'table', getattr(config, 'table_name', ''))}"
        )

        run_timestamp = output.get("timestamp") or output.get("run_timestamp")

        sql = """
            INSERT INTO validation_runs (
                run_id, config_id, config_name, project_id, dataset,
                table_name, file_path, gcs_result_path, overall_status,
                total_tests, passed_tests, failed_tests, error_tests,
                warned_tests, skipped_tests, total_execution_time_ms,
                run_timestamp, created_at
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s
            )
            ON CONFLICT (run_id) DO NOTHING
        """

        params = (
            output.get("run_id"),
            config_id,
            config_name,
            getattr(config, "project", None),
            output.get("dataset") or getattr(config, "dataset", None),
            output.get("table") or getattr(
                config, "table", getattr(config, "table_name", None)
            ),
            output.get("file_path") or getattr(config, "file_path", None),
            gcs_result_path,
            output.get("overall_status"),
            summary.get("total", 0),
            summary.get("passed", 0),
            summary.get("failed", 0),
            summary.get("errors", 0),
            summary.get("warned", 0),
            summary.get("skipped", 0),
            output.get("total_execution_time_ms", 0.0),
            _parse_timestamp(run_timestamp),
            _now_dt(),
        )

        self._execute(sql, params)
        logger.info(
            "validation_runs row written -- run_id=%s  status=%s",
            output.get("run_id"),
            output.get("overall_status"),
        )

    def write_tests(
        self,
        config: Any,
        output: Dict[str, Any],
    ) -> None:
        """Insert one row per individual test result into validation_tests."""
        run_id = output.get("run_id")
        run_timestamp = _parse_timestamp(
            output.get("timestamp") or output.get("run_timestamp")
        )
        dataset = output.get("dataset") or getattr(config, "dataset", None)
        table_name = output.get("table") or getattr(
            config, "table", getattr(config, "table_name", None)
        )
        now = _now_dt()

        test_results: List[Dict[str, Any]] = output.get("results", [])
        if not test_results:
            logger.warning(
                "No test results found in output -- validation_tests will be empty"
            )
            return

        sql = """
            INSERT INTO validation_tests (
                run_id, test_name, status, expected, actual,
                execution_time_ms, details, dataset, table_name,
                run_timestamp, created_at
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s
            )
        """

        rows = []
        for result in test_results:
            details = result.get("details")
            if details is not None and not isinstance(details, str):
                details_json = json.dumps(details, default=str)
            else:
                details_json = details

            expected = result.get("expected")
            actual = result.get("actual")

            rows.append((
                run_id,
                result.get("test_name"),
                result.get("status"),
                str(expected) if expected is not None else None,
                str(actual) if actual is not None else None,
                result.get("execution_time_ms", 0.0),
                details_json,
                dataset,
                table_name,
                run_timestamp,
                now,
            ))

        # Insert in batches of 500
        batch_size = 500
        total_written = 0
        for i in range(0, len(rows), batch_size):
            batch = rows[i: i + batch_size]
            self._executemany(sql, batch)
            total_written += len(batch)

        logger.info(
            "validation_tests rows written -- run_id=%s  count=%d",
            run_id,
            total_written,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_conn(self):
        """Lazy-initialise and return the psycopg2 connection."""
        if self._conn is None or self._conn.closed:
            import psycopg2  # noqa: PLC0415
            self._conn = psycopg2.connect(
                host=self.pg_host,
                port=self.pg_port,
                dbname=self.pg_db,
                user=self.pg_user,
                password=self.pg_password,
                connect_timeout=10,
            )
            self._conn.autocommit = True
        return self._conn

    def _execute(self, sql: str, params: tuple) -> None:
        """Execute a single DML statement. Errors are logged, never raised."""
        try:
            conn = self._get_conn()
            with conn.cursor() as cur:
                cur.execute(sql, params)
            logger.debug("SQL executed successfully")
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning("Postgres execute failed: %s", exc, exc_info=True)

    def _executemany(self, sql: str, params_list: list) -> None:
        """Execute a DML statement for multiple rows. Errors are logged, never raised."""
        if not params_list:
            return
        try:
            conn = self._get_conn()
            with conn.cursor() as cur:
                cur.executemany(sql, params_list)
            logger.debug("Batch SQL executed: %d rows", len(params_list))
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning("Postgres executemany failed: %s", exc, exc_info=True)

    def close(self) -> None:
        """Close the database connection if open."""
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None
            logger.debug("Postgres connection closed")
