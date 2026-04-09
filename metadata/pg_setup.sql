-- =============================================================================
-- pg_setup.sql
-- ------------
-- DDL to create the validation metadata tables in PostgreSQL.
--
-- This script is executed automatically on first container start when placed
-- in /docker-entrypoint-initdb.d/ inside the Postgres container.
--
-- To run manually against a running Postgres instance:
--   psql -h localhost -p 5433 -U validator -d validation_db -f pg_setup.sql
--
-- Sections:
--   1. GCP File Load Tester validation metadata
--   2. Cross-DB validation metadata
-- =============================================================================


-- =============================================================================
-- Section 1 — GCP File Load Tester validation metadata
-- (gcp-file-load-tester / BigQuery ↔ file validation)
-- =============================================================================

CREATE TABLE IF NOT EXISTS validation_configs (
  config_id TEXT PRIMARY KEY,
  config_name TEXT NOT NULL,
  project_id TEXT,
  dataset TEXT,
  table_name TEXT,
  file_path TEXT,
  primary_keys TEXT[],
  partition_enabled BOOLEAN,
  partition_column TEXT,
  partition_type TEXT,
  random_sample_size BIGINT,
  validation_layers JSONB,
  aggregate_columns JSONB,
  distribution_columns TEXT[],
  null_check_columns TEXT[],
  column_checksum_columns TEXT[],
  config_yaml TEXT,
  is_active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP
);


CREATE TABLE IF NOT EXISTS validation_runs (
  run_id TEXT PRIMARY KEY,
  config_id TEXT,
  config_name TEXT,
  project_id TEXT,
  dataset TEXT,
  table_name TEXT,
  file_path TEXT,
  gcs_result_path TEXT,
  overall_status TEXT,
  total_tests BIGINT,
  passed_tests BIGINT,
  failed_tests BIGINT,
  error_tests BIGINT,
  warned_tests BIGINT,
  skipped_tests BIGINT,
  total_execution_time_ms DOUBLE PRECISION,
  run_timestamp TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_config
    FOREIGN KEY (config_id)
    REFERENCES validation_configs(config_id)
);


CREATE TABLE IF NOT EXISTS validation_tests (
  id BIGSERIAL PRIMARY KEY,
  run_id TEXT NOT NULL,
  test_name TEXT,
  status TEXT,
  expected TEXT,
  actual TEXT,
  execution_time_ms DOUBLE PRECISION,
  details JSONB,
  dataset TEXT,
  table_name TEXT,
  run_timestamp TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_run
    FOREIGN KEY (run_id)
    REFERENCES validation_runs(run_id)
);


-- =============================================================================
-- Section 2 — Cross-DB validation metadata
-- (cross_db_validation / source ↔ target comparison runs)
-- =============================================================================

CREATE TABLE IF NOT EXISTS cross_db_validation_configs (
  config_id         TEXT PRIMARY KEY,
  config_name       TEXT,
  source_type       TEXT,              -- bigquery | snowflake | postgres | …
  source_db         TEXT,
  source_schema     TEXT,
  source_table      TEXT,
  target_type       TEXT,
  target_db         TEXT,
  target_schema     TEXT,
  target_table      TEXT,
  primary_keys      TEXT[],
  validation_layers JSONB,
  config_yaml       TEXT,
  is_active         BOOLEAN DEFAULT TRUE,
  created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at        TIMESTAMP
);


CREATE TABLE IF NOT EXISTS cross_db_validation_runs (
  run_id                  TEXT PRIMARY KEY,
  config_id               TEXT,
  config_name             TEXT,
  source_type             TEXT,
  source_table            TEXT,
  target_type             TEXT,
  target_table            TEXT,
  overall_status          TEXT,
  total_tests             BIGINT,
  passed_tests            BIGINT,
  failed_tests            BIGINT,
  error_tests             BIGINT,
  warned_tests            BIGINT,
  skipped_tests           BIGINT,
  total_execution_time_ms DOUBLE PRECISION,
  run_timestamp           TIMESTAMP,
  created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_cross_db_config
    FOREIGN KEY (config_id)
    REFERENCES cross_db_validation_configs(config_id)
);


CREATE TABLE IF NOT EXISTS cross_db_validation_tests (
  id                BIGSERIAL PRIMARY KEY,
  run_id            TEXT NOT NULL,
  test_name         TEXT,
  status            TEXT,
  expected          TEXT,
  actual            TEXT,
  execution_time_ms DOUBLE PRECISION,
  details           JSONB,
  source_table      TEXT,
  target_table      TEXT,
  run_timestamp     TIMESTAMP,
  created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_cross_db_run
    FOREIGN KEY (run_id)
    REFERENCES cross_db_validation_runs(run_id)
);

-- Indexes for cross_db_validation_runs
CREATE INDEX IF NOT EXISTS idx_cross_db_runs_config_id
  ON cross_db_validation_runs (config_id);
CREATE INDEX IF NOT EXISTS idx_cross_db_runs_run_timestamp
  ON cross_db_validation_runs (run_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_cross_db_runs_overall_status
  ON cross_db_validation_runs (overall_status);

-- Indexes for cross_db_validation_tests
CREATE INDEX IF NOT EXISTS idx_cross_db_tests_run_id
  ON cross_db_validation_tests (run_id);
CREATE INDEX IF NOT EXISTS idx_cross_db_tests_status
  ON cross_db_validation_tests (status);
CREATE INDEX IF NOT EXISTS idx_cross_db_tests_test_name
  ON cross_db_validation_tests (test_name);
CREATE INDEX IF NOT EXISTS idx_cross_db_tests_run_timestamp
  ON cross_db_validation_tests (run_timestamp DESC);
