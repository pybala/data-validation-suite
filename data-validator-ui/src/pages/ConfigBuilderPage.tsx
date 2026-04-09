import React, { useState } from 'react'
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useSensor,
  useSensors,
  DragEndEvent,
  DragStartEvent,
} from '@dnd-kit/core'
import {
  Box,
  AppBar,
  Toolbar,
  Typography,
  Button,
  ButtonGroup,
  Tooltip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  CircularProgress,
  Alert,
  Snackbar,
  Divider,
  IconButton,
  Menu,
  MenuItem,
} from '@mui/material'
import AddIcon from '@mui/icons-material/Add'
import FolderOpenIcon from '@mui/icons-material/FolderOpen'
import SaveIcon from '@mui/icons-material/Save'
import FileDownloadIcon from '@mui/icons-material/FileDownload'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import HistoryIcon from '@mui/icons-material/History'
import { useNavigate } from 'react-router-dom'

import { ValidationToolbar } from '../components/toolbar/ValidationToolbar'
import { ValidationCanvas, DragOverlayCard } from '../components/canvas/ValidationCanvas'
import { ConfigPropertiesPanel } from '../components/properties/ConfigPropertiesPanel'
import { useValidationStore } from '../store/validationStore'
import { configToYaml } from '../utils/yamlConverter'
import {
  listConfigs,
  saveConfig,
  updateConfig,
  runSuiteValidation,
  LoadConfigResponse,
} from '../services/api'

// Local alias matching what ConfigBuilderPage expects
type SavedConfig = LoadConfigResponse & {
  id: string
  updated_at: string
  config: { project?: string; dataset?: string; table?: string } & Record<string, unknown>
  blocks: unknown[]
}

export function ConfigBuilderPage() {
  const navigate = useNavigate()

  const config = useValidationStore((s) => s.config)
  const canvasBlocks = useValidationStore((s) => s.canvasBlocks)
  const addBlock = useValidationStore((s) => s.addBlock)
  const reorderBlocks = useValidationStore((s) => s.reorderBlocks)
  const resetConfig = useValidationStore((s) => s.resetConfig)
  const loadConfig = useValidationStore((s) => s.loadConfig)
  const currentConfigId = useValidationStore((s) => s.currentConfigId)
  const setCurrentConfigId = useValidationStore((s) => s.setCurrentConfigId)
  const setCurrentRunId = useValidationStore((s) => s.setCurrentRunId)

  const [activeDragType, setActiveDragType] = useState<string | null>(null)
  const [saveDialogOpen, setSaveDialogOpen] = useState(false)
  const [loadDialogOpen, setLoadDialogOpen] = useState(false)
  const [configName, setConfigName] = useState('')
  const [savedConfigs, setSavedConfigs] = useState<SavedConfig[]>([])  // eslint-disable-line @typescript-eslint/no-explicit-any
  const [loading, setLoading] = useState(false)
  const [running, setRunning] = useState(false)
  const [snackbar, setSnackbar] = useState<{ open: boolean; message: string; severity: 'success' | 'error' }>({
    open: false,
    message: '',
    severity: 'success',
  })

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } })
  )

  const showSnackbar = (message: string, severity: 'success' | 'error' = 'success') => {
    setSnackbar({ open: true, message, severity })
  }

  // ── Drag handlers ──────────────────────────────────────────────────────────

  function handleDragStart(event: DragStartEvent) {
    const data = event.active.data.current
    if (data?.source === 'toolbar') {
      setActiveDragType(data.type)
    }
  }

  function handleDragEnd(event: DragEndEvent) {
    setActiveDragType(null)
    const { active, over } = event
    if (!over) return

    const activeData = active.data.current

    // Drop from toolbar → canvas
    // Accept drop onto the canvas drop zone OR onto any existing canvas block
    if (activeData?.source === 'toolbar') {
      const overCanvas =
        over.id === 'canvas-drop-zone' ||
        canvasBlocks.some((b) => b.id === String(over.id))
      if (overCanvas) {
        addBlock({
          id: `block-${Date.now()}`,
          type: activeData.type,
          label: activeData.label,
        })
      }
      return
    }

    // Reorder within canvas (sortable)
    const activeId = String(active.id)
    const overId = String(over.id)
    if (activeId !== overId && !activeId.startsWith('toolbar-')) {
      reorderBlocks(activeId, overId)
    }
  }

  // ── Config actions ─────────────────────────────────────────────────────────

  const handleNew = () => {
    if (canvasBlocks.length > 0 || config.project) {
      if (!window.confirm('Create a new config? Unsaved changes will be lost.')) return
    }
    resetConfig()
    setConfigName('')
    showSnackbar('New config created')
  }

  const handleSave = async () => {
    if (!configName.trim()) {
      setSaveDialogOpen(true)
      return
    }
    setLoading(true)
    try {
      if (currentConfigId) {
        await updateConfig(currentConfigId, configName, config as unknown as Record<string, unknown>, canvasBlocks)
        showSnackbar('Config saved successfully')
      } else {
        const saved = await saveConfig({ suite_type: 'gcp_file_load', name: configName, config: config as unknown as Record<string, unknown>, blocks: canvasBlocks })
        setCurrentConfigId(saved.config_id)
        showSnackbar('Config saved successfully')
      }
    } catch (e) {
      showSnackbar(`Save failed: ${e}`, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleSaveAs = async () => {
    if (!configName.trim()) {
      showSnackbar('Please enter a config name', 'error')
      return
    }
    setLoading(true)
    try {
      // If a config is already loaded, update it; otherwise create new
      if (currentConfigId) {
        await updateConfig(currentConfigId, configName, config as unknown as Record<string, unknown>, canvasBlocks)
        showSnackbar('Config updated successfully')
      } else {
        const saved = await saveConfig({ suite_type: 'gcp_file_load', name: configName, config: config as unknown as Record<string, unknown>, blocks: canvasBlocks })
        setCurrentConfigId(saved.config_id)
        showSnackbar('Config saved successfully')
      }
      setSaveDialogOpen(false)
    } catch (e) {
      showSnackbar(`Save failed: ${e}`, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleSaveNew = async () => {
    if (!configName.trim()) {
      showSnackbar('Please enter a config name', 'error')
      return
    }
    setLoading(true)
    try {
      const saved = await saveConfig({ suite_type: 'gcp_file_load', name: configName, config: config as unknown as Record<string, unknown>, blocks: canvasBlocks })
      setCurrentConfigId(saved.config_id)
      setSaveDialogOpen(false)
      showSnackbar('Config saved as new successfully')
    } catch (e) {
      showSnackbar(`Save failed: ${e}`, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleLoad = async () => {
    setLoading(true)
    try {
      const configs = await listConfigs()
      setSavedConfigs(configs as SavedConfig[])
      setLoadDialogOpen(true)
    } catch (e) {
      showSnackbar(`Failed to load configs: ${e}`, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleSelectConfig = (saved: SavedConfig) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    loadConfig(saved.config as unknown as Parameters<typeof loadConfig>[0], saved.blocks as any)
    setCurrentConfigId(saved.id)
    setConfigName(saved.name)
    setLoadDialogOpen(false)
    showSnackbar(`Loaded: ${saved.name}`)
  }

  const handleExportYaml = () => {
    const yaml = configToYaml(config)
    const blob = new Blob([yaml], { type: 'text/yaml' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'validation_config.yaml'
    a.click()
    URL.revokeObjectURL(url)
    showSnackbar('YAML exported')
  }

  const handleRunValidation = async () => {
    if (!config.project || !config.dataset || !config.table) {
      showSnackbar('Please fill in Project, Dataset, and Table before running', 'error')
      return
    }
    if (canvasBlocks.length === 0) {
      showSnackbar('Please add at least one validation block', 'error')
      return
    }

    // All configs must be saved to Postgres before running.
    // If no saved config yet, require the user to name and save it first.
    let configId = currentConfigId
    if (!configId) {
      if (!configName.trim()) {
        showSnackbar('Please save the config with a name before running', 'error')
        setSaveDialogOpen(true)
        return
      }
      // Auto-save under the current configName then run
      try {
        const saved = await saveConfig({
          suite_type: 'gcp_file_load',
          name: configName,
          config: config as unknown as Record<string, unknown>,
          blocks: canvasBlocks,
        })
        configId = saved.config_id
        setCurrentConfigId(configId)
      } catch (e) {
        showSnackbar(`Auto-save failed: ${e}`, 'error')
        return
      }
    }

    setRunning(true)
    try {
      const { run_id } = await runSuiteValidation({ suite_type: 'gcp_file_load', config_id: configId })
      setCurrentRunId(run_id)
      showSnackbar(`Validation started — run ID: ${run_id}`)
      setTimeout(() => navigate(`/runs/${run_id}`), 800)
    } catch (e) {
      showSnackbar(`Run failed: ${e}`, 'error')
    } finally {
      setRunning(false)
    }
  }

  return (
    <DndContext sensors={sensors} onDragStart={handleDragStart} onDragEnd={handleDragEnd}>
      <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden' }}>
        {/* Top App Bar */}
        <AppBar position="static" elevation={0} sx={{ bgcolor: '#0d1117', borderBottom: '1px solid #30363d', zIndex: 10 }}>
          <Toolbar variant="dense" sx={{ gap: 1 }}>
            <Typography
              variant="h6"
              fontWeight={700}
              onClick={() => navigate('/')}
              sx={{ mr: 2, fontSize: 16, cursor: 'pointer', '&:hover': { opacity: 0.8 } }}
            >
              🔍 Data Validator UI
            </Typography>

            {configName && (
              <Typography variant="caption" color="rgba(255,255,255,0.7)" sx={{ mr: 1 }}>
                {configName}
              </Typography>
            )}

            <Box flex={1} />

            <Tooltip title="New Config">
              <Button
                size="small"
                startIcon={<AddIcon />}
                onClick={handleNew}
                sx={{ color: 'white', borderColor: 'rgba(255,255,255,0.4)', fontSize: 12 }}
                variant="outlined"
              >
                New
              </Button>
            </Tooltip>

            <Tooltip title="Load Config">
              <Button
                size="small"
                startIcon={loading ? <CircularProgress size={14} color="inherit" /> : <FolderOpenIcon />}
                onClick={handleLoad}
                sx={{ color: 'white', borderColor: 'rgba(255,255,255,0.4)', fontSize: 12 }}
                variant="outlined"
                disabled={loading}
              >
                Load
              </Button>
            </Tooltip>

            <Tooltip title="Save Config">
              <Button
                size="small"
                startIcon={<SaveIcon />}
                onClick={() => setSaveDialogOpen(true)}
                sx={{ color: 'white', borderColor: 'rgba(255,255,255,0.4)', fontSize: 12 }}
                variant="outlined"
              >
                Save
              </Button>
            </Tooltip>

            <Tooltip title="Export YAML">
              <Button
                size="small"
                startIcon={<FileDownloadIcon />}
                onClick={handleExportYaml}
                sx={{ color: 'white', borderColor: 'rgba(255,255,255,0.4)', fontSize: 12 }}
                variant="outlined"
              >
                Export
              </Button>
            </Tooltip>

            <Divider orientation="vertical" flexItem sx={{ borderColor: 'rgba(255,255,255,0.2)', mx: 0.5 }} />

            <Tooltip title="View Run History">
              <Button
                size="small"
                startIcon={<HistoryIcon />}
                onClick={() => navigate('/runs')}
                sx={{ color: 'white', borderColor: 'rgba(255,255,255,0.4)', fontSize: 12 }}
                variant="outlined"
              >
                History
              </Button>
            </Tooltip>

            <Tooltip title="Run Validation">
              <Button
                size="small"
                startIcon={running ? <CircularProgress size={14} color="inherit" /> : <PlayArrowIcon />}
                onClick={handleRunValidation}
                disabled={running}
                variant="contained"
                sx={{ bgcolor: '#00c853', '&:hover': { bgcolor: '#00a843' }, fontWeight: 700, fontSize: 12 }}
              >
                Run Validation
              </Button>
            </Tooltip>
          </Toolbar>
        </AppBar>

        {/* 3-panel middle area */}
        <Box sx={{ display: 'flex', flex: 1, overflow: 'hidden', minHeight: 0 }}>
          {/* Left: Toolbar */}
          <ValidationToolbar />

          {/* Center: Canvas */}
          <ValidationCanvas />

          {/* Right: Properties */}
          <ConfigPropertiesPanel />
        </Box>
      </Box>

      {/* Drag Overlay */}
      <DragOverlay dropAnimation={null}>
        {activeDragType ? <DragOverlayCard type={activeDragType} /> : null}
      </DragOverlay>

      {/* Save Dialog */}
      <Dialog open={saveDialogOpen} onClose={() => setSaveDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>{currentConfigId ? 'Save Configuration' : 'Save New Configuration'}</DialogTitle>
        <DialogContent>
          <TextField
            label="Configuration Name"
            value={configName}
            onChange={(e) => setConfigName(e.target.value)}
            fullWidth
            autoFocus
            sx={{ mt: 1 }}
            placeholder="e.g. Generic File Load Test"
            onKeyDown={(e) => e.key === 'Enter' && handleSaveAs()}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setSaveDialogOpen(false)}>Cancel</Button>
          {currentConfigId && (
            <Button
              onClick={handleSaveNew}
              disabled={loading || !configName.trim()}
            >
              Save as New
            </Button>
          )}
          <Button
            onClick={handleSaveAs}
            variant="contained"
            disabled={loading || !configName.trim()}
            startIcon={loading ? <CircularProgress size={16} /> : <SaveIcon />}
          >
            {currentConfigId ? 'Update' : 'Save'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Load Dialog */}
      <Dialog open={loadDialogOpen} onClose={() => setLoadDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Load Configuration</DialogTitle>
        <DialogContent sx={{ p: 0 }}>
          {savedConfigs.length === 0 ? (
            <Box p={3} textAlign="center">
              <Typography color="text.secondary">No saved configurations found</Typography>
            </Box>
          ) : (
            <List disablePadding>
              {savedConfigs.map((c) => (
                <ListItem key={c.id} disablePadding divider>
                  <ListItemButton onClick={() => handleSelectConfig(c)}>
                    <ListItemText
                      primary={c.name}
                      secondary={`${c.config.project}/${c.config.dataset}/${c.config.table} · ${new Date(c.updated_at).toLocaleString()}`}
                      primaryTypographyProps={{ fontWeight: 600 }}
                      secondaryTypographyProps={{ fontSize: 11 }}
                    />
                  </ListItemButton>
                </ListItem>
              ))}
            </List>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setLoadDialogOpen(false)}>Cancel</Button>
        </DialogActions>
      </Dialog>

      {/* Snackbar */}
      <Snackbar
        open={snackbar.open}
        autoHideDuration={3000}
        onClose={() => setSnackbar((s) => ({ ...s, open: false }))}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert severity={snackbar.severity} variant="filled" sx={{ width: '100%' }}>
          {snackbar.message}
        </Alert>
      </Snackbar>
    </DndContext>
  )
}
