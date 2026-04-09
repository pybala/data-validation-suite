import yaml from 'js-yaml'
import { CrossDbConfig } from '../store/crossDbStore'

export function crossDbConfigToYaml(config: CrossDbConfig): string {
  const out: Record<string, unknown> = {}

  // Source
  out.source_type = config.source_type
  if (config.source_type === 'bigquery') {
    if (config.source_project) out.source_project = config.source_project
    if (config.source_dataset) out.source_dataset = config.source_dataset
  } else {
    if (config.source_database) out.source_database = config.source_database
    if (config.source_schema) out.source_schema = config.source_schema
  }
  if (config.source_table) out.source_table = config.source_table

  // Target
  out.target_type = config.target_type
  if (config.target_type === 'bigquery') {
    if (config.target_project) out.target_project = config.target_project
    if (config.target_dataset) out.target_dataset = config.target_dataset
  } else {
    if (config.target_database) out.target_database = config.target_database
    if (config.target_schema) out.target_schema = config.target_schema
  }
  if (config.target_table) out.target_table = config.target_table

  // Primary keys
  if (config.primary_keys.length > 0) out.primary_keys = config.primary_keys

  // Filters & sampling
  if (config.row_filter) out.row_filter = config.row_filter
  out.random_sample_size = config.random_sample_size
  if (config.stratified_column) {
    out.stratified_column = config.stratified_column
    out.stratified_sample_size = config.stratified_sample_size
  }

  // Incremental
  if (config.incremental_column) {
    out.incremental_column = config.incremental_column
    if (config.incremental_start) out.incremental_start = config.incremental_start
    if (config.incremental_end) out.incremental_end = config.incremental_end
  }

  // Validation layers (only enabled ones)
  const layers: Record<string, boolean> = {}
  for (const [k, v] of Object.entries(config.validation_layers)) {
    if (v) layers[k] = true
  }
  if (Object.keys(layers).length > 0) out.validation_layers = layers

  // Column configs
  if (config.aggregate_columns.length > 0) {
    out.aggregate_columns = config.aggregate_columns.map((ac) => {
      const entry: Record<string, unknown> = { column: ac.column, functions: ac.functions }
      if (ac.group_by.length > 0) { entry.group_by = ac.group_by; entry.agg_func = ac.agg_func }
      return entry
    })
  }
  if (config.hash_columns.length > 0) out.hash_columns = config.hash_columns
  if (config.null_check_columns.length > 0) out.null_check_columns = config.null_check_columns
  if (config.null_ratio_columns.length > 0) out.null_ratio_columns = config.null_ratio_columns
  if (config.empty_string_columns.length > 0) out.empty_string_columns = config.empty_string_columns
  if (config.distribution_columns.length > 0) out.distribution_columns = config.distribution_columns
  if (config.percentile_columns.length > 0) out.percentile_columns = config.percentile_columns
  if (config.histogram_columns.length > 0) out.histogram_columns = config.histogram_columns
  if (config.non_negative_columns.length > 0) out.non_negative_columns = config.non_negative_columns
  if (config.threshold_columns.length > 0) out.threshold_columns = config.threshold_columns
  if (config.range_columns.length > 0) {
    out.range_columns = config.range_columns.map((rc) => {
      const e: Record<string, unknown> = { column: rc.column }
      if (rc.min !== undefined) e.min = rc.min
      if (rc.max !== undefined) e.max = rc.max
      return e
    })
  }
  if (config.regex_columns.length > 0) {
    out.regex_columns = config.regex_columns.map((rc) => ({ column: rc.column, pattern: rc.pattern }))
  }
  if (config.length_columns.length > 0) out.length_columns = config.length_columns
  if (config.trim_columns.length > 0) out.trim_columns = config.trim_columns
  if (config.case_columns.length > 0) out.case_columns = config.case_columns
  if (config.enum_columns.length > 0) {
    out.enum_columns = config.enum_columns.map((ec) => ({ column: ec.column, allowed_values: ec.allowed_values }))
  }
  if (config.datatype_columns.length > 0) {
    out.datatype_columns = config.datatype_columns.map((dc) => ({ column: dc.column, expected_type: dc.expected_type }))
  }
  if (config.json_schema_columns.length > 0) {
    out.json_schema_columns = config.json_schema_columns.map((jc) => ({ column: jc.column, required_keys: jc.required_keys }))
  }
  if (config.compare_columns.length > 0) out.compare_columns = config.compare_columns
  if (config.timestamp_columns.length > 0) out.timestamp_columns = config.timestamp_columns
  if (config.date_range_columns.length > 0) out.date_range_columns = config.date_range_columns

  return yaml.dump(out, { indent: 2, lineWidth: 120, noRefs: true, sortKeys: false })
}