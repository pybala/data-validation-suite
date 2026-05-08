# Cross-Database Validation Suite

A validation framework for comparing data between **BigQuery** and **Snowflake** tables. Detects schema differences, row count discrepancies, data quality issues, and value-level mismatches across the two platforms.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Validation Layers](#validation-layers)
- [Schema Validation & Type Normalization](#schema-validation--type-normalization)
- [Connectors](#connectors)
- [Output Format](#output-format)
- [Directory Structure](#directory-structure)

---

## Quick Start

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set up environment variables
cp .env.example .env
# Edit .env with your BigQuery project, Snowflake credentials, etc.

# 4. Run validation
python main.py --config config/validation_config.yaml
```

---

## Configuration

Edit `config/validation_config.yaml` to specify the source and target tables and which validation layers to enable.

```yaml
source:
  type: bigquery
  project: my-gcp-project

target:
  type: snowflake
  database: MYDB
  schema: MY_SCHEMA

tables:
  source_table: my_dataset.my_table
  target_table: MY_DATASET.MY_TABLE

primary_keys:
  - id

validation_layers:
  schema_validation: true
  row_count_validation: true
  datatype_validation: false
  # ... (see config/validation_config.yaml for all layers)
```

---

## Validation Layers

| Layer | Description |
|-------|-------------|
| `schema_validation` | Compare column names and data types (with cross-DB normalization) |
| `datatype_validation` | Verify specific columns match an expected type |
| `row_count_validation` | Compare total row counts |
| `filtered_row_count_validation` | Row count with a WHERE clause |
| `partition_row_count_validation` | Row count per partition value |
| `duplicate_row_validation` | Detect duplicate primary keys |
| `primary_key_uniqueness_source` | PK uniqueness on source |
| `primary_key_uniqueness_target` | PK uniqueness on target |
| `primary_key_null_check` | Null PKs on source and target |
| `primary_key_match_between_systems` | PKs present in one but not the other |
| `source_minus_target` | Rows in source missing from target |
| `target_minus_source` | Rows in target missing from source |
| `symmetric_difference` | Combined set difference |
| `missing_row_detection` | Detect missing rows by PK |
| `aggregate_validation` | SUM / MIN / MAX / AVG / DISTINCT COUNT per column |
| `grouped_aggregate_validation` | Aggregate grouped by another column |
| `conditional_aggregate_validation` | Aggregate with WHERE clause |
| `table_hash_validation` | MD5 hash of entire table |
| `column_hash_validation` | Per-column hash comparison |
| `partition_hash_validation` | Hash comparison per partition |
| `full_outer_join_mismatch` | Row-level mismatch via FULL OUTER JOIN |
| `column_value_mismatch_count` | Count of mismatched values per column |
| `row_level_diff_sample` | Sample mismatched rows per column |
| `random_sampling_validation` | Compare random sample of rows |
| `stratified_sampling` | Compare stratified sample |
| `column_distribution_validation` | Statistical distribution comparison |
| `percentile_validation` | Percentile comparison |
| `histogram_validation` | Histogram bucket comparison |
| `null_validation` | Null count comparison per column |
| `null_ratio_validation` | Null ratio comparison |
| `empty_string_validation` | Empty string count comparison |
| `range_validation` | Min/max range check |
| `non_negative_validation` | Detect negative values |
| `threshold_validation` | Threshold-based check |
| `regex_validation` | Pattern match validation |
| `length_validation` | String length comparison |
| `trim_whitespace_validation` | Leading/trailing whitespace check |
| `case_sensitivity_validation` | Case consistency check |
| `enum_validation` | Check values against allowed list |
| `json_schema_validation` | Required keys in JSON columns |
| `array_length_validation` | Array column length comparison |
| `nested_field_validation` | Nested/struct field comparison |
| `timestamp_precision_validation` | Timestamp precision comparison |
| `timezone_alignment_validation` | Timezone consistency check |
| `date_range_validation` | Date range comparison |
| `incremental_row_count_validation` | Row count for incremental window |
| `watermark_validation` | Max watermark comparison |
| `late_arrival_detection` | Detect late-arriving rows |
| `derived_column_validation` | Validate computed/derived columns |
| `cross_column_validation` | Validate relationships between columns |
| `conditional_logic_validation` | Conditional business rule validation |

---

## Schema Validation & Type Normalization

### Overview

When comparing schemas between BigQuery and Snowflake, identical data stored in each platform may be reported under different type names. Without normalization, this produces false-positive mismatches that hide real issues.

The `schema_validation` layer uses **normalized type groups** to treat semantically equivalent types as compatible.

### Normalized Type Groups

Defined in `validators/schema_validators.py` as `NORMALIZED_TYPE_GROUPS`:

| Group | Included Types |
|-------|----------------|
| `INTEGER` | `INT64`, `NUMBER`, `INT`, `INTEGER` |
| `FLOAT` | `FLOAT64`, `FLOAT`, `DOUBLE`, `DOUBLE PRECISION` |
| `DECIMAL` | `NUMERIC`, `BIGNUMERIC`, `DECIMAL` |
| `STRING` | `STRING`, `VARCHAR`, `TEXT` |
| `BOOLEAN` | `BOOL`, `BOOLEAN` |
| `BINARY` | `BYTES`, `BINARY`, `VARBINARY` |
| `DATE` | `DATE` |
| `TIME` | `TIME` |
| `TIMESTAMP` | `TIMESTAMP`, `TIMESTAMP_NTZ`, `TIMESTAMP_LTZ`, `TIMESTAMP_TZ`, `DATETIME` |
| `JSON` | `JSON`, `VARIANT` |
| `ARRAY` | `ARRAY` |
| `OBJECT` | `STRUCT`, `OBJECT` |

### Snowflake NUMBER Compatibility

Snowflake's `NUMBER` type is the platform's **universal numeric storage type**. Depending on the DDL used to create a column, Snowflake may report integer, decimal, or floating-point columns all as `NUMBER` in `INFORMATION_SCHEMA`. To avoid false-positive mismatches, `NUMBER` is treated as compatible with **any** numeric group (`INTEGER`, `FLOAT`, or `DECIMAL`).

**Examples of type pairs now correctly resolved as COMPATIBLE:**

| BigQuery Type | Snowflake Type | Resolved As |
|---------------|----------------|-------------|
| `STRING` | `TEXT` | ✅ PASS — same STRING group |
| `TIMESTAMP` | `TIMESTAMP_NTZ` | ✅ PASS — same TIMESTAMP group |
| `INTEGER` | `NUMBER` | ✅ PASS — same INTEGER group |
| `NUMERIC` | `NUMBER` | ✅ PASS — DECIMAL group ↔ NUMBER numeric alias |
| `FLOAT` | `NUMBER` | ✅ PASS — FLOAT group ↔ NUMBER numeric alias |
| `BOOL` | `BOOLEAN` | ✅ PASS — same BOOLEAN group |

**Examples that remain INCOMPATIBLE (genuine mismatches):**

| Source Type | Target Type | Result |
|-------------|-------------|--------|
| `STRING` | `INTEGER` | ❌ FAIL |
| `BOOLEAN` | `FLOAT` | ❌ FAIL |
| `DATE` | `TIMESTAMP` | ❌ FAIL |
| `NUMBER` | `STRING` | ❌ FAIL |

### Helper Functions

```python
from validators.schema_validators import normalize_type, types_are_compatible

normalize_type("TEXT")          # → "STRING"
normalize_type("TIMESTAMP_NTZ") # → "TIMESTAMP"
normalize_type("NUMBER")        # → "INTEGER"
normalize_type("NUMERIC")       # → "DECIMAL"

types_are_compatible("FLOAT", "NUMBER")   # → True  (Snowflake NUMBER alias)
types_are_compatible("NUMERIC", "NUMBER") # → True  (Snowflake NUMBER alias)
types_are_compatible("STRING", "INTEGER") # → False
```

---

## Connectors

### BigQuery (`connectors/bigquery.py`)

Authenticates using Application Default Credentials (ADC) or a service account key specified via the `GOOGLE_APPLICATION_CREDENTIALS` environment variable.

```env
GOOGLE_APPLICATION_CREDENTIALS=/path/to/sa-key.json
BQ_PROJECT=my-gcp-project
```

### Snowflake (`connectors/snowflake.py`)

Authenticates using Snowflake account credentials from environment variables.

```env
SNOWFLAKE_ACCOUNT=myaccount.us-east-1
SNOWFLAKE_USER=myuser
SNOWFLAKE_PASSWORD=mypassword
SNOWFLAKE_DATABASE=MYDB
SNOWFLAKE_SCHEMA=MY_SCHEMA
SNOWFLAKE_WAREHOUSE=MY_WH
SNOWFLAKE_ROLE=MY_ROLE
```

---

## Output Format

Each validation layer returns a result dict (or list of dicts for per-column validators):

```json
{
  "test_name": "schema_validation",
  "status": "PASS",
  "execution_time_ms": 342.15,
  "details": {
    "source_table": "project.dataset.table",
    "target_table": "DB.SCHEMA.TABLE",
    "source_column_count": 13,
    "target_column_count": 13,
    "common_columns": 13,
    "missing_in_target": [],
    "extra_in_target": [],
    "type_mismatches": []
  }
}
```

The overall run output (from `engine/result_formatter.py`) has the key `overall_status` (not `status`):

```json
{
  "run_id": "uuid",
  "source_table": "...",
  "target_table": "...",
  "timestamp": "2026-05-07T10:00:00Z",
  "overall_status": "PASS",
  "total_execution_time_ms": 4200.0,
  "summary": {
    "total": 5,
    "passed": 5,
    "failed": 0,
    "errors": 0,
    "warned": 0,
    "skipped": 0
  },
  "results": [ ... ]
}
```

---

## Directory Structure

```
cross_db_validation/
├── config/
│   └── validation_config.yaml      # Active validation config
├── connectors/
│   ├── base.py                     # Abstract connector interface
│   ├── bigquery.py                 # BigQuery connector
│   └── snowflake.py                # Snowflake connector
├── core/
│   ├── config_loader.py            # Pydantic config model
│   ├── metadata_writer.py          # Writes run metadata to PostgreSQL
│   └── result_model.py             # Result data models
├── engine/
│   ├── result_formatter.py         # Formats final output dict
│   └── validation_runner.py        # Orchestrates all validation layers
├── validators/
│   ├── schema_validators.py        # Schema & type validation (with normalization)
│   ├── row_count_validators.py     # Row count & volume checks
│   ├── primary_key_validators.py   # PK uniqueness & null checks
│   ├── delta_validators.py         # Set difference detection
│   ├── aggregate_validators.py     # SUM / MIN / MAX / AVG / DISTINCT COUNT
│   ├── hash_validators.py          # Table & column hash comparison
│   ├── row_level_validators.py     # Row-level diff & sampling
│   ├── sampling_validators.py      # Random & stratified sampling
│   ├── distribution_validators.py  # Statistical distribution checks
│   ├── null_validators.py          # Null & empty string checks
│   ├── range_validators.py         # Range & non-negative checks
│   ├── string_validators.py        # Regex, length, trim, case checks
│   ├── enum_validators.py          # Enum / reference data checks
│   ├── json_validators.py          # JSON schema & array checks
│   ├── time_validators.py          # Timestamp, timezone, date range
│   ├── incremental_validators.py   # Incremental & watermark checks
│   └── business_logic_validators.py # Derived column & cross-column rules
├── main.py                         # CLI entry point
├── requirements.txt
├── .env.example
└── README.md