import { create } from 'zustand'

export type CrossDbAggregateFunction = 'sum' | 'min' | 'max' | 'avg' | 'distinct_count'

export interface CrossDbAggregateColumn {
  column: string
  functions: CrossDbAggregateFunction[]
  group_by: string[]
  agg_func: string
}

export interface CrossDbRangeColumn {
  column: string
  min?: number
  max?: number
}

export interface CrossDbRegexColumn {
  column: string
  pattern: string
}

export interface CrossDbEnumColumn {
  column: string
  allowed_values: string[]
}

export interface CrossDbDataTypeColumn {
  column: string
  expected_type: string
}

export interface CrossDbJsonSchemaColumn {
  column: string
  required_keys: string[]
}

export interface CrossDbValidationLayers {
  // Schema & Metadata
  schema_validation: boolean
  datatype_validation: boolean
  // Row Count & Volume
  row_count_validation: boolean
  filtered_row_count_validation: boolean
  partition_row_count_validation: boolean
  duplicate_row_validation: boolean
  // Primary Key
  primary_key_uniqueness_source: boolean
  primary_key_uniqueness_target: boolean
  primary_key_null_check: boolean
  primary_key_match_between_systems: boolean
  // Delta Detection
  source_minus_target: boolean
  target_minus_source: boolean
  symmetric_difference: boolean
  missing_row_detection: boolean
  // Aggregates
  aggregate_validation: boolean
  grouped_aggregate_validation: boolean
  conditional_aggregate_validation: boolean
  // Hash Validation
  table_hash_validation: boolean
  column_hash_validation: boolean
  partition_hash_validation: boolean
  // Row-Level Comparison
  full_outer_join_mismatch: boolean
  column_value_mismatch_count: boolean
  row_level_diff_sample: boolean
  // Sampling
  random_sampling_validation: boolean
  stratified_sampling: boolean
  // Distribution & Stats
  column_distribution_validation: boolean
  percentile_validation: boolean
  histogram_validation: boolean
  // Null & Data Quality
  null_validation: boolean
  null_ratio_validation: boolean
  empty_string_validation: boolean
  // Range & Numeric
  range_validation: boolean
  non_negative_validation: boolean
  threshold_validation: boolean
  // String & Pattern
  regex_validation: boolean
  length_validation: boolean
  trim_whitespace_validation: boolean
  case_sensitivity_validation: boolean
  // Enum & Reference
  enum_validation: boolean
  reference_data_validation: boolean
  // JSON & Complex
  json_schema_validation: boolean
  array_length_validation: boolean
  nested_field_validation: boolean
  // Time-Based
  timestamp_precision_validation: boolean
  timezone_alignment_validation: boolean
  date_range_validation: boolean
  // Incremental
  incremental_row_count_validation: boolean
  watermark_validation: boolean
  late_arrival_detection: boolean
  // Business Logic
  derived_column_validation: boolean
  cross_column_validation: boolean
  conditional_logic_validation: boolean
}

export type CrossDbLayerType = keyof CrossDbValidationLayers

export interface CrossDbConfig {
  source_type: 'bigquery' | 'snowflake'
  source_project: string
  source_dataset: string
  source_table: string
  source_database: string
  source_schema: string
  target_type: 'bigquery' | 'snowflake'
  target_project: string
  target_dataset: string
  target_database: string
  target_schema: string
  target_table: string
  primary_keys: string[]
  row_filter: string
  random_sample_size: number
  stratified_column: string
  stratified_sample_size: number
  incremental_column: string
  incremental_start: string
  incremental_end: string
  validation_layers: CrossDbValidationLayers
  aggregate_columns: CrossDbAggregateColumn[]
  hash_columns: string[]
  null_check_columns: string[]
  null_ratio_columns: string[]
  empty_string_columns: string[]
  distribution_columns: string[]
  percentile_columns: string[]
  histogram_columns: string[]
  non_negative_columns: string[]
  threshold_columns: string[]
  range_columns: CrossDbRangeColumn[]
  regex_columns: CrossDbRegexColumn[]
  length_columns: string[]
  trim_columns: string[]
  case_columns: string[]
  enum_columns: CrossDbEnumColumn[]
  datatype_columns: CrossDbDataTypeColumn[]
  json_schema_columns: CrossDbJsonSchemaColumn[]
  compare_columns: string[]
  timestamp_columns: string[]
  date_range_columns: string[]
}

export interface CrossDbCanvasBlock {
  id: string
  type: CrossDbLayerType
  label: string
}

interface CrossDbStore {
  config: CrossDbConfig
  canvasBlocks: CrossDbCanvasBlock[]
  selectedBlockId: string | null
  currentRunId: string | null
  currentConfigId: string | null

  updateConfig: (updates: Partial<CrossDbConfig>) => void
  addBlock: (block: CrossDbCanvasBlock) => void
  removeBlock: (id: string) => void
  reorderBlocks: (activeId: string, overId: string) => void
  setSelectedBlockId: (id: string | null) => void
  setCurrentRunId: (id: string | null) => void
  setCurrentConfigId: (id: string | null) => void
  resetConfig: () => void
  loadConfig: (config: CrossDbConfig, blocks: CrossDbCanvasBlock[]) => void

  addAggregateColumn: (col: CrossDbAggregateColumn) => void
  updateAggregateColumn: (index: number, col: CrossDbAggregateColumn) => void
  removeAggregateColumn: (index: number) => void

  addRangeColumn: (col: CrossDbRangeColumn) => void
  updateRangeColumn: (index: number, col: CrossDbRangeColumn) => void
  removeRangeColumn: (index: number) => void

  addRegexColumn: (col: CrossDbRegexColumn) => void
  updateRegexColumn: (index: number, col: CrossDbRegexColumn) => void
  removeRegexColumn: (index: number) => void

  addEnumColumn: (col: CrossDbEnumColumn) => void
  updateEnumColumn: (index: number, col: CrossDbEnumColumn) => void
  removeEnumColumn: (index: number) => void

  addDataTypeColumn: (col: CrossDbDataTypeColumn) => void
  updateDataTypeColumn: (index: number, col: CrossDbDataTypeColumn) => void
  removeDataTypeColumn: (index: number) => void

  addJsonSchemaColumn: (col: CrossDbJsonSchemaColumn) => void
  updateJsonSchemaColumn: (index: number, col: CrossDbJsonSchemaColumn) => void
  removeJsonSchemaColumn: (index: number) => void

  setHashColumns: (cols: string[]) => void
  setNullCheckColumns: (cols: string[]) => void
  setNullRatioColumns: (cols: string[]) => void
  setEmptyStringColumns: (cols: string[]) => void
  setDistributionColumns: (cols: string[]) => void
  setPercentileColumns: (cols: string[]) => void
  setHistogramColumns: (cols: string[]) => void
  setNonNegativeColumns: (cols: string[]) => void
  setThresholdColumns: (cols: string[]) => void
  setLengthColumns: (cols: string[]) => void
  setTrimColumns: (cols: string[]) => void
  setCaseColumns: (cols: string[]) => void
  setCompareColumns: (cols: string[]) => void
  setTimestampColumns: (cols: string[]) => void
  setDateRangeColumns: (cols: string[]) => void
  setPrimaryKeys: (keys: string[]) => void
}

const defaultLayers: CrossDbValidationLayers = {
  schema_validation: false,
  datatype_validation: false,
  row_count_validation: false,
  filtered_row_count_validation: false,
  partition_row_count_validation: false,
  duplicate_row_validation: false,
  primary_key_uniqueness_source: false,
  primary_key_uniqueness_target: false,
  primary_key_null_check: false,
  primary_key_match_between_systems: false,
  source_minus_target: false,
  target_minus_source: false,
  symmetric_difference: false,
  missing_row_detection: false,
  aggregate_validation: false,
  grouped_aggregate_validation: false,
  conditional_aggregate_validation: false,
  table_hash_validation: false,
  column_hash_validation: false,
  partition_hash_validation: false,
  full_outer_join_mismatch: false,
  column_value_mismatch_count: false,
  row_level_diff_sample: false,
  random_sampling_validation: false,
  stratified_sampling: false,
  column_distribution_validation: false,
  percentile_validation: false,
  histogram_validation: false,
  null_validation: false,
  null_ratio_validation: false,
  empty_string_validation: false,
  range_validation: false,
  non_negative_validation: false,
  threshold_validation: false,
  regex_validation: false,
  length_validation: false,
  trim_whitespace_validation: false,
  case_sensitivity_validation: false,
  enum_validation: false,
  reference_data_validation: false,
  json_schema_validation: false,
  array_length_validation: false,
  nested_field_validation: false,
  timestamp_precision_validation: false,
  timezone_alignment_validation: false,
  date_range_validation: false,
  incremental_row_count_validation: false,
  watermark_validation: false,
  late_arrival_detection: false,
  derived_column_validation: false,
  cross_column_validation: false,
  conditional_logic_validation: false,
}

const defaultConfig: CrossDbConfig = {
  source_type: 'bigquery',
  source_project: '',
  source_dataset: '',
  source_table: '',
  source_database: '',
  source_schema: '',
  target_type: 'snowflake',
  target_project: '',
  target_dataset: '',
  target_database: '',
  target_schema: '',
  target_table: '',
  primary_keys: [],
  row_filter: '',
  random_sample_size: 100,
  stratified_column: '',
  stratified_sample_size: 50,
  incremental_column: '',
  incremental_start: '',
  incremental_end: '',
  validation_layers: { ...defaultLayers },
  aggregate_columns: [],
  hash_columns: [],
  null_check_columns: [],
  null_ratio_columns: [],
  empty_string_columns: [],
  distribution_columns: [],
  percentile_columns: [],
  histogram_columns: [],
  non_negative_columns: [],
  threshold_columns: [],
  range_columns: [],
  regex_columns: [],
  length_columns: [],
  trim_columns: [],
  case_columns: [],
  enum_columns: [],
  datatype_columns: [],
  json_schema_columns: [],
  compare_columns: [],
  timestamp_columns: [],
  date_range_columns: [],
}

export const useCrossDbStore = create<CrossDbStore>((set) => ({
  config: { ...defaultConfig, validation_layers: { ...defaultLayers } },
  canvasBlocks: [],
  selectedBlockId: null,
  currentRunId: null,
  currentConfigId: null,

  updateConfig: (updates) =>
    set((state) => ({ config: { ...state.config, ...updates } })),

  addBlock: (block) =>
    set((state) => {
      if (state.canvasBlocks.find((b) => b.type === block.type)) return state
      const newBlocks = [...state.canvasBlocks, block]
      const newLayers = { ...state.config.validation_layers, [block.type]: true }
      return { canvasBlocks: newBlocks, config: { ...state.config, validation_layers: newLayers } }
    }),

  removeBlock: (id) =>
    set((state) => {
      const block = state.canvasBlocks.find((b) => b.id === id)
      const newBlocks = state.canvasBlocks.filter((b) => b.id !== id)
      if (!block) return { canvasBlocks: newBlocks }
      const newLayers = { ...state.config.validation_layers, [block.type]: false }
      return {
        canvasBlocks: newBlocks,
        config: { ...state.config, validation_layers: newLayers },
        selectedBlockId: state.selectedBlockId === id ? null : state.selectedBlockId,
      }
    }),

  reorderBlocks: (activeId, overId) =>
    set((state) => {
      const old = state.canvasBlocks.findIndex((b) => b.id === activeId)
      const next = state.canvasBlocks.findIndex((b) => b.id === overId)
      if (old === -1 || next === -1) return state
      const arr = [...state.canvasBlocks]
      const [moved] = arr.splice(old, 1)
      arr.splice(next, 0, moved)
      return { canvasBlocks: arr }
    }),

  setSelectedBlockId: (id) => set({ selectedBlockId: id }),
  setCurrentRunId: (id) => set({ currentRunId: id }),
  setCurrentConfigId: (id) => set({ currentConfigId: id }),

  resetConfig: () =>
    set({
      config: { ...defaultConfig, validation_layers: { ...defaultLayers } },
      canvasBlocks: [],
      selectedBlockId: null,
      currentConfigId: null,
    }),

  loadConfig: (config, blocks) =>
    set({
      config: {
        ...defaultConfig,
        ...config,
        validation_layers: { ...defaultLayers, ...(config.validation_layers ?? {}) },
      },
      canvasBlocks: blocks,
      selectedBlockId: null,
    }),

  // Aggregate
  addAggregateColumn: (col) =>
    set((s) => ({ config: { ...s.config, aggregate_columns: [...s.config.aggregate_columns, col] } })),
  updateAggregateColumn: (index, col) =>
    set((s) => {
      const cols = [...s.config.aggregate_columns]; cols[index] = col
      return { config: { ...s.config, aggregate_columns: cols } }
    }),
  removeAggregateColumn: (index) =>
    set((s) => ({ config: { ...s.config, aggregate_columns: s.config.aggregate_columns.filter((_, i) => i !== index) } })),

  // Range
  addRangeColumn: (col) =>
    set((s) => ({ config: { ...s.config, range_columns: [...s.config.range_columns, col] } })),
  updateRangeColumn: (index, col) =>
    set((s) => {
      const cols = [...s.config.range_columns]; cols[index] = col
      return { config: { ...s.config, range_columns: cols } }
    }),
  removeRangeColumn: (index) =>
    set((s) => ({ config: { ...s.config, range_columns: s.config.range_columns.filter((_, i) => i !== index) } })),

  // Regex
  addRegexColumn: (col) =>
    set((s) => ({ config: { ...s.config, regex_columns: [...s.config.regex_columns, col] } })),
  updateRegexColumn: (index, col) =>
    set((s) => {
      const cols = [...s.config.regex_columns]; cols[index] = col
      return { config: { ...s.config, regex_columns: cols } }
    }),
  removeRegexColumn: (index) =>
    set((s) => ({ config: { ...s.config, regex_columns: s.config.regex_columns.filter((_, i) => i !== index) } })),

  // Enum
  addEnumColumn: (col) =>
    set((s) => ({ config: { ...s.config, enum_columns: [...s.config.enum_columns, col] } })),
  updateEnumColumn: (index, col) =>
    set((s) => {
      const cols = [...s.config.enum_columns]; cols[index] = col
      return { config: { ...s.config, enum_columns: cols } }
    }),
  removeEnumColumn: (index) =>
    set((s) => ({ config: { ...s.config, enum_columns: s.config.enum_columns.filter((_, i) => i !== index) } })),

  // DataType
  addDataTypeColumn: (col) =>
    set((s) => ({ config: { ...s.config, datatype_columns: [...s.config.datatype_columns, col] } })),
  updateDataTypeColumn: (index, col) =>
    set((s) => {
      const cols = [...s.config.datatype_columns]; cols[index] = col
      return { config: { ...s.config, datatype_columns: cols } }
    }),
  removeDataTypeColumn: (index) =>
    set((s) => ({ config: { ...s.config, datatype_columns: s.config.datatype_columns.filter((_, i) => i !== index) } })),

  // JsonSchema
  addJsonSchemaColumn: (col) =>
    set((s) => ({ config: { ...s.config, json_schema_columns: [...s.config.json_schema_columns, col] } })),
  updateJsonSchemaColumn: (index, col) =>
    set((s) => {
      const cols = [...s.config.json_schema_columns]; cols[index] = col
      return { config: { ...s.config, json_schema_columns: cols } }
    }),
  removeJsonSchemaColumn: (index) =>
    set((s) => ({ config: { ...s.config, json_schema_columns: s.config.json_schema_columns.filter((_, i) => i !== index) } })),

  // String list setters
  setHashColumns: (cols) => set((s) => ({ config: { ...s.config, hash_columns: cols } })),
  setNullCheckColumns: (cols) => set((s) => ({ config: { ...s.config, null_check_columns: cols } })),
  setNullRatioColumns: (cols) => set((s) => ({ config: { ...s.config, null_ratio_columns: cols } })),
  setEmptyStringColumns: (cols) => set((s) => ({ config: { ...s.config, empty_string_columns: cols } })),
  setDistributionColumns: (cols) => set((s) => ({ config: { ...s.config, distribution_columns: cols } })),
  setPercentileColumns: (cols) => set((s) => ({ config: { ...s.config, percentile_columns: cols } })),
  setHistogramColumns: (cols) => set((s) => ({ config: { ...s.config, histogram_columns: cols } })),
  setNonNegativeColumns: (cols) => set((s) => ({ config: { ...s.config, non_negative_columns: cols } })),
  setThresholdColumns: (cols) => set((s) => ({ config: { ...s.config, threshold_columns: cols } })),
  setLengthColumns: (cols) => set((s) => ({ config: { ...s.config, length_columns: cols } })),
  setTrimColumns: (cols) => set((s) => ({ config: { ...s.config, trim_columns: cols } })),
  setCaseColumns: (cols) => set((s) => ({ config: { ...s.config, case_columns: cols } })),
  setCompareColumns: (cols) => set((s) => ({ config: { ...s.config, compare_columns: cols } })),
  setTimestampColumns: (cols) => set((s) => ({ config: { ...s.config, timestamp_columns: cols } })),
  setDateRangeColumns: (cols) => set((s) => ({ config: { ...s.config, date_range_columns: cols } })),
  setPrimaryKeys: (keys) => set((s) => ({ config: { ...s.config, primary_keys: keys } })),
}))
