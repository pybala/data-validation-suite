#!/usr/bin/env python3
"""
smoke_test_metadata.py
----------------------
End-to-end smoke test for the cross_db_validation MetadataWriter.
Writes a synthetic run to Postgres and reads it back to confirm the data.

Run from the cross_db_validation directory:
    python3 smoke_test_metadata.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

# Point at the running Postgres container (localhost:5433)
os.environ.setdefault("METADATA_PG_HOST", "localhost")
os.environ.setdefault("METADATA_PG_PORT", "5433")
os.environ.setdefault("METADATA_PG_DB", "validation_db")
os.environ.setdefault("METADATA_PG_USER", "validator")
os.environ.setdefault("METADATA_PG_PASSWORD", "validator")

from datetime import datetime, timezone

import psycopg2
import psycopg2.extras

from core.config_loader import CrossDbValidationConfig
from core.metadata_writer import MetadataWriter
from engine.result_formatter import format_results

RUN_ID = "smoke-test-0002"

# ---------------------------------------------------------------------------
# 1. Build a minimal in-memory config
# ---------------------------------------------------------------------------
config = CrossDbValidationConfig(
    source_type="bigquery",
    source_project="my-project",
    source_dataset="my_dataset",
    source_table="orders_smoke",
    target_type="snowflake",
    target_database="MY_DB",
    target_schema="MY_SCHEMA",
    target_table="ORDERS_SMOKE",
    primary_keys=["order_id"],
)

# ---------------------------------------------------------------------------
# 2. Build a synthetic result dict (mimics what format_results returns)
# ---------------------------------------------------------------------------
start_ts = datetime.now(tz=timezone.utc)
fake_results = [
    {
        "test_name": "row_count_validation",
        "status": "PASS",
        "expected": 5000,
        "actual": 5000,
        "execution_time_ms": 120.5,
        "details": {"source": 5000, "target": 5000},
    },
    {
        "test_name": "schema_validation",
        "status": "PASS",
        "expected": 0,
        "actual": 0,
        "execution_time_ms": 85.2,
        "details": {"missing_columns": [], "extra_columns": []},
    },
    {
        "test_name": "full_outer_join_mismatch",
        "status": "FAIL",
        "expected": 0,
        "actual": 3,
        "execution_time_ms": 540.0,
        "details": {"only_in_source": 2, "only_in_target": 1, "value_mismatches": 0},
    },
]
output = format_results(
    run_id=RUN_ID,
    config=config,
    results=fake_results,
    start_ts=start_ts,
    total_execution_time_ms=745.7,
)

# ---------------------------------------------------------------------------
# 3. Write to Postgres via MetadataWriter
# ---------------------------------------------------------------------------
print("Writing metadata to Postgres …")
writer = MetadataWriter()
writer.write_all(config, output, config_path="config/validation_config.yaml")
writer.close()
print("write_all() completed successfully.\n")

# ---------------------------------------------------------------------------
# 4. Read back and verify
# ---------------------------------------------------------------------------
conn = psycopg2.connect(
    host=os.environ["METADATA_PG_HOST"],
    port=int(os.environ["METADATA_PG_PORT"]),
    dbname=os.environ["METADATA_PG_DB"],
    user=os.environ["METADATA_PG_USER"],
    password=os.environ["METADATA_PG_PASSWORD"],
)
conn.autocommit = True
cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

# cross_db_validation_configs
cur.execute(
    "SELECT config_id, source_type, source_table, target_type, target_table "
    "FROM cross_db_validation_configs WHERE source_table = %s LIMIT 1",
    ("orders_smoke",),
)
row = cur.fetchone()
assert row, "FAIL: no row in cross_db_validation_configs for source_table='orders_smoke'"
print(
    f"cross_db_validation_configs:\n"
    f"  config_id   = {row['config_id']}\n"
    f"  source      = {row['source_type']}:{row['source_table']}\n"
    f"  target      = {row['target_type']}:{row['target_table']}"
)

# cross_db_validation_runs
cur.execute(
    "SELECT run_id, overall_status, total_tests, passed_tests, failed_tests "
    "FROM cross_db_validation_runs WHERE run_id = %s",
    (RUN_ID,),
)
row = cur.fetchone()
assert row, f"FAIL: no row in cross_db_validation_runs for run_id={RUN_ID!r}"
print(
    f"\ncross_db_validation_runs:\n"
    f"  run_id         = {row['run_id']}\n"
    f"  overall_status = {row['overall_status']}\n"
    f"  total/pass/fail= {row['total_tests']}/{row['passed_tests']}/{row['failed_tests']}"
)

# cross_db_validation_tests
cur.execute(
    "SELECT test_name, status FROM cross_db_validation_tests "
    "WHERE run_id = %s ORDER BY id",
    (RUN_ID,),
)
rows = cur.fetchall()
assert rows, f"FAIL: no rows in cross_db_validation_tests for run_id={RUN_ID!r}"
print(f"\ncross_db_validation_tests ({len(rows)} rows):")
for r in rows:
    print(f"  [{r['status']}] {r['test_name']}")

cur.close()
conn.close()

print("\n✓ SMOKE TEST PASSED — all three cross_db_validation tables written and verified.")