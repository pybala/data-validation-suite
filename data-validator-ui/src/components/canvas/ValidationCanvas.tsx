import React from 'react'
import {
  SortableContext,
  verticalListSortingStrategy,
  useSortable,
} from '@dnd-kit/sortable'
import { useDroppable } from '@dnd-kit/core'
import { CSS } from '@dnd-kit/utilities'
import {
  Box,
  Typography,
  Card,
  CardContent,
  IconButton,
  Chip,
  Tooltip,
} from '@mui/material'
import DeleteIcon from '@mui/icons-material/Delete'
import DragIndicatorIcon from '@mui/icons-material/DragIndicator'
import AddCircleOutlineIcon from '@mui/icons-material/AddCircleOutline'
import { useValidationStore, CanvasBlock } from '../../store/validationStore'
import { TOOLBAR_ITEMS } from '../toolbar/ValidationToolbar'

// ── Generic block type (works for both suites) ────────────────────────────────

export interface GenericCanvasBlock {
  id: string
  type: string
  label: string
}

// ── Metadata lookup (for FileToBQ blocks) ────────────────────────────────────

function getItemMeta(type: string) {
  return TOOLBAR_ITEMS.find((i) => i.type === type)
}

// ── Sortable block ────────────────────────────────────────────────────────────

interface SortableBlockProps {
  block: GenericCanvasBlock
  isSelected: boolean
  onSelect: () => void
  onRemove: () => void
}

function SortableBlock({ block, isSelected, onSelect, onRemove }: SortableBlockProps) {
  const meta = getItemMeta(block.type)
  const color = meta?.color || '#6366f1'

  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: block.id })

  const style: React.CSSProperties = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.3 : 1,
  }

  return (
    <Box ref={setNodeRef} style={style} sx={{ mb: 1 }}>
      <Card
        onClick={onSelect}
        sx={{
          border: `2px solid ${isSelected ? color : 'rgba(255,255,255,0.18)'}`,
          borderRadius: 2,
          cursor: 'pointer',
          bgcolor: isSelected ? `${color}28` : 'background.paper',
          boxShadow: isSelected ? 3 : 1,
          transition: 'all 0.15s ease',
          '&:hover': {
            boxShadow: 2,
            bgcolor: isSelected ? `${color}28` : 'action.hover',
            borderColor: isSelected ? color : color,
          },
        }}
      >
        <CardContent sx={{ py: 1, px: 1.5, '&:last-child': { pb: 1 } }}>
          <Box display="flex" alignItems="center" gap={1}>
            {/* Drag handle */}
            <Box
              {...attributes}
              {...listeners}
              sx={{
                cursor: 'grab',
                color: 'text.disabled',
                display: 'flex',
                alignItems: 'center',
                '&:active': { cursor: 'grabbing' },
              }}
            >
              <DragIndicatorIcon fontSize="small" />
            </Box>

            {/* Color dot for CrossDB layers (no icon) */}
            {!meta?.icon && (
              <Box sx={{
                width: 8, height: 8, borderRadius: '50%',
                bgcolor: color, flexShrink: 0,
              }} />
            )}

            {/* Icon (FileToBQ only) */}
            {meta?.icon && (
              <Box sx={{ color, display: 'flex', alignItems: 'center' }}>
                {meta.icon}
              </Box>
            )}

            {/* Label */}
            <Box flex={1}>
              <Typography variant="body2" fontWeight={600} fontSize={13} color="text.primary">
                {block.label}
              </Typography>
              {meta?.description && (
                <Typography variant="caption" color="text.secondary" fontSize={11}>
                  {meta.description}
                </Typography>
              )}
            </Box>

            {/* Status chip */}
            <Chip
              label="Active"
              size="small"
              sx={{
                bgcolor: `${color}30`,
                color,
                fontWeight: 600,
                fontSize: 10,
                height: 20,
              }}
            />

            {/* Remove button */}
            <Tooltip title="Remove from canvas">
              <IconButton
                size="small"
                onClick={(e) => {
                  e.stopPropagation()
                  onRemove()
                }}
                sx={{ color: 'text.disabled', '&:hover': { color: 'error.main' } }}
              >
                <DeleteIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
        </CardContent>
      </Card>
    </Box>
  )
}

// ── Drag overlay card ─────────────────────────────────────────────────────────

export function DragOverlayCard({ type }: { type: string }) {
  const meta = getItemMeta(type)
  if (!meta) return null
  return (
    <Card
      sx={{
        border: `2px solid ${meta.color}`,
        borderRadius: 2,
        boxShadow: 8,
        minWidth: 280,
        opacity: 0.9,
      }}
    >
      <CardContent sx={{ py: 1, px: 1.5, '&:last-child': { pb: 1 } }}>
        <Box display="flex" alignItems="center" gap={1}>
          <Box sx={{ color: meta.color, display: 'flex', alignItems: 'center' }}>{meta.icon}</Box>
          <Typography variant="body2" fontWeight={600} fontSize={13}>
            {meta.label}
          </Typography>
        </Box>
      </CardContent>
    </Card>
  )
}

// ── Prop-driven canvas (used by CrossDB and optionally FileToBQ) ──────────────

interface ValidationCanvasProps {
  blocks?: GenericCanvasBlock[]
  selectedBlockId?: string | null
  onSelectBlock?: (id: string | null) => void
  onRemoveBlock?: (id: string) => void
  onReorderBlocks?: (activeId: string, overId: string) => void
  suiteLabel?: string
  emptyHint?: string
}

export function ValidationCanvas(props: ValidationCanvasProps) {
  // If props are provided, use them. Otherwise fall back to the FileToBQ store.
  const store = useValidationStore()
  const canvasBlocks: GenericCanvasBlock[] = props.blocks ?? store.canvasBlocks
  const selectedBlockId = props.selectedBlockId !== undefined ? props.selectedBlockId : store.selectedBlockId
  const onSelectBlock = props.onSelectBlock ?? ((id: string | null) => store.setSelectedBlockId(id))
  const onRemoveBlock = props.onRemoveBlock ?? ((id: string) => store.removeBlock(id))
  const suiteLabel = props.suiteLabel ?? 'Validation Canvas'
  const emptyHint = props.emptyHint ?? 'Drag validation blocks here to build your pipeline'

  const { setNodeRef, isOver } = useDroppable({ id: 'canvas-drop-zone' })

  return (
    <Box
      sx={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        bgcolor: 'background.default',
        overflow: 'hidden',
      }}
    >
      {/* Canvas header */}
      <Box
        sx={{
          p: 1.5,
          borderBottom: '1px solid',
          borderColor: 'divider',
          bgcolor: 'background.paper',
        }}
      >
        <Typography variant="subtitle2" fontWeight={700} color="text.secondary" fontSize={11} textTransform="uppercase" letterSpacing={0.5}>
          {suiteLabel}
        </Typography>
        <Typography variant="caption" color="text.disabled">
          {canvasBlocks.length === 0
            ? emptyHint
            : `${canvasBlocks.length} validation layer${canvasBlocks.length > 1 ? 's' : ''} configured`}
        </Typography>
      </Box>

      {/* Drop zone */}
      <Box
        ref={setNodeRef}
        sx={{
          flex: 1,
          overflowY: 'auto',
          p: 2,
          border: isOver ? '2px dashed' : '2px dashed transparent',
          borderColor: isOver ? 'primary.main' : 'transparent',
          borderRadius: 2,
          m: 1,
          bgcolor: isOver ? 'rgba(88,166,255,0.08)' : 'transparent',
          transition: 'all 0.15s ease',
        }}
      >
        {canvasBlocks.length === 0 ? (
          <Box
            display="flex"
            flexDirection="column"
            alignItems="center"
            justifyContent="center"
            height="100%"
            gap={2}
            sx={{ minHeight: 300, opacity: 0.5 }}
          >
            <AddCircleOutlineIcon sx={{ fontSize: 64, color: 'text.disabled' }} />
            <Typography variant="h6" color="text.disabled" textAlign="center">
              Drop Validation Blocks Here
            </Typography>
            <Typography variant="body2" color="text.disabled" textAlign="center" maxWidth={300}>
              Drag blocks from the left panel to build your validation pipeline. Blocks can be
              reordered by dragging.
            </Typography>
          </Box>
        ) : (
          <SortableContext items={canvasBlocks.map((b) => b.id)} strategy={verticalListSortingStrategy}>
            {canvasBlocks.map((block) => (
              <SortableBlock
                key={block.id}
                block={block}
                isSelected={selectedBlockId === block.id}
                onSelect={() => onSelectBlock(selectedBlockId === block.id ? null : block.id)}
                onRemove={() => onRemoveBlock(block.id)}
              />
            ))}
          </SortableContext>
        )}
      </Box>
    </Box>
  )
}