"""bigquery.py — BigQuery connector."""
import os
from typing import Any, Dict, List, Optional

from .base import BaseConnector


class BigQueryConnector(BaseConnector):
    """Connects to Google BigQuery using the google-cloud-bigquery SDK."""

    dialect = "bigquery"

    def __init__(
        self,
        project: Optional[str] = None,
        credentials_path: Optional[str] = None,
    ):
        self.project = project or os.environ.get("GOOGLE_CLOUD_PROJECT")
        self.credentials_path = credentials_path or os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS"
        )
        self._client = None

    def connect(self) -> None:
        from google.cloud import bigquery
        from google.oauth2 import service_account

        if self.credentials_path:
            creds = service_account.Credentials.from_service_account_file(
                self.credentials_path
            )
            self._client = bigquery.Client(project=self.project, credentials=creds)
        else:
            self._client = bigquery.Client(project=self.project)

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        if self._client is None:
            self.connect()
        job = self._client.query(sql)
        rows = job.result()
        return [dict(row) for row in rows]

    def get_schema(self, table: str) -> Dict[str, str]:
        """Return {column_name: data_type} for the given BigQuery table.

        ``table`` should be a fully-qualified reference: ``project.dataset.table``.
        """
        if self._client is None:
            self.connect()
        bq_table = self._client.get_table(table)
        return {field.name: field.field_type for field in bq_table.schema}

    def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None

    @property
    def client(self):
        if self._client is None:
            self.connect()
        return self._client