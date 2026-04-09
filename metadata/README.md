# Validation Metadata Store

Shared PostgreSQL metadata layer used by all validation suites in this repo.

---

## Contents

| File | Purpose |
|------|---------|
| `Dockerfile.postgres` | Builds a Postgres image pre-loaded with the schema |
| `pg_setup.sql` | DDL — creates all metadata tables and indexes on first startup |
| `metadata_writer.py` | Python writer used by `gcp-file-load-tester`; writes configs, runs, and per-test rows |
| `requirements.txt` | Python dependencies (`psycopg2-binary`) |

---

## Database Details

| Setting | Value |
|---------|-------|
| Host (Docker Compose) | `validation-postgres` |
| Host (local) | `localhost` |
| Port | `5433` |
| Database | `validation_db` |
| User | `validator` |
| Password | `validator` |

---

## Starting Postgres

### Via Docker Compose (recommended)

```bash
# From the project root (my-git-docker/)
docker compose up --build
```

This automatically runs `pg_setup.sql` on first startup.

### Standalone Docker

```bash
cd repo/app/metadata
docker build -f Dockerfile.postgres -t validation-postgres .
docker run -d \
  --name validation-postgres \
  -p 5433:5433 \
  -e POSTGRES_DB=validation_db \
  -e POSTGRES_USER=validator \
  -e POSTGRES_PASSWORD=validator \
  validation-postgres
```

### Verify

```bash
psql -h localhost -p 5433 -U validator -d validation_db -c "\dt"
```

Expected tables: `validation_configs`, `validation_runs`, `validation_tests`,
`cross_db_validation_configs`, `cross_db_validation_runs`, `cross_db_validation_tests`.

---

## Schema — GCP File Load Tester

### `validation_configs`

One row per unique validation configuration (upserted — safe to call repeatedly).

| Column | Type | Description |
|--------|------|-------------|
| `config_id` | TEXT PK | Stable UUID derived from config content hash |
| `config_name` | TEXT | Human-readable name (from registry or auto-generated) |
| `project_id` | TEXT | GCP project |
| `dataset` | TEXT | BigQuery dataset |
| `table_name` | TEXT | BigQuery table |
| `file_path` | TEXT | Source file path or GCS URI |
| `primary_keys` | TEXT[] | Primary key columns |
| `partition_enabled` | BOOLEAN | Whether partition validation is active |
| `validation_layers` | JSONB | Map of layer name → enabled boolean |
| `aggregate_columns` | JSONB | Aggregate validation column specs |
| `config_yaml` | TEXT | Full config serialised as YAML |
| `is_active` | BOOLEAN | Soft-delete flag |
| `created_at` | TIMESTAMP | Row creation time |
| `updated_at` | TIMESTAMP | Last upsert time |

### `validation_runs`

One row per validation execution.

| Column | Type | Description |
|--------|------|-------------|
| `run_id` | TEXT PK | UUID from `validation_runner` |
| `config_id` | TEXT FK | References `validation_configs.config_id` |
| `overall_status` | TEXT | `PASS` / `FAIL` / `ERROR` / `WARN` |
| `total_tests` | BIGINT | Total test count |
| `passed_tests` | BIGINT | Tests that passed |
| `failed_tests` | BIGINT | Tests that failed |
| `error_tests` | BIGINT | Tests that errored |
| `total_execution_time_ms` | DOUBLE PRECISION | Wall-clock time |
| `run_timestamp` | TIMESTAMP | When the run started |

### `validation_tests`

One row per individual test result within a run.

| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGSERIAL PK | Auto-increment |
| `run_id` | TEXT FK | References `validation_runs.run_id` |
| `test_name` | TEXT | Validator layer name |
| `status` | TEXT | `PASS` / `FAIL` / `ERROR` / `WARN` / `SKIPPED` |
| `expected` | TEXT | Expected value (stringified) |
| `actual` | TEXT | Actual value (stringified) |
| `execution_time_ms` | DOUBLE PRECISION | Test execution time |
| `details` | JSONB | Structured detail payload from the validator |

---

## Schema — Cross-DB Validation

Six analogous tables (`cross_db_validation_configs`, `cross_db_validation_runs`,
`cross_db_validation_tests`) follow the same pattern for the
`repo/app/suites/cross_db_validation` suite. See `pg_setup.sql` Section 2 for
full column definitions.

---

## `metadata_writer.py`

Python class used by `gcp-file-load-tester/api_server.py` and
`backfill_runs.py` to write metadata to Postgres.

### Public methods

| Method | Description |
|--------|-------------|
| `write_config(config, config_path, config_name)` | Upserts a row into `validation_configs`. Returns the resolved `config_id`. |
| `write_run(config, output, config_id, config_name)` | Inserts a row into `validation_runs`. |
| `write_tests(config, output)` | Batch-inserts rows into `validation_tests`. |

### Connection settings

Reads from environment variables (with fallbacks):

| Env var | Default |
|---------|---------|
| `METADATA_PG_HOST` | `localhost` |
| `METADATA_PG_PORT` | `5433` |
| `METADATA_PG_DB` | `validation_db` |
| `METADATA_PG_USER` | `validator` |
| `METADATA_PG_PASSWORD` | `validator` |

---

## Backfilling Historic Runs

If validation runs were executed before the Postgres metadata writer was active,
use the backfill script to reconcile `runs_cache.json` with Postgres:

```bash
cd repo/app/suites/gcp-file-load-tester
python3 backfill_runs.py
# or
make backfill
```

The script is idempotent — runs already in Postgres are skipped automatically.