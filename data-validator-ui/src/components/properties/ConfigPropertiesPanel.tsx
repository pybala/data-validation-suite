import React, { useState } from 'react'
import {
  Box,
  Typography,
  TextField,
  Switch,
  FormControlLabel,
  Select,
  MenuItem,
  InputLabel,
  FormControl,
  Chip,
  Button,
  Divider,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  IconButton,
  Paper,
  Checkbox,
  ListItemText,
  OutlinedInput,
  SelectChangeEvent,
} from '@mui/material'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import AddIcon from '@mui/icons-material/Add'
import DeleteIcon from '@mui/icons-material/Delete'
import {
  useValidationStore,
  AggregateFunction,
  DataTypeColumn,
  EnumColumn,
  RangeColumn,
  RegexColumn,
  JsonSchemaColumn,
} from '../../store/validationStore'
import { TOOLBAR_ITEMS } from '../toolbar/ValidationToolbar'

const AGGREGATE_FUNCTIONS: AggregateFunction[] = ['sum', 'min', 'max', 'avg', 'distinct_count']

const EXPECTED_TYPES: DataTypeColumn['expected_type'][] = [
  'integer',
  'float',
  'string',
  'boolean',
  'date',
  'timestamp',
]

// ─── Reusable Tag Editor ────────────────────────────────────────────────────

function TagEditor({
  label,
  values,
  onChange,
  placeholder,
}: {
  label: string
  values: string[]
  onChange: (vals: string[]) => void
  placeholder?: string
}) {
  const [input, setInput] = useState('')

  const addTag = () => {
    const trimmed = input.trim()
    if (trimmed && !values.includes(trimmed)) {
      onChange([...values, trimmed])
      setInput('')
    }
  }

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={0.5} display="block">
        {label}
      </Typography>
      <Box display="flex" flexWrap="wrap" gap={0.5} mb={0.5}>
        {values.map((v) => (
          <Chip key={v} label={v} size="small" onDelete={() => onChange(values.filter((x) => x !== v))} />
        ))}
      </Box>
      <Box display="flex" gap={0.5}>
        <TextField
          size="small"
          fullWidth
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && addTag()}
          placeholder={placeholder || 'Enter value and press Enter'}
          inputProps={{ style: { fontSize: 12 } }}
        />
        <Button size="small" variant="outlined" onClick={addTag} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

// ─── Existing sections ───────────────────────────────────────────────────────

function GlobalConfigSection() {
  const config = useValidationStore((s) => s.config)
  const updateConfig = useValidationStore((s) => s.updateConfig)
  const setPrimaryKeys = useValidationStore((s) => s.setPrimaryKeys)

  return (
    <Box>
      <Typography variant="subtitle2" fontWeight={700} mb={1.5} color="primary">
        BigQuery Target
      </Typography>
      <TextField label="GCP Project" value={config.project} onChange={(e) => updateConfig({ project: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} placeholder="my-gcp-project-id" />
      <TextField label="Dataset" value={config.dataset} onChange={(e) => updateConfig({ dataset: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} placeholder="my_dataset" />
      <TextField label="Table" value={config.table} onChange={(e) => updateConfig({ table: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} placeholder="my_table" />
      <TextField label="File Path" value={config.file_path} onChange={(e) => updateConfig({ file_path: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} placeholder="/path/to/file.csv or gs://bucket/file.csv" />
      <Divider sx={{ my: 1.5 }} />
      <TagEditor label="Primary Keys" values={config.primary_keys} onChange={setPrimaryKeys} placeholder="Add column name" />
    </Box>
  )
}

function FileFormatSection() {
  const config = useValidationStore((s) => s.config)
  const updateFileFormat = useValidationStore((s) => s.updateFileFormat)
  const fmt = config.file_format || {}

  return (
    <Box>
      <FormControl size="small" fullWidth sx={{ mb: 1.5 }}>
        <InputLabel>File Type</InputLabel>
        <Select label="File Type" value={fmt.file_type || ''} onChange={(e) => updateFileFormat({ file_type: e.target.value as 'csv' | 'json' | 'jsonl' })}>
          <MenuItem value="">Auto-detect</MenuItem>
          <MenuItem value="csv">CSV</MenuItem>
          <MenuItem value="json">JSON</MenuItem>
          <MenuItem value="jsonl">JSONL (Newline-delimited)</MenuItem>
        </Select>
      </FormControl>
      {(!fmt.file_type || fmt.file_type === 'csv') && (
        <>
          <TextField label="Delimiter" value={fmt.delimiter ?? ','} onChange={(e) => updateFileFormat({ delimiter: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} />
          <TextField label="Quote Character" value={fmt.enclosed_by ?? '"'} onChange={(e) => updateFileFormat({ enclosed_by: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} />
          <TextField label="Encoding" value={fmt.encoding ?? 'utf-8'} onChange={(e) => updateFileFormat({ encoding: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} />
          <FormControlLabel
            control={<Switch size="small" checked={fmt.has_header !== false} onChange={(e) => updateFileFormat({ has_header: e.target.checked })} />}
            label={<Typography variant="caption">Has Header Row</Typography>}
          />
          <TextField label="Skip Rows" type="number" value={fmt.skip_rows ?? 0} onChange={(e) => updateFileFormat({ skip_rows: parseInt(e.target.value) || 0 })} size="small" fullWidth sx={{ mt: 1.5 }} inputProps={{ min: 0 }} />
        </>
      )}
    </Box>
  )
}

function PartitionSection() {
  const config = useValidationStore((s) => s.config)
  const updatePartition = useValidationStore((s) => s.updatePartition)

  return (
    <Box>
      <FormControlLabel
        control={<Switch checked={config.partition.enabled} onChange={(e) => updatePartition({ enabled: e.target.checked })} />}
        label={<Typography variant="body2">Enable Partition Validation</Typography>}
        sx={{ mb: 1 }}
      />
      {config.partition.enabled && (
        <>
          <TextField label="Partition Column" value={config.partition.column} onChange={(e) => updatePartition({ column: e.target.value })} size="small" fullWidth sx={{ mb: 1.5 }} placeholder="event_date" />
          <FormControl size="small" fullWidth>
            <InputLabel>Partition Type</InputLabel>
            <Select label="Partition Type" value={config.partition.type} onChange={(e) => updatePartition({ type: e.target.value })}>
              <MenuItem value="DATE">DATE</MenuItem>
              <MenuItem value="TIMESTAMP">TIMESTAMP</MenuItem>
            </Select>
          </FormControl>
        </>
      )}
    </Box>
  )
}

function AggregateSection() {
  const config = useValidationStore((s) => s.config)
  const addAggregateColumn = useValidationStore((s) => s.addAggregateColumn)
  const updateAggregateColumn = useValidationStore((s) => s.updateAggregateColumn)
  const removeAggregateColumn = useValidationStore((s) => s.removeAggregateColumn)
  const [newCol, setNewCol] = useState('')

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={1} display="block">
        Aggregate Columns
      </Typography>
      {config.aggregate_columns.map((ac, idx) => (
        <Paper key={idx} variant="outlined" sx={{ p: 1, mb: 1, borderRadius: 1 }}>
          <Box display="flex" alignItems="center" gap={0.5} mb={1}>
            <TextField size="small" label="Column" value={ac.column} onChange={(e) => updateAggregateColumn(idx, { ...ac, column: e.target.value })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <IconButton size="small" onClick={() => removeAggregateColumn(idx)} color="error"><DeleteIcon fontSize="small" /></IconButton>
          </Box>
          <FormControl size="small" fullWidth>
            <InputLabel>Functions</InputLabel>
            <Select
              multiple
              label="Functions"
              value={ac.functions}
              onChange={(e: SelectChangeEvent<AggregateFunction[]>) => updateAggregateColumn(idx, { ...ac, functions: e.target.value as AggregateFunction[] })}
              input={<OutlinedInput label="Functions" />}
              renderValue={(selected) => (
                <Box display="flex" flexWrap="wrap" gap={0.3}>
                  {(selected as AggregateFunction[]).map((v) => <Chip key={v} label={v} size="small" sx={{ height: 16, fontSize: 10 }} />)}
                </Box>
              )}
            >
              {AGGREGATE_FUNCTIONS.map((fn) => (
                <MenuItem key={fn} value={fn}>
                  <Checkbox size="small" checked={ac.functions.includes(fn)} />
                  <ListItemText primary={fn} primaryTypographyProps={{ fontSize: 12 }} />
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </Paper>
      ))}
      <Box display="flex" gap={0.5} mt={1}>
        <TextField size="small" placeholder="Column name" value={newCol} onChange={(e) => setNewCol(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newCol.trim()) { addAggregateColumn({ column: newCol.trim(), functions: ['sum'] }); setNewCol('') } }} fullWidth inputProps={{ style: { fontSize: 12 } }} />
        <Button size="small" variant="outlined" onClick={() => { if (newCol.trim()) { addAggregateColumn({ column: newCol.trim(), functions: ['sum'] }); setNewCol('') } }} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

function RandomSamplingSection() {
  const config = useValidationStore((s) => s.config)
  const updateConfig = useValidationStore((s) => s.updateConfig)

  return (
    <Box>
      <TextField
        label="Sample Size"
        type="number"
        value={config.random_sample_size}
        onChange={(e) => updateConfig({ random_sample_size: Math.max(1, parseInt(e.target.value) || 100) })}
        size="small"
        fullWidth
        inputProps={{ min: 1 }}
        helperText="Number of rows to randomly sample for comparison"
      />
    </Box>
  )
}

function DistributionSection() {
  const config = useValidationStore((s) => s.config)
  const setDistributionColumns = useValidationStore((s) => s.setDistributionColumns)

  return (
    <Box>
      <TagEditor label="Distribution Columns (numeric only)" values={config.distribution_columns} onChange={setDistributionColumns} placeholder="Enter numeric column name" />
      <Typography variant="caption" color="text.secondary" mt={0.5} display="block">
        Leave empty to check no columns. Only numeric columns (INTEGER, FLOAT, NUMERIC).
      </Typography>
    </Box>
  )
}

function NullValidationSection() {
  const config = useValidationStore((s) => s.config)
  const setNullCheckColumns = useValidationStore((s) => s.setNullCheckColumns)

  return (
    <Box>
      <TagEditor label="Null Check Columns" values={config.null_check_columns} onChange={setNullCheckColumns} placeholder="Enter column name" />
      <Typography variant="caption" color="text.secondary" mt={0.5} display="block">
        Leave empty to automatically check all columns.
      </Typography>
    </Box>
  )
}

function ColumnChecksumSection() {
  const config = useValidationStore((s) => s.config)
  const setChecksumColumns = useValidationStore((s) => s.setChecksumColumns)

  return (
    <Box>
      <TagEditor label="Checksum Columns" values={config.column_checksum_columns} onChange={setChecksumColumns} placeholder="Enter column name" />
      <Typography variant="caption" color="text.secondary" mt={0.5} display="block">
        Leave empty to checksum all columns. Avoid BOOL columns.
      </Typography>
    </Box>
  )
}

// ─── NEW: Layer 11 — Data Type Validation ────────────────────────────────────

function DatatypeValidationSection() {
  const config = useValidationStore((s) => s.config)
  const addDatatypeColumn = useValidationStore((s) => s.addDatatypeColumn)
  const updateDatatypeColumn = useValidationStore((s) => s.updateDatatypeColumn)
  const removeDatatypeColumn = useValidationStore((s) => s.removeDatatypeColumn)
  const [newCol, setNewCol] = useState('')

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={1} display="block">
        Columns to Type-Check
      </Typography>
      {config.datatype_columns.map((dc, idx) => (
        <Paper key={idx} variant="outlined" sx={{ p: 1, mb: 1, borderRadius: 1 }}>
          <Box display="flex" alignItems="center" gap={0.5} mb={1}>
            <TextField size="small" label="Column" value={dc.column} onChange={(e) => updateDatatypeColumn(idx, { ...dc, column: e.target.value })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <IconButton size="small" onClick={() => removeDatatypeColumn(idx)} color="error"><DeleteIcon fontSize="small" /></IconButton>
          </Box>
          <FormControl size="small" fullWidth>
            <InputLabel>Expected Type</InputLabel>
            <Select label="Expected Type" value={dc.expected_type} onChange={(e) => updateDatatypeColumn(idx, { ...dc, expected_type: e.target.value as DataTypeColumn['expected_type'] })}>
              {EXPECTED_TYPES.map((t) => <MenuItem key={t} value={t}>{t}</MenuItem>)}
            </Select>
          </FormControl>
        </Paper>
      ))}
      <Box display="flex" gap={0.5} mt={1}>
        <TextField size="small" placeholder="Column name" value={newCol} onChange={(e) => setNewCol(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newCol.trim()) { addDatatypeColumn({ column: newCol.trim(), expected_type: 'string' }); setNewCol('') } }} fullWidth inputProps={{ style: { fontSize: 12 } }} />
        <Button size="small" variant="outlined" onClick={() => { if (newCol.trim()) { addDatatypeColumn({ column: newCol.trim(), expected_type: 'string' }); setNewCol('') } }} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

// ─── NEW: Layer 12 — Enum Validation ─────────────────────────────────────────

function EnumValidationSection() {
  const config = useValidationStore((s) => s.config)
  const addEnumColumn = useValidationStore((s) => s.addEnumColumn)
  const updateEnumColumn = useValidationStore((s) => s.updateEnumColumn)
  const removeEnumColumn = useValidationStore((s) => s.removeEnumColumn)
  const [newCol, setNewCol] = useState('')

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={1} display="block">
        Enum Columns
      </Typography>
      {config.enum_columns.map((ec, idx) => (
        <Paper key={idx} variant="outlined" sx={{ p: 1, mb: 1, borderRadius: 1 }}>
          <Box display="flex" alignItems="center" gap={0.5} mb={1}>
            <TextField size="small" label="Column" value={ec.column} onChange={(e) => updateEnumColumn(idx, { ...ec, column: e.target.value })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <IconButton size="small" onClick={() => removeEnumColumn(idx)} color="error"><DeleteIcon fontSize="small" /></IconButton>
          </Box>
          <TagEditor
            label="Allowed Values"
            values={ec.allowed_values}
            onChange={(vals) => updateEnumColumn(idx, { ...ec, allowed_values: vals })}
            placeholder="Add allowed value"
          />
        </Paper>
      ))}
      <Box display="flex" gap={0.5} mt={1}>
        <TextField size="small" placeholder="Column name" value={newCol} onChange={(e) => setNewCol(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newCol.trim()) { addEnumColumn({ column: newCol.trim(), allowed_values: [] }); setNewCol('') } }} fullWidth inputProps={{ style: { fontSize: 12 } }} />
        <Button size="small" variant="outlined" onClick={() => { if (newCol.trim()) { addEnumColumn({ column: newCol.trim(), allowed_values: [] }); setNewCol('') } }} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

// ─── NEW: Layer 13 — Range Validation ────────────────────────────────────────

function RangeValidationSection() {
  const config = useValidationStore((s) => s.config)
  const addRangeColumn = useValidationStore((s) => s.addRangeColumn)
  const updateRangeColumn = useValidationStore((s) => s.updateRangeColumn)
  const removeRangeColumn = useValidationStore((s) => s.removeRangeColumn)
  const [newCol, setNewCol] = useState('')

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={1} display="block">
        Range Columns
      </Typography>
      {config.range_columns.map((rc, idx) => (
        <Paper key={idx} variant="outlined" sx={{ p: 1, mb: 1, borderRadius: 1 }}>
          <Box display="flex" alignItems="center" gap={0.5} mb={1}>
            <TextField size="small" label="Column" value={rc.column} onChange={(e) => updateRangeColumn(idx, { ...rc, column: e.target.value })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <IconButton size="small" onClick={() => removeRangeColumn(idx)} color="error"><DeleteIcon fontSize="small" /></IconButton>
          </Box>
          <Box display="flex" gap={1}>
            <TextField size="small" label="Min" type="number" value={rc.min ?? ''} onChange={(e) => updateRangeColumn(idx, { ...rc, min: e.target.value === '' ? undefined : Number(e.target.value) })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <TextField size="small" label="Max" type="number" value={rc.max ?? ''} onChange={(e) => updateRangeColumn(idx, { ...rc, max: e.target.value === '' ? undefined : Number(e.target.value) })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
          </Box>
        </Paper>
      ))}
      <Box display="flex" gap={0.5} mt={1}>
        <TextField size="small" placeholder="Column name" value={newCol} onChange={(e) => setNewCol(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newCol.trim()) { addRangeColumn({ column: newCol.trim() }); setNewCol('') } }} fullWidth inputProps={{ style: { fontSize: 12 } }} />
        <Button size="small" variant="outlined" onClick={() => { if (newCol.trim()) { addRangeColumn({ column: newCol.trim() }); setNewCol('') } }} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

// ─── NEW: Layer 14 — Regex Validation ────────────────────────────────────────

function RegexValidationSection() {
  const config = useValidationStore((s) => s.config)
  const addRegexColumn = useValidationStore((s) => s.addRegexColumn)
  const updateRegexColumn = useValidationStore((s) => s.updateRegexColumn)
  const removeRegexColumn = useValidationStore((s) => s.removeRegexColumn)
  const [newCol, setNewCol] = useState('')

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={1} display="block">
        Regex Columns
      </Typography>
      {config.regex_columns.map((rc, idx) => (
        <Paper key={idx} variant="outlined" sx={{ p: 1, mb: 1, borderRadius: 1 }}>
          <Box display="flex" alignItems="center" gap={0.5} mb={1}>
            <TextField size="small" label="Column" value={rc.column} onChange={(e) => updateRegexColumn(idx, { ...rc, column: e.target.value })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <IconButton size="small" onClick={() => removeRegexColumn(idx)} color="error"><DeleteIcon fontSize="small" /></IconButton>
          </Box>
          <TextField size="small" label="Pattern (regex)" value={rc.pattern} onChange={(e) => updateRegexColumn(idx, { ...rc, pattern: e.target.value })} fullWidth inputProps={{ style: { fontSize: 12, fontFamily: 'monospace' } }} placeholder="^[A-Z]{2}$" />
        </Paper>
      ))}
      <Box display="flex" gap={0.5} mt={1}>
        <TextField size="small" placeholder="Column name" value={newCol} onChange={(e) => setNewCol(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newCol.trim()) { addRegexColumn({ column: newCol.trim(), pattern: '' }); setNewCol('') } }} fullWidth inputProps={{ style: { fontSize: 12 } }} />
        <Button size="small" variant="outlined" onClick={() => { if (newCol.trim()) { addRegexColumn({ column: newCol.trim(), pattern: '' }); setNewCol('') } }} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

// ─── NEW: Layer 15 — Duplicate Row (no extra config needed) ──────────────────

// ─── NEW: Layer 16 — JSON Schema Validation ───────────────────────────────────

function JsonSchemaValidationSection() {
  const config = useValidationStore((s) => s.config)
  const addJsonSchemaColumn = useValidationStore((s) => s.addJsonSchemaColumn)
  const updateJsonSchemaColumn = useValidationStore((s) => s.updateJsonSchemaColumn)
  const removeJsonSchemaColumn = useValidationStore((s) => s.removeJsonSchemaColumn)
  const [newCol, setNewCol] = useState('')

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" fontWeight={600} mb={1} display="block">
        JSON / STRUCT Columns
      </Typography>
      {config.json_schema_columns.map((jc, idx) => (
        <Paper key={idx} variant="outlined" sx={{ p: 1, mb: 1, borderRadius: 1 }}>
          <Box display="flex" alignItems="center" gap={0.5} mb={1}>
            <TextField size="small" label="Column" value={jc.column} onChange={(e) => updateJsonSchemaColumn(idx, { ...jc, column: e.target.value })} sx={{ flex: 1 }} inputProps={{ style: { fontSize: 12 } }} />
            <IconButton size="small" onClick={() => removeJsonSchemaColumn(idx)} color="error"><DeleteIcon fontSize="small" /></IconButton>
          </Box>
          <TagEditor
            label="Required Keys"
            values={jc.required_keys}
            onChange={(keys) => updateJsonSchemaColumn(idx, { ...jc, required_keys: keys })}
            placeholder="Add required key"
          />
        </Paper>
      ))}
      <Box display="flex" gap={0.5} mt={1}>
        <TextField size="small" placeholder="Column name" value={newCol} onChange={(e) => setNewCol(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newCol.trim()) { addJsonSchemaColumn({ column: newCol.trim(), required_keys: [] }); setNewCol('') } }} fullWidth inputProps={{ style: { fontSize: 12 } }} />
        <Button size="small" variant="outlined" onClick={() => { if (newCol.trim()) { addJsonSchemaColumn({ column: newCol.trim(), required_keys: [] }); setNewCol('') } }} sx={{ minWidth: 36, px: 1 }}>
          <AddIcon fontSize="small" />
        </Button>
      </Box>
    </Box>
  )
}

// ─── NEW: Layer 17 — Non-Negative Validation ─────────────────────────────────

function NonNegativeValidationSection() {
  const config = useValidationStore((s) => s.config)
  const setNonNegativeColumns = useValidationStore((s) => s.setNonNegativeColumns)

  return (
    <Box>
      <TagEditor
        label="Non-Negative Columns"
        values={config.non_negative_columns}
        onChange={setNonNegativeColumns}
        placeholder="Enter numeric column name"
      />
      <Typography variant="caption" color="text.secondary" mt={0.5} display="block">
        All values in these columns must be ≥ 0.
      </Typography>
    </Box>
  )
}

// ─── Router ──────────────────────────────────────────────────────────────────

function BlockPropertiesSection({ blockType }: { blockType: string }) {
  switch (blockType) {
    case 'aggregate_validation':
      return <AggregateSection />
    case 'random_sampling':
      return <RandomSamplingSection />
    case 'column_distribution':
      return <DistributionSection />
    case 'partition_validation':
      return <PartitionSection />
    case 'null_validation':
      return <NullValidationSection />
    case 'column_checksum':
      return <ColumnChecksumSection />
    case 'datatype_validation':
      return <DatatypeValidationSection />
    case 'enum_validation':
      return <EnumValidationSection />
    case 'range_validation':
      return <RangeValidationSection />
    case 'regex_validation':
      return <RegexValidationSection />
    case 'json_schema_validation':
      return <JsonSchemaValidationSection />
    case 'non_negative_validation':
      return <NonNegativeValidationSection />
    default:
      return (
        <Typography variant="body2" color="text.secondary" textAlign="center" py={2}>
          No additional configuration required for this validation layer.
        </Typography>
      )
  }
}

export function ConfigPropertiesPanel() {
  const selectedBlockId = useValidationStore((s) => s.selectedBlockId)
  const canvasBlocks = useValidationStore((s) => s.canvasBlocks)
  const selectedBlock = canvasBlocks.find((b) => b.id === selectedBlockId)
  const selectedMeta = selectedBlock ? TOOLBAR_ITEMS.find((i) => i.type === selectedBlock.type) : null

  return (
    <Box
      sx={{
        width: 300,
        minWidth: 300,
        bgcolor: 'background.paper',
        borderLeft: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        overflow: 'hidden',
      }}
    >
      {/* Header */}
      <Box sx={{ p: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}>
        <Typography variant="subtitle2" fontWeight={700} color="text.secondary" fontSize={11} textTransform="uppercase" letterSpacing={0.5}>
          Properties
        </Typography>
        {selectedBlock ? (
          <Typography variant="caption" color={selectedMeta?.color || 'text.primary'} fontWeight={600}>
            {selectedBlock.label}
          </Typography>
        ) : (
          <Typography variant="caption" color="text.disabled">
            Select a block to configure
          </Typography>
        )}
      </Box>

      <Box sx={{ flex: 1, overflowY: 'auto', p: 1.5 }}>
        {/* Block-specific properties */}
        {selectedBlock && (
          <>
            <Box
              sx={{
                p: 1,
                mb: 2,
                bgcolor: `${selectedMeta?.color}28`,
                borderRadius: 1,
                border: `1px solid ${selectedMeta?.color}60`,
              }}
            >
              <Box display="flex" alignItems="center" gap={1}>
                <Box sx={{ color: selectedMeta?.color }}>{selectedMeta?.icon}</Box>
                <Box>
                  <Typography variant="body2" fontWeight={700} fontSize={13}>
                    {selectedBlock.label}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {selectedMeta?.description}
                  </Typography>
                </Box>
              </Box>
            </Box>

            <BlockPropertiesSection blockType={selectedBlock.type} />

            <Divider sx={{ my: 2 }} />
          </>
        )}

        {/* Global config */}
        <Accordion defaultExpanded disableGutters elevation={0} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: '8px !important', mb: 1, '&:before': { display: 'none' } }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />} sx={{ minHeight: 40, '& .MuiAccordionSummary-content': { my: 0.5 } }}>
            <Typography variant="caption" fontWeight={700} textTransform="uppercase" letterSpacing={0.5} color="text.secondary">
              BigQuery Config
            </Typography>
          </AccordionSummary>
          <AccordionDetails sx={{ pt: 0 }}>
            <GlobalConfigSection />
          </AccordionDetails>
        </Accordion>

        <Accordion disableGutters elevation={0} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: '8px !important', mb: 1, '&:before': { display: 'none' } }}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />} sx={{ minHeight: 40, '& .MuiAccordionSummary-content': { my: 0.5 } }}>
            <Typography variant="caption" fontWeight={700} textTransform="uppercase" letterSpacing={0.5} color="text.secondary">
              File Format
            </Typography>
          </AccordionSummary>
          <AccordionDetails sx={{ pt: 0 }}>
            <FileFormatSection />
          </AccordionDetails>
        </Accordion>
      </Box>
    </Box>
  )
}
