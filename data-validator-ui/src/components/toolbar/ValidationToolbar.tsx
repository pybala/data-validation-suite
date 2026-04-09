import React from 'react'
import { useDraggable } from '@dnd-kit/core'
import {
  Box,
  Typography,
  Card,
  CardContent,
  Tooltip,
  Divider,
} from '@mui/material'
import TableChartIcon from '@mui/icons-material/TableChart'
import NumbersIcon from '@mui/icons-material/Numbers'
import KeyIcon from '@mui/icons-material/Key'
import FunctionsIcon from '@mui/icons-material/Functions'
import TagIcon from '@mui/icons-material/Tag'
import ShuffleIcon from '@mui/icons-material/Shuffle'
import BarChartIcon from '@mui/icons-material/BarChart'
import CalendarViewMonthIcon from '@mui/icons-material/CalendarViewMonth'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline'
import VerifiedIcon from '@mui/icons-material/Verified'
import CategoryIcon from '@mui/icons-material/Category'
import TuneIcon from '@mui/icons-material/Tune'
import DataObjectIcon from '@mui/icons-material/DataObject'
import FilterListIcon from '@mui/icons-material/FilterList'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import SchemaIcon from '@mui/icons-material/Schema'
import ExposureIcon from '@mui/icons-material/Exposure'
import { ValidationLayerType } from '../../store/validationStore'
import { useValidationStore } from '../../store/validationStore'

export interface ToolbarItem {
  type: ValidationLayerType
  label: string
  description: string
  icon: React.ReactNode
  color: string
}

export const TOOLBAR_ITEMS: ToolbarItem[] = [
  {
    type: 'metadata_validation',
    label: 'Metadata Validation',
    description: 'Checks column names match between file and BigQuery schema',
    icon: <TableChartIcon />,
    color: '#1976d2',
  },
  {
    type: 'row_count_validation',
    label: 'Row Count Validation',
    description: 'Compares total row counts between file and BigQuery',
    icon: <NumbersIcon />,
    color: '#388e3c',
  },
  {
    type: 'primary_key_uniqueness',
    label: 'Primary Key Validation',
    description: 'Checks PK uniqueness and null values in file and BigQuery',
    icon: <KeyIcon />,
    color: '#f57c00',
  },
  {
    type: 'aggregate_validation',
    label: 'Aggregate Validation',
    description: 'Computes column aggregates (sum, min, max, avg, distinct_count)',
    icon: <FunctionsIcon />,
    color: '#7b1fa2',
  },
  {
    type: 'hash_validation',
    label: 'Hash Validation',
    description: 'Computes deterministic hash comparison over all rows',
    icon: <TagIcon />,
    color: '#c62828',
  },
  {
    type: 'random_sampling',
    label: 'Random Sampling',
    description: 'Randomly samples rows for field-level comparison',
    icon: <ShuffleIcon />,
    color: '#00838f',
  },
  {
    type: 'column_distribution',
    label: 'Column Distribution',
    description: 'Statistics comparison: min, max, avg, stddev, null_count',
    icon: <BarChartIcon />,
    color: '#558b2f',
  },
  {
    type: 'partition_validation',
    label: 'Partition Validation',
    description: 'Validates per-partition row counts for partitioned tables',
    icon: <CalendarViewMonthIcon />,
    color: '#5d4037',
  },
  {
    type: 'null_validation',
    label: 'Null Validation',
    description: 'Counts null values per column and compares with BigQuery',
    icon: <CheckCircleOutlineIcon />,
    color: '#1565c0',
  },
  {
    type: 'column_checksum',
    label: 'Column Checksum',
    description: 'Computes per-column hash checksums and validates data presence',
    icon: <VerifiedIcon />,
    color: '#ad1457',
  },
  {
    type: 'datatype_validation',
    label: 'Data Type Validation',
    description: 'Validates each column value matches the expected data type',
    icon: <CategoryIcon />,
    color: '#00695c',
  },
  {
    type: 'enum_validation',
    label: 'Enum Validation',
    description: 'Checks column values belong to a fixed set of allowed values',
    icon: <FilterListIcon />,
    color: '#e65100',
  },
  {
    type: 'range_validation',
    label: 'Range Validation',
    description: 'Validates numeric columns fall within configured min/max bounds',
    icon: <TuneIcon />,
    color: '#6a1b9a',
  },
  {
    type: 'regex_validation',
    label: 'Regex Validation',
    description: 'Validates string columns match a regular expression pattern',
    icon: <DataObjectIcon />,
    color: '#0277bd',
  },
  {
    type: 'duplicate_row_validation',
    label: 'Duplicate Row Validation',
    description: 'Detects fully duplicate rows where every column value is identical',
    icon: <ContentCopyIcon />,
    color: '#558b2f',
  },
  {
    type: 'json_schema_validation',
    label: 'JSON Schema Validation',
    description: 'Validates JSON/STRUCT columns contain required keys',
    icon: <SchemaIcon />,
    color: '#4527a0',
  },
  {
    type: 'non_negative_validation',
    label: 'Non-Negative Validation',
    description: 'Ensures numeric columns contain no negative values',
    icon: <ExposureIcon />,
    color: '#c62828',
  },
]

interface DraggableBlockProps {
  item: ToolbarItem
  isOnCanvas: boolean
}

function DraggableBlock({ item, isOnCanvas }: DraggableBlockProps) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: `toolbar-${item.type}`,
    data: { type: item.type, label: item.label, source: 'toolbar' },
    disabled: isOnCanvas,
  })

  return (
    <Tooltip
      title={isOnCanvas ? 'Already added to canvas' : item.description}
      placement="right"
      arrow
    >
      <Card
        ref={setNodeRef}
        {...listeners}
        {...attributes}
        sx={{
          mb: 1,
          cursor: isOnCanvas ? 'not-allowed' : isDragging ? 'grabbing' : 'grab',
          opacity: isOnCanvas ? 0.45 : isDragging ? 0.5 : 1,
          border: `2px solid ${isOnCanvas ? '#ccc' : item.color}`,
          borderRadius: 2,
          transition: 'all 0.15s ease',
          boxShadow: isDragging ? 4 : 1,
          '&:hover': {
            boxShadow: isOnCanvas ? 1 : 3,
            transform: isOnCanvas ? 'none' : 'translateX(2px)',
          },
          userSelect: 'none',
        }}
      >
        <CardContent sx={{ py: 1, px: 1.5, '&:last-child': { pb: 1 } }}>
          <Box display="flex" alignItems="center" gap={1}>
            <Box
              sx={{
                color: isOnCanvas ? '#aaa' : item.color,
                display: 'flex',
                alignItems: 'center',
                fontSize: 20,
              }}
            >
              {item.icon}
            </Box>
            <Box>
              <Typography
                variant="body2"
                fontWeight={600}
                fontSize={12}
                color={isOnCanvas ? 'text.disabled' : 'text.primary'}
                lineHeight={1.2}
              >
                {item.label}
              </Typography>
            </Box>
          </Box>
        </CardContent>
      </Card>
    </Tooltip>
  )
}

export function ValidationToolbar() {
  const canvasBlocks = useValidationStore((s) => s.canvasBlocks)
  const canvasTypes = new Set(canvasBlocks.map((b) => b.type))

  return (
    <Box
      sx={{
        width: 220,
        minWidth: 220,
        bgcolor: 'background.paper',
        borderRight: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        overflow: 'hidden',
      }}
    >
      <Box sx={{ p: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}>
        <Typography variant="subtitle2" fontWeight={700} color="text.secondary" fontSize={11} textTransform="uppercase" letterSpacing={0.5}>
          Validation Blocks
        </Typography>
        <Typography variant="caption" color="text.disabled">
          Drag to canvas to add
        </Typography>
      </Box>

      <Box sx={{ flex: 1, overflowY: 'auto', p: 1 }}>
        {TOOLBAR_ITEMS.map((item) => (
          <DraggableBlock
            key={item.type}
            item={item}
            isOnCanvas={canvasTypes.has(item.type)}
          />
        ))}
      </Box>

      <Divider />
      <Box sx={{ p: 1, bgcolor: 'background.paper' }}>
        <Typography variant="caption" color="text.disabled" fontSize={10}>
          {canvasBlocks.length} / {TOOLBAR_ITEMS.length} layers active
        </Typography>
      </Box>
    </Box>
  )
}