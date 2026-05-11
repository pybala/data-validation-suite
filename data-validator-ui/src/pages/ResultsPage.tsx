import React, { useEffect, useState } from 'react'
import { useParams, useNavigate, useSearchParams } from 'react-router-dom'
import {
  Box,
  AppBar,
  Toolbar,
  Typography,
  Button,
  Paper,
  Chip,
  CircularProgress,
  Alert,
  Collapse,
  IconButton,
  Tooltip,
  LinearProgress,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
} from '@mui/material'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import RefreshIcon from '@mui/icons-material/Refresh'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import ExpandLessIcon from '@mui/icons-material/ExpandLess'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import CancelIcon from '@mui/icons-material/Cancel'
import ErrorIcon from '@mui/icons-material/Error'
import SkipNextIcon from '@mui/icons-material/SkipNext'
import { getRunResult, listRuns, getGenericRunResults, RunResult } from '../services/api'

// Local aliases for the types used in this file
type TestResult = {
  test_name: string
  status: string
  expected?: string | null
  actual?: string | null
  execution_time_ms?: number
  details?: Record<string, unknown> | null
  message?: string
}
type ValidationRun = RunResult & { created_at: string }

// ── Status badge ─────────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: string }) {
  const cfg: Record<string, { color: 'success' | 'error' | 'warning' | 'default'; icon: React.ReactNode; label: string }> = {
    PASS:      { color: 'success', icon: <CheckCircleIcon fontSize="small" />, label: 'PASS' },
    FAIL:      { color: 'error',   icon: <CancelIcon fontSize="small" />,      label: 'FAIL' },
    ERROR:     { color: 'warning', icon: <ErrorIcon fontSize="small" />,       label: 'ERROR' },
    SKIPPED:   { color: 'default', icon: <SkipNextIcon fontSize="small" />,    label: 'SKIPPED' },
    RUNNING:   { color: 'default', icon: null,                                 label: 'RUNNING' },
    COMPLETED: { color: 'success', icon: <CheckCircleIcon fontSize="small" />, label: 'COMPLETED' },
    FAILED:    { color: 'error',   icon: <CancelIcon fontSize="small" />,      label: 'FAILED' },
  }
  const c = cfg[status.toUpperCase()] ?? cfg['SKIPPED']
  return (
    <Chip
      icon={c.icon as React.ReactElement}
      label={c.label}
      color={c.color}
      size="small"
      variant="filled"
      sx={{ fontWeight: 700, fontSize: 11 }}
    />
  )
}

// ── Summary card ─────────────────────────────────────────────────────────────

function SummaryCard({ label, value, color }: { label: string; value: number | string; color: string }) {
  return (
    <Paper elevation={2} sx={{ p: 2, textAlign: 'center', borderTop: `4px solid ${color}`, minWidth: 120, flex: 1 }}>
      <Typography variant="h4" fontWeight={700} color={color}>{value}</Typography>
      <Typography variant="caption" color="text.secondary" fontWeight={600} textTransform="uppercase" letterSpacing={0.5}>
        {label}
      </Typography>
    </Paper>
  )
}

// ── Expandable result row ─────────────────────────────────────────────────────

function ResultRow({ result }: { result: TestResult }) {
  const [expanded, setExpanded] = useState(false)
  return (
    <>
      <TableRow
        sx={{
          cursor: 'pointer',
          '&:hover': { bgcolor: 'action.hover' },
          bgcolor:
            result.status === 'FAIL'
              ? 'rgba(211,47,47,0.15)'
              : result.status === 'ERROR'
              ? 'rgba(237,108,2,0.12)'
              : 'inherit',
        }}
        onClick={() => setExpanded(!expanded)}
      >
        <TableCell>
          <Box display="flex" alignItems="center" gap={1}>
            <StatusBadge status={result.status} />
            <Typography variant="body2" fontWeight={600} sx={{ fontFamily: 'monospace', fontSize: 12 }}>
              {result.test_name}
            </Typography>
          </Box>
        </TableCell>
        <TableCell>
          <Typography variant="body2" sx={{ fontFamily: 'monospace', fontSize: 12, color: 'text.secondary' }}>
            {result.expected ?? '—'}
          </Typography>
        </TableCell>
        <TableCell>
          <Typography
            variant="body2"
            sx={{
              fontFamily: 'monospace', fontSize: 12,
              color: result.status === 'FAIL' ? 'error.main' : 'text.secondary',
              fontWeight: result.status === 'FAIL' ? 700 : 400,
            }}
          >
            {result.actual ?? '—'}
          </Typography>
        </TableCell>
        <TableCell>
          <Typography variant="body2" fontSize={12} color="text.secondary">
            {result.execution_time_ms != null ? `${result.execution_time_ms} ms` : '—'}
          </Typography>
        </TableCell>
        <TableCell padding="checkbox">
          <IconButton size="small">
            {expanded ? <ExpandLessIcon fontSize="small" /> : <ExpandMoreIcon fontSize="small" />}
          </IconButton>
        </TableCell>
      </TableRow>
      {expanded && (
        <TableRow>
          <TableCell colSpan={5} sx={{ p: 0, borderBottom: 'none' }}>
            <Collapse in={expanded}>
              <Box
                sx={{
                  p: 2,
                  bgcolor: 'background.paper',
                  borderLeft: '4px solid',
                  borderColor:
                    result.status === 'FAIL' ? 'error.main' :
                    result.status === 'ERROR' ? 'warning.main' : 'success.main',
                }}
              >
                {result.message && (
                  <Alert severity={result.status === 'FAIL' ? 'error' : 'warning'} sx={{ mb: 1 }}>
                    {result.message}
                  </Alert>
                )}
                {result.details && Object.keys(result.details).length > 0 && (
                  <Box
                    component="pre"
                    sx={{
                      m: 0, p: 1.5, bgcolor: '#1e1e1e', color: '#d4d4d4',
                      borderRadius: 1, fontSize: 12, fontFamily: 'monospace',
                      overflow: 'auto', maxHeight: 200,
                    }}
                  >
                    {JSON.stringify(result.details, null, 2)}
                  </Box>
                )}
              </Box>
            </Collapse>
          </TableCell>
        </TableRow>
      )}
    </>
  )
}

// ── Run history list ──────────────────────────────────────────────────────────

function RunHistoryPage() {
  const navigate = useNavigate()
  const [runs, setRuns] = useState<ValidationRun[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    listRuns().then(setRuns as (runs: RunResult[]) => void).finally(() => setLoading(false))
  }, [])

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <AppBar position="static" elevation={1} sx={{ bgcolor: '#1565c0' }}>
        <Toolbar variant="dense">
          <IconButton color="inherit" onClick={() => navigate('/')} size="small" sx={{ mr: 1 }}>
            <ArrowBackIcon />
          </IconButton>
          <Typography variant="h6" fontWeight={700} fontSize={16}>
            🔍 Run History
          </Typography>
        </Toolbar>
      </AppBar>

      <Box sx={{ flex: 1, p: 3, overflow: 'auto' }}>
        {loading ? (
          <Box display="flex" justifyContent="center" pt={4}><CircularProgress /></Box>
        ) : runs.length === 0 ? (
          <Alert severity="info">No validation runs found. Run a validation from the builder.</Alert>
        ) : (
          <TableContainer component={Paper} elevation={2}>
            <Table size="small">
              <TableHead>
                <TableRow sx={{ bgcolor: 'action.hover' }}>
                  <TableCell><Typography variant="caption" fontWeight={700}>Run ID</Typography></TableCell>
                  <TableCell><Typography variant="caption" fontWeight={700}>Suite</Typography></TableCell>
                  <TableCell><Typography variant="caption" fontWeight={700}>Status</Typography></TableCell>
                  <TableCell><Typography variant="caption" fontWeight={700}>Started</Typography></TableCell>
                  <TableCell><Typography variant="caption" fontWeight={700}>Actions</Typography></TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {runs.map((run) => {
                  const isCrossDb = run.suite_type === 'cross_db_validation'
                  const suiteParam = isCrossDb ? '?suite=cross_db_validation' : ''
                  return (
                    <TableRow key={run.run_id} hover>
                      <TableCell>
                        <Typography variant="body2" sx={{ fontFamily: 'monospace', fontSize: 12 }}>
                          {run.run_id}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={isCrossDb ? 'Cross-DB' : 'GCP File Load'}
                          size="small"
                          variant="outlined"
                          color={isCrossDb ? 'secondary' : 'primary'}
                          sx={{ fontSize: 10 }}
                        />
                      </TableCell>
                      <TableCell><StatusBadge status={(run.status ?? 'unknown').toUpperCase()} /></TableCell>
                      <TableCell>
                        <Typography variant="body2" fontSize={12} color="text.secondary">
                          {run.started_at ? new Date(run.started_at).toLocaleString() : (run as ValidationRun).created_at ? new Date((run as ValidationRun).created_at).toLocaleString() : '—'}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Button size="small" onClick={() => navigate(`/runs/${run.run_id}${suiteParam}`)}>
                          View Results
                        </Button>
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </Box>
    </Box>
  )
}

// ── Single run detail page ────────────────────────────────────────────────────

interface RunData {
  run_id: string
  status: string
  suite_type?: string
  config_name?: string
  summary: {
    total: number
    passed: number
    failed: number
    skipped: number
    errors: number
    execution_time_ms: number
  }
  results: Array<NonNullable<RunResult['results']>[number]>
  config?: {
    // File → BQ
    project?: string
    dataset?: string
    table?: string
    file_path?: string
    // Cross DB
    source_type?: string
    source_project?: string
    source_dataset?: string
    source_database?: string
    source_schema?: string
    source_table?: string
    target_type?: string
    target_project?: string
    target_dataset?: string
    target_database?: string
    target_schema?: string
    target_table?: string
    row_filter?: string
    primary_keys?: string[]
  }
  created_at: string
  completed_at?: string
  started_at?: string
}

function SingleRunPage({ runId, suiteType }: { runId: string; suiteType?: string | null }) {
  const navigate = useNavigate()
  const [data, setData] = useState<RunData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchResults = () => {
    setLoading(true)
    setError(null)
    // Try generic endpoint first (works for both suites), fall back if needed
    const fetcher =
      suiteType === 'cross_db_validation'
        ? getGenericRunResults(runId)
        : getRunResult(runId)
    fetcher
      .then((r) => setData(r as RunData))
      .catch((e: unknown) => setError(String(e)))
      .finally(() => setLoading(false))
  }

  useEffect(() => { fetchResults() }, [runId, suiteType]) // eslint-disable-line react-hooks/exhaustive-deps

  const passRate = data
    ? Math.round(((data.summary?.passed ?? 0) / (data.summary?.total || 1)) * 100)
    : 0

  // Determine suite type from URL param OR from the run data itself
  const resolvedSuiteType = suiteType ?? data?.suite_type
  const isCrossDb = resolvedSuiteType === 'cross_db_validation'
  const suiteLabel = isCrossDb ? '🔄 Cross DB Validation Results' : '🔍 Validation Results'
  const backRoute = isCrossDb ? '/cross-db-validation' : '/'
  const appBarBg = isCrossDb ? '#0d1117' : '#1565c0'

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <AppBar position="static" elevation={1} sx={{ bgcolor: appBarBg }}>
        <Toolbar variant="dense" sx={{ gap: 1 }}>
          <IconButton color="inherit" onClick={() => navigate(backRoute)} size="small">
            <ArrowBackIcon />
          </IconButton>
          <Typography variant="h6" fontWeight={700} fontSize={16} sx={{ flex: 1 }}>
            {suiteLabel}
          </Typography>
          {resolvedSuiteType && (
            <Chip
              label={resolvedSuiteType.replace(/_/g, ' ')}
              size="small"
              sx={{ bgcolor: 'rgba(255,255,255,0.15)', color: 'white', fontSize: 10, height: 20 }}
            />
          )}
          <Typography variant="caption" sx={{ color: 'rgba(255,255,255,0.7)', fontFamily: 'monospace', fontSize: 10 }}>
            {runId}
          </Typography>
          <Tooltip title="Refresh">
            <IconButton color="inherit" size="small" onClick={fetchResults}>
              <RefreshIcon />
            </IconButton>
          </Tooltip>
        </Toolbar>
      </AppBar>

      <Box sx={{ flex: 1, p: 3, overflow: 'auto', bgcolor: 'background.default' }}>
        {loading && (
          <Box display="flex" justifyContent="center" pt={4}><CircularProgress /></Box>
        )}

        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>
        )}

        {data && !loading && (
          <Box>
            {/* Summary Cards */}
            <Box display="flex" gap={2} mb={3} flexWrap="wrap">
              <SummaryCard label="Total Tests"  value={data.summary?.total ?? 0}   color="#1976d2" />
              <SummaryCard label="Passed"       value={data.summary?.passed ?? 0}  color="#388e3c" />
              <SummaryCard label="Failed"       value={data.summary?.failed ?? 0}  color="#d32f2f" />
              <SummaryCard label="Skipped"      value={data.summary?.skipped ?? 0} color="#757575" />
              <SummaryCard label="Errors"       value={data.summary?.errors ?? 0}  color="#f57c00" />
              <SummaryCard
                label="Exec Time"
                value={`${((data.summary?.execution_time_ms ?? 0) / 1000).toFixed(2)}s`}
                color="#7b1fa2"
              />
            </Box>

            {/* Pass Rate */}
            <Paper elevation={1} sx={{ p: 2, mb: 3 }}>
              <Box display="flex" justifyContent="space-between" mb={0.5}>
                <Typography variant="body2" fontWeight={600}>Pass Rate</Typography>
                <Typography variant="body2" fontWeight={700} color={passRate >= 80 ? 'success.main' : 'error.main'}>
                  {passRate}%
                </Typography>
              </Box>
              <LinearProgress
                variant="determinate"
                value={passRate}
                color={passRate >= 80 ? 'success' : 'error'}
                sx={{ height: 8, borderRadius: 4 }}
              />
            </Paper>

            {/* Config / Target info */}
            {data.config && (
              <Paper elevation={1} sx={{ p: 2, mb: 3 }}>
                {isCrossDb ? (
                  <>
                    <Typography variant="caption" fontWeight={700} color="text.secondary" textTransform="uppercase" letterSpacing={0.5} display="block" mb={1}>
                      Source → Target
                    </Typography>
                    <Box display="flex" gap={2} flexWrap="wrap" mb={data.config.row_filter || (data.config.primary_keys?.length ?? 0) > 0 ? 1.5 : 0}>
                      {/* Source */}
                      {data.config.source_type && (
                        <Chip label={`Source: ${data.config.source_type.toUpperCase()}`} size="small" color="primary" variant="outlined" />
                      )}
                      {(data.config.source_project || data.config.source_database) && (
                        <Chip label={`DB: ${data.config.source_project ?? data.config.source_database}`} size="small" variant="outlined" />
                      )}
                      {(data.config.source_dataset || data.config.source_schema) && (
                        <Chip label={`Schema: ${data.config.source_dataset ?? data.config.source_schema}`} size="small" variant="outlined" />
                      )}
                      {data.config.source_table && (
                        <Chip label={`Table: ${data.config.source_table}`} size="small" variant="filled" color="primary" />
                      )}

                      <Box sx={{ width: '100%', height: 0 }} />

                      {/* Target */}
                      {data.config.target_type && (
                        <Chip label={`Target: ${data.config.target_type.toUpperCase()}`} size="small" color="secondary" variant="outlined" />
                      )}
                      {(data.config.target_database || data.config.target_project) && (
                        <Chip label={`DB: ${data.config.target_database ?? data.config.target_project}`} size="small" variant="outlined" />
                      )}
                      {(data.config.target_schema || data.config.target_dataset) && (
                        <Chip label={`Schema: ${data.config.target_schema ?? data.config.target_dataset}`} size="small" variant="outlined" />
                      )}
                      {data.config.target_table && (
                        <Chip label={`Table: ${data.config.target_table}`} size="small" variant="filled" color="secondary" />
                      )}
                    </Box>
                    {/* Row filter / Primary keys */}
                    {((data.config.primary_keys?.length ?? 0) > 0 || data.config.row_filter) && (
                      <Box display="flex" gap={1} flexWrap="wrap" mt={0.5}>
                        {(data.config.primary_keys ?? []).map((k) => (
                          <Chip key={k} label={`PK: ${k}`} size="small" variant="outlined" color="warning" sx={{ fontSize: 11 }} />
                        ))}
                        {data.config.row_filter && (
                          <Chip label={`Filter: ${data.config.row_filter}`} size="small" variant="outlined" sx={{ fontFamily: 'monospace', fontSize: 11 }} />
                        )}
                      </Box>
                    )}
                  </>
                ) : (
                  <>
                    <Typography variant="caption" fontWeight={700} color="text.secondary" textTransform="uppercase" letterSpacing={0.5} display="block" mb={1}>
                      Target
                    </Typography>
                    <Box display="flex" gap={2} flexWrap="wrap">
                      {data.config.project && (
                        <Chip label={`Project: ${data.config.project}`} size="small" variant="outlined" />
                      )}
                      {data.config.dataset && (
                        <Chip label={`Dataset: ${data.config.dataset}`} size="small" variant="outlined" />
                      )}
                      {data.config.table && (
                        <Chip label={`Table: ${data.config.table}`} size="small" variant="outlined" />
                      )}
                      {data.config.file_path && (
                        <Chip label={`File: ${data.config.file_path}`} size="small" variant="outlined" />
                      )}
                    </Box>
                  </>
                )}
              </Paper>
            )}

            {/* Results Table */}
            {data.results && data.results.length > 0 && (
              <Paper elevation={2}>
                <Box sx={{ p: 1.5, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}>
                  <Typography variant="subtitle2" fontWeight={700} fontSize={13}>
                    Test Results ({data.results.length})
                  </Typography>
                </Box>
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow sx={{ bgcolor: 'action.hover' }}>
                        <TableCell><Typography variant="caption" fontWeight={700}>Test</Typography></TableCell>
                        <TableCell><Typography variant="caption" fontWeight={700}>Expected</Typography></TableCell>
                        <TableCell><Typography variant="caption" fontWeight={700}>Actual</Typography></TableCell>
                        <TableCell><Typography variant="caption" fontWeight={700}>Time</Typography></TableCell>
                        <TableCell padding="checkbox" />
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {data.results.map((result, idx) => (
                        <ResultRow key={idx} result={result as TestResult} />
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </Paper>
            )}

            {data.results && data.results.length === 0 && (
              <Alert severity="info">No test results found for this run.</Alert>
            )}
          </Box>
        )}
      </Box>
    </Box>
  )
}

// ── Page router ───────────────────────────────────────────────────────────────

export function ResultsPage() {
  const { runId } = useParams<{ runId: string }>()
  const [searchParams] = useSearchParams()
  const suiteType = searchParams.get('suite')

  if (!runId) {
    return <RunHistoryPage />
  }

  return <SingleRunPage runId={runId} suiteType={suiteType} />
}