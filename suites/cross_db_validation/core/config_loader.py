"""config_loader.py — Load and validate YAML configuration for cross-db validation."""
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, Field


class PartitionConfig(BaseModel):
    enabled: bool = False
    column: Optional[str] = None
    type: Optional[str] = None  # DATE | TIMESTAMP


class AggregateColumnConfig(BaseModel):
    column: str
    functions: List[str] = []
    group_by: List[str] = []          # used by grouped_aggregate_validation
    agg_func: str = "sum"             # used by grouped / conditional aggregate
    where_clause: Optional[str] = None  # used by conditional_aggregate_validation


class DataTypeColumnConfig(BaseModel):
    column: str
    expected_type: str


class EnumColumnConfig(BaseModel):
    column: str
    allowed_values: List[str] = []


class RangeColumnConfig(BaseModel):
    column: str
    min: Optional[float] = None
    max: Optional[float] = None


class RegexColumnConfig(BaseModel):
    column: str
    pattern: str


class JsonSchemaColumnConfig(BaseModel):
    column: str
    required_keys: List[str] = []


class ValidationLayersConfig(BaseModel):
    # Schema & Metadata
    schema_validation: bool = True
    datatype_validation: bool = True
    # Row Count & Volume
    row_count_validation: bool = True
    filtered_row_count_validation: bool = True
    partition_row_count_validation: bool = True
    duplicate_row_validation: bool = True
    # Primary Key
    primary_key_uniqueness_source: bool = True
    primary_key_uniqueness_target: bool = True
    primary_key_null_check: bool = True
    primary_key_match_between_systems: bool = True
    # Delta Detection
    source_minus_target: bool = True
    target_minus_source: bool = True
    symmetric_difference: bool = True
    missing_row_detection: bool = True
    # Aggregates
    aggregate_validation: bool = True
    grouped_aggregate_validation: bool = True
    conditional_aggregate_validation: bool = True
    # Hash Validation
    table_hash_validation: bool = True
    column_hash_validation: bool = True
    partition_hash_validation: bool = True
    # Row-Level Comparison
    full_outer_join_mismatch: bool = True
    column_value_mismatch_count: bool = True
    row_level_diff_sample: bool = True
    # Sampling
    random_sampling_validation: bool = True
    stratified_sampling: bool = True
    # Distribution & Statistics
    column_distribution_validation: bool = True
    percentile_validation: bool = True
    histogram_validation: bool = True
    # Null & Data Quality
    null_validation: bool = True
    null_ratio_validation: bool = True
    empty_string_validation: bool = True
    # Range & Numeric Rules
    range_validation: bool = True
    non_negative_validation: bool = True
    threshold_validation: bool = True
    # String & Pattern
    regex_validation: bool = True
    length_validation: bool = True
    trim_whitespace_validation: bool = True
    case_sensitivity_validation: bool = True
    # Enum & Reference
    enum_validation: bool = True
    reference_data_validation: bool = True
    # JSON & Complex
    json_schema_validation: bool = True
    array_length_validation: bool = True
    nested_field_validation: bool = True
    # Time-Based
    timestamp_precision_validation: bool = True
    timezone_alignment_validation: bool = True
    date_range_validation: bool = True
    # Incremental Validation
    incremental_row_count_validation: bool = True
    watermark_validation: bool = True
    late_arrival_detection: bool = True
    # Business Logic
    derived_column_validation: bool = True
    cross_column_validation: bool = True
    conditional_logic_validation: bool = True


class CrossDbValidationConfig(BaseModel):
    # ------------------------------------------------------------------
    # Source database (default: BigQuery)
    # ------------------------------------------------------------------
    source_type: str = "bigquery"
    source_project: Optional[str] = None    # BQ project / GCP project
    source_dataset: Optional[str] = None    # BQ dataset (also used as SF schema alias)
    source_table: str = ""
    source_database: Optional[str] = None   # Snowflake database (when source = SF)
    source_schema: Optional[str] = None     # Snowflake schema   (when source = SF)

    # ------------------------------------------------------------------
    # Target database (default: Snowflake)
    # ------------------------------------------------------------------
    target_type: str = "snowflake"
    target_project: Optional[str] = None    # BQ project (when target = BQ)
    target_dataset: Optional[str] = None    # BQ dataset (when target = BQ)
    target_database: Optional[str] = None   # Snowflake database
    target_schema: Optional[str] = None     # Snowflake schema
    target_table: str = ""

    # ------------------------------------------------------------------
    # Keys & Partition
    # ------------------------------------------------------------------
    primary_keys: List[str] = []
    partition: PartitionConfig = Field(default_factory=PartitionConfig)
    row_filter: Optional[str] = None           # e.g. "date = '2026-01-01'"
    incremental_column: Optional[str] = None   # watermark column
    incremental_start: Optional[str] = None
    incremental_end: Optional[str] = None
    late_arrival_threshold_hours: int = 24

    # ------------------------------------------------------------------
    # Sampling
    # ------------------------------------------------------------------
    random_sample_size: int = 100
    stratified_column: Optional[str] = None
    stratified_sample_size: int = 50

    # ------------------------------------------------------------------
    # Validation toggles
    # ------------------------------------------------------------------
    validation_layers: ValidationLayersConfig = Field(default_factory=ValidationLayersConfig)

    # ------------------------------------------------------------------
    # Per-validator column configs
    # ------------------------------------------------------------------
    aggregate_columns: List[AggregateColumnConfig] = []
    distribution_columns: List[str] = []
    null_check_columns: List[str] = []
    non_negative_columns: List[str] = []
    datatype_columns: List[DataTypeColumnConfig] = []
    enum_columns: List[EnumColumnConfig] = []
    range_columns: List[RangeColumnConfig] = []
    regex_columns: List[RegexColumnConfig] = []
    json_schema_columns: List[JsonSchemaColumnConfig] = []
    hash_columns: List[str] = []
    length_columns: List[str] = []
    trim_columns: List[str] = []
    case_columns: List[str] = []
    timestamp_columns: List[str] = []
    date_range_columns: List[str] = []
    percentile_columns: List[str] = []
    histogram_columns: List[str] = []
    null_ratio_columns: List[str] = []
    empty_string_columns: List[str] = []
    threshold_columns: List[str] = []
    compare_columns: List[str] = []           # columns for row-level comparison

    # ------------------------------------------------------------------
    # Internal (set at load time)
    # ------------------------------------------------------------------
    config_path: Optional[str] = None
    config_yaml: Optional[str] = None        # raw YAML text (set at load time)

    class Config:
        extra = "allow"

    # ------------------------------------------------------------------
    # Derived properties (used by MetadataWriter and validation_runner)
    # ------------------------------------------------------------------

    @property
    def source(self) -> Dict[str, Any]:
        """Return source connection info as a dict (used by MetadataWriter)."""
        return {
            "type": self.source_type,
            "project": self.source_project,
            "dataset": self.source_dataset,
            "database": self.source_database,
            "schema": self.source_schema,
            "table": self.source_table,
        }

    @property
    def target(self) -> Dict[str, Any]:
        """Return target connection info as a dict (used by MetadataWriter)."""
        return {
            "type": self.target_type,
            "project": self.target_project,
            "dataset": self.target_dataset,
            "database": self.target_database,
            "schema": self.target_schema,
            "table": self.target_table,
        }

    @property
    def source_fq_table(self) -> str:
        """Fully-qualified source table name suitable for embedding in SQL."""
        if self.source_type.lower() == "bigquery":
            parts = [p for p in [self.source_project, self.source_dataset, self.source_table] if p]
        else:
            parts = [p for p in [self.source_database, self.source_schema, self.source_table] if p]
        return ".".join(parts) if parts else self.source_table

    @property
    def target_fq_table(self) -> str:
        """Fully-qualified target table name suitable for embedding in SQL."""
        if self.target_type.lower() == "bigquery":
            parts = [p for p in [self.target_project, self.target_dataset, self.target_table] if p]
        else:
            parts = [p for p in [self.target_database, self.target_schema, self.target_table] if p]
        return ".".join(parts) if parts else self.target_table

    @property
    def partition_column(self) -> Optional[str]:
        """Convenience accessor for the partition column."""
        return self.partition.column if self.partition.enabled else None


def load_config(path: str) -> CrossDbValidationConfig:
    """Load config from a local YAML file path."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    raw_text = p.read_text(encoding="utf-8")
    raw = yaml.safe_load(raw_text) or {}
    cfg = CrossDbValidationConfig(**raw)
    cfg.config_path = str(p.absolute())
    cfg.config_yaml = raw_text
    return cfg


def load_config_from_dict(d: Dict[str, Any]) -> CrossDbValidationConfig:
    """Load config from an in-memory dict."""
    return CrossDbValidationConfig(**d)