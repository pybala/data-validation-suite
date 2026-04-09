"""snowflake.py — Snowflake connector."""
import os
from typing import Any, Dict, List, Optional

from .base import BaseConnector


class SnowflakeConnector(BaseConnector):
    """Connects to Snowflake using the snowflake-connector-python SDK."""

    dialect = "snowflake"

    def __init__(
        self,
        account: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        warehouse: Optional[str] = None,
        database: Optional[str] = None,
        schema: Optional[str] = None,
    ):
        self.account = account or os.environ.get("SF_ACCOUNT")
        self.user = user or os.environ.get("SF_USER")
        self.password = password or os.environ.get("SF_PASSWORD")
        self.warehouse = warehouse or os.environ.get("SF_WAREHOUSE")
        self.database = database or os.environ.get("SF_DATABASE")
        self.schema = schema or os.environ.get("SF_SCHEMA")
        self._conn = None
        self._cursor = None

    def connect(self) -> None:
        import snowflake.connector

        self._conn = snowflake.connector.connect(
            account=self.account,
            user=self.user,
            password=self.password,
            warehouse=self.warehouse,
            database=self.database,
            schema=self.schema,
        )
        self._cursor = self._conn.cursor(snowflake.connector.DictCursor)

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        if self._conn is None:
            self.connect()
        self._cursor.execute(sql, params or {})
        # Snowflake DictCursor returns uppercase keys — normalise to lowercase
        return [{k.lower(): v for k, v in row.items()} for row in self._cursor.fetchall()]

    def get_schema(self, table: str) -> Dict[str, str]:
        """Return {column_name: data_type} for the given Snowflake table.

        ``table`` may be fully-qualified (``db.schema.table``) or just the
        table name when the connector already has database/schema set.
        """
        rows = self.execute(f"DESCRIBE TABLE {table}")
        schema: Dict[str, str] = {}
        for row in rows:
            # DESCRIBE TABLE columns: name, type, kind, null?, default, …
            # execute() normalises all keys to lowercase
            name = row.get("name") or ""
            dtype = row.get("type") or ""
            if name:
                schema[name] = dtype
        return schema

    def close(self) -> None:
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        if self._conn:
            self._conn.close()
            self._conn = None