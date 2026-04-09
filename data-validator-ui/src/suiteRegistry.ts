// suiteRegistry.ts
// Maps suite_type to route + label for the landing page and routing
import { SvgIconComponent } from '@mui/icons-material';
import FileCopyOutlinedIcon from '@mui/icons-material/FileCopyOutlined'
import DatasetOutlinedIcon from '@mui/icons-material/DatasetOutlined';

export interface SuiteEntry {
  id: string
  label: string
  description: string
  route: string
  icon: SvgIconComponent
  subLabel?: string
}

export const SUITES: SuiteEntry[] = [
  {
    id: 'file-to-bq',
    label: 'File to BigQuery',
    description:
      'Validate data loaded from a file (CSV/JSONL) into BigQuery with 17+ validation checks including schema, row count, aggregates, data types, null checks, and more.',
    route: '/file-to-bq',
    icon: FileCopyOutlinedIcon,
  },
  {
    id: 'cross-db-validation',
    label: 'Cross DB Validation',
    description:
      'Validate data parity between BigQuery and Snowflake with 60+ cross-database checks across 14 categories.',
    route: '/cross-db-validation',
    icon: DatasetOutlinedIcon,
    subLabel: 'BigQuery vs Snowflake',
  },
]

export function getSuiteById(id: string): SuiteEntry | undefined {
  return SUITES.find((s) => s.id === id)
}