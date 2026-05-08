# RUNNER FIRST 100 LINES
"""validation_runner.py — Orchestrates all cross-db validation checks."""
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Union

from core.config_loader import CrossDbValidationConfig as CrossDbConfig
from engine.result_formatter import format_results

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Connector factory
# ---------------------------------------------------------------------------

def _build_connector(config: CrossDbConfig, side: str):
    """Instantiate and connect the appropriate database connector.

    Args:
        config: Parsed CrossDbValidationConfig.
        side:   ``"source"`` or ``"target"``.
    """
    if side == "source":
        db_type = config.source_type.lower()
        if db_type == "bigquery":
            from connectors.bigquery import BigQueryConnector
            conn = BigQueryConnector(project=config.source_project)
        elif db_type == "snowflake":
            from connectors.snowflake import SnowflakeConnector
            conn = SnowflakeConnector(
                database=config.source_database,
                schema=config.source_schema,
            )
        else:
            raise ValueError(f"Unsupported source type: {db_type!r}")
    else:
        db_type = config.target_type.lower()
        if db_type == "bigquery":
            from connectors.bigquery import BigQueryConnector
            conn = BigQueryConnector(project=config.target_project)
        elif db_type == "snowflake":
            from connectors.snowflake import SnowflakeConnector
            conn = SnowflakeConnector(
                database=config.target_database,
                schema=config.target_schema,
            )
        else:
            raise ValueError(f"Unsupported target type: {db_type!r}")

    conn.connect()
    return conn


# ---------------------------------------------------------------------------
# Result collection helper
# ---------------------------------------------------------------------------

def _collect(
    results: List[Dict],
    val_result: Union[Dict[str, Any], List[Dict[str, Any]]],
) -> None:
    """Append a single result dict or a list of result dicts to *results*."""
    if isinstance(val_result, list):
        results.extend(val_result)
    elif isinstance(val_result, dict):
        results.append(val_result)


# ---------------------------------------------------------------------------
# Main run entry point
# ---------------------------------------------------------------------------

def run(config: CrossDbConfig) -> Dict[str, Any]:
    """Execute all enabled validation checks and return the formatted output dict."""
    run_id = str(uuid.uuid4())
    start_ts = datetime.now(tz=timezone.utc)
    results: List[Dict[str, Any]] = []

    src_conn = _build_connector(config, "source")
    tgt_conn = _build_connector(config, "target")

    src_table = config.source_fq_table
    tgt_table = config.target_fq_table
    layers = config.validation_layers
    pks = config.primary_keys

    # Base config dict shared by every validator call
    vc: Dict[str, Any] = {
        "source_table": src_table,
        "target_table": tgt_table,
    }

    # ------------------------------------------------------------------
    # Schema & Metadata
    # ------------------------------------------------------------------
    if layers.schema_validation:
        from validators.schema_validators import schema_validation
        _collect(results, schema_validation(src_conn, tgt_conn, vc))