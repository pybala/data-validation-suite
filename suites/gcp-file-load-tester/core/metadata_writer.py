"""
metadata_writer.py
------------------
Thin adapter that delegates to the shared Postgres MetadataWriter in
repo/app/metadata/metadata_writer.py.

The old BigQuery-backed implementation has been moved to Postgres.
All public methods (write_all, write_config, write_run, write_tests) are
preserved so that api_server.py and main.py continue to work unchanged.

Connection is configured via environment variables (same defaults):
  METADATA_PG_HOST      default: localhost
  METADATA_PG_PORT      default: 5433
  METADATA_PG_DB        default: validation_db
  METADATA_PG_USER      default: validator
  METADATA_PG_PASSWORD  default: validator

Pass METADATA_PG_HOST / METADATA_PG_PORT overrides to point at the
Docker-hosted Postgres instance (see repo/app/metadata/Dockerfile.postgres
and docker-compose.yml).
"""

import logging
import sys
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Resolve the shared metadata package from repo/app/metadata
# ---------------------------------------------------------------------------
_METADATA_DIR = Path(__file__).resolve().parents[3] / "metadata"
if str(_METADATA_DIR) not in sys.path:
    sys.path.insert(0, str(_METADATA_DIR))

try:
    from metadata_writer import MetadataWriter as _PgMetadataWriter  # type: ignore
except ImportError as _err:
    raise ImportError(
        f"Cannot import Postgres MetadataWriter from {_METADATA_DIR}. "
        "Ensure psycopg2-binary is installed and repo/app/metadata/metadata_writer.py exists. "
        f"Original error: {_err}"
    ) from _err


class MetadataWriter:
    """
    Public API wrapper around the shared Postgres MetadataWriter.

    Accepts the same constructor signature as the old BigQuery writer
    (metadata_project, metadata_dataset) so existing callers need no changes.
    Those parameters are accepted but unused — connection details come from
    METADATA_PG_* environment variables instead.
    """

    def __init__(
        self,
        metadata_project: Optional[str] = None,   # accepted for backward compat
        metadata_dataset: Optional[str] = None,    # accepted for backward compat
    ):
        self._writer = _PgMetadataWriter(
            metadata_project=metadata_project,
            metadata_dataset=metadata_dataset,
        )

    # ------------------------------------------------------------------
    # Forwarded public methods
    # ------------------------------------------------------------------

    def write_all(
        self,
        config: Any,
        output: Dict[str, Any],
        *,
        config_path: Optional[str] = None,
        gcs_result_path: Optional[str] = None,
    ) -> None:
        """Upsert config, insert run summary and all test-level rows."""
        self._writer.write_all(
            config, output,
            config_path=config_path,
            gcs_result_path=gcs_result_path,
        )

    def write_config(
        self,
        config: Any,
        *,
        config_path: Optional[str] = None,
        config_name: Optional[str] = None,
    ) -> str:
        """Upsert the config row and return the stable config_id."""
        return self._writer.write_config(
            config,
            config_path=config_path,
            config_name=config_name,
        )

    def write_run(
        self,
        config: Any,
        output: Dict[str, Any],
        *,
        config_id: Optional[str] = None,
        config_name: Optional[str] = None,
        gcs_result_path: Optional[str] = None,
    ) -> None:
        """Insert the run summary row."""
        self._writer.write_run(
            config, output,
            config_id=config_id,
            config_name=config_name,
            gcs_result_path=gcs_result_path,
        )

    def write_tests(
        self,
        config: Any,
        output: Dict[str, Any],
    ) -> None:
        """Insert one row per individual test result."""
        self._writer.write_tests(config, output)