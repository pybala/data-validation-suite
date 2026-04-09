import { create } from 'zustand'

// ── Layer types ──────────────────────────────────────────────────────────────

export type ValidationLayerType =
  | 'metadata_validation'
  | 'row_count_validation'
  | 'primary_key_uniqueness'
  | 'aggregate_validation'
  | 'hash_validation'
  | 'random_sampling'
  | 'column_distribution'
  | 'partition_validation'
  | 'null_validation'
  | 'column_checksum'
  | 'datatype_validation'
  | 'enum_validation'
  | 'range_validation'
  | 'regex_validation'
  | 'duplicate_row_validation'
  | 'json_schema_validation'
  | 'non_negative_validation'

// Backward compat alias
export type BlockType = ValidationLayerType

// ── Column types ─────────────────────────────────────────────────────────────

export type AggregateFunction = 'sum' | 'min' | 'max' | 'avg' | 'distinct_count'

export interface AggregateColumn {
  column: string
  functions: AggregateFunction[]
}

export interface DataTypeColumn {
  column: string
  expected_type: 'integer' | 'float' | 'string' | 'boolean' | 'date' | 'timestamp'
}

// Alias for internal use
export type DatatypeColumn = DataTypeColumn

export interface EnumColumn {
  column: string
  allowed_values: string[]
}

export interface RangeColumn {
  column: string
  min?: number
  max?: number
}

export interface RegexColumn {
  column: string
  pattern: string
}

export interface JsonSchemaColumn {
  column: string
  required_keys: string[]
}

// ── Canvas block ──────────────────────────────────────────────────────────────

export interface CanvasBlock {
  id: string
  type: ValidationLayerType
  label: string
}

// ── Config sub-types ──────────────────────────────────────────────────────────

export interface FileFormat {
  file_type: string
  delimiter?: string
  enclosed_by?: string
  escape_char?: string
  has_header?: boolean
  skip_rows?: number
  null_values?: string[]
  encoding?: string
}

export interface PartitionConfig {
  enabled: boolean
  column?: string
  type?: string
}

export type ValidationLayers = {
  [K in ValidationLayerType]: boolean
}

// ── Main config ───────────────────────────────────────────────────────────────

export interface ValidationConfig {
  project: string
  dataset: string
  table: string
  file_path: string
  file_format: FileFormat
  primary_keys: string[]
  partition: PartitionConfig
  random_sample_size: number
  validation_layers: ValidationLayers
  aggregate_columns: AggregateColumn[]
  distribution_columns: string[]
  null_check_columns: string[]
  column_checksum_columns: string[]
  datatype_columns: DataTypeColumn[]
  enum_columns: EnumColumn[]
  range_columns: RangeColumn[]
  regex_columns: RegexColumn[]
  json_schema_columns: JsonSchemaColumn[]
  non_negative_columns: string[]
}

// ── Defaults ──────────────────────────────────────────────────────────────────

const defaultLayers: ValidationLayers = {
  metadata_validation: false,
  row_count_validation: false,
  primary_key_uniqueness: false,
  aggregate_validation: false,
  hash_validation: false,
  random_sampling: false,
  column_distribution: false,
  partition_validation: false,
  null_validation: false,
  column_checksum: false,
  datatype_validation: false,
  enum_validation: false,
  range_validation: false,
  regex_validation: false,
  duplicate_row_validation: false,
  json_schema_validation: false,
  non_negative_validation: false,
}

const defaultConfig: ValidationConfig = {
  project: '',
  dataset: '',
  table: '',
  file_path: '',
  file_format: { file_type: 'csv' },
  primary_keys: [],
  partition: { enabled: false },
  random_sample_size: 100,
  validation_layers: { ...defaultLayers },
  aggregate_columns: [],
  distribution_columns: [],
  null_check_columns: [],
  column_checksum_columns: [],
  datatype_columns: [],
  enum_columns: [],
  range_columns: [],
  regex_columns: [],
  json_schema_columns: [],
  non_negative_columns: [],
}

// ── Store interface ───────────────────────────────────────────────────────────

interface ValidationStore {
  config: ValidationConfig
  canvasBlocks: CanvasBlock[]
  selectedBlockId: string | null
  currentConfigId: string | null
  currentRunId: string | null

  updateConfig: (updates: Partial<ValidationConfig>) => void
  updateFileFormat: (updates: Partial<FileFormat>) => void
  updatePartition: (updates: Partial<PartitionConfig>) => void
  setPrimaryKeys: (keys: string[]) => void
  setDistributionColumns: (cols: string[]) => void
  setNullCheckColumns: (cols: string[]) => void
  setChecksumColumns: (cols: string[]) => void
  setNonNegativeColumns: (cols: string[]) => void

  addAggregateColumn: (col?: Partial<AggregateColumn>) => void
  updateAggregateColumn: (index: number, updates: Partial<AggregateColumn>) => void
  removeAggregateColumn: (index: number) => void

  addDatatypeColumn: (col?: Partial<DataTypeColumn>) => void
  updateDatatypeColumn: (index: number, updates: Partial<DataTypeColumn>) => void
  removeDatatypeColumn: (index: number) => void

  addEnumColumn: (col?: Partial<EnumColumn>) => void
  updateEnumColumn: (index: number, updates: Partial<EnumColumn>) => void
  removeEnumColumn: (index: number) => void

  addRangeColumn: (col?: Partial<RangeColumn>) => void
  updateRangeColumn: (index: number, updates: Partial<RangeColumn>) => void
  removeRangeColumn: (index: number) => void

  addRegexColumn: (col?: Partial<RegexColumn>) => void
  updateRegexColumn: (index: number, updates: Partial<RegexColumn>) => void
  removeRegexColumn: (index: number) => void

  addJsonSchemaColumn: (col?: Partial<JsonSchemaColumn>) => void
  updateJsonSchemaColumn: (index: number, updates: Partial<JsonSchemaColumn>) => void
  removeJsonSchemaColumn: (index: number) => void

  addBlock: (block: CanvasBlock) => void
  removeBlock: (id: string) => void
  reorderBlocks: (activeId: string, overId: string) => void
  setSelectedBlockId: (id: string | null) => void
  resetConfig: () => void
  loadConfig: (config: ValidationConfig, blocks: CanvasBlock[]) => void
  setCurrentConfigId: (id: string | null) => void
  setCurrentRunId: (id: string | null) => void
}

// ── Store implementation ──────────────────────────────────────────────────────

export const useValidationStore = create<ValidationStore>((set) => ({
  config: { ...defaultConfig, validation_layers: { ...defaultLayers } },
  canvasBlocks: [],
  selectedBlockId: null,
  currentConfigId: null,
  currentRunId: null,

  updateConfig: (updates) =>
    set((state) => ({ config: { ...state.config, ...updates } })),

  updateFileFormat: (updates) =>
    set((state) => ({
      config: { ...state.config, file_format: { ...state.config.file_format, ...updates } },
    })),

  updatePartition: (updates) =>
    set((state) => ({
      config: { ...state.config, partition: { ...state.config.partition, ...updates } },
    })),

  setPrimaryKeys: (keys) =>
    set((state) => ({ config: { ...state.config, primary_keys: keys } })),

  setDistributionColumns: (cols) =>
    set((state) => ({ config: { ...state.config, distribution_columns: cols } })),

  setNullCheckColumns: (cols) =>
    set((state) => ({ config: { ...state.config, null_check_columns: cols } })),

  setChecksumColumns: (cols) =>
    set((state) => ({ config: { ...state.config, column_checksum_columns: cols } })),

  setNonNegativeColumns: (cols) =>
    set((state) => ({ config: { ...state.config, non_negative_columns: cols } })),

  addAggregateColumn: (col) =>
    set((state) => ({
      config: {
        ...state.config,
        aggregate_columns: [...state.config.aggregate_columns, { column: '', functions: [], ...col }],
      },
    })),

  updateAggregateColumn: (index, updates) =>
    set((state) => {
      const cols = [...state.config.aggregate_columns]
      cols[index] = { ...cols[index], ...updates }
      return { config: { ...state.config, aggregate_columns: cols } }
    }),

  removeAggregateColumn: (index) =>
    set((state) => ({
      config: {
        ...state.config,
        aggregate_columns: state.config.aggregate_columns.filter((_, i) => i !== index),
      },
    })),

  addDatatypeColumn: (col) =>
    set((state) => ({
      config: {
        ...state.config,
        datatype_columns: [
          ...state.config.datatype_columns,
          { column: '', expected_type: 'string' as const, ...col },
        ],
      },
    })),

  updateDatatypeColumn: (index, updates) =>
    set((state) => {
      const cols = [...state.config.datatype_columns]
      cols[index] = { ...cols[index], ...updates }
      return { config: { ...state.config, datatype_columns: cols } }
    }),

  removeDatatypeColumn: (index) =>
    set((state) => ({
      config: {
        ...state.config,
        datatype_columns: state.config.datatype_columns.filter((_, i) => i !== index),
      },
    })),

  addEnumColumn: (col) =>
    set((state) => ({
      config: {
        ...state.config,
        enum_columns: [...state.config.enum_columns, { column: '', allowed_values: [], ...col }],
      },
    })),

  updateEnumColumn: (index, updates) =>
    set((state) => {
      const cols = [...state.config.enum_columns]
      cols[index] = { ...cols[index], ...updates }
      return { config: { ...state.config, enum_columns: cols } }
    }),

  removeEnumColumn: (index) =>
    set((state) => ({
      config: {
        ...state.config,
        enum_columns: state.config.enum_columns.filter((_, i) => i !== index),
      },
    })),

  addRangeColumn: (col) =>
    set((state) => ({
      config: {
        ...state.config,
        range_columns: [...state.config.range_columns, { column: '', ...col }],
      },
    })),

  updateRangeColumn: (index, updates) =>
    set((state) => {
      const cols = [...state.config.range_columns]
      cols[index] = { ...cols[index], ...updates }
      return { config: { ...state.config, range_columns: cols } }
    }),

  removeRangeColumn: (index) =>
    set((state) => ({
      config: {
        ...state.config,
        range_columns: state.config.range_columns.filter((_, i) => i !== index),
      },
    })),

  addRegexColumn: (col) =>
    set((state) => ({
      config: {
        ...state.config,
        regex_columns: [...state.config.regex_columns, { column: '', pattern: '', ...col }],
      },
    })),

  updateRegexColumn: (index, updates) =>
    set((state) => {
      const cols = [...state.config.regex_columns]
      cols[index] = { ...cols[index], ...updates }
      return { config: { ...state.config, regex_columns: cols } }
    }),

  removeRegexColumn: (index) =>
    set((state) => ({
      config: {
        ...state.config,
        regex_columns: state.config.regex_columns.filter((_, i) => i !== index),
      },
    })),

  addJsonSchemaColumn: (col) =>
    set((state) => ({
      config: {
        ...state.config,
        json_schema_columns: [
          ...state.config.json_schema_columns,
          { column: '', required_keys: [], ...col },
        ],
      },
    })),

  updateJsonSchemaColumn: (index, updates) =>
    set((state) => {
      const cols = [...state.config.json_schema_columns]
      cols[index] = { ...cols[index], ...updates }
      return { config: { ...state.config, json_schema_columns: cols } }
    }),

  removeJsonSchemaColumn: (index) =>
    set((state) => ({
      config: {
        ...state.config,
        json_schema_columns: state.config.json_schema_columns.filter((_, i) => i !== index),
      },
    })),

  addBlock: (block) =>
    set((state) => {
      if (state.canvasBlocks.find((b) => b.type === block.type)) return state
      const newBlocks = [...state.canvasBlocks, block]
      const newLayers = { ...state.config.validation_layers, [block.type]: true }
      return {
        canvasBlocks: newBlocks,
        config: { ...state.config, validation_layers: newLayers },
      }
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
      const oldIndex = state.canvasBlocks.findIndex((b) => b.id === activeId)
      const newIndex = state.canvasBlocks.findIndex((b) => b.id === overId)
      if (oldIndex === -1 || newIndex === -1) return state
      const arr = [...state.canvasBlocks]
      const [moved] = arr.splice(oldIndex, 1)
      arr.splice(newIndex, 0, moved)
      return { canvasBlocks: arr }
    }),

  setSelectedBlockId: (id) => set({ selectedBlockId: id }),

  resetConfig: () =>
    set({
      config: { ...defaultConfig, validation_layers: { ...defaultLayers } },
      canvasBlocks: [],
      selectedBlockId: null,
      currentConfigId: null,
    }),

  loadConfig: (config, blocks) =>
    set({ config, canvasBlocks: blocks, selectedBlockId: null }),

  setCurrentConfigId: (id) => set({ currentConfigId: id }),
  setCurrentRunId: (id) => set({ currentRunId: id }),
}))
