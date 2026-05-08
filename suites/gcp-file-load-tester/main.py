"""
main.py
-------
Entry point for the GCP File-Load Validation Suite.

Runs as a CLI tool: python main.py --config path/to/config.yaml
"""

import argparse
import json
import logging
import os
import re
import sys
import tempfile
from typing import Any, Dict

from core.config_loader import load_config
from engine import validation_runner

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# GCS helper
# ---------------------------------------------------------------------------

def _download_gcs_file(gcs_uri: str) -> str:
    """Download a GCS blob to a local temp file and return the local path.

    If ``gcs_uri`` is not a GCS URI (i.e. doesn't start with ``gs://``)
    the value is returned unchanged so local paths pass through unmodified.
    """
    match = re.match(r"gs://([^/]+)/(.+)", gcs_uri)
    if not match:
        return gcs_uri  # Not a GCS URI — return as-is

    bucket_name = match.group(1)
    blob_path = match.group(2)

    from google.cloud import storage
    from google.auth import default as google_auth_default

    credentials, _ = google_auth_default()
    storage_client = storage.Client(credentials=credentials)
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    suffix = os.path.splitext(blob_path)[1] or ".csv"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        local_path = tmp.name

    blob.download_to_filename(local_path)
    logger.info("Downloaded %s → %s", gcs_uri, local_path)
    return local_path


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def _setup_logging(level: str = "INFO") -> None:
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s [%(levelname)-7s] %(name)s - %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="GCP File-Load Validation Suite",
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Path to the YAML config file (local or gs://).",
    )
    parser.add_argument(
        "--file-path",
        dest="file_path",
        help="Override the file_path in the config.",
    )
    parser.add_argument(
        "--output",
        help="Write JSON result to this local file path.",
    )
    parser.add_argument(
        "--no-metadata",
        dest="no_metadata",
        action="store_true",
        default=False,
        help="Skip writing run metadata to BigQuery.",
    )
    parser.add_argument(
        "--metadata-project",
        dest="metadata_project",
        default=None,
        help="Override GCP project for metadata tables.",
    )
    parser.add_argument(
        "--metadata-dataset",
        dest="metadata_dataset",
        default=None,
        help="Override BigQuery dataset for metadata tables.",
    )
    parser.add_argument(
        "--gcs-output",
        dest="gcs_output",
        default=None,
        help="GCS URI to upload the JSON results (gs://bucket/path/run.json).",
    )
    parser.add_argument(
        "--log-level",
        dest="log_level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO).",
    )
    args = parser.parse_args()

    _setup_logging(args.log_level)

    try:
        # ------------------------------------------------------------------
        # 1. Resolve + load the configuration file
        # ------------------------------------------------------------------
        logger.info("Loading configuration from: %s", args.config)
        local_config_path = _download_gcs_file(args.config)
        config = load_config(local_config_path)

        # Override file path if provided via CLI
        if args.file_path:
            config.file_path = args.file_path

        active_layers = [
            name for name, flag in vars(config.validation_layers).items()
            if flag
        ]
        logger.info(
            "Configuration parsed — dataset=%s, table=%s, active_layers=%s",
            config.dataset, config.table, active_layers,
        )

        # ------------------------------------------------------------------
        # 2. Resolve the source data file (download from GCS if needed)
        # ------------------------------------------------------------------
        local_file_path = _download_gcs_file(config.file_path)
        if not os.path.exists(local_file_path):
            raise FileNotFoundError(
                f"Source file not found: {local_file_path!r}"
            )
        config.file_path = local_file_path

        # ------------------------------------------------------------------
        # 3. Run the validation suite
        # ------------------------------------------------------------------
        output = validation_runner.run(config)

        # ------------------------------------------------------------------
        # 4. Emit results
        # ------------------------------------------------------------------
        json_str = json.dumps(output, indent=2, default=str)
        print(json_str)

        if args.output:
            with open(args.output, "w") as f:
                f.write(json_str)
            logger.info("Results written to %s", args.output)

        # Exit code: 0 = PASS, 1 = FAIL/WARN, 2 = ERROR
        status = output.get("overall_status", "ERROR")
        sys.exit(0 if status == "PASS" else 2 if status == "ERROR" else 1)

    except Exception as exc:
        logger.error("Unexpected error during validation: %s", exc, exc_info=True)
        sys.exit(2)


if __name__ == "__main__":
    main()