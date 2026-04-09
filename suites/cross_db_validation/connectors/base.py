"""base.py — Abstract base connector for cross-DB validation."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseConnector(ABC):
    """Abstract connector that every database adapter must implement."""

    @abstractmethod
    def connect(self) -> None:
        """Establish connection."""

    @abstractmethod
    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Execute SQL and return rows as list of dicts."""

    @abstractmethod
    def close(self) -> None:
        """Close connection."""

    @abstractmethod
    def get_schema(self, table: str) -> Dict[str, str]:
        """Return {column_name: data_type} for the given table."""

    def query_rows(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Execute SQL and return all rows as a list of dicts (alias for execute)."""
        return self.execute(sql, params)

    def query(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Alias for query_rows / execute."""
        return self.execute(sql, params)

    def query_one(self, sql: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute SQL and return the first row as a dict (or empty dict if no rows)."""
        rows = self.execute(sql, params)
        return rows[0] if rows else {}

    def query_value(self, sql: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Execute SQL and return the scalar value from the first column of the first row."""
        rows = self.execute(sql, params)
        if not rows:
            return None
        first_row = rows[0]
        if not first_row:
            return None
        return next(iter(first_row.values()))

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *_):
        self.close()