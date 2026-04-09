# GCP File Load Tester — BigQuery Data Validation Framework

Validates data loaded into BigQuery against source files, running up to 10 validation layers.

---

## Quick Start

```bash
cd repo/app/suites/gcp-file-load-tester

# 1. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env — set GOOGLE_APPLICATION_CREDENTIALS and other values

# 4. Start the API server
python api_server.py --port 8000
```

---

## Postgres Metadata Store Setup (REQUIRED)

Validation configs and run results are written to a PostgreSQL database.
The easiest way to run it is via Docker Compose (from the project root):

```bash
# From my-git-docker/ (project root)
docker compose up --build
```

This starts two containers:
- **validation-postgres** — PostgreSQL on port 5433, with all three metadata tables
  created automatically by `repo/app/metadata/pg_setup.sql` on first startup.
- **gitbox** — Development/git environment with GCP credentials mounted.

### Running Postgres standalone (without Docker Compose)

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

### Verify tables were created

```bash
psql -h localhost -p 5433 -U validator -d validation_db \
  -c "\dt"
```

Expected tables: `validation_configs`, `validation_runs`, `validation_tests`
(plus the cross-DB tables from Section 2 of `pg_setup.sql`).

---

## Authentication

The API server needs GCP credentials to query BigQuery.

### Using a Service Account Key File

```bash
# Set the env var to point at the key file
export GOOGLE_APPLICATION_CREDENTIALS=/Users/balakumar/Work/apps/myapps/my-git-docker/terraform-key.json

# Or add it to .env:
echo 'GOOGLE_APPLICATION_CREDENTIALS=/Users/balakumar/Work/apps/myapps/my-git-docker/terraform-key.json' >> .env
```

### Skip Postgres Metadata Writes (local dev without Postgres)

```bash
python api_server.py --no-metadata
```

This skips all Postgres metadata writes — validations still run and results are saved locally in `saved_configs/runs_cache.json`.

---

## Starting the API Server

```bash
# Recommended: load .env, then start
cd repo/app/suites/gcp-file-load-tester
set -a && source .env && set +a
python api_server.py --port 8000
```

Server starts at `http://localhost:8000`.

---

## Backfilling Historic Runs into Postgres

If validation runs were executed before the Postgres integration was active
(or while the API server was started with `--no-metadata`), their results will
exist in `saved_configs/runs_cache.json` but not in Postgres.

Run the backfill script to reconcile:

```bash
cd repo/app/suites/gcp-file-load-tester
python3 backfill_runs.py
```

The script:
- Reads all runs from `runs_cache.json`
- Skips runs already present in Postgres (`ON CONFLICT DO NOTHING` semantics)
- Matches each run to a registry config entry by dataset/table/timestamp
- Writes `validation_configs`, `validation_runs`, and `validation_tests` rows
- Prints a summary of written / skipped / error counts

Or via Makefile:

```bash
make backfill
```

---

## Debugging Notes

### Issue: Configs and validation results not saved to Postgres

**Root Causes Found:**

#### 1. Postgres container not running
The `validation-postgres` container must be up before the API server starts.

**Fix:** Run `docker compose up --build` from the project root, or start the Postgres container manually (see above).

#### 2. Wrong host/port in `.env`
By default the API server connects to `localhost:5433`. Inside Docker Compose, use `validation-postgres:5433`.

**Fix:** Set `METADATA_PG_HOST` and `METADATA_PG_PORT` in your `.env` file.

#### 3. `run_id` inconsistency (historical)
`api_server.py` previously generated its own short `run_id` while `validation_runner.py` independently generated a full UUID. The two IDs diverged.

**Fix:** `api_server.py` now uses the `run_id` from `validation_runner`'s output as the single source of truth.

#### 4. `write_config` not called before `write_run` (historical)
When `/run-validation` was called without a prior `/configs` save, no row existed in `validation_configs` for that config.

**Fix:** `_try_write_run_pg()` now calls `writer.write_config()` first (upsert — safe to call repeatedly), then `write_run` and `write_tests`.

#### 5. GCP credentials not configured
`GOOGLE_APPLICATION_CREDENTIALS` was not set, causing the BigQuery client to fail during validation queries.

**Fix:** Document the credential setup (above). Use `--no-metadata` flag during local dev without GCP access.

#### 6. Historic runs missing from Postgres (pre-integration backlog)
Runs that were executed before the Postgres metadata writer was activated are stored only in `runs_cache.json` and do not appear in `validation_runs`.

**Fix:** Run the backfill script:
```bash
python3 backfill_runs.py
```
See the [Backfilling Historic Runs](#backfilling-historic-runs-into-postgres) section above for details.

---

## Postgres Metadata Tables Schema

| Table | Purpose |
|---|---|
| `validation_configs` | One row per unique config (upserted via INSERT ON CONFLICT) |
| `validation_runs` | One row per validation execution |
| `validation_tests` | One row per individual test result |

See `repo/app/metadata/pg_setup.sql` for full column definitions.

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/configs` | List all saved configs |
| GET | `/configs/<id>` | Get a config by ID |
| POST | `/configs` | Save a new config |
| PUT | `/configs/<id>` | Update an existing config |
| DELETE | `/configs/<id>` | Delete a config |
| POST | `/run-validation` | Run validation and get results |
| GET | `/runs` | List all past runs |
| GET | `/runs/<run_id>` | Get a specific run result |

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS` | — | Path to GCP service account JSON key |
| `GOOGLE_CLOUD_PROJECT` | — | GCP project ID |
| `METADATA_PG_HOST` | `localhost` | Postgres host (use `validation-postgres` inside Docker Compose) |
| `METADATA_PG_PORT` | `5433` | Postgres port |
| `METADATA_PG_DB` | `validation_db` | Postgres database name |
| `METADATA_PG_USER` | `validator` | Postgres user |
| `METADATA_PG_PASSWORD` | `validator` | Postgres password |
| `LOG_LEVEL` | `INFO` | Logging verbosity |