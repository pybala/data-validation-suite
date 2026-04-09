"""
metadata_writer.py
------------------
Writes cross-DB validation run metadata to PostgreSQL tracking tables:

  cross_db_validation_configs  -- one row per unique config (upsert via INSERT ON CONFLICT)
  cross_db_validation_runs     -- one row per validation execution
  cross_db_validation_tests    -- one row per individual test result

Tables are created by repo/app/metadata/pg_setup.sql (Section 2).

Connection is configured via environment variables (shared with gcp-file-load-tester):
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
# Connection defaults — override via environment variables
# ---------------------------------------------------------------------------
_DEFAULT_PG_HOST = "localhost"
_DEFAULT_PG_PORT = 5433
_DEFAULT_PG_DB = "validation_db"
_DEFAULT_PG_USER = "validator"
_DEFAULT_PG_PASSWORD = "validator"


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _config_id(config: Any) -> str:
    """Derive a stable config_id from source/target table identifiers."""
    key = (
        f"{getattr(config, 'source', {}).get('type', '')}"
        f".{getattr(config, 'source', {}).get('table', '')}"
        f"|"
        f"{getattr(config, 'target', {}).get('type', '')}"
        f".{getattr(config, 'target', {}).get('table', '')}"
    )
    digest = hashlib.sha256(key.encode()).hexdigest()
    return f"{digest[0:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:32]}"


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


class MetadataWriter:
    """
    Writes cross-DB validation run metadata to the three PostgreSQL tracking tables.

    Usage::

        writer = MetadataWriter()
        writer.write_all(config, output)

    Individual methods (write_config, write_run, write_tests) are also
    available if finer control is needed.
    """

    def __init__(
        self,
        metadata_project: Optional[str] = None,   # kept for API compat, unused
        metadata_dataset: Optional[str] = None,    # kept for API compat, unused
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
            "CrossDbMetadataWriter (Postgres) initialised -- host=%s  port=%d  db=%s",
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
        cid = self.write_config(config, config_path=config_path)
        self.write_run(config, output, config_id=cid)
        self.write_tests(config, output)

    def write_config(
        self,
        config: Any,
        *,
        config_path: Optional[str] = None,
        config_name: Optional[str] = None,
    ) -> str:
        """
        Upsert a row in cross_db_validation_configs.

        Returns the config_id used.
        """
        cid = _config_id(config)
        source = getattr(config, "source", {}) or {}
        target = getattr(config, "target", {}) or {}
        friendly_name = config_name or config_path or (
            f"{source.get('type', '')}:{source.get('table', '')} "
            f"→ {target.get('type', '')}:{target.get('table', '')}"
        )
        now = _now()

        # Build validation_layers dict
        vl = getattr(config, "validation_layers", None)
        if vl is None:
            layers_dict = {}
        elif isinstance(vl, dict):
            layers_dict = vl
        elif hasattr(vl, "model_dump"):
            layers_dict = vl.model_dump()
        else:
            layers_dict = {}

        config_yaml_text = getattr(config, "config_yaml", None)

        sql = """
            INSERT INTO cross_db_validation_configs (
                config_id, config_name,
                source_type, source_db, source_schema, source_table,
                target_type, target_db, target_schema, target_table,
                primary_keys, validation_layers, config_yaml,
                is_active, created_at, updated_at
            ) VALUES (
                %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
            ON CONFLICT (config_id) DO UPDATE SET
                config_name       = EXCLUDED.config_name,
                source_type       = EXCLUDED.source_type,
                source_db         = EXCLUDED.source_db,
                source_schema     = EXCLUDED.source_schema,
                source_table      = EXCLUDED.source_table,
                target_type       = EXCLUDED.target_type,
                target_db         = EXCLUDED.target_db,
                target_schema     = EXCLUDED.target_schema,
                target_table      = EXCLUDED.target_table,
                primary_keys      = EXCLUDED.primary_keys,
                validation_layers = EXCLUDED.validation_layers,
                config_yaml       = EXCLUDED.config_yaml,
                is_active         = EXCLUDED.is_active,
                updated_at        = EXCLUDED.updated_at
        """

        params = (
            cid,
            friendly_name,
            source.get("type"),
            source.get("database") or source.get("project"),
            source.get("schema") or source.get("dataset"),
            source.get("table"),
            target.get("type"),
            target.get("database") or target.get("project"),
            target.get("schema") or target.get("dataset"),
            target.get("table"),
            list(getattr(config, "primary_keys", None) or []),
            json.dumps(layers_dict),
            config_yaml_text,
            True,
            now,
            now,
        )

        self._execute(sql, params)
        logger.info("cross_db_validation_configs row upserted -- config_id=%s", cid)
        return cid

    def write_run(
        self,
        config: Any,
        output: Dict[str, Any],
        *,
        config_id: Optional[str] = None,
        config_name: Optional[str] = None,
    ) -> None:
        """Insert a row into cross_db_validation_runs."""
        source = getattr(config, "source", {}) or {}
        target = getattr(config, "target", {}) or {}
        summary = output.get("summary", {})
        cid = config_id or _config_id(config)
        friendly_name = config_name or (
            f"{source.get('type', '')}:{source.get('table', '')} "
            f"→ {target.get('type', '')}:{target.get('table', '')}"
        )
        run_timestamp = _parse_timestamp(
            output.get("timestamp") or output.get("run_timestamp")
        )

        sql = """
            INSERT INTO cross_db_validation_runs (
                run_id, config_id, config_name,
                source_type, source_table,
                target_type, target_table,
                overall_status,
                total_tests, passed_tests, failed_tests, error_tests,
                warned_tests, skipped_tests,
                total_execution_time_ms, run_timestamp, created_at
            ) VALUES (
                %s, %s, %s,
                %s, %s,
                %s, %s,
                %s,
                %s, %s, %s, %s,
                %s, %s,
                %s, %s, %s
            )
            ON CONFLICT (run_id) DO NOTHING
        """

        params = (
            output.get("run_id"),
            cid,
            friendly_name,
            source.get("type"),
            source.get("table"),
            target.get("type"),
            target.get("table"),
            output.get("overall_status"),
            summary.get("total", 0),
            summary.get("passed", 0),
            summary.get("failed", 0),
            summary.get("errors", 0),
            summary.get("warned", 0),
            summary.get("skipped", 0),
            output.get("total_execution_time_ms", 0.0),
            run_timestamp,
            _now(),
        )

        self._execute(sql, params)
        logger.info(
            "cross_db_validation_runs row written -- run_id=%s  status=%s",
            output.get("run_id"),
            output.get("overall_status"),
        )

    def write_tests(
        self,
        config: Any,
        output: Dict[str, Any],
    ) -> None:
        """Insert one row per individual test result into cross_db_validation_tests."""
        source = getattr(config, "source", {}) or {}
        target = getattr(config, "target", {}) or {}
        run_id = output.get("run_id")
        run_timestamp = _parse_timestamp(
            output.get("timestamp") or output.get("run_timestamp")
        )
        now = _now()

        test_results: List[Dict[str, Any]] = output.get("results", [])
        if not test_results:
            logger.warning("No test results in output — cross_db_validation_tests empty")
            return

        sql = """
            INSERT INTO cross_db_validation_tests (
                run_id, test_name, status, expected, actual,
                execution_time_ms, details,
                source_table, target_table,
                run_timestamp, created_at
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s,
                %s, %s,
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
                source.get("table"),
                target.get("table"),
                run_timestamp,
                now,
            ))

        # Insert in batches of 500
        total_written = 0
        for i in range(0, len(rows), 500):
            self._executemany(sql, rows[i: i + 500])
            total_written += len(rows[i: i + 500])

        logger.info(
            "cross_db_validation_tests rows written -- run_id=%s  count=%d",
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