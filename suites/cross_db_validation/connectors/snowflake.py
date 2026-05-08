"""
connectors/snowflake.py
-----------------------
Snowflake database connector for the Cross-DB Validation Framework.

Supports two authentication modes (detected automatically from env vars):

  1. Key-pair / JWT authentication  (preferred for service accounts)
     Activated when SF_AUTHENTICATOR=SNOWFLAKE_JWT  OR  SF_PRIVATE_KEY_PATH is set.
     Env vars: SF_AUTHENTICATOR, SF_PRIVATE_KEY_PATH, SF_PRIVATE_KEY_PASSPHRASE

  2. Password authentication  (fallback)
     Activated when SF_PASSWORD is set and key-pair vars are absent.
     Env vars: SF_PASSWORD

Common env vars (both modes):
  SF_ACCOUNT    – Snowflake account identifier (e.g. abc123.us-east-1)
  SF_USER       – Snowflake username
  SF_WAREHOUSE  – Virtual warehouse
  SF_DATABASE   – Target database
  SF_SCHEMA     – Default schema
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import snowflake.connector
import snowflake.connector.cursor

from .base import BaseConnector

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Private-key loader (key-pair / JWT auth only)
# ---------------------------------------------------------------------------

def _load_private_key_bytes(key_path: str, passphrase: Optional[str]) -> bytes:
    """
    Read a PEM-encoded PKCS8 private key file (.p8) and return the
    DER-encoded bytes required by ``snowflake.connector.connect(private_key=…)``.

    Args:
        key_path:   Filesystem path to the .p8 key file.
        passphrase: Passphrase to decrypt an encrypted key, or ``None``/``""``
                    for an unencrypted key.

    Returns:
        Unencrypted DER-encoded PKCS8 private key bytes.

    Raises:
        FileNotFoundError: if *key_path* does not exist.
        ValueError:        on wrong passphrase or corrupt key file.
    """
    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives import serialization

    key_path = os.path.expanduser(key_path)
    if not os.path.isfile(key_path):
        raise FileNotFoundError(
            f"Snowflake private key file not found: {key_path!r}"
        )

    pw_bytes: Optional[bytes] = passphrase.encode("utf-8") if passphrase else None

    try:
        with open(key_path, "rb") as fh:
            private_key = serialization.load_pem_private_key(
                fh.read(),
                password=pw_bytes,
                backend=default_backend(),
            )
    except Exception as exc:
        raise ValueError(
            f"Failed to load Snowflake private key from {key_path!r}: {exc}"
        ) from exc

    return private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


# ---------------------------------------------------------------------------
# SnowflakeConnector
# ---------------------------------------------------------------------------

class SnowflakeConnector(BaseConnector):
    """
    Wraps ``snowflake.connector`` with automatic authentication-mode detection.

    Authentication priority (checked in ``__init__``):
      1. Key-pair (JWT) — when ``SF_AUTHENTICATOR == "SNOWFLAKE_JWT"`` (case-insensitive)
                          OR ``SF_PRIVATE_KEY_PATH`` is non-empty.
      2. Password       — when ``SF_PASSWORD`` is set.
    """

    def __init__(
        self,
        database: Optional[str] = None,
        schema: Optional[str] = None,
    ) -> None:
        self._conn: Optional[snowflake.connector.SnowflakeConnection] = None

        # Required for both auth modes — kwargs override env vars
        self._account: str = os.environ["SF_ACCOUNT"]
        self._user: str = os.environ["SF_USER"]
        self._warehouse: str = os.environ["SF_WAREHOUSE"]
        self._database: str = database or os.environ["SF_DATABASE"]
        self._schema: str = schema or os.environ["SF_SCHEMA"]

        # Auth-mode detection
        authenticator: str = os.environ.get("SF_AUTHENTICATOR", "").strip()
        private_key_path: str = os.environ.get("SF_PRIVATE_KEY_PATH", "").strip()

        self._use_key_pair: bool = (
            authenticator.upper() == "SNOWFLAKE_JWT" or bool(private_key_path)
        )

        if self._use_key_pair:
            if not private_key_path:
                raise ValueError(
                    "SF_PRIVATE_KEY_PATH must be set when using key-pair "
                    "(SNOWFLAKE_JWT) authentication."
                )
            self._private_key_path: str = private_key_path
            self._private_key_passphrase: Optional[str] = (
                os.environ.get("SF_PRIVATE_KEY_PASSPHRASE") or None
            )
            logger.debug(
                "Snowflake auth mode: key-pair (JWT) | key: %s",
                self._private_key_path,
            )
        else:
            self._password: str = os.environ.get("SF_PASSWORD", "")
            if not self._password:
                raise ValueError(
                    "Snowflake authentication is not configured. "
                    "Set SF_PRIVATE_KEY_PATH (key-pair) or SF_PASSWORD."
                )
            logger.debug("Snowflake auth mode: password")

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """Open the Snowflake connection using the detected auth mode."""
        kwargs: Dict[str, Any] = {
            "account": self._account,
            "user": self._user,
            "warehouse": self._warehouse,
            "database": self._database,
            "schema": self._schema,
        }

        if self._use_key_pair:
            logger.info(
                "Connecting to Snowflake (%s) with key-pair (JWT) authentication …",
                self._account,
            )
            kwargs["private_key"] = _load_private_key_bytes(
                self._private_key_path,
                self._private_key_passphrase,
            )
            kwargs["authenticator"] = "snowflake_jwt"
        else:
            logger.info(
                "Connecting to Snowflake (%s) with password authentication …",
                self._account,
            )
            kwargs["password"] = self._password

        self._conn = snowflake.connector.connect(**kwargs)
        logger.info("Snowflake connection established.")

    def close(self) -> None:
        """Close the Snowflake connection (no-op if already closed)."""
        if self._conn is not None:
            try:
                self._conn.close()
                logger.info("Snowflake connection closed.")
            except Exception as exc:  # pylint: disable=broad-except
                logger.warning("Error closing Snowflake connection: %s", exc)
            finally:
                self._conn = None

    # ------------------------------------------------------------------
    # Query interface — method names match BaseConnector abstract interface
    # ------------------------------------------------------------------

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Execute *sql* and return all rows as a list of lowercase-keyed dicts.

        Snowflake returns column names in UPPER_CASE by default; this method
        normalises them to lower_case for consistent downstream access.

        Args:
            sql: SQL statement to execute.

        Returns:
            ``[{column_name: value, …}, …]`` with lower-cased keys.

        Raises:
            RuntimeError: if the connection is not open.
        """
        if self._conn is None:
            raise RuntimeError(
                "Snowflake connection is not open — call connect() first."
            )
        logger.debug("Snowflake SQL:\n%s", sql)
        cur = self._conn.cursor(snowflake.connector.DictCursor)
        try:
            cur.execute(sql)
            rows = cur.fetchall() or []
            return [{k.lower(): v for k, v in row.items()} for row in rows]
        finally:
            cur.close()

    def get_schema(self, table: str) -> Dict[str, str]:
        """
        Return ``{column_name: data_type}`` for the given Snowflake table.

        ``table`` must be a fully-qualified reference: ``DATABASE.SCHEMA.TABLE``.
        Column names are returned in their native Snowflake casing (UPPER_CASE).
        """
        parts = table.split(".")
        if len(parts) == 3:
            database, schema, tbl = parts
        elif len(parts) == 2:
            database = self._database
            schema, tbl = parts
        else:
            database = self._database
            schema = self._schema
            tbl = parts[0]

        sql = f"""
            SELECT
                COLUMN_NAME AS column_name,
                DATA_TYPE   AS data_type
            FROM {database}.INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = UPPER('{schema}')
              AND TABLE_NAME   = UPPER('{tbl}')
            ORDER BY ORDINAL_POSITION
        """
        rows = self.execute(sql)
        return {row["column_name"]: row["data_type"] for row in rows}

    # ------------------------------------------------------------------
    # Context-manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> "SnowflakeConnector":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()