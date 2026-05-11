# Data Validation Platform

A GCP-based data validation platform that provides two backend validation suites, a unified REST API, and a React/TypeScript web UI. It validates data loaded into BigQuery from files and compares data across BigQuery and Snowflake.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Directory Structure](#directory-structure)
- [Technology Stack](#technology-stack)
- [Backend: API Server](#backend-api-server)
  - [Endpoints Reference](#endpoints-reference)
  - [Validation Run Flow](#validation-run-flow)
  - [Output Schema](#output-schema)
- [Suite 1: GCP File Load Tester](#suite-1-gcp-file-load-tester)
  - [How It Works](#how-it-works-gcp)
  - [Validation Layers](#validation-layers)
  - [Configuration](#configuration-gcp)
  - [Running CLI](#running-cli-gcp)
- [Suite 2: Cross-DB Validation](#suite-2-cross-db-validation)
  - [How It Works](#how-it-works-cross-db)
  - [Validation Categories](#validation-categories)
  - [Configuration](#configuration-cross-db)
  - [Running CLI](#running-cli-cross-db)
- [Frontend: data-validator-ui](#frontend-data-validator-ui)
  - [Pages](#pages)
  - [State Management](#state-management)
  - [API Integration](#api-integration)
  - [Running the UI](#running-the-ui)
- [Metadata Store (PostgreSQL)](#metadata-store-postgresql)
  - [Schema](#schema)
  - [Setting Up PostgreSQL](#setting-up-postgresql)
- [Environment Variables](#environment-variables)
- [Running Locally (Full Stack)](#running-locally-full-stack)
- [Exit Codes and Status Values](#exit-codes-and-status-values)
- [Key Conventions](#key-conventions)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Browser / UI Client                          │
│                  data-validator-ui  (React + Vite)                  │
│   LandingPage → ConfigBuilderPage → Run → ResultsPage               │
└────────────────────────────┬────────────────────────────────────────┘
                             │  HTTP (port 5173 dev / 4173 preview)
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│              api_server.py  (Flask, port 8000)                      │
│                                                                     │
│  /configs  /generic-configs  /run-validation  /run-suite-validation │
│  /runs  /health                                                     │
│                          │                                          │
│          ┌───────────────┴───────────────┐                          │
│          ▼                               ▼                          │
│   suites/gcp-file-load-tester     suites/cross_db_validation        │
│   (subprocess: main.py)           (subprocess: main.py)             │
└──────────┬────────────────────────────────┬─────────────────────────┘
           │                                │
           ▼                                ▼
   ┌───────────────┐               ┌────────────────────┐
   │  Google       │               │  BigQuery ←→       │
   │  BigQuery     │               │  Snowflake         │
   │  + GCS File   │               │  (read-only)       │
   └───────────────┘               └────────────────────┘
           │                                │
           └──────────────┬─────────────────┘
                          ▼
               ┌─────────────────────┐
               │  PostgreSQL         │
               │  (metadata/runs)    │
               │  port 5433          │
               └─────────────────────┘
```

The API server spawns each validation suite as a **subprocess** (`python main.py --config <tmp.yaml> --no-metadata`). The suite writes its JSON result to stdout; the API server reads it, stores it in PostgreSQL, and returns a `run_id` to the UI.

---

## Directory Structure

```
repo/app/
├── api_server.py                        # Unified Flask REST API (port 8000)
├── .env                                 # Environment variables (not committed)
├── .gitignore
│
├── data-validator-ui/                   # React + TypeScript frontend
│   ├── index.html
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx                      # Router root (React Router v6)
│       ├── main.tsx                     # Vite entry point
│       ├── suiteRegistry.ts             # Suite definitions registry
│       ├── pages/
│       │   ├── LandingPage.tsx          # Suite selector + run history
│       │   ├── ConfigBuilderPage.tsx    # GCP file-load config builder
│       │   ├── CrossDBConfigBuilderPage.tsx  # Cross-DB config builder
│       │   └── ResultsPage.tsx          # Validation results viewer
│       ├── components/
│       │   ├── canvas/
│       │   │   ├── BlockCanvas.tsx      # Drag-and-drop block canvas (GCP)
│       │   │   └── CrossDBBlockCanvas.tsx  # Block canvas (Cross-DB)
│       │   ├── properties/
│       │   │   ├── BlockPropertiesPanel.tsx     # Properties panel (GCP)
│       │   │   └── CrossDBPropertiesPanel.tsx   # Properties panel (Cross-DB)
│       │   └── toolbar/
│       │       ├── BlockToolbar.tsx     # Toolbar (GCP)
│       │       └── CrossDBToolbar.tsx   # Toolbar (Cross-DB)
│       ├── services/
│       │   └── api.ts                   # All API calls to api_server.py
│       ├── store/
│       │   ├── validationStore.ts       # Zustand store (GCP suite state)
│       │   └── crossDbStore.ts          # Zustand store (Cross-DB suite state)
│       └── utils/
│           ├── yamlConverter.ts         # GCP config → YAML conversion
│           └── crossDbYamlConverter.ts  # Cross-DB config → YAML conversion
│
├── metadata/                            # PostgreSQL metadata infrastructure
│   ├── Dockerfile.postgres              # Custom Postgres Docker image
│   ├── pg_setup.sql                     # DDL: creates tables
│   ├── pg_migration_001.sql             # Schema migrations
│   ├── metadata_writer.py               # Shared metadata writer (BigQuery)
│   └── requirements.txt
│
└── suites/
    ├── gcp-file-load-tester/            # Suite 1: File vs BigQuery
    │   ├── main.py                      # CLI entry point
    │   ├── requirements.txt
    │   ├── config/
    │   │   ├── validation_config.yaml           # Active config
    │   │   └── validation_config_reference.yaml # Full reference config
    │   ├── core/
    │   │   ├── bigquery_client.py       # BQ connection + queries
    │   │   ├── config_loader.py         # YAML config parsing
    │   │   ├── file_reader.py           # CSV/JSON/Parquet reader
    │   │   └── metadata_writer.py       # Run result persistence
    │   ├── engine/
    │   │   ├── validation_runner.py     # Orchestrates 17 layers
    │   │   └── result_formatter.py      # Formats output JSON
    │   ├── validators/                  # One module per validator
    │   │   ├── aggregate_validator.py
    │   │   ├── column_checksum_validator.py
    │   │   ├── datatype_validator.py
    │   │   ├── distribution_validator.py
    │   │   ├── duplicate_row_validator.py
    │   │   ├── enum_validator.py
    │   │   ├── hash_validator.py
    │   │   ├── json_schema_validator.py
    │   │   ├── metadata_validator.py
    │   │   ├── non_negative_validator.py
    │   │   └── null_validator.py
    │   └── tests/                       # Sample test datasets
    │       ├── test1/
    │       ├── test2_nested/
    │       ├── test3_complex_csv/
    │       ├── test4_simple_csv/
    │       └── test5_all_cases_json/
    │
    └── cross_db_validation/             # Suite 2: BigQuery vs Snowflake
        ├── main.py                      # CLI entry point
        ├── requirements.txt
        ├── config/
        │   └── validation_config.yaml   # Active config
        ├── connectors/
        │   ├── base.py                  # Abstract connector interface
        │   ├── bigquery.py              # BigQuery connector
        │   └── snowflake.py             # Snowflake connector
        ├── core/
        │   ├── config_loader.py         # YAML config parsing
        │   ├── metadata_writer.py       # Run result persistence
        │   └── result_model.py          # Validation result dataclass
        ├── engine/
        │   ├── validation_runner.py     # Orchestrates all layers
        │   ├── result_formatter.py      # Formats output JSON
        │   └── _runner_summary.py       # Summary computation
        └── validators/                  # 18 validator modules
            ├── schema_validators.py
            ├── row_count_validators.py
            ├── primary_key_validators.py
            ├── hash_validators.py
            ├── delta_validators.py
            ├── aggregate_validators.py
            ├── distribution_validators.py
            ├── null_validators.py
            ├── range_validators.py
            ├── string_validators.py
            ├── enum_validators.py
            ├── json_validators.py
            ├── time_validators.py
            ├── incremental_validators.py
            ├── sampling_validators.py
            ├── row_level_validators.py
            ├── business_logic_validators.py
            └── aggregate_validators.py
```

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | React 18, TypeScript, Vite, Material UI (MUI), @dnd-kit (drag-and-drop), @monaco-editor/react, @tanstack/react-table, zustand 5, react-router-dom 6 |
| **Backend API** | Python 3.x, Flask, flask-cors |
| **GCP Suite** | google-cloud-bigquery, pandas, PyYAML, pyarrow |
| **Cross-DB Suite** | google-cloud-bigquery, snowflake-connector-python, pandas, PyYAML |
| **Metadata Store** | PostgreSQL (port 5433), psycopg2 |
| **Config Format** | YAML |
| **Cloud** | Google Cloud Platform (BigQuery, GCS), Snowflake |

---

## Backend: API Server

**File:** `api_server.py`  
**Framework:** Flask  
**Default Port:** `8000`

The API server is the central hub of the platform. It:

1. Stores and retrieves validation configurations from PostgreSQL.
2. Accepts run requests from the UI.
3. Serialises the active config to a temporary YAML file.
4. Spawns the relevant suite's `main.py` as a subprocess.
5. Parses the JSON output from stdout.
6. Persists run results in PostgreSQL.
7. Returns the `run_id` to the UI.

### Starting the API Server

```bash
cd repo/app
source .venv/bin/activate
set -a && source .env && set +a

# Default (port 8000)
python api_server.py

# Custom options
python api_server.py --host 0.0.0.0 --port 8000 --debug

# Skip PostgreSQL metadata (in-memory only, results not persisted)
python api_server.py --no-metadata
```

### Endpoints Reference

#### Health

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Returns `{"status": "ok", "version": "2.0"}` |

#### GCP File Load Configs (`suite_type = gcp_file_load`)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/configs` | List all GCP suite configs |
| `POST` | `/configs` | Create or update a GCP config |
| `GET` | `/configs/<config_id>` | Fetch a single GCP config |
| `PUT` | `/configs/<config_id>` | Update a GCP config |
| `DELETE` | `/configs/<config_id>` | Soft-delete a GCP config |

#### Generic Configs (all suites)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/generic-configs?suite_type=<type>` | List configs by suite type |
| `POST` | `/generic-configs` | Create or update any suite config |
| `GET` | `/generic-configs/<config_id>` | Fetch a config |
| `PUT` | `/generic-configs/<config_id>` | Update a config |
| `DELETE` | `/generic-configs/<config_id>` | Soft-delete a config |

#### Running Validations

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/run-suite-validation` | Run any suite by `config_id` |
| `POST` | `/run-validation` | Run GCP suite (backward-compatible, accepts inline `config`) |

**`POST /run-suite-validation` body:**
```json
{
  "config_id": "uuid-of-saved-config",
  "suite_type": "gcp_file_load"
}
```

**`POST /run-validation` body (GCP inline):**
```json
{
  "config": { "project": "...", "dataset": "...", "table": "...", ... },
  "config_id": "optional-hint"
}
```

#### Run Results

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/runs` | List runs (supports `?suite_type=`, `?config_id=`, `?limit=`) |
| `GET` | `/runs/<run_id>` | Get a single run result |
| `GET` | `/generic-runs/<run_id>` | Alias for `/runs/<run_id>` |

### Validation Run Flow

```
UI                    api_server.py              suite/main.py           PostgreSQL
 │                          │                         │                       │
 │  POST /run-suite-        │                         │                       │
 │  validation {config_id}  │                         │                       │
 │─────────────────────────►│                         │                       │
 │                          │  SELECT config from PG  │                       │
 │                          │────────────────────────────────────────────────►│
 │                          │◄────────────────────────────────────────────────│
 │                          │  Write config to /tmp/val_XXXXX.yaml            │
 │                          │  spawn subprocess ──────►│                      │
 │                          │                         │ validate()             │
 │                          │                         │ print(json.dumps(out)) │
 │                          │◄── stdout (JSON) ───────│                       │
 │                          │  parse + normalise       │                       │
 │                          │  INSERT validation_runs ──────────────────────►│
 │                          │◄──────────────────────────────────────────────── │
 │◄─── {"run_id": "..."} ───│                         │                       │
 │                          │                         │                       │
 │  GET /runs/{run_id}      │                         │                       │
 │─────────────────────────►│                         │                       │
 │                          │ SELECT from validation_runs ───────────────────►│
 │◄─── full run result ─────│◄────────────────────────────────────────────────│
```

### Output Schema

Every validation suite produces a JSON object on stdout. The API server reads the `overall_status` key (never `status`):

```json
{
  "run_id": "gcp_file_load-run-abc123",
  "dataset": "my_dataset",
  "table": "my_table",
  "file_path": "/path/to/file.csv",
  "timestamp": "2026-05-08T10:00:00+00:00",
  "overall_status": "PASS",
  "total_execution_time_ms": 4200,
  "summary": {
    "total": 17,
    "passed": 16,
    "failed": 0,
    "errors": 0,
    "warned": 1,
    "skipped": 0
  },
  "results": [
    {
      "test_name": "row_count_validation",
      "status": "PASS",
      "expected": "10000",
      "actual": "10000",
      "execution_time_ms": 120,
      "details": null,
      "message": null
    }
  ]
}
```

---

## Suite 1: GCP File Load Tester

**Directory:** `suites/gcp-file-load-tester/`  
**Purpose:** Validates that a file (CSV, JSON, Parquet) was loaded correctly into a BigQuery table.

### How It Works (GCP)

1. **Config is loaded** from YAML (`core/config_loader.py`).
2. **File is read** from local disk or GCS (`core/file_reader.py`), supporting CSV, newline-delimited JSON, and Parquet.
3. **BigQuery client** connects to the target project/dataset/table (`core/bigquery_client.py`).
4. **Validation runner** (`engine/validation_runner.py`) orchestrates 17 sequential validation layers, executing each enabled validator.
5. **Result formatter** (`engine/result_formatter.py`) produces the final JSON output with `overall_status`.
6. **Exit codes:** `0` = PASS, `1` = FAIL or WARN, `2` = ERROR.

### Validation Layers

The GCP suite runs up to 17 validation layers (numbered `[1/8]` through `[17/17]` in logs — the first 7 use legacy `of 8` numbering):

| Layer | Name | Description |
|-------|------|-------------|
| 1 | **Metadata Validation** | Checks BQ table exists, schema field counts, file format |
| 2 | **Schema Validation** | Compares column names and order between file and BQ table |
| 3 | **Data Type Validation** | Validates column type compatibility (file ↔ BQ) |
| 4 | **Row Count Validation** | Asserts file row count equals BQ table row count |
| 5 | **Null Value Validation** | Checks nullable columns for unexpected nulls |
| 6 | **Non-Negative Validation** | Validates numeric columns contain no negative values |
| 7 | **Duplicate Row Validation** | Checks for duplicate rows by primary key |
| 8 | **Hash Validation** | Row-level SHA-256 + MD5 aggregate hash comparison (file vs BQ) |
| 9 | **Enum Validation** | Validates categorical columns against allowed value sets |
| 10 | **Aggregate Validation** | Compares SUM/AVG/MIN/MAX for numeric columns |
| 11 | **Distribution Validation** | Compares value distribution across categories |
| 12 | **Column Checksum Validation** | Per-column checksum comparison |
| 13 | **JSON Schema Validation** | Validates JSON-type columns against a schema |
| 14 | **Random Sampling Validation** | Spot-checks N random rows field-by-field |
| 15 | **Partition Row Count Validation** | Row count per partition value |
| 16 | **Aggregate by Group Validation** | GROUP BY aggregates comparison |
| 17 | **Column-Level Statistics** | Extended statistics (stddev, percentiles) |

> **Hash algorithm:** Both Python and BigQuery sides use SHA-256 per row combined with MD5 aggregate — `TO_HEX(MD5(STRING_AGG(TO_HEX(SHA256(TO_JSON_STRING(t))), ...)))`. Python's built-in `hash()` is NOT used (it is non-deterministic).

### Configuration (GCP)

```yaml
# suites/gcp-file-load-tester/config/validation_config.yaml
project: my-gcp-project
dataset: my_dataset
table: my_table
file_path: /path/to/data.csv          # or gs://bucket/path/file.csv

primary_keys:
  - id

partition:
  enabled: false
  column: date_col
  type: DATE

random_sample_size: 100

aggregate_columns:
  - amount
  - quantity

null_check_columns:
  - email
  - phone

column_checksum_columns:
  - name
  - status

validation_layers:
  metadata_validation: true
  schema_validation: true
  datatype_validation: true
  row_count_validation: true
  null_validation: true
  non_negative_validation: false
  duplicate_row_validation: true
  hash_validation: true
  enum_validation: false
  aggregate_validation: true
  distribution_validation: false
  column_checksum_validation: false
  json_schema_validation: false
  random_sampling_validation: true
  partition_row_count_validation: false
  grouped_aggregate_validation: false
  column_statistics_validation: false
```

### Running CLI (GCP)

```bash
cd repo/app/suites/gcp-file-load-tester
source .venv/bin/activate
set -a && source ../../.env && set +a

python main.py --config config/validation_config.yaml

# Skip metadata write
python main.py --config config/validation_config.yaml --no-metadata
```

**Exit codes:**

| Code | Meaning |
|------|---------|
| `0` | All enabled validations PASSED |
| `1` | One or more validations FAILED or WARNED |
| `2` | Unhandled exception or `overall_status == "ERROR"` |

---

## Suite 2: Cross-DB Validation

**Directory:** `suites/cross_db_validation/`  
**Purpose:** Compares data between a BigQuery source table and a Snowflake target table across 50+ configurable validation layers.

### How It Works (Cross-DB)

1. **Config is loaded** from YAML (`core/config_loader.py`), defining source (BigQuery) and target (Snowflake) connection details and which validation layers to enable.
2. **Connectors** (`connectors/bigquery.py`, `connectors/snowflake.py`) establish read-only connections to each database.
3. **Validation runner** (`engine/validation_runner.py`) iterates through all enabled layers, dispatching to the appropriate validator module.
4. **Result formatter** produces the final JSON output with `overall_status`.
5. The runner emits per-test results with `PASS`, `FAIL`, `WARN`, `ERROR`, or `SKIPPED` status.

### Validation Categories

The cross-DB suite provides **50+ validation layers** grouped into categories:

#### Schema & Structure
| Layer | Description |
|-------|-------------|
| `schema_validation` | Column names, types, nullability match between BQ and Snowflake |
| `datatype_validation` | Fine-grained data type compatibility check |

#### Row Counts
| Layer | Description |
|-------|-------------|
| `row_count_validation` | Total row counts must match |
| `filtered_row_count_validation` | Row counts under a filter condition |
| `partition_row_count_validation` | Row counts per partition value |

#### Primary Keys
| Layer | Description |
|-------|-------------|
| `primary_key_uniqueness_source` | No duplicate PKs in source |
| `primary_key_uniqueness_target` | No duplicate PKs in target |
| `primary_key_null_check` | No null PKs in either system |
| `primary_key_match_between_systems` | PK sets are identical |

#### Row-Level Comparison
| Layer | Description |
|-------|-------------|
| `source_minus_target` | Rows in source not in target |
| `target_minus_source` | Rows in target not in source |
| `symmetric_difference` | Combined set difference |
| `missing_row_detection` | Identifies missing rows by PK |
| `full_outer_join_mismatch` | Full outer join to find all mismatches |
| `column_value_mismatch_count` | Count of column-level mismatches |
| `row_level_diff_sample` | Sample of differing rows with column diffs |

#### Hash Validation
| Layer | Description |
|-------|-------------|
| `table_hash_validation` | Full-table hash comparison |
| `column_hash_validation` | Per-column hash comparison |
| `partition_hash_validation` | Hash per partition value |

#### Aggregates
| Layer | Description |
|-------|-------------|
| `aggregate_validation` | SUM/AVG/MIN/MAX for numeric columns |
| `grouped_aggregate_validation` | Aggregates by group/dimension |
| `conditional_aggregate_validation` | Aggregates under a filter |

#### Sampling
| Layer | Description |
|-------|-------------|
| `random_sampling_validation` | Random N-row spot check |
| `stratified_sampling` | Stratified random sample by group |

#### Data Quality
| Layer | Description |
|-------|-------------|
| `null_validation` | Null counts per column |
| `null_ratio_validation` | Null percentage thresholds |
| `empty_string_validation` | Empty string counts |
| `range_validation` | Values within min/max bounds |
| `non_negative_validation` | No negative numeric values |
| `threshold_validation` | Custom numeric threshold checks |
| `regex_validation` | Column values match regex pattern |
| `length_validation` | String length within bounds |
| `trim_whitespace_validation` | Leading/trailing whitespace check |
| `case_sensitivity_validation` | Case consistency check |

#### Reference Data
| Layer | Description |
|-------|-------------|
| `enum_validation` | Values in allowed set |
| `reference_data_validation` | FK-style reference table check |

#### Complex Types
| Layer | Description |
|-------|-------------|
| `json_schema_validation` | JSON columns match schema |
| `array_length_validation` | Array column length bounds |
| `nested_field_validation` | Nested/struct field comparison |

#### Time & Date
| Layer | Description |
|-------|-------------|
| `timestamp_precision_validation` | Timestamp precision consistency |
| `timezone_alignment_validation` | Timezone handling alignment |
| `date_range_validation` | Date values within expected range |

#### Incremental / Watermark
| Layer | Description |
|-------|-------------|
| `incremental_row_count_validation` | Row counts in incremental windows |
| `watermark_validation` | Max watermark column value matches |
| `late_arrival_detection` | Detects late-arriving records |

#### Distribution & Statistics
| Layer | Description |
|-------|-------------|
| `column_distribution_validation` | Value distribution comparison |
| `percentile_validation` | Percentile value comparison |
| `histogram_validation` | Bucket distribution comparison |

#### Business Logic
| Layer | Description |
|-------|-------------|
| `derived_column_validation` | Computed/derived column consistency |
| `cross_column_validation` | Rules spanning multiple columns |
| `conditional_logic_validation` | Conditional business rules |

### Configuration (Cross-DB)

```yaml
# suites/cross_db_validation/config/validation_config.yaml
source_type: bigquery
source_project: my-gcp-project
source_dataset: my_dataset
source_table: my_table

target_type: snowflake
target_database: TEST_DB
target_schema: TEST_DEV
target_table: my_table

primary_keys:
  - id

validation_layers:
  schema_validation: true
  row_count_validation: true
  primary_key_uniqueness_source: true
  primary_key_uniqueness_target: true
  primary_key_null_check: true
  primary_key_match_between_systems: true
  source_minus_target: true
  target_minus_source: true
  table_hash_validation: true
  aggregate_validation: true
  null_validation: true
  # ... enable/disable any of the 50+ layers
```

### Running CLI (Cross-DB)

```bash
cd repo/app/suites/cross_db_validation
source .venv/bin/activate
set -a && source ../../.env && set +a

python main.py --config config/validation_config.yaml

# Skip metadata write
python main.py --config config/validation_config.yaml --no-metadata
```

---

## Frontend: data-validator-ui

**Directory:** `data-validator-ui/`  
**Framework:** React 18 + TypeScript + Vite  
**Proxied API:** `http://localhost:8000`

### Pages

#### LandingPage (`/`)

The home page of the application. It:

- Displays the two available validation suites (GCP File Load Tester, Cross-DB Validation) as suite cards.
- Shows a **run history table** (powered by `@tanstack/react-table`) listing recent validation runs with status, suite type, config name, timestamps, and pass/fail counts.
- Provides navigation to the appropriate Config Builder page for each suite.
- Allows clicking a run to view its full results.

#### ConfigBuilderPage (`/config-builder`)

The configuration builder for the **GCP File Load Tester** suite. Features:

- **Drag-and-drop block canvas** (using `@dnd-kit`) — validation layer blocks can be added, reordered, and removed.
- **Properties panel** — clicking a block opens a form to configure that layer's parameters (columns, thresholds, etc.).
- **Toolbar** — controls for adding blocks, saving config, and triggering a run.
- **YAML preview** — live preview of the generated YAML config using `@monaco-editor/react`.
- **Save config** — POSTs to `/configs`, storing in PostgreSQL.
- **Run validation** — POSTs to `/run-validation` or `/run-suite-validation`, then polls `/runs/<run_id>` for results.
- Configs are loaded from `/configs` on mount; existing configs can be selected and edited.

#### CrossDBConfigBuilderPage (`/cross-db-config-builder`)

The configuration builder for the **Cross-DB Validation** suite. Features:

- Same drag-and-drop + properties panel pattern as the GCP builder, adapted for cross-DB layers.
- Source (BigQuery) and target (Snowflake) connection fields.
- Layer selector covering all 50+ cross-DB validation layers.
- Saves to `/generic-configs` with `suite_type: cross_db_validation`.
- Runs via `/run-suite-validation`.

#### ResultsPage (`/results/:runId`)

Displays the full results of a completed validation run. Features:

- **Summary cards** — total, passed, failed, warned, skipped, and execution time.
- **Overall status badge** — PASS (green), FAIL (red), WARN (amber), ERROR (grey).
- **Results table** — expandable rows per validation layer showing test name, status, expected vs actual, execution time, and details/message.
- **Config snapshot** — the YAML config used for the run, rendered in the Monaco editor (read-only).
- Data is fetched from `GET /runs/<run_id>` or `GET /generic-runs/<run_id>`.

### State Management

The UI uses **Zustand 5** for client-side state:

| Store | File | Purpose |
|-------|------|---------|
| `validationStore` | `store/validationStore.ts` | GCP suite: active config, blocks, run state, results |
| `crossDbStore` | `store/crossDbStore.ts` | Cross-DB suite: active config, layer toggles, run state, results |

Both stores handle:
- Current configuration being built.
- List of saved configurations.
- Active run ID and polling status.
- Run history.

### API Integration

All backend calls are centralised in `services/api.ts`:

```typescript
// Config management
GET    /configs                          → listGcpConfigs()
POST   /configs                          → saveGcpConfig(config, blocks, name)
GET    /configs/:id                      → getGcpConfig(id)
PUT    /configs/:id                      → updateGcpConfig(id, config, blocks, name)
DELETE /configs/:id                      → deleteGcpConfig(id)

GET    /generic-configs?suite_type=...   → listGenericConfigs(suiteType)
POST   /generic-configs                  → saveGenericConfig(suiteType, config, blocks, name)
GET    /generic-configs/:id              → getGenericConfig(id)
PUT    /generic-configs/:id              → updateGenericConfig(id, ...)
DELETE /generic-configs/:id              → deleteGenericConfig(id)

// Running validations
POST   /run-validation                   → runGcpValidation(config, configId?)
POST   /run-suite-validation             → runSuiteValidation(configId, suiteType)

// Results
GET    /runs                             → listRuns(suiteType?, configId?, limit?)
GET    /runs/:runId                      → getRun(runId)
GET    /generic-runs/:runId              → getGenericRun(runId)
```

### Running the UI

```bash
cd repo/app/data-validator-ui
npm install

# Development server (default: http://localhost:5173)
npm run dev

# Production build
npm run build

# Preview production build
npm run preview

# TypeScript type check (no emit)
npm run typecheck
```

The Vite dev server is configured to proxy `/api` requests to `http://localhost:8000`. The API base URL is set in `vite.config.ts`.

---

## Metadata Store (PostgreSQL)

**Directory:** `metadata/`  
**Port:** `5433`  
**Database:** `validation_db`

PostgreSQL is the single source of truth for all configurations and run history. The API server connects using environment variables (`METADATA_PG_HOST`, `METADATA_PG_PORT`, `METADATA_PG_DB`, `METADATA_PG_USER`, `METADATA_PG_PASSWORD`).

### Schema

#### `validation_configs`

Stores saved validation configurations for both suites.

| Column | Type | Description |
|--------|------|-------------|
| `config_id` | UUID (PK) | Deterministic UUID derived from `suite_type:name` |
| `config_name` | TEXT | Human-readable name |
| `suite_type` | TEXT | `gcp_file_load` or `cross_db_validation` |
| `project_id` | TEXT | GCP project (GCP suite) |
| `dataset` | TEXT | BigQuery dataset |
| `table_name` | TEXT | Table name |
| `file_path` | TEXT | Source file path (GCP suite) |
| `primary_keys` | TEXT[] | Primary key columns |
| `validation_layers` | JSONB | Layer enable/disable map |
| `config_yaml` | TEXT | Full YAML serialisation |
| `blocks` | JSONB | UI block layout (for canvas restore) |
| `is_active` | BOOLEAN | Soft-delete flag |
| `created_at` | TIMESTAMPTZ | Creation time |
| `updated_at` | TIMESTAMPTZ | Last update time |

#### `validation_runs`

Stores every validation run result.

| Column | Type | Description |
|--------|------|-------------|
| `run_id` | TEXT (PK) | Unique run identifier |
| `config_id` | UUID (FK) | Reference to `validation_configs` |
| `config_name` | TEXT | Config name snapshot |
| `suite_type` | TEXT | Suite that produced this run |
| `status` | TEXT | `completed` or `failed` |
| `started_at` | TIMESTAMPTZ | Run start time |
| `completed_at` | TIMESTAMPTZ | Run end time |
| `total_checks` | INT | Total validation checks run |
| `passed_checks` | INT | Number that passed |
| `failed_checks` | INT | Number that failed |
| `results_summary` | JSONB | Full per-layer result array |

### Setting Up PostgreSQL

```bash
# Using Docker (recommended)
cd repo/app/metadata
docker build -f Dockerfile.postgres -t validator-postgres .
docker run -d \
  --name validator-postgres \
  -p 5433:5432 \
  -e POSTGRES_DB=validation_db \
  -e POSTGRES_USER=validator \
  -e POSTGRES_PASSWORD=validator \
  validator-postgres

# Apply schema
psql -h localhost -p 5433 -U validator -d validation_db -f metadata/pg_setup.sql

# Apply migrations (if upgrading)
psql -h localhost -p 5433 -U validator -d validation_db -f metadata/pg_migration_001.sql
```

---

## Environment Variables

Copy `.env.example` (in each suite directory) to `.env` in `repo/app/` and fill in values:

```bash
# ---------------------------------------------------------------------------
# GCP Authentication
# ---------------------------------------------------------------------------
GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
GOOGLE_CLOUD_PROJECT=your-gcp-project-id
METADATA_PROJECT=your-gcp-project-id
METADATA_DATASET=validation_ds

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL=INFO

# ---------------------------------------------------------------------------
# PostgreSQL Metadata Store
# ---------------------------------------------------------------------------
METADATA_PG_HOST=localhost
METADATA_PG_PORT=5433
METADATA_PG_DB=validation_db
METADATA_PG_USER=validator
METADATA_PG_PASSWORD=validator

# ---------------------------------------------------------------------------
# Snowflake (Cross-DB suite)
# ---------------------------------------------------------------------------
SF_ACCOUNT=your-snowflake-account
SF_USER=your_user
SF_PASSWORD=your_password
SF_WAREHOUSE=COMPUTE_WH
SF_DATABASE=YOUR_DB
SF_SCHEMA=YOUR_SCHEMA
```

> **Security:** Never commit `.env` files. They are excluded by `.gitignore`.

---

## Running Locally (Full Stack)

### Prerequisites

- Python 3.10+
- Node.js 18+
- Docker (for PostgreSQL)
- GCP service account with BigQuery read access
- Snowflake read-only credentials (Cross-DB suite only)

### Step 1: Start PostgreSQL

```bash
cd repo/app/metadata
docker build -f Dockerfile.postgres -t validator-postgres .
docker run -d --name validator-postgres -p 5433:5432 \
  -e POSTGRES_DB=validation_db \
  -e POSTGRES_USER=validator \
  -e POSTGRES_PASSWORD=validator \
  validator-postgres
```

### Step 2: Set Up Python Virtual Environment

```bash
cd repo/app
python3 -m venv .venv
source .venv/bin/activate

pip install -r suites/gcp-file-load-tester/requirements.txt
pip install -r suites/cross_db_validation/requirements.txt
pip install flask flask-cors psycopg2-binary pyyaml
```

### Step 3: Configure Environment

```bash
cd repo/app
cp suites/gcp-file-load-tester/.env.example .env
# Edit .env with your GCP, Snowflake, and PostgreSQL credentials
set -a && source .env && set +a
```

### Step 4: Apply Database Schema

```bash
psql -h localhost -p 5433 -U validator -d validation_db -f metadata/pg_setup.sql
```

### Step 5: Start the API Server

```bash
cd repo/app
source .venv/bin/activate
set -a && source .env && set +a
python api_server.py --port 8000
```

### Step 6: Start the Frontend

```bash
cd repo/app/data-validator-ui
npm install
npm run dev
```

The UI will be available at **http://localhost:5173**  
The API server runs at **http://localhost:8000**

---

## Exit Codes and Status Values

### Validation Suite Exit Codes

| Code | Meaning |
|------|---------|
| `0` | All enabled validations PASSED |
| `1` | One or more validations FAILED or WARNED |
| `2` | Unhandled exception or `overall_status == "ERROR"` |

### `overall_status` Values

The JSON output from each suite uses the key `overall_status` (not `status`):

| Value | Meaning |
|-------|---------|
| `PASS` | All enabled checks passed |
| `FAIL` | One or more checks failed |
| `WARN` | No failures but at least one warning |
| `ERROR` | An exception prevented completion |

### Per-Check `status` Values

| Value | Meaning |
|-------|---------|
| `PASS` | This check passed |
| `FAIL` | This check failed |
| `WARN` | This check passed with a warning |
| `ERROR` | This check threw an exception |
| `SKIPPED` | This check was disabled in config |

---

## Key Conventions

### Config IDs

Config IDs are **deterministic UUIDs** derived from `suite_type:name` using `uuid.uuid3(uuid.NAMESPACE_DNS, ...)`. Re-saving a config with the same name performs an upsert, not a duplicate insert.

### Soft Deletes

Configs are never hard-deleted from PostgreSQL. `DELETE` endpoints set `is_active = FALSE`. All list queries filter `WHERE is_active = TRUE`.

### Subprocess Isolation

Each validation run spawns a fresh subprocess. This ensures:
- Clean module state for each run.
- Suite-specific virtual environments can be used.
- Failures in one run cannot affect the API server process.

### YAML Normalisation

Before running or saving, the API server strips UI-only keys (`id`, `created_at`, `updated_at`, `blocks`, etc.) and empty values from the config dict. The normalised dict is serialised to YAML and written to a temp file, which is cleaned up after the subprocess exits.

### Read-Only Database Access

All SQL executed by both suites against BigQuery and Snowflake is **read-only SELECT** queries. No DDL or DML is ever issued to either cloud database.

---

## Related Documentation

- [`suites/gcp-file-load-tester/README.md`](suites/gcp-file-load-tester/README.md) — GCP suite detailed docs
- [`suites/gcp-file-load-tester/CONFIGURATION.md`](suites/gcp-file-load-tester/CONFIGURATION.md) — Full config reference
- [`suites/gcp-file-load-tester/VALIDATORS.md`](suites/gcp-file-load-tester/VALIDATORS.md) — Validator module reference
- [`suites/gcp-file-load-tester/TEST_CASES.md`](suites/gcp-file-load-tester/TEST_CASES.md) — Test case documentation
- [`suites/cross_db_validation/README.md`](suites/cross_db_validation/README.md) — Cross-DB suite detailed docs
- [`metadata/README.md`](metadata/README.md) — PostgreSQL metadata store setup
- [`data-validator-ui/README.md`](data-validator-ui/README.md) — Frontend-specific docs