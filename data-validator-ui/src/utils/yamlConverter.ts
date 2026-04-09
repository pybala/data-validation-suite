import yaml from 'js-yaml'
import { ValidationConfig } from '../store/validationStore'

export function configToYaml(config: ValidationConfig): string {
  // Build the YAML object, omitting empty/false optional sections
  const output: Record<string, unknown> = {}

  if (config.project) output.project = config.project
  if (config.dataset) output.dataset = config.dataset
  if (config.table) output.table = config.table
  if (config.file_path) output.file_path = config.file_path

  // File format (only include if fields are set)
  if (config.file_format) {
    const ff: Record<string, unknown> = {}
    const fmt = config.file_format
    if (fmt.file_type) ff.file_type = fmt.file_type
    if (fmt.delimiter !== undefined) ff.delimiter = fmt.delimiter
    if (fmt.enclosed_by !== undefined) ff.enclosed_by = fmt.enclosed_by
    if (fmt.escape_char !== undefined) ff.escape_char = fmt.escape_char
    if (fmt.has_header !== undefined) ff.has_header = fmt.has_header
    if (fmt.skip_rows !== undefined && fmt.skip_rows > 0) ff.skip_rows = fmt.skip_rows
    if (fmt.null_values && fmt.null_values.length > 0) ff.null_values = fmt.null_values
    if (fmt.encoding) ff.encoding = fmt.encoding
    if (Object.keys(ff).length > 0) output.file_format = ff
  }

  // Primary keys
  if (config.primary_keys && config.primary_keys.length > 0) {
    output.primary_keys = config.primary_keys
  }

  // Partition
  if (config.partition?.enabled) {
    output.partition = {
      enabled: config.partition.enabled,
      column: config.partition.column,
      type: config.partition.type,
    }
  }

  // Random sample size
  if (config.random_sample_size && config.random_sample_size !== 100) {
    output.random_sample_size = config.random_sample_size
  } else if (config.validation_layers.random_sampling) {
    output.random_sample_size = config.random_sample_size
  }

  // Validation layers — only include enabled ones
  const enabledLayers: Record<string, boolean> = {}
  for (const [key, value] of Object.entries(config.validation_layers)) {
    if (value) enabledLayers[key] = true
  }
  if (Object.keys(enabledLayers).length > 0) {
    output.validation_layers = enabledLayers
  }

  // Aggregate columns
  if (config.aggregate_columns && config.aggregate_columns.length > 0) {
    output.aggregate_columns = config.aggregate_columns
  }

  // Distribution columns
  if (config.distribution_columns && config.distribution_columns.length > 0) {
    output.distribution_columns = config.distribution_columns
  }

  // Null check columns
  if (config.null_check_columns && config.null_check_columns.length > 0) {
    output.null_check_columns = config.null_check_columns
  }

  // Column checksum columns
  if (config.column_checksum_columns && config.column_checksum_columns.length > 0) {
    output.column_checksum_columns = config.column_checksum_columns
  }

  // Layer 11 — Data type columns
  if (config.datatype_columns && config.datatype_columns.length > 0) {
    output.datatype_columns = config.datatype_columns.map((dc) => ({
      column: dc.column,
      expected_type: dc.expected_type,
    }))
  }

  // Layer 12 — Enum columns
  if (config.enum_columns && config.enum_columns.length > 0) {
    output.enum_columns = config.enum_columns.map((ec) => ({
      column: ec.column,
      allowed_values: ec.allowed_values,
    }))
  }

  // Layer 13 — Range columns
  if (config.range_columns && config.range_columns.length > 0) {
    output.range_columns = config.range_columns.map((rc) => {
      const entry: Record<string, unknown> = { column: rc.column }
      if (rc.min !== undefined) entry.min = rc.min
      if (rc.max !== undefined) entry.max = rc.max
      return entry
    })
  }

  // Layer 14 — Regex columns
  if (config.regex_columns && config.regex_columns.length > 0) {
    output.regex_columns = config.regex_columns.map((rc) => ({
      column: rc.column,
      pattern: rc.pattern,
    }))
  }

  // Layer 16 — JSON schema columns
  if (config.json_schema_columns && config.json_schema_columns.length > 0) {
    output.json_schema_columns = config.json_schema_columns.map((jc) => ({
      column: jc.column,
      required_keys: jc.required_keys,
    }))
  }

  // Layer 17 — Non-negative columns
  if (config.non_negative_columns && config.non_negative_columns.length > 0) {
    output.non_negative_columns = config.non_negative_columns
  }

  return yaml.dump(output, {
    indent: 2,
    lineWidth: 120,
    noRefs: true,
    sortKeys: false,
  })
}

export function yamlToConfig(yamlStr: string): Partial<ValidationConfig> {
  try {
    const parsed = yaml.load(yamlStr) as Record<string, unknown>
    return parsed as Partial<ValidationConfig>
  } catch (e) {
    throw new Error(`Invalid YAML: ${e}`)
  }
}