"""
main.py
-------
CLI entry point for the Cross-DB Validation Framework.

Usage:
    python main.py --config config/validation_config.yaml
    python main.py --config config/validation_config.yaml --output results.json
    python main.py --config config/validation_config.yaml --no-metadata
    python main.py --config config/validation_config.yaml --log-level DEBUG

Exit codes:
    0 — PASS / WARN / SKIPPED
    1 — FAIL / ERROR  (validation failures)
    2 — Framework-level error (bad config, connection failure)

PostgreSQL Metadata Tables
--------------------------
After every successful run the framework writes metadata to three PostgreSQL
tables (defined in repo/app/metadata/pg_setup.sql, Section 2):

  cross_db_validation_configs  -- one row per unique config (upsert)
  cross_db_validation_runs     -- one row per validation execution
  cross_db_validation_tests    -- one row per individual test result

Connection is configured via environment variables:
  METADATA_PG_HOST      (default: localhost)
  METADATA_PG_PORT      (default: 5433)
  METADATA_PG_DB        (default: validation_db)
  METADATA_PG_USER      (default: validator)
  METADATA_PG_PASSWORD  (default: validator)

Pass --no-metadata to disable metadata writes (useful for local dev/testing).
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv(override=True)


def _configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)-8s] %(name)s - %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        stream=sys.stderr,
    )


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Metadata write helper
# ---------------------------------------------------------------------------

def _write_metadata(config, output: dict) -> None:
    """
    Write run metadata to the three PostgreSQL tracking tables.

    This is best-effort: any failure is logged as a warning and does not
    affect the overall exit code.
    """
    try:
        from core.metadata_writer import MetadataWriter

        writer = MetadataWriter()
        writer.write_all(
            config,
            output,
            config_path=getattr(config, "config_path", None),
        )
        logger.info("Metadata written to PostgreSQL successfully.")
    except Exception as exc:  # pylint: disable=broad-except
        logger.warning(
            "Metadata write failed (validation result unaffected): %s",
            exc,
            exc_info=True,
        )


# ---------------------------------------------------------------------------
# CLI argument parser
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cross-db-validator",
        description="Cross-DB Data Validation Framework — BigQuery ↔ Snowflake",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic run
  python main.py --config config/validation_config.yaml

  # Write results to a JSON file
  python main.py --config config/validation_config.yaml --output results.json

  # Skip PostgreSQL metadata writes (dry-run / local dev)
  python main.py --config config/validation_config.yaml --no-metadata

  # Verbose logging
  python main.py --config config/validation_config.yaml --log-level DEBUG
        """,
    )
    parser.add_argument(
        "--config",
        required=True,
        metavar="PATH",
        help="Path to YAML validation config file.",
    )
    parser.add_argument(
        "--output",
        required=False,
        metavar="PATH",
        default=None,
        help="Optional local path to write the JSON results file.",
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        default=False,
        help=(
            "Skip writing run metadata to PostgreSQL. "
            "Useful for local development or dry-run testing."
        ),
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity level (default: INFO).",
    )
    parser.add_argument(
        "--indent",
        required=False,
        type=int,
        default=2,
        help="JSON output indentation spaces (default: 2).",
    )
    return parser


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> int:
    args = _build_parser().parse_args()
    _configure_logging(args.log_level)

    from core.config_loader import load_config
    from engine.validation_runner import run
    from engine.result_formatter import to_json

    # ------------------------------------------------------------------
    # 1. Load configuration
    # ------------------------------------------------------------------
    try:
        config = load_config(args.config)
    except FileNotFoundError as exc:
        logger.error("Configuration file not found: %s", exc)
        return 2
    except Exception as exc:
        logger.error("Failed to load config: %s", exc, exc_info=True)
        return 2

    # ------------------------------------------------------------------
    # 2. Run validation
    # ------------------------------------------------------------------
    try:
        output = run(config)
    except Exception as exc:
        logger.error("Validation run failed: %s", exc, exc_info=True)
        return 2

    # ------------------------------------------------------------------
    # 3. Serialise and output results
    # ------------------------------------------------------------------
    json_output = to_json(output, indent=args.indent)
    print(json_output)

    if args.output:
        out_path = Path(args.output)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json_output, encoding="utf-8")
            logger.info("Results written to: %s", args.output)
        except Exception as exc:
            logger.error("Failed to write output file '%s': %s", args.output, exc)

    # ------------------------------------------------------------------
    # 4. Write metadata to PostgreSQL
    # ------------------------------------------------------------------
    if not args.no_metadata:
        _write_metadata(config, output)
    else:
        logger.info("Metadata write skipped (--no-metadata flag set).")

    # ------------------------------------------------------------------
    # 5. Exit code
    # ------------------------------------------------------------------
    overall = output.get("overall_status", "ERROR").upper()
    summary = output.get("summary", {})
    logger.info(
        "Run complete — status=%s | total=%d | passed=%d | failed=%d | errors=%d | skipped=%d",
        overall,
        summary.get("total", 0),
        summary.get("passed", 0),
        summary.get("failed", 0),
        summary.get("errors", 0),
        summary.get("skipped", 0),
    )
    return 0 if overall in ("PASS", "WARN", "SKIPPED") else 1


if __name__ == "__main__":
    sys.exit(main())