"""validation_runner.py — Orchestrates all cross-db validation checks."""
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Union

from core.config_loader import CrossDbValidationConfig as CrossDbConfig
from engine.result_formatter import format_results

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Connector factory
# ---------------------------------------------------------------------------

def _build_connector(config: CrossDbConfig, side: str):
    """Instantiate and connect the appropriate database connector.

    Args:
        config: Parsed CrossDbValidationConfig.
        side:   ``"source"`` or ``"target"``.
    """
    if side == "source":
        db_type = config.source_type.lower()
        if db_type == "bigquery":
            from connectors.bigquery import BigQueryConnector
            conn = BigQueryConnector(project=config.source_project)
        elif db_type == "snowflake":
            from connectors.snowflake import SnowflakeConnector
            conn = SnowflakeConnector(
                database=config.source_database,
                schema=config.source_schema,
            )
        else:
            raise ValueError(f"Unsupported source type: {db_type!r}")
    else:
        db_type = config.target_type.lower()
        if db_type == "bigquery":
            from connectors.bigquery import BigQueryConnector
            conn = BigQueryConnector(project=config.target_project)
        elif db_type == "snowflake":
            from connectors.snowflake import SnowflakeConnector
            conn = SnowflakeConnector(
                database=config.target_database,
                schema=config.target_schema,
            )
        else:
            raise ValueError(f"Unsupported target type: {db_type!r}")

    conn.connect()
    return conn


# ---------------------------------------------------------------------------
# Result collection helper
# ---------------------------------------------------------------------------

def _collect(
    results: List[Dict],
    val_result: Union[Dict[str, Any], List[Dict[str, Any]]],
) -> None:
    """Append a single result dict or a list of result dicts to *results*."""
    if isinstance(val_result, list):
        results.extend(val_result)
    elif isinstance(val_result, dict):
        results.append(val_result)


# ---------------------------------------------------------------------------
# Main run entry point
# ---------------------------------------------------------------------------

def run(config: CrossDbConfig) -> Dict[str, Any]:
    """Execute all enabled validation checks and return the formatted output dict."""
    run_id = str(uuid.uuid4())
    start_ts = datetime.now(tz=timezone.utc)
    results: List[Dict[str, Any]] = []

    src_conn = _build_connector(config, "source")
    tgt_conn = _build_connector(config, "target")

    src_table = config.source_fq_table
    tgt_table = config.target_fq_table
    layers = config.validation_layers
    pks = config.primary_keys

    # Base config dict shared by every validator call
    vc: Dict[str, Any] = {
        "source_table": src_table,
        "target_table": tgt_table,
    }

    # ------------------------------------------------------------------
    # Schema & Metadata
    # ------------------------------------------------------------------
    if layers.schema_validation:
        from validators.schema_validators import schema_validation
        _collect(results, schema_validation(src_conn, tgt_conn, vc))

    if layers.datatype_validation and config.datatype_columns:
        from validators.schema_validators import datatype_validation
        col_dicts = [c.model_dump() for c in config.datatype_columns]
        _collect(results, datatype_validation(src_conn, tgt_conn, {**vc, "columns": col_dicts}))

    # ------------------------------------------------------------------
    # Row Count & Volume
    # ------------------------------------------------------------------
    if layers.row_count_validation:
        from validators.row_count_validators import row_count_validation
        _collect(results, row_count_validation(src_conn, tgt_conn, vc))

    if layers.filtered_row_count_validation and config.row_filter:
        from validators.row_count_validators import filtered_row_count_validation
        _collect(results, filtered_row_count_validation(
            src_conn, tgt_conn, {**vc, "filter_condition": config.row_filter}
        ))

    if layers.partition_row_count_validation and config.partition_column:
        from validators.row_count_validators import partition_row_count_validation
        _collect(results, partition_row_count_validation(
            src_conn, tgt_conn, {**vc, "partition_column": config.partition_column}
        ))

    if layers.duplicate_row_validation:
        from validators.row_count_validators import duplicate_row_validation
        _collect(results, duplicate_row_validation(
            src_conn, tgt_conn, {**vc, "key_columns": pks}
        ))

    # ------------------------------------------------------------------
    # Primary Key
    # ------------------------------------------------------------------
    if pks and layers.primary_key_uniqueness_source:
        from validators.primary_key_validators import primary_key_uniqueness_source
        _collect(results, primary_key_uniqueness_source(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    if pks and layers.primary_key_uniqueness_target:
        from validators.primary_key_validators import primary_key_uniqueness_target
        _collect(results, primary_key_uniqueness_target(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    if pks and layers.primary_key_null_check:
        from validators.primary_key_validators import primary_key_null_check
        _collect(results, primary_key_null_check(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    if pks and layers.primary_key_match_between_systems:
        from validators.primary_key_validators import primary_key_match_between_systems
        _collect(results, primary_key_match_between_systems(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    # ------------------------------------------------------------------
    # Delta Detection
    # ------------------------------------------------------------------
    if pks and layers.source_minus_target:
        from validators.delta_validators import source_minus_target
        _collect(results, source_minus_target(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    if pks and layers.target_minus_source:
        from validators.delta_validators import target_minus_source
        _collect(results, target_minus_source(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    if pks and layers.symmetric_difference:
        from validators.delta_validators import symmetric_difference
        _collect(results, symmetric_difference(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    if pks and layers.missing_row_detection:
        from validators.delta_validators import missing_row_detection
        _collect(results, missing_row_detection(src_conn, tgt_conn, {**vc, "primary_keys": pks}))

    # ------------------------------------------------------------------
    # Aggregates
    # ------------------------------------------------------------------
    if config.aggregate_columns and layers.aggregate_validation:
        from validators.aggregate_validators import (
            aggregate_sum, aggregate_min, aggregate_max,
            aggregate_avg, aggregate_distinct_count,
        )
        for col_cfg in config.aggregate_columns:
            col = col_cfg.column
            fns = col_cfg.functions
            agg_vc = {**vc, "column": col}
            if "sum" in fns:
                _collect(results, aggregate_sum(src_conn, tgt_conn, agg_vc))
            if "min" in fns:
                _collect(results, aggregate_min(src_conn, tgt_conn, agg_vc))
            if "max" in fns:
                _collect(results, aggregate_max(src_conn, tgt_conn, agg_vc))
            if "avg" in fns:
                _collect(results, aggregate_avg(src_conn, tgt_conn, agg_vc))
            if "distinct_count" in fns:
                _collect(results, aggregate_distinct_count(src_conn, tgt_conn, agg_vc))

            if col_cfg.group_by and layers.grouped_aggregate_validation:
                from validators.aggregate_validators import grouped_aggregate_validation
                _collect(results, grouped_aggregate_validation(src_conn, tgt_conn, {
                    **vc,
                    "column": col,
                    "group_by": col_cfg.group_by,
                    "agg_func": col_cfg.agg_func,
                }))

            if col_cfg.where_clause and layers.conditional_aggregate_validation:
                from validators.aggregate_validators import conditional_aggregate_validation
                _collect(results, conditional_aggregate_validation(src_conn, tgt_conn, {
                    **vc,
                    "column": col,
                    "agg_func": col_cfg.agg_func,
                    "where_clause": col_cfg.where_clause,
                }))

    # ------------------------------------------------------------------
    # Hash Validation
    # ------------------------------------------------------------------
    if layers.table_hash_validation:
        from validators.hash_validators import table_hash_validation
        _collect(results, table_hash_validation(src_conn, tgt_conn, vc))

    if config.hash_columns and layers.column_hash_validation:
        from validators.hash_validators import column_hash_validation
        for col in config.hash_columns:
            _collect(results, column_hash_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.partition_column and layers.partition_hash_validation:
        from validators.hash_validators import partition_hash_validation
        _collect(results, partition_hash_validation(
            src_conn, tgt_conn, {**vc, "partition_column": config.partition_column}
        ))

    # ------------------------------------------------------------------
    # Row-Level Comparison
    # ------------------------------------------------------------------
    if pks and layers.full_outer_join_mismatch:
        from validators.row_level_validators import full_outer_join_mismatch
        _collect(results, full_outer_join_mismatch(
            src_conn, tgt_conn, {**vc, "primary_keys": pks, "compare_columns": config.compare_columns}
        ))

    if pks and layers.column_value_mismatch_count and config.compare_columns:
        from validators.row_level_validators import column_value_mismatch_count
        for col in config.compare_columns:
            _collect(results, column_value_mismatch_count(
                src_conn, tgt_conn, {**vc, "primary_keys": pks, "column": col}
            ))

    if pks and layers.row_level_diff_sample and config.compare_columns:
        from validators.row_level_validators import row_level_diff_sample
        for col in config.compare_columns:
            _collect(results, row_level_diff_sample(
                src_conn, tgt_conn, {**vc, "primary_keys": pks, "column": col}
            ))

    # ------------------------------------------------------------------
    # Sampling
    # ------------------------------------------------------------------
    if pks and layers.random_sampling_validation:
        from validators.sampling_validators import random_sampling_validation
        _collect(results, random_sampling_validation(
            src_conn, tgt_conn,
            {**vc, "primary_keys": pks, "sample_size": config.random_sample_size}
        ))

    if pks and layers.stratified_sampling and config.stratified_column:
        from validators.sampling_validators import stratified_sampling
        _collect(results, stratified_sampling(
            src_conn, tgt_conn, {
                **vc,
                "primary_keys": pks,
                "strata_column": config.stratified_column,
                "sample_size": config.stratified_sample_size,
            }
        ))

    # ------------------------------------------------------------------
    # Distribution & Statistics
    # ------------------------------------------------------------------
    if config.distribution_columns and layers.column_distribution_validation:
        from validators.distribution_validators import column_distribution_validation
        for col in config.distribution_columns:
            _collect(results, column_distribution_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.percentile_columns and layers.percentile_validation:
        from validators.distribution_validators import percentile_validation
        for col in config.percentile_columns:
            _collect(results, percentile_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.histogram_columns and layers.histogram_validation:
        from validators.distribution_validators import histogram_validation
        for col in config.histogram_columns:
            _collect(results, histogram_validation(src_conn, tgt_conn, {**vc, "column": col}))

    # ------------------------------------------------------------------
    # Null & Data Quality
    # ------------------------------------------------------------------
    if layers.null_validation and config.null_check_columns:
        from validators.null_validators import null_validation
        for col in config.null_check_columns:
            _collect(results, null_validation(
                src_conn, tgt_conn, {**vc, "column": col}
            ))

    if layers.null_ratio_validation and config.null_ratio_columns:
        from validators.null_validators import null_ratio_validation
        for col in config.null_ratio_columns:
            _collect(results, null_ratio_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if layers.empty_string_validation and config.empty_string_columns:
        from validators.null_validators import empty_string_validation
        for col in config.empty_string_columns:
            _collect(results, empty_string_validation(src_conn, tgt_conn, {**vc, "column": col}))

    # ------------------------------------------------------------------
    # Range & Numeric Rules
    # ------------------------------------------------------------------
    if config.range_columns and layers.range_validation:
        from validators.range_validators import range_validation
        for col_cfg in config.range_columns:
            _collect(results, range_validation(src_conn, tgt_conn, {
                **vc,
                "column": col_cfg.column,
                "min": col_cfg.min,
                "max": col_cfg.max,
            }))

    if config.non_negative_columns and layers.non_negative_validation:
        from validators.range_validators import non_negative_validation
        for col in config.non_negative_columns:
            _collect(results, non_negative_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.threshold_columns and layers.threshold_validation:
        from validators.range_validators import threshold_validation
        for col in config.threshold_columns:
            _collect(results, threshold_validation(src_conn, tgt_conn, {**vc, "column": col}))

    # ------------------------------------------------------------------
    # String & Pattern
    # ------------------------------------------------------------------
    if config.regex_columns and layers.regex_validation:
        from validators.string_validators import regex_validation
        for col_cfg in config.regex_columns:
            _collect(results, regex_validation(src_conn, tgt_conn, {
                **vc, "column": col_cfg.column, "pattern": col_cfg.pattern
            }))

    if config.length_columns and layers.length_validation:
        from validators.string_validators import length_validation
        for col in config.length_columns:
            _collect(results, length_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.trim_columns and layers.trim_whitespace_validation:
        from validators.string_validators import trim_whitespace_validation
        for col in config.trim_columns:
            _collect(results, trim_whitespace_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.case_columns and layers.case_sensitivity_validation:
        from validators.string_validators import case_sensitivity_validation
        for col in config.case_columns:
            _collect(results, case_sensitivity_validation(src_conn, tgt_conn, {**vc, "column": col}))

    # ------------------------------------------------------------------
    # Enum & Reference
    # ------------------------------------------------------------------
    if config.enum_columns and layers.enum_validation:
        from validators.enum_validators import enum_validation
        for col_cfg in config.enum_columns:
            _collect(results, enum_validation(src_conn, tgt_conn, {
                **vc, "column": col_cfg.column, "allowed_values": col_cfg.allowed_values
            }))

    # reference_data_validation requires a specific column + allowed_values config;
    # use enum_validation (configured via config.enum_columns) instead.
    # if layers.reference_data_validation:
    #     from validators.enum_validators import reference_data_validation
    #     _collect(results, reference_data_validation(src_conn, tgt_conn, vc))

    # ------------------------------------------------------------------
    # JSON & Complex
    # ------------------------------------------------------------------
    if config.json_schema_columns and layers.json_schema_validation:
        from validators.json_validators import json_schema_validation
        for col_cfg in config.json_schema_columns:
            _collect(results, json_schema_validation(src_conn, tgt_conn, {
                **vc, "column": col_cfg.column, "required_keys": col_cfg.required_keys
            }))

    if layers.array_length_validation:
        from validators.json_validators import array_length_validation
        _collect(results, array_length_validation(src_conn, tgt_conn, vc))

    if layers.nested_field_validation:
        from validators.json_validators import nested_field_validation
        _collect(results, nested_field_validation(src_conn, tgt_conn, vc))

    # ------------------------------------------------------------------
    # Time-Based
    # ------------------------------------------------------------------
    if config.timestamp_columns and layers.timestamp_precision_validation:
        from validators.time_validators import timestamp_precision_validation
        for col in config.timestamp_columns:
            _collect(results, timestamp_precision_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.timestamp_columns and layers.timezone_alignment_validation:
        from validators.time_validators import timezone_alignment_validation
        for col in config.timestamp_columns:
            _collect(results, timezone_alignment_validation(src_conn, tgt_conn, {**vc, "column": col}))

    if config.date_range_columns and layers.date_range_validation:
        from validators.time_validators import date_range_validation
        for col in config.date_range_columns:
            _collect(results, date_range_validation(src_conn, tgt_conn, {**vc, "column": col}))

    # ------------------------------------------------------------------
    # Incremental Validation
    # ------------------------------------------------------------------
    if config.incremental_column and layers.incremental_row_count_validation:
        from validators.incremental_validators import incremental_row_count_validation
        _collect(results, incremental_row_count_validation(
            src_conn, tgt_conn, {
                **vc,
                "incremental_column": config.incremental_column,
                "incremental_start": config.incremental_start,
                "incremental_end": config.incremental_end,
            }
        ))

    if config.incremental_column and layers.watermark_validation:
        from validators.incremental_validators import watermark_validation
        _collect(results, watermark_validation(
            src_conn, tgt_conn, {**vc, "watermark_column": config.incremental_column}
        ))

    if config.incremental_column and layers.late_arrival_detection:
        from validators.incremental_validators import late_arrival_detection
        _collect(results, late_arrival_detection(
            src_conn, tgt_conn, {
                **vc,
                "incremental_column": config.incremental_column,
                "threshold_hours": config.late_arrival_threshold_hours,
            }
        ))

    # ------------------------------------------------------------------
    # Business Logic
    # ------------------------------------------------------------------
    if layers.derived_column_validation:
        from validators.business_logic_validators import derived_column_validation
        _collect(results, derived_column_validation(src_conn, tgt_conn, vc))

    if layers.cross_column_validation:
        from validators.business_logic_validators import cross_column_validation
        _collect(results, cross_column_validation(src_conn, tgt_conn, vc))

    if layers.conditional_logic_validation:
        from validators.business_logic_validators import conditional_logic_validation
        _collect(results, conditional_logic_validation(src_conn, tgt_conn, vc))

    # ------------------------------------------------------------------
    # Finalise
    # ------------------------------------------------------------------
    end_ts = datetime.now(tz=timezone.utc)
    total_ms = (end_ts - start_ts).total_seconds() * 1000

    return format_results(
        run_id=run_id,
        config=config,
        results=results,
        start_ts=start_ts,
        total_execution_time_ms=total_ms,
    )
