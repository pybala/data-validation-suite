import React, { useState } from 'react'
import {
  Box, Typography, Accordion, AccordionSummary, AccordionDetails,
  Tooltip, Chip,
} from '@mui/material'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { useCrossDbStore, CrossDbLayerType } from '../../store/crossDbStore'

interface LayerDef {
  type: CrossDbLayerType
  label: string
  color: string
}

interface LayerGroup {
  group: string
  icon: string
  color: string
  layers: LayerDef[]
}

const LAYER_GROUPS: LayerGroup[] = [
  {
    group: 'Schema & Metadata', icon: '🗂️', color: '#6366f1',
    layers: [
      { type: 'schema_validation', label: 'Schema Validation', color: '#6366f1' },
      { type: 'datatype_validation', label: 'Data Type Validation', color: '#6366f1' },
    ],
  },
  {
    group: 'Row Count & Volume', icon: '📊', color: '#3b82f6',
    layers: [
      { type: 'row_count_validation', label: 'Row Count', color: '#3b82f6' },
      { type: 'filtered_row_count_validation', label: 'Filtered Row Count', color: '#3b82f6' },
      { type: 'partition_row_count_validation', label: 'Partition Row Count', color: '#3b82f6' },
      { type: 'duplicate_row_validation', label: 'Duplicate Rows', color: '#3b82f6' },
    ],
  },
  {
    group: 'Primary Key', icon: '🔑', color: '#f59e0b',
    layers: [
      { type: 'primary_key_uniqueness_source', label: 'PK Uniqueness (Source)', color: '#f59e0b' },
      { type: 'primary_key_uniqueness_target', label: 'PK Uniqueness (Target)', color: '#f59e0b' },
      { type: 'primary_key_null_check', label: 'PK Null Check', color: '#f59e0b' },
      { type: 'primary_key_match_between_systems', label: 'PK Match Between Systems', color: '#f59e0b' },
    ],
  },
  {
    group: 'Delta Detection', icon: '🔍', color: '#ec4899',
    layers: [
      { type: 'source_minus_target', label: 'Source − Target', color: '#ec4899' },
      { type: 'target_minus_source', label: 'Target − Source', color: '#ec4899' },
      { type: 'symmetric_difference', label: 'Symmetric Difference', color: '#ec4899' },
      { type: 'missing_row_detection', label: 'Missing Row Detection', color: '#ec4899' },
    ],
  },
  {
    group: 'Aggregates', icon: '∑', color: '#10b981',
    layers: [
      { type: 'aggregate_validation', label: 'Aggregate Validation', color: '#10b981' },
      { type: 'grouped_aggregate_validation', label: 'Grouped Aggregates', color: '#10b981' },
      { type: 'conditional_aggregate_validation', label: 'Conditional Aggregates', color: '#10b981' },
    ],
  },
  {
    group: 'Hash Validation', icon: '#', color: '#8b5cf6',
    layers: [
      { type: 'table_hash_validation', label: 'Table Hash', color: '#8b5cf6' },
      { type: 'column_hash_validation', label: 'Column Hash', color: '#8b5cf6' },
      { type: 'partition_hash_validation', label: 'Partition Hash', color: '#8b5cf6' },
    ],
  },
  {
    group: 'Row-Level Comparison', icon: '⚡', color: '#ef4444',
    layers: [
      { type: 'full_outer_join_mismatch', label: 'Full Outer Join Mismatch', color: '#ef4444' },
      { type: 'column_value_mismatch_count', label: 'Column Value Mismatch Count', color: '#ef4444' },
      { type: 'row_level_diff_sample', label: 'Row-Level Diff Sample', color: '#ef4444' },
    ],
  },
  {
    group: 'Sampling', icon: '🎲', color: '#06b6d4',
    layers: [
      { type: 'random_sampling_validation', label: 'Random Sampling', color: '#06b6d4' },
      { type: 'stratified_sampling', label: 'Stratified Sampling', color: '#06b6d4' },
    ],
  },
  {
    group: 'Distribution & Stats', icon: '📈', color: '#84cc16',
    layers: [
      { type: 'column_distribution_validation', label: 'Column Distribution', color: '#84cc16' },
      { type: 'percentile_validation', label: 'Percentile Validation', color: '#84cc16' },
      { type: 'histogram_validation', label: 'Histogram Validation', color: '#84cc16' },
    ],
  },
  {
    group: 'Null & Data Quality', icon: '🚫', color: '#f97316',
    layers: [
      { type: 'null_validation', label: 'Null Check', color: '#f97316' },
      { type: 'null_ratio_validation', label: 'Null Ratio', color: '#f97316' },
      { type: 'empty_string_validation', label: 'Empty String Check', color: '#f97316' },
    ],
  },
  {
    group: 'Range & Numeric', icon: '📏', color: '#14b8a6',
    layers: [
      { type: 'range_validation', label: 'Range Validation', color: '#14b8a6' },
      { type: 'non_negative_validation', label: 'Non-Negative Check', color: '#14b8a6' },
      { type: 'threshold_validation', label: 'Threshold Check', color: '#14b8a6' },
    ],
  },
  {
    group: 'String & Pattern', icon: '🔤', color: '#a855f7',
    layers: [
      { type: 'regex_validation', label: 'Regex Pattern', color: '#a855f7' },
      { type: 'length_validation', label: 'String Length Check', color: '#a855f7' },
      { type: 'trim_whitespace_validation', label: 'Trim Whitespace', color: '#a855f7' },
      { type: 'case_sensitivity_validation', label: 'Case Sensitivity', color: '#a855f7' },
    ],
  },
  {
    group: 'Enum & Reference', icon: '📋', color: '#0ea5e9',
    layers: [
      { type: 'enum_validation', label: 'Enum Validation', color: '#0ea5e9' },
      { type: 'reference_data_validation', label: 'Reference Data', color: '#0ea5e9' },
    ],
  },
  {
    group: 'JSON & Complex', icon: '{}', color: '#d946ef',
    layers: [
      { type: 'json_schema_validation', label: 'JSON Schema', color: '#d946ef' },
      { type: 'array_length_validation', label: 'Array Length', color: '#d946ef' },
      { type: 'nested_field_validation', label: 'Nested Field', color: '#d946ef' },
    ],
  },
  {
    group: 'Time-Based', icon: '🕐', color: '#f43f5e',
    layers: [
      { type: 'timestamp_precision_validation', label: 'Timestamp Precision', color: '#f43f5e' },
      { type: 'timezone_alignment_validation', label: 'Timezone Alignment', color: '#f43f5e' },
      { type: 'date_range_validation', label: 'Date Range', color: '#f43f5e' },
    ],
  },
  {
    group: 'Incremental', icon: '📅', color: '#64748b',
    layers: [
      { type: 'incremental_row_count_validation', label: 'Incremental Row Count', color: '#64748b' },
      { type: 'watermark_validation', label: 'Watermark Validation', color: '#64748b' },
      { type: 'late_arrival_detection', label: 'Late Arrival Detection', color: '#64748b' },
    ],
  },
  {
    group: 'Business Logic', icon: '⚙️', color: '#78716c',
    layers: [
      { type: 'derived_column_validation', label: 'Derived Column', color: '#78716c' },
      { type: 'cross_column_validation', label: 'Cross-Column', color: '#78716c' },
      { type: 'conditional_logic_validation', label: 'Conditional Logic', color: '#78716c' },
    ],
  },
]

function DraggableLayer({ layer }: { layer: LayerDef }) {
  const { canvasBlocks } = useCrossDbStore()
  const isAdded = canvasBlocks.some((b) => b.type === layer.type)

  const handleDragStart = (e: React.DragEvent) => {
    e.dataTransfer.setData('text/plain', JSON.stringify({ type: layer.type, label: layer.label }))
    e.dataTransfer.effectAllowed = 'copy'
  }

  return (
    <Tooltip title={isAdded ? 'Already added to canvas' : 'Drag to canvas'} placement="right" arrow>
      <Box
        draggable={!isAdded}
        onDragStart={handleDragStart}
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 1.5,
          py: 0.75,
          borderRadius: 1.5,
          mb: 0.5,
          cursor: isAdded ? 'default' : 'grab',
          bgcolor: isAdded ? 'action.disabledBackground' : `${layer.color}15`,
          border: `1px solid ${isAdded ? 'transparent' : layer.color + '40'}`,
          opacity: isAdded ? 0.5 : 1,
          transition: 'all 0.15s',
          '&:hover': !isAdded ? {
            bgcolor: `${layer.color}25`,
            border: `1px solid ${layer.color}70`,
            transform: 'translateX(2px)',
          } : {},
        }}
      >
        <Typography variant="caption" fontWeight={600} color={isAdded ? 'text.disabled' : 'text.primary'} sx={{ fontSize: 11 }}>
          {layer.label}
        </Typography>
        {isAdded && <Chip label="✓" size="small" sx={{ height: 16, fontSize: 9, bgcolor: 'success.light', color: 'white', '& .MuiChip-label': { px: 0.5 } }} />}
      </Box>
    </Tooltip>
  )
}

export function CrossDBValidationToolbar() {
  const [expanded, setExpanded] = useState<string | false>('Schema & Metadata')

  return (
    <Box sx={{ width: 240, borderRight: '1px solid', borderColor: 'divider', height: '100%', overflowY: 'auto', bgcolor: 'background.default' }}>
      <Box sx={{ px: 2, py: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', position: 'sticky', top: 0, zIndex: 1 }}>
        <Typography variant="subtitle2" fontWeight={700} color="text.primary" sx={{ fontSize: 12 }}>
          Validation Layers
        </Typography>
        <Typography variant="caption" color="text.secondary" sx={{ fontSize: 10 }}>
          Drag to canvas to add
        </Typography>
      </Box>

      <Box sx={{ p: 1 }}>
        {LAYER_GROUPS.map((group) => (
          <Accordion
            key={group.group}
            expanded={expanded === group.group}
            onChange={(_, isExpanded) => setExpanded(isExpanded ? group.group : false)}
            disableGutters
            elevation={0}
            sx={{
              mb: 0.5,
              border: '1px solid',
              borderColor: 'divider',
              borderRadius: '8px !important',
              bgcolor: 'background.paper',
              '&:before': { display: 'none' },
              '&.Mui-expanded': { margin: '0 0 4px 0' },
            }}
          >
            <AccordionSummary
              expandIcon={<ExpandMoreIcon sx={{ fontSize: 14 }} />}
              sx={{ minHeight: 36, px: 1.5, py: 0, '& .MuiAccordionSummary-content': { my: 0.5 } }}
            >
              <Box display="flex" alignItems="center" gap={0.75}>
                <Typography sx={{ fontSize: 14, lineHeight: 1 }}>{group.icon}</Typography>
                <Typography variant="caption" fontWeight={700} color={group.color} sx={{ fontSize: 11 }}>
                  {group.group}
                </Typography>
              </Box>
            </AccordionSummary>
            <AccordionDetails sx={{ px: 1, pb: 1, pt: 0 }}>
              {group.layers.map((layer) => (
                <DraggableLayer key={layer.type} layer={layer} />
              ))}
            </AccordionDetails>
          </Accordion>
        ))}
      </Box>
    </Box>
  )
}