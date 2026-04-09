# Cross-DB Validation Framework

Validates data between BigQuery and Snowflake across 54 validation checks organized into 17 categories.

---

## Quick Start

```bash
cd repo/app/suites/cross_db_validation

# 1. Setup
make setup

# 2. Configure environment
cp .env.example .env
# Edit .env — fill in GCP and Snowflake credentials

# 3. Create a config
cp config/validation_config.yaml my_config.yaml
# Edit my_config.yaml

# 4. Run
make run CONFIG=my_config.yaml
```

---

## Folder Structure

```
cross_db_validation/
├── connectors/                  # Database connection adapters
│   ├── base.py                  # BaseConnector abstract class
│   ├── bigquery.py              # BigQueryConnector
│   └── snowflake.py             # SnowflakeConnector
├── core/                        # Config loading & result models
│   ├── config_loader.py
│   └── result_model.py
├── engine/                      # Orchestration & formatting
│   ├── validation_runner.py
│   └── result_formatter.py
├── validators/                  # All validation implementations
│   ├── schema_validators.py
│   ├── row_count_validators.py
│   ├── primary_key_validators.py
│   ├── delta_validators.py
│   ├── aggregate_validators.py
│   ├── hash_validators.py
│   ├── row_level_validators.py
│   ├── sampling_validators.py
│   ├── distribution_validators.py
│   ├── null_validators.py
│   ├── range_validators.py
│   ├── string_validators.py
│   ├── enum_validators.py
│   ├── json_validators.py
│   ├── time_validators.py
│   ├── incremental_validators.py
│   └── business_logic_validators.py
├── config/                      # Sample YAML configs
├── main.py                      # CLI entry point
├── requirements.txt
├── .env.example
└── Makefile
```

---

## Environment Variables

| Variable | Description |
|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to GCP service account JSON key |
| `GOOGLE_CLOUD_PROJECT` | GCP project ID |
| `SF_ACCOUNT` | Snowflake account (e.g. `abc123.us-east-1`) |
| `SF_USER` | Snowflake username |
| `SF_PASSWORD` | Snowflake password |
| `SF_WAREHOUSE` | Snowflake warehouse |
| `SF_DATABASE` | Snowflake database |
| `SF_SCHEMA` | Snowflake schema |
| `LOG_LEVEL` | Logging verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR` |

---

## Configuration Reference

```yaml
# Source (BigQuery)
source:
  type: bigquery
  project: my-gcp-project
  dataset: my_dataset
  table: my_table

# Target (Snowflake)
target:
  type: snowflake
  database: MY_DB
  schema: MY_SCHEMA
  table: MY_TABLE

# Primary key columns
primary_keys:
  - id

# Partition config (optional)
partition:
  column: event_date
  type: DATE

# Sample size for sampling validations
sample_size: 100

# Incremental / watermark settings
watermark_column: updated_at
watermark_value: "2026-01-01"

# Enable/disable validation categories
validations:
  schema_validation: true
  datatype_validation: true
  row_count_validation: true
  filtered_row_count_validation: true
  partition_row_count_validation: true
  duplicate_row_validation: true
  primary_key_uniqueness_source: true
  primary_key_uniqueness_target: true
  primary_key_null_check: true
  primary_key_match_between_systems: true
  source_minus_target: true
  target_minus_source: true
  symmetric_difference: true
  missing_row_detection: true
  aggregate_sum: true
  aggregate_min: true
  aggregate_max: true
  aggregate_avg: true
  aggregate_distinct_count: true
  grouped_aggregate_validation: true
  conditional_aggregate_validation: true
  table_hash_validation: true
  column_hash_validation: true
  partition_hash_validation: true
  full_outer_join_mismatch: true
  column_value_mismatch_count: true
  row_level_diff_sample: true
  random_sampling_validation: true
  stratified_sampling: true
  column_distribution_validation: true
  percentile_validation: true
  histogram_validation: true
  null_validation: true
  null_ratio_validation: true
  empty_string_validation: true
  range_validation: true
  non_negative_validation: true
  threshold_validation: true
  regex_validation: true
  length_validation: true
  trim_whitespace_validation: true
  case_sensitivity_validation: true
  enum_validation: true
  reference_data_validation: true
  json_schema_validation: true
  array_length_validation: true
  nested_field_validation: true
  timestamp_precision_validation: true
  timezone_alignment_validation: true
  date_range_validation: true
  incremental_row_count_validation: true
  watermark_validation: true
  late_arrival_detection: true
  derived_column_validation: true
  cross_column_validation: true
  conditional_logic_validation: true

# Column-specific configs
aggregate_columns:
  - column: amount
    functions: [sum, min, max, avg, distinct_count]

group_by_columns:
  - status

conditional_aggregate:
  column: amount
  function: sum
  filter: "status = 'active'"

hash_columns:
  - id
  - amount
  - status

distribution_columns:
  - amount
  - quantity

percentile_columns:
  - amount

histogram_columns:
  - amount
  - quantity

null_check_columns:
  - id
  - amount

range_columns:
  - column: amount
    min: 0
    max: 1000000

non_negative_columns:
  - amount
  - quantity

threshold_columns:
  - column: amount
    threshold: 0
    operator: ">"

regex_columns:
  - column: email
    pattern: "^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"

length_columns:
  - column: code
    min_length: 2
    max_length: 10

case_columns:
  - column: country_code
    expected_case: upper

enum_columns:
  - column: status
    allowed_values: [active, inactive, pending]

reference_columns:
  - column: country_code
    reference_values: [US, UK, CA, AU, IN]

json_schema_columns:
  - column: metadata
    required_keys: [source, version]

array_length_columns:
  - column: tags
    min_length: 1
    max_length: 10

nested_field_columns:
  - column: address
    required_fields: [city, country]

timestamp_columns:
  - created_at
  - updated_at

date_range_columns:
  - column: event_date
    min_date: "2020-01-01"
    max_date: "2030-12-31"

derived_column_rules:
  - name: tax_check
    expression: "amount * 0.1"
    target_column: tax_amount
    tolerance: 0.01

cross_column_rules:
  - name: end_after_start
    rule: "end_date >= start_date"

conditional_logic_rules:
  - name: premium_discount
    condition: "customer_type = 'premium'"
    rule: "discount_percent >= 10"

row_filter: "status != 'deleted'"
stratify_column: status
late_arrival_days: 3
```

---

## Validation Categories

| # | Category | Validations | Count |
|---|---|---|---|
| 1 | Schema & Metadata | schema_validation, datatype_validation | 2 |
| 2 | Row Count & Volume | row_count_validation, filtered_row_count_validation, partition_row_count_validation, duplicate_row_validation | 4 |
| 3 | Primary Key | primary_key_uniqueness_source, primary_key_uniqueness_target, primary_key_null_check, primary_key_match_between_systems | 4 |
| 4 | Delta Detection | source_minus_target, target_minus_source, symmetric_difference, missing_row_detection | 4 |
| 5 | Aggregates | aggregate_validation, grouped_aggregate_validation, conditional_aggregate_validation | 3 |
| 6 | Hash Validation | table_hash_validation, column_hash_validation, partition_hash_validation | 3 |
| 7 | Row-Level | full_outer_join_mismatch, column_value_mismatch_count, row_level_diff_sample | 3 |
| 8 | Sampling | random_sampling_validation, stratified_sampling | 2 |
| 9 | Distribution | column_distribution_validation, percentile_validation, histogram_validation | 3 |
| 10 | Null & Quality | null_validation, null_ratio_validation, empty_string_validation | 3 |
| 11 | Range & Numeric | range_validation, non_negative_validation, threshold_validation | 3 |
| 12 | String & Pattern | regex_validation, length_validation, trim_whitespace_validation, case_sensitivity_validation | 4 |
| 13 | Enum & Reference | enum_validation, reference_data_validation | 2 |
| 14 | JSON & Complex | json_schema_validation, array_length_validation, nested_field_validation | 3 |
| 15 | Time-Based | timestamp_precision_validation, timezone_alignment_validation, date_range_validation | 3 |
| 16 | Incremental | incremental_row_count_validation, watermark_validation, late_arrival_detection | 3 |
| 17 | Business Logic | derived_column_validation, cross_column_validation, conditional_logic_validation | 3 |

---

## Hash Algorithm (Cross-Platform)

The hash validators use MD5 for cross-platform compatibility:

- **BigQuery:** `MD5(TO_JSON_STRING(row))`
- **Snowflake:** `MD5(TO_JSON(OBJECT_CONSTRUCT(*)))`

Results are aggregated and compared as hex-encoded MD5 XOR aggregates.

---

## CLI Usage

```bash
# Basic run
python main.py --config config/validation_config.yaml

# Write results to JSON file
python main.py --config config/validation_config.yaml --output results.json

# Verbose logging
python main.py --config config/validation_config.yaml --log-level DEBUG
```

Exit codes:
- `0` — PASS / WARN / SKIPPED
- `1` — FAIL / ERROR (validation failures)
- `2` — Framework error (bad config, connection failure)