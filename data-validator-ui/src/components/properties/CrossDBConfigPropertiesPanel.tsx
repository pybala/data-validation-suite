import React, { useState } from 'react'
import {
  Box, Typography, TextField, Select, MenuItem, FormControl, InputLabel,
  Divider, Button, IconButton, Chip, Accordion, AccordionSummary, AccordionDetails,
} from '@mui/material'
import AddIcon from '@mui/icons-material/Add'
import DeleteIcon from '@mui/icons-material/Delete'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { useCrossDbStore, CrossDbLayerType, CrossDbAggregateColumn } from '../../store/crossDbStore'

// ── Chip-based multi-value input ──────────────────────────────────────────────

function ChipListInput({
  label, values, onChange,
}: { label: string; values: string[]; onChange: (v: string[]) => void }) {
  const [inputVal, setInputVal] = useState('')
  const add = () => {
    const v = inputVal.trim()
    if (v && !values.includes(v)) onChange([...values, v])
    setInputVal('')
  }
  return (
    <Box>
      <Box display="flex" gap={1} mb={0.5}>
        <TextField
          size="small" label={label} value={inputVal}
          onChange={(e) => setInputVal(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } }}
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 12 } }}
        />
        <IconButton size="small" onClick={add} sx={{ border: '1px solid #e0e0e0', borderRadius: 1 }}>
          <AddIcon fontSize="small" />
        </IconButton>
      </Box>
      {values.length > 0 && (
        <Box display="flex" flexWrap="wrap" gap={0.5}>
          {values.map((v) => (
            <Chip key={v} label={v} size="small" onDelete={() => onChange(values.filter((x) => x !== v))}
              sx={{ fontSize: 11 }} />
          ))}
        </Box>
      )}
    </Box>
  )
}

// ── Section header ────────────────────────────────────────────────────────────

function SectionHeader({ title }: { title: string }) {
  return (
    <Typography variant="caption" fontWeight={700} color="text.secondary"
      sx={{ fontSize: 10, letterSpacing: 1, textTransform: 'uppercase', mt: 1.5, display: 'block' }}>
      {title}
    </Typography>
  )
}

// ── Connection Panel (Source & Target DB config) ───────────────────────────────

function ConnectionPanel() {
  const { config, updateConfig } = useCrossDbStore()
  const isSrcBQ = config.source_type === 'bigquery'
  const isTgtSF = config.target_type === 'snowflake'

  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      {/* ── Source ── */}
      <SectionHeader title="Source Database" />
      <FormControl size="small" fullWidth>
        <InputLabel sx={{ fontSize: 12 }}>Source Type</InputLabel>
        <Select
          value={config.source_type} label="Source Type"
          onChange={(e) => updateConfig({ source_type: e.target.value as 'bigquery' | 'snowflake' })}
          sx={{ fontSize: 12 }}
        >
          <MenuItem value="bigquery">BigQuery</MenuItem>
          <MenuItem value="snowflake">Snowflake</MenuItem>
        </Select>
      </FormControl>

      {isSrcBQ ? (
        <>
          <TextField size="small" label="Source Project" value={config.source_project}
            onChange={(e) => updateConfig({ source_project: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
          <TextField size="small" label="Source Dataset" value={config.source_dataset}
            onChange={(e) => updateConfig({ source_dataset: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
        </>
      ) : (
        <>
          <TextField size="small" label="Source Database" value={config.source_database}
            onChange={(e) => updateConfig({ source_database: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
          <TextField size="small" label="Source Schema" value={config.source_schema}
            onChange={(e) => updateConfig({ source_schema: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
        </>
      )}
      <TextField size="small" label="Source Table" value={config.source_table}
        onChange={(e) => updateConfig({ source_table: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />

      <Divider />

      {/* ── Target ── */}
      <SectionHeader title="Target Database" />
      <FormControl size="small" fullWidth>
        <InputLabel sx={{ fontSize: 12 }}>Target Type</InputLabel>
        <Select
          value={config.target_type} label="Target Type"
          onChange={(e) => updateConfig({ target_type: e.target.value as 'bigquery' | 'snowflake' })}
          sx={{ fontSize: 12 }}
        >
          <MenuItem value="bigquery">BigQuery</MenuItem>
          <MenuItem value="snowflake">Snowflake</MenuItem>
        </Select>
      </FormControl>

      {isTgtSF ? (
        <>
          <TextField size="small" label="Target Database" value={config.target_database}
            onChange={(e) => updateConfig({ target_database: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
          <TextField size="small" label="Target Schema" value={config.target_schema}
            onChange={(e) => updateConfig({ target_schema: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
        </>
      ) : (
        <>
          <TextField size="small" label="Target Project" value={config.target_project}
            onChange={(e) => updateConfig({ target_project: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
          <TextField size="small" label="Target Dataset" value={config.target_dataset}
            onChange={(e) => updateConfig({ target_dataset: e.target.value })}
            sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
        </>
      )}
      <TextField size="small" label="Target Table" value={config.target_table}
        onChange={(e) => updateConfig({ target_table: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />

      <Divider />

      {/* ── Keys & Filters ── */}
      <SectionHeader title="Keys & Filters" />
      <ChipListInput
        label="Primary Keys (Enter to add)"
        values={config.primary_keys}
        onChange={(v) => updateConfig({ primary_keys: v })}
      />
      <TextField size="small" label="Row Filter (WHERE clause)" value={config.row_filter}
        onChange={(e) => updateConfig({ row_filter: e.target.value })}
        multiline rows={2}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
    </Box>
  )
}

// ── Layer-specific panels ─────────────────────────────────────────────────────

function AggregatePanel() {
  const { config, addAggregateColumn, removeAggregateColumn } = useCrossDbStore()
  const [newCol, setNewCol] = useState<CrossDbAggregateColumn>({ column: '', functions: [], group_by: [], agg_func: '' })
  const FN_OPTIONS = ['sum', 'min', 'max', 'avg', 'distinct_count']

  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>
        Define aggregate functions to compare between source and target.
      </Typography>
      {config.aggregate_columns.map((ac, idx) => (
        <Box key={idx} sx={{ border: '1px solid #e0e0e0', borderRadius: 1.5, p: 1, position: 'relative' }}>
          <IconButton size="small" sx={{ position: 'absolute', top: 4, right: 4 }} onClick={() => removeAggregateColumn(idx)}>
            <DeleteIcon fontSize="small" />
          </IconButton>
          <Typography variant="caption" fontWeight={700} sx={{ fontSize: 11 }}>{ac.column}</Typography>
          <Box display="flex" flexWrap="wrap" gap={0.5} mt={0.5}>
            {ac.functions.map((f) => <Chip key={f} label={f} size="small" sx={{ fontSize: 10 }} />)}
          </Box>
          {ac.group_by.length > 0 && (
            <Typography variant="caption" color="text.secondary" sx={{ fontSize: 10 }}>Group by: {ac.group_by.join(', ')}</Typography>
          )}
        </Box>
      ))}
      <Divider />
      <SectionHeader title="Add Aggregate Column" />
      <TextField size="small" label="Column Name" value={newCol.column}
        onChange={(e) => setNewCol({ ...newCol, column: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
      <FormControl size="small" fullWidth>
        <InputLabel sx={{ fontSize: 12 }}>Functions</InputLabel>
        <Select multiple value={newCol.functions} label="Functions"
          onChange={(e) => setNewCol({ ...newCol, functions: e.target.value as CrossDbAggregateColumn['functions'] })}
          renderValue={(selected) => (selected as string[]).join(', ')} sx={{ fontSize: 12 }}>
          {FN_OPTIONS.map((f) => <MenuItem key={f} value={f} sx={{ fontSize: 12 }}>{f}</MenuItem>)}
        </Select>
      </FormControl>
      <Button size="small" variant="outlined" startIcon={<AddIcon />}
        disabled={!newCol.column || newCol.functions.length === 0}
        onClick={() => { addAggregateColumn(newCol); setNewCol({ column: '', functions: [], group_by: [], agg_func: '' }) }}>
        Add
      </Button>
    </Box>
  )
}

function HashPanel() {
  const { config, setHashColumns } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1}>
      <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>
        Columns to include in hash comparison.
      </Typography>
      <ChipListInput label="Hash Column (Enter to add)" values={config.hash_columns} onChange={setHashColumns} />
    </Box>
  )
}

function NullPanel() {
  const { config, setNullCheckColumns, setNullRatioColumns, setEmptyStringColumns } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <SectionHeader title="Null Check Columns" />
      <ChipListInput label="Column" values={config.null_check_columns} onChange={setNullCheckColumns} />
      <SectionHeader title="Null Ratio Columns" />
      <ChipListInput label="Column" values={config.null_ratio_columns} onChange={setNullRatioColumns} />
      <SectionHeader title="Empty String Columns" />
      <ChipListInput label="Column" values={config.empty_string_columns} onChange={setEmptyStringColumns} />
    </Box>
  )
}

function RangePanel() {
  const { config, addRangeColumn, removeRangeColumn, setNonNegativeColumns, setThresholdColumns } = useCrossDbStore()
  const [col, setCol] = useState('')
  const [minV, setMinV] = useState('')
  const [maxV, setMaxV] = useState('')

  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <SectionHeader title="Range Validation Columns" />
      {config.range_columns.map((rc, idx) => (
        <Box key={idx} sx={{ border: '1px solid #e0e0e0', borderRadius: 1, p: 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography variant="caption" sx={{ fontSize: 11 }}>
            {rc.column}: [{rc.min ?? '–'}, {rc.max ?? '–'}]
          </Typography>
          <IconButton size="small" onClick={() => removeRangeColumn(idx)}><DeleteIcon fontSize="small" /></IconButton>
        </Box>
      ))}
      <Box display="flex" gap={1}>
        <TextField size="small" label="Column" value={col} onChange={(e) => setCol(e.target.value)} sx={{ flex: 2, '& .MuiInputBase-input': { fontSize: 12 } }} />
        <TextField size="small" label="Min" value={minV} onChange={(e) => setMinV(e.target.value)} sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 12 } }} />
        <TextField size="small" label="Max" value={maxV} onChange={(e) => setMaxV(e.target.value)} sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 12 } }} />
      </Box>
      <Button size="small" variant="outlined" startIcon={<AddIcon />} disabled={!col}
        onClick={() => {
          addRangeColumn({ column: col, min: minV ? Number(minV) : undefined, max: maxV ? Number(maxV) : undefined })
          setCol(''); setMinV(''); setMaxV('')
        }}>
        Add Range
      </Button>
      <Divider />
      <SectionHeader title="Non-Negative Columns" />
      <ChipListInput label="Column" values={config.non_negative_columns} onChange={setNonNegativeColumns} />
      <SectionHeader title="Threshold Columns" />
      <ChipListInput label="Column" values={config.threshold_columns} onChange={setThresholdColumns} />
    </Box>
  )
}

function SamplingPanel() {
  const { config, updateConfig } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <TextField size="small" label="Random Sample Size" type="number" value={config.random_sample_size}
        onChange={(e) => updateConfig({ random_sample_size: Number(e.target.value) })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
      <TextField size="small" label="Stratified Column" value={config.stratified_column}
        onChange={(e) => updateConfig({ stratified_column: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
      <TextField size="small" label="Stratified Sample Size" type="number" value={config.stratified_sample_size}
        onChange={(e) => updateConfig({ stratified_sample_size: Number(e.target.value) })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
    </Box>
  )
}

function IncrementalPanel() {
  const { config, updateConfig } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <TextField size="small" label="Incremental Column" value={config.incremental_column}
        onChange={(e) => updateConfig({ incremental_column: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
      <TextField size="small" label="Incremental Start" value={config.incremental_start}
        onChange={(e) => updateConfig({ incremental_start: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
      <TextField size="small" label="Incremental End" value={config.incremental_end}
        onChange={(e) => updateConfig({ incremental_end: e.target.value })}
        sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
    </Box>
  )
}

function DistributionPanel() {
  const { config, setDistributionColumns, setPercentileColumns, setHistogramColumns } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <SectionHeader title="Distribution Columns" />
      <ChipListInput label="Column" values={config.distribution_columns} onChange={setDistributionColumns} />
      <SectionHeader title="Percentile Columns" />
      <ChipListInput label="Column" values={config.percentile_columns} onChange={setPercentileColumns} />
      <SectionHeader title="Histogram Columns" />
      <ChipListInput label="Column" values={config.histogram_columns} onChange={setHistogramColumns} />
    </Box>
  )
}

function RegexPanel() {
  const { config, addRegexColumn, removeRegexColumn, setTrimColumns, setCaseColumns } = useCrossDbStore()
  const [col, setCol] = useState('')
  const [pat, setPat] = useState('')
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <SectionHeader title="Regex Columns" />
      {config.regex_columns.map((rc, idx) => (
        <Box key={idx} sx={{ border: '1px solid #e0e0e0', borderRadius: 1, p: 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography variant="caption" sx={{ fontSize: 11 }}>{rc.column}: <code>{rc.pattern}</code></Typography>
          <IconButton size="small" onClick={() => removeRegexColumn(idx)}><DeleteIcon fontSize="small" /></IconButton>
        </Box>
      ))}
      <Box display="flex" gap={1}>
        <TextField size="small" label="Column" value={col} onChange={(e) => setCol(e.target.value)} sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 12 } }} />
        <TextField size="small" label="Pattern" value={pat} onChange={(e) => setPat(e.target.value)} sx={{ flex: 2, '& .MuiInputBase-input': { fontSize: 12 } }} />
      </Box>
      <Button size="small" variant="outlined" startIcon={<AddIcon />} disabled={!col || !pat}
        onClick={() => { addRegexColumn({ column: col, pattern: pat }); setCol(''); setPat('') }}>
        Add Regex
      </Button>
      <Divider />
      <SectionHeader title="Trim Whitespace Columns" />
      <ChipListInput label="Column" values={config.trim_columns} onChange={setTrimColumns} />
      <SectionHeader title="Case Sensitivity Columns" />
      <ChipListInput label="Column" values={config.case_columns} onChange={setCaseColumns} />
    </Box>
  )
}

function LengthPanel() {
  const { config, setLengthColumns } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <SectionHeader title="Length Check Columns" />
      <ChipListInput label="Column" values={config.length_columns} onChange={setLengthColumns} />
    </Box>
  )
}

function EnumPanel() {
  const { config, addEnumColumn, removeEnumColumn } = useCrossDbStore()
  const [col, setCol] = useState('')
  const [val, setVal] = useState('')
  const [vals, setVals] = useState<string[]>([])
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      {config.enum_columns.map((ec, idx) => (
        <Box key={idx} sx={{ border: '1px solid #e0e0e0', borderRadius: 1, p: 1, position: 'relative' }}>
          <IconButton size="small" sx={{ position: 'absolute', top: 4, right: 4 }} onClick={() => removeEnumColumn(idx)}>
            <DeleteIcon fontSize="small" />
          </IconButton>
          <Typography variant="caption" fontWeight={700} sx={{ fontSize: 11 }}>{ec.column}</Typography>
          <Box display="flex" flexWrap="wrap" gap={0.5} mt={0.5}>
            {ec.allowed_values.map((v) => <Chip key={v} label={v} size="small" sx={{ fontSize: 10 }} />)}
          </Box>
        </Box>
      ))}
      <Divider />
      <SectionHeader title="Add Enum Column" />
      <TextField size="small" label="Column" value={col} onChange={(e) => setCol(e.target.value)} sx={{ '& .MuiInputBase-input': { fontSize: 12 } }} />
      <Box display="flex" gap={1}>
        <TextField size="small" label="Allowed Value" value={val}
          onChange={(e) => setVal(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); if (val.trim()) { setVals([...vals, val.trim()]); setVal('') } } }}
          sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 12 } }} />
        <IconButton size="small" onClick={() => { if (val.trim()) { setVals([...vals, val.trim()]); setVal('') } }} sx={{ border: '1px solid #e0e0e0', borderRadius: 1 }}>
          <AddIcon fontSize="small" />
        </IconButton>
      </Box>
      {vals.length > 0 && (
        <Box display="flex" flexWrap="wrap" gap={0.5}>
          {vals.map((v) => <Chip key={v} label={v} size="small" onDelete={() => setVals(vals.filter((x) => x !== v))} sx={{ fontSize: 10 }} />)}
        </Box>
      )}
      <Button size="small" variant="outlined" startIcon={<AddIcon />} disabled={!col || vals.length === 0}
        onClick={() => { addEnumColumn({ column: col, allowed_values: vals }); setCol(''); setVals([]) }}>
        Add Enum
      </Button>
    </Box>
  )
}

function RowLevelPanel() {
  const { config, setCompareColumns } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>
        Columns to compare in row-level diff. Leave empty to compare all columns.
      </Typography>
      <ChipListInput label="Compare Column" values={config.compare_columns} onChange={setCompareColumns} />
    </Box>
  )
}

function TimePanel() {
  const { config, setTimestampColumns, setDateRangeColumns } = useCrossDbStore()
  return (
    <Box display="flex" flexDirection="column" gap={1.5}>
      <SectionHeader title="Timestamp Columns" />
      <ChipListInput label="Column" values={config.timestamp_columns} onChange={setTimestampColumns} />
      <SectionHeader title="Date Range Columns" />
      <ChipListInput label="Column" values={config.date_range_columns} onChange={setDateRangeColumns} />
    </Box>
  )
}

// ── Layer type → panel mapping ─────────────────────────────────────────────────
// Maps layer types that have layer-specific config (beyond the base connection config)

const LAYER_SPECIFIC_PANELS: Partial<Record<CrossDbLayerType, React.FC>> = {
  source_minus_target: RowLevelPanel,
  target_minus_source: RowLevelPanel,
  symmetric_difference: RowLevelPanel,
  missing_row_detection: RowLevelPanel,
  full_outer_join_mismatch: RowLevelPanel,
  column_value_mismatch_count: RowLevelPanel,
  row_level_diff_sample: RowLevelPanel,
  aggregate_validation: AggregatePanel,
  grouped_aggregate_validation: AggregatePanel,
  table_hash_validation: HashPanel,
  column_hash_validation: HashPanel,
  random_sampling_validation: SamplingPanel,
  stratified_sampling: SamplingPanel,
  column_distribution_validation: DistributionPanel,
  percentile_validation: DistributionPanel,
  histogram_validation: DistributionPanel,
  null_validation: NullPanel,
  null_ratio_validation: NullPanel,
  empty_string_validation: NullPanel,
  range_validation: RangePanel,
  non_negative_validation: RangePanel,
  threshold_validation: RangePanel,
  regex_validation: RegexPanel,
  trim_whitespace_validation: RegexPanel,
  case_sensitivity_validation: RegexPanel,
  enum_validation: EnumPanel,
  reference_data_validation: EnumPanel,
  partition_row_count_validation: undefined,
  conditional_aggregate_validation: AggregatePanel,
  partition_hash_validation: HashPanel,
  length_validation: LengthPanel,
  array_length_validation: undefined,
  nested_field_validation: undefined,
  derived_column_validation: undefined,
  cross_column_validation: undefined,
  conditional_logic_validation: undefined,
  timestamp_precision_validation: TimePanel,
  timezone_alignment_validation: TimePanel,
  date_range_validation: TimePanel,
  incremental_row_count_validation: IncrementalPanel,
  watermark_validation: IncrementalPanel,
  late_arrival_detection: IncrementalPanel,
}

// ── Main export ────────────────────────────────────────────────────────────────

export function CrossDBConfigPropertiesPanel() {
  const { canvasBlocks, selectedBlockId } = useCrossDbStore()
  const selectedBlock = canvasBlocks.find((b) => b.id === selectedBlockId)
  const LayerPanel = selectedBlock ? LAYER_SPECIFIC_PANELS[selectedBlock.type] : undefined

  return (
    <Box sx={{ width: 300, borderLeft: '1px solid', borderColor: 'divider', height: '100%', overflowY: 'auto', bgcolor: 'background.default', display: 'flex', flexDirection: 'column' }}>
      {/* ── Header ── */}
      <Box sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', position: 'sticky', top: 0, zIndex: 1 }}>
        <Typography variant="subtitle2" fontWeight={700} sx={{ fontSize: 12 }}>
          Configuration
        </Typography>
        <Typography variant="caption" color="text.secondary" sx={{ fontSize: 10 }}>
          Source & Target DB · Layer Settings
        </Typography>
      </Box>

      <Box sx={{ flex: 1, overflowY: 'auto' }}>
        {/* ── Always-visible: Source & Target Connection ── */}
        <Accordion defaultExpanded disableGutters elevation={0}
          sx={{ '&:before': { display: 'none' }, borderBottom: '1px solid', borderColor: 'divider' }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon sx={{ fontSize: 16 }} />}
            sx={{ minHeight: 36, px: 2, py: 0, bgcolor: 'rgba(88,166,255,0.08)', '& .MuiAccordionSummary-content': { my: 0.5 } }}>
            <Box display="flex" alignItems="center" gap={0.75}>
              <Typography sx={{ fontSize: 13 }}>🔗</Typography>
              <Typography variant="caption" fontWeight={700} color="primary.main" sx={{ fontSize: 11 }}>
                Source &amp; Target DB
              </Typography>
            </Box>
          </AccordionSummary>
          <AccordionDetails sx={{ px: 2, pb: 2, pt: 1 }}>
            <ConnectionPanel />
          </AccordionDetails>
        </Accordion>

        {/* ── Layer-specific config (only when a block is selected) ── */}
        {selectedBlock ? (
          <Accordion defaultExpanded disableGutters elevation={0}
            sx={{ '&:before': { display: 'none' } }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon sx={{ fontSize: 16 }} />}
              sx={{ minHeight: 36, px: 2, py: 0, bgcolor: 'action.hover', '& .MuiAccordionSummary-content': { my: 0.5 } }}>
              <Box display="flex" alignItems="center" gap={0.75}>
                <Typography sx={{ fontSize: 13 }}>⚙️</Typography>
                <Typography variant="caption" fontWeight={700} color="text.primary" sx={{ fontSize: 11 }}>
                  {selectedBlock.label}
                </Typography>
              </Box>
            </AccordionSummary>
            <AccordionDetails sx={{ px: 2, pb: 2, pt: 1 }}>
              {LayerPanel ? (
                <LayerPanel />
              ) : (
                <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>
                  This layer uses the source &amp; target configuration above. No additional settings needed.
                </Typography>
              )}
            </AccordionDetails>
          </Accordion>
        ) : (
          <Box sx={{ px: 2, py: 3, textAlign: 'center' }}>
            <Typography sx={{ fontSize: 24, mb: 1 }}>🖱️</Typography>
            <Typography variant="body2" color="text.secondary" sx={{ fontSize: 12 }}>
              Click a layer on the canvas to configure layer-specific settings
            </Typography>
          </Box>
        )}
      </Box>
    </Box>
  )
}
