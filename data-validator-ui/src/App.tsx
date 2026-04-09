import { ThemeProvider, createTheme } from '@mui/material/styles'
import CssBaseline from '@mui/material/CssBaseline'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import LandingPage from './pages/LandingPage'
import { ConfigBuilderPage } from './pages/ConfigBuilderPage'
import { CrossDBConfigBuilderPage } from './pages/CrossDBConfigBuilderPage'
import { ResultsPage } from './pages/ResultsPage'

const darkTheme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: '#58a6ff' },
    secondary: { main: '#ce93d8' },
    background: { default: '#0d1117', paper: '#161b22' },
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

export default function App() {
  return (
    <ThemeProvider theme={darkTheme}>
      <CssBaseline />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/file-to-bq" element={<ConfigBuilderPage />} />
          <Route path="/cross-db-validation" element={<CrossDBConfigBuilderPage />} />
          <Route path="/results" element={<ResultsPage />} />
          <Route path="/runs" element={<ResultsPage />} />
          <Route path="/runs/:runId" element={<ResultsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  )
}