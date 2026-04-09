-- =============================================================================
-- pg_migration_001.sql
-- --------------------
-- Adds suite_type and blocks columns to validation_configs so the unified
-- api_server can distinguish GCP vs Cross-DB configs and store canvas blocks.
-- Also adds suite_type to validation_runs.
--
-- Safe to run multiple times (uses IF NOT EXISTS / DO $$ pattern).
--
-- Run manually:
--   psql -h localhost -p 5433 -U validator -d validation_db -f pg_migration_001.sql
-- =============================================================================

-- Add suite_type to validation_configs
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_configs' AND column_name='suite_type'
    ) THEN
        ALTER TABLE validation_configs ADD COLUMN suite_type TEXT DEFAULT 'gcp_file_load';
    END IF;
END $$;

-- Add blocks (canvas UI blocks) to validation_configs
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_configs' AND column_name='blocks'
    ) THEN
        ALTER TABLE validation_configs ADD COLUMN blocks JSONB DEFAULT '[]';
    END IF;
END $$;

-- Add suite_type to validation_runs
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='suite_type'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN suite_type TEXT DEFAULT 'gcp_file_load';
    END IF;
END $$;

-- Add full result JSON to validation_runs so the UI can retrieve complete run data
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='result_json'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN result_json JSONB;
    END IF;
END $$;

-- Add completed_at to validation_runs (for UI display)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='completed_at'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN completed_at TIMESTAMP;
    END IF;
END $$;

-- Add status (unified status text used by the new api_server)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='status'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN status TEXT DEFAULT 'completed';
    END IF;
END $$;

-- Add started_at (alias-style column; run_timestamp already exists but may not be populated)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='started_at'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN started_at TIMESTAMP;
    END IF;
END $$;

-- Add total_checks / passed_checks / failed_checks used by the unified api_server
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='total_checks'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN total_checks BIGINT DEFAULT 0;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='passed_checks'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN passed_checks BIGINT DEFAULT 0;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='failed_checks'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN failed_checks BIGINT DEFAULT 0;
    END IF;
END $$;

-- Add results_summary JSONB to store full per-test results for the UI
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='validation_runs' AND column_name='results_summary'
    ) THEN
        ALTER TABLE validation_runs ADD COLUMN results_summary JSONB DEFAULT '[]';
    END IF;
END $$;

-- Drop the FK constraint on validation_runs.config_id so runs can be saved
-- even when the config_id is a transient/provisional value.
ALTER TABLE validation_runs DROP CONSTRAINT IF EXISTS fk_config;
