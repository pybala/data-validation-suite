"""
bigquery.py — BigQuery connector.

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

from .base import BaseConnector

logger = logging.getLogger(__name__)


_BQ_SCOPES = [
    "https://www.googleapis.com/auth/bigquery",
    "https://www.googleapis.com/auth/cloud-platform",
]


def _resolve_bq_credentials():
    """
    Resolve Google Cloud credentials using the project's priority order.

    Returns:
        google.oauth2.credentials.Credentials or None.
        If None, the BigQuery client will use Application Default Credentials.
    """
    from google.oauth2 import service_account

    # 1. GCP_SA_RO_CREDS_DATA_VALIDATOR — JSON string (read-only SA)
    ro_creds_json = os.environ.get("GCP_SA_RO_CREDS_DATA_VALIDATOR", "").strip()
    if ro_creds_json:
        try:
            creds_info = json.loads(ro_creds_json)
            logger.info(
                "GCP auth: using GCP_SA_RO_CREDS_DATA_VALIDATOR "
                "(read-only SA: %s)",
                creds_info.get("client_email", "<unknown>"),
            )
            return service_account.Credentials.from_service_account_info(
                creds_info, scopes=_BQ_SCOPES
            )
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning(
                "GCP_SA_RO_CREDS_DATA_VALIDATOR is set but could not be parsed "
                "as JSON (%s). Falling back to GOOGLE_APPLICATION_CREDENTIALS.",
                exc,
            )

    # 2. GOOGLE_APPLICATION_CREDENTIALS — file path
    gac = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if gac:
        logger.info("GCP auth: using GOOGLE_APPLICATION_CREDENTIALS (%s)", gac)
        return service_account.Credentials.from_service_account_file(
            gac, scopes=_BQ_SCOPES
        )

    # 3. Application Default Credentials
    logger.info("GCP auth: using Application Default Credentials (ADC).")
    return None  # Let the client library pick up ADC


class BigQueryConnector(BaseConnector):
    """Connects to Google BigQuery using the google-cloud-bigquery SDK."""

    dialect = "bigquery"

    def __init__(
        self,
        project: Optional[str] = None,
        credentials_path: Optional[str] = None,
    ):
        self.project = project or os.environ.get("GOOGLE_CLOUD_PROJECT")
        # credentials_path is retained for backward compatibility but is
        # overridden by _resolve_bq_credentials() inside connect().
        self.credentials_path = credentials_path or os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS"
        )
        self._client = None

    def connect(self) -> None:
        from google.cloud import bigquery

        credentials = _resolve_bq_credentials()
        self._client = bigquery.Client(project=self.project, credentials=credentials)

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