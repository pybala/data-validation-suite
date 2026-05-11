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
  suite_type TEXT DEFAULT 'gcp_file_load'::text NULL,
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
  blocks JSONB DEFAULT '[]'::jsonb NULL,  -- for storing canvas UI block metadata
  is_active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP,
  CONSTRAINT validation_configs_pkey PRIMARY KEY (config_id)
);


CREATE TABLE IF NOT EXISTS validation_runs (
  run_id TEXT PRIMARY KEY,
  config_id TEXT,
  config_name TEXT,
  suite_type TEXT DEFAULT 'gcp_file_load'::text NULL,
  status TEXT DEFAULT 'completed'::text NULL,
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
  started_at TIMESTAMP,
  completed_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  total_checks BIGINT DEFAULT 0,
  passed_checks BIGINT DEFAULT 0,
  failed_checks BIGINT DEFAULT 0,
  result_json JSONB,
  results_summary JSONB DEFAULT '[]'::jsonb NULL,
  CONSTRAINT validation_runs_pkey PRIMARY KEY (run_id)
);
