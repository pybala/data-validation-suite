import React, { useState, useCallback, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Box, AppBar, Toolbar, Typography, Button, IconButton,
  Snackbar, Alert, Tooltip, Chip, Dialog, DialogTitle,
  DialogContent, DialogActions, TextField, List, ListItem,
  ListItemButton, ListItemText, CircularProgress,
} from '@mui/material'
import { createTheme, ThemeProvider } from '@mui/material/styles'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import SaveIcon from '@mui/icons-material/Save'
import RestartAltIcon from '@mui/icons-material/RestartAlt'
import CodeIcon from '@mui/icons-material/Code'
import FolderOpenIcon from '@mui/icons-material/FolderOpen'
import HistoryIcon from '@mui/icons-material/History'
import {
  DndContext, PointerSensor, useSensor, useSensors, DragEndEvent,
} from '@dnd-kit/core'

import { CrossDBValidationToolbar } from '../components/toolbar/CrossDBValidationToolbar'
import { CrossDBConfigPropertiesPanel } from '../components/properties/CrossDBConfigPropertiesPanel'
import { ValidationCanvas } from '../components/canvas/ValidationCanvas'
import { useCrossDbStore, CrossDbCanvasBlock, CrossDbLayerType } from '../store/crossDbStore'
import { crossDbConfigToYaml } from '../utils/crossDbYamlConverter'
import { saveConfig, loadConfig, listGenericConfigs, listSuiteRuns, runSuiteValidation, LoadConfigResponse, RunResult } from '../services/api'

// ── Dark theme for the entire Cross DB builder page ───────────────────────────
const darkTheme = createTheme({
  palette: {
    mode: 'dark',
    background: { default: '#0d1117', paper: '#161b22' },
    primary: { main: '#58a6ff' },
    success: { main: '#3fb950' },
    divider: '#30363d',
    text: { primary: '#e6edf3', secondary: '#8b949e', disabled: '#484f58' },
    action: {
      hover: 'rgba(255,255,255,0.08)',
      selected: 'rgba(255,255,255,0.12)',
      disabledBackground: 'rgba(255,255,255,0.06)',
    },
  },
  components: {
    MuiAccordion: { styleOverrides: { root: { backgroundImage: 'none' } } },
    MuiCard: { styleOverrides: { root: { backgroundImage: 'none' } } },
    MuiPaper: { styleOverrides: { root: { backgroundImage: 'none' } } },
  },
})

export function CrossDBConfigBuilderPage() {
  const navigate = useNavigate()
  const {
    config, canvasBlocks, selectedBlockId,
    addBlock, removeBlock, reorderBlocks, setSelectedBlockId,
    setCurrentRunId, setCurrentConfigId, resetConfig, loadConfig: loadStoreConfig,
  } = useCrossDbStore()

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
  )

  const handleDndEnd = (event: DragEndEvent) => {
    const { active, over } = event
    if (over && active.id !== over.id) {
      reorderBlocks(String(active.id), String(over.id))
    }
  }

  const [snack, setSnack] = useState<{ open: boolean; msg: string; severity: 'success' | 'error' | 'info' }>({
    open: false, msg: '', severity: 'success',
  })
  const [yamlOpen, setYamlOpen] = useState(false)
  const [loadDialogOpen, setLoadDialogOpen] = useState(false)
  const [savedConfigs, setSavedConfigs] = useState<LoadConfigResponse[]>([])
  const [loadingConfigs, setLoadingConfigs] = useState(false)
  const [saveDialogOpen, setSaveDialogOpen] = useState(false)
  const [saveNameInput, setSaveNameInput] = useState('')
  const [currentConfigName, setCurrentConfigName] = useState('')
  const [running, setRunning] = useState(false)
  const [saving, setSaving] = useState(false)
  const [historyDialogOpen, setHistoryDialogOpen] = useState(false)
  const [runHistory, setRunHistory] = useState<RunResult[]>([])
  const [loadingHistory, setLoadingHistory] = useState(false)

  const showSnack = (msg: string, severity: 'success' | 'error' | 'info' = 'success') =>
    setSnack({ open: true, msg, severity })

  // ── Fetch run history when history dialog opens ────────────────────────────
  useEffect(() => {
    if (!historyDialogOpen) return
    setLoadingHistory(true)
    listSuiteRuns('cross_db_validation', 50)
      .then((list) => setRunHistory(list))
      .catch(() => showSnack('Failed to load run history', 'error'))
      .finally(() => setLoadingHistory(false))
  }, [historyDialogOpen])

  // ── Fetch saved configs when load dialog opens ─────────────────────────────
  useEffect(() => {
    if (!loadDialogOpen) return
    setLoadingConfigs(true)
    listGenericConfigs('cross_db_validation')
      .then((list) => setSavedConfigs(list))
      .catch(() => showSnack('Failed to load config list', 'error'))
      .finally(() => setLoadingConfigs(false))
  }, [loadDialogOpen])

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      try {
        const data = JSON.parse(e.dataTransfer.getData('text/plain')) as { type: CrossDbLayerType; label: string }
        const block: CrossDbCanvasBlock = { id: `${data.type}-${Date.now()}`, type: data.type, label: data.label }
        addBlock(block)
      } catch { /* ignore */ }
    },
    [addBlock],
  )

  const handleRun = async () => {
    if (canvasBlocks.length === 0) { showSnack('Add at least one validation layer', 'error'); return }
    if (!config.source_table || !config.target_table) { showSnack('Source and Target table are required', 'error'); return }
    setRunning(true)
    try {
      let configId = useCrossDbStore.getState().currentConfigId
      if (!configId) {
        const saved = await saveConfig({
          suite_type: 'cross_db_validation',
          name: 'auto-save',
          config: config as unknown as Record<string, unknown>,
        })
        configId = saved.config_id
        setCurrentConfigId(configId)
      }
      const result = await runSuiteValidation({ suite_type: 'cross_db_validation', config_id: configId! })
      setCurrentRunId(result.run_id)
      showSnack('Validation started!', 'success')
      navigate(`/runs/${result.run_id}?suite=cross_db_validation`)
    } catch (err: unknown) {
      showSnack(`Error: ${err instanceof Error ? err.message : String(err)}`, 'error')
    } finally { setRunning(false) }
  }

  const handleSaveClick = () => {
    if (canvasBlocks.length === 0) { showSnack('Nothing to save — add at least one validation layer', 'error'); return }
    // Pre-populate with existing name when updating a loaded config
    setSaveNameInput(currentConfigName || '')
    setSaveDialogOpen(true)
  }

  const handleSaveConfirm = async () => {
    const name = saveNameInput.trim()
    if (!name) { showSnack('Please enter a config name', 'error'); return }
    setSaving(true)
    setSaveDialogOpen(false)
    try {
      const existingId = useCrossDbStore.getState().currentConfigId
      const result = await saveConfig({
        suite_type: 'cross_db_validation',
        name,
        config: config as unknown as Record<string, unknown>,
        // Pass config_id so the server upserts the existing record instead of creating a new one
        ...(existingId ? { config_id: existingId } : {}),
      })
      setCurrentConfigId(result.config_id)
      setCurrentConfigName(name)
      showSnack(`Saved as "${name}" (ID: ${result.config_id})`, 'success')
    } catch (err: unknown) {
      showSnack(`Save failed: ${err instanceof Error ? err.message : String(err)}`, 'error')
    } finally { setSaving(false) }
  }

  const handleLoadSelect = async (meta: LoadConfigResponse) => {
    const id = meta.config_id ?? meta.id ?? ''
    try {
      const data = await loadConfig(id)
      const layers = (data.config?.validation_layers ?? {}) as Record<string, unknown>
      const blocks: CrossDbCanvasBlock[] = Object.entries(layers)
        .filter(([, v]) => v)
        .map(([k]) => ({ id: `${k}-${Date.now()}`, type: k as CrossDbLayerType, label: k.replace(/_/g, ' ') }))
      loadStoreConfig(data.config as unknown as Parameters<typeof loadStoreConfig>[0], blocks)
      setCurrentConfigId(id)
      setCurrentConfigName(meta.name)
      setLoadDialogOpen(false)
      showSnack(`Loaded "${meta.name}"`, 'success')
    } catch (err: unknown) {
      showSnack(`Load failed: ${err instanceof Error ? err.message : String(err)}`, 'error')
    }
  }

  const yamlPreview = crossDbConfigToYaml(config)

  return (
    <ThemeProvider theme={darkTheme}>
      <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden', bgcolor: 'background.default' }}>
        {/* App Bar */}
        <AppBar position="static" elevation={0} sx={{ bgcolor: '#0d1117', borderBottom: '1px solid #30363d' }}>
          <Toolbar variant="dense" sx={{ gap: 1 }}>
            <Tooltip title="Back to suites">
              <IconButton size="small" color="inherit" onClick={() => navigate('/')}>
                <ArrowBackIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Box display="flex" alignItems="center" gap={0.75} sx={{ flex: 1 }}>
              <Typography sx={{ fontSize: 16 }}>🔄</Typography>
              <Typography variant="subtitle1" fontWeight={700} sx={{ fontSize: 14 }}>
                Cross DB Validation
              </Typography>
              <Chip label="BQ ↔ Snowflake" size="small" sx={{ bgcolor: '#21262d', color: '#58a6ff', fontSize: 10, height: 18 }} />
              {canvasBlocks.length > 0 && (
                <Chip label={`${canvasBlocks.length} layers`} size="small" sx={{ bgcolor: '#388e3c20', color: '#66bb6a', fontSize: 10, height: 18 }} />
              )}
            </Box>
            <Tooltip title="View YAML">
              <IconButton size="small" color="inherit" onClick={() => setYamlOpen(true)}>
                <CodeIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Tooltip title="Run History">
              <IconButton size="small" color="inherit" onClick={() => setHistoryDialogOpen(true)}>
                <HistoryIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Tooltip title="Load Config">
              <IconButton size="small" color="inherit" onClick={() => setLoadDialogOpen(true)}>
                <FolderOpenIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Tooltip title="Reset">
              <IconButton size="small" color="inherit" onClick={() => { resetConfig(); showSnack('Reset!', 'info') }}>
                <RestartAltIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Button size="small" variant="outlined" startIcon={<SaveIcon />}
              onClick={handleSaveClick} disabled={saving}
              sx={{ color: '#e6edf3', borderColor: '#30363d', fontSize: 12, textTransform: 'none', px: 1.5 }}>
              {saving ? 'Saving…' : 'Save'}
            </Button>
            <Button size="small" variant="contained" startIcon={<PlayArrowIcon />}
              onClick={handleRun} disabled={running}
              sx={{ bgcolor: '#238636', '&:hover': { bgcolor: '#2ea043' }, fontSize: 12, textTransform: 'none', px: 1.5 }}>
              {running ? 'Running…' : 'Run Validation'}
            </Button>
          </Toolbar>
        </AppBar>

        {/* Three-panel layout */}
        <DndContext sensors={sensors} onDragEnd={handleDndEnd}>
          <Box sx={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
            <CrossDBValidationToolbar />
            <Box
              sx={{ flex: 1, overflow: 'hidden' }}
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
            >
              <ValidationCanvas
                blocks={canvasBlocks}
                selectedBlockId={selectedBlockId}
                onSelectBlock={setSelectedBlockId}
                onRemoveBlock={removeBlock}
                onReorderBlocks={reorderBlocks}
                suiteLabel="Cross DB Validation"
                emptyHint="Drag validation layers from the left panel to build your cross-database validation pipeline"
              />
            </Box>
            <CrossDBConfigPropertiesPanel />
          </Box>
        </DndContext>

        {/* YAML preview dialog */}
        <Dialog open={yamlOpen} onClose={() => setYamlOpen(false)} maxWidth="md" fullWidth>
          <DialogTitle sx={{ fontSize: 14, fontWeight: 700 }}>Generated YAML Config</DialogTitle>
          <DialogContent>
            <Box component="pre" sx={{
              bgcolor: '#0d1117', color: '#e6edf3', p: 2, borderRadius: 1,
              fontSize: 12, fontFamily: 'monospace', overflowX: 'auto',
              maxHeight: 480, overflowY: 'auto', whiteSpace: 'pre-wrap',
            }}>
              {yamlPreview}
            </Box>
          </DialogContent>
          <DialogActions>
            <Button size="small" onClick={() => { navigator.clipboard.writeText(yamlPreview); showSnack('Copied!', 'success') }}>
              Copy
            </Button>
            <Button size="small" onClick={() => setYamlOpen(false)}>Close</Button>
          </DialogActions>
        </Dialog>

        {/* Save config dialog */}
        <Dialog
          open={saveDialogOpen}
          onClose={() => setSaveDialogOpen(false)}
          maxWidth="xs"
          fullWidth
          PaperProps={{ sx: { bgcolor: '#161b22', color: '#e6edf3' } }}
        >
          <DialogTitle sx={{ fontSize: 14, fontWeight: 700, borderBottom: '1px solid #30363d' }}>
            💾 Save Configuration
          </DialogTitle>
          <DialogContent sx={{ pt: 2 }}>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
              Enter a descriptive name for this validation config. You can use the saved ID to reload it later.
            </Typography>
            <TextField
              autoFocus
              fullWidth
              size="small"
              label="Config Name"
              placeholder="e.g. orders_parity_check_prod"
              value={saveNameInput}
              onChange={(e) => setSaveNameInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') handleSaveConfirm() }}
              sx={{ mt: 0.5 }}
            />
          </DialogContent>
          <DialogActions sx={{ borderTop: '1px solid #30363d', px: 2 }}>
            <Button size="small" onClick={() => setSaveDialogOpen(false)}>Cancel</Button>
            <Button
              size="small"
              variant="contained"
              onClick={handleSaveConfirm}
              disabled={!saveNameInput.trim()}
              sx={{ bgcolor: '#238636', '&:hover': { bgcolor: '#2ea043' } }}
            >
              Save
            </Button>
          </DialogActions>
        </Dialog>

        {/* Run history dialog */}
        <Dialog open={historyDialogOpen} onClose={() => setHistoryDialogOpen(false)} maxWidth="md" fullWidth>
          <DialogTitle sx={{ fontSize: 14, fontWeight: 700 }}>Cross DB Validation — Run History</DialogTitle>
          <DialogContent sx={{ p: 0 }}>
            {loadingHistory ? (
              <Box p={3} textAlign="center"><CircularProgress size={24} /></Box>
            ) : runHistory.length === 0 ? (
              <Box p={3} textAlign="center">
                <Typography variant="body2" color="text.secondary">No validation runs found</Typography>
              </Box>
            ) : (
              <List disablePadding>
                {runHistory.map((run) => {
                  const runId = run.run_id
                  const status: string = (run as unknown as Record<string, unknown>).overall_status as string || run.status || 'UNKNOWN'
                  const statusColor = status === 'PASS' ? '#3fb950' : status === 'FAIL' ? '#f85149' : status === 'ERROR' ? '#ff7b72' : '#8b949e'
                  const ts = run.started_at || run.created_at || ''
                  const summary = run.summary
                  return (
                    <ListItem key={runId} disablePadding divider>
                      <ListItemButton onClick={() => { navigate(`/runs/${runId}?suite=cross_db_validation`); setHistoryDialogOpen(false) }}>
                        <ListItemText
                          primary={
                            <Box display="flex" alignItems="center" gap={1}>
                              <Chip label={status} size="small" sx={{ bgcolor: `${statusColor}22`, color: statusColor, fontSize: 10, height: 18, fontWeight: 700 }} />
                              <Typography variant="body2" sx={{ fontWeight: 600, fontSize: 13 }}>{run.config_name || runId}</Typography>
                            </Box>
                          }
                          secondary={
                            <Box display="flex" gap={2} mt={0.25}>
                              <Typography variant="caption" color="text.secondary">{ts ? new Date(ts).toLocaleString() : ''}</Typography>
                              {summary && (
                                <Typography variant="caption" color="text.secondary">
                                  {summary.total} tests · {summary.passed} passed · {summary.failed} failed
                                </Typography>
                              )}
                            </Box>
                          }
                        />
                      </ListItemButton>
                    </ListItem>
                  )
                })}
              </List>
            )}
          </DialogContent>
          <DialogActions>
            <Button size="small" onClick={() => setHistoryDialogOpen(false)}>Close</Button>
          </DialogActions>
        </Dialog>

        {/* Load config dialog */}
        <Dialog open={loadDialogOpen} onClose={() => setLoadDialogOpen(false)} maxWidth="sm" fullWidth>
          <DialogTitle sx={{ fontSize: 14, fontWeight: 700 }}>Load Saved Config</DialogTitle>
          <DialogContent sx={{ p: 0 }}>
            {loadingConfigs ? (
              <Box p={3} textAlign="center"><CircularProgress size={24} /></Box>
            ) : savedConfigs.length === 0 ? (
              <Box p={3} textAlign="center">
                <Typography variant="body2" color="text.secondary">No saved configurations found</Typography>
              </Box>
            ) : (
              <List disablePadding>
                {savedConfigs.map((c) => {
                  const id = c.config_id ?? c.id ?? ''
                  return (
                    <ListItem key={id} disablePadding divider>
                      <ListItemButton onClick={() => handleLoadSelect(c)}>
                        <ListItemText
                          primary={c.name}
                          secondary={`${new Date(c.created_at ?? '').toLocaleString()}`}
                          primaryTypographyProps={{ fontWeight: 600, fontSize: 13 }}
                          secondaryTypographyProps={{ fontSize: 11 }}
                        />
                      </ListItemButton>
                    </ListItem>
                  )
                })}
              </List>
            )}
          </DialogContent>
          <DialogActions>
            <Button size="small" onClick={() => setLoadDialogOpen(false)}>Cancel</Button>
          </DialogActions>
        </Dialog>

        {/* Snackbar */}
        <Snackbar open={snack.open} autoHideDuration={3000}
          onClose={() => setSnack((s) => ({ ...s, open: false }))}
          anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
          <Alert severity={snack.severity} variant="filled" sx={{ fontSize: 12 }}>{snack.msg}</Alert>
        </Snackbar>
      </Box>
    </ThemeProvider>
  )
}