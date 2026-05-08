# Data Validator UI

A React-based drag-and-drop UI for building data validation pipelines. Supports two suites:

- **File → BigQuery** — validate data loaded from CSV/JSONL files into BigQuery (17+ checks)
- **Cross DB Validation** — validate data parity between BigQuery and Snowflake (54+ checks across 17 categories)

Built with **Vite**, **TypeScript**, **MUI v6**, **@dnd-kit**, and **Zustand**.

---

## Getting Started

### Install dependencies
```bash
cd repo/app/data-validator-ui
npm install
```

### Run the development server
```bash
# Recommended for active development (foreground)
npm run dev

# Background (prevents tty suspension on macOS/Linux — see Debugging Notes)
node_modules/.bin/vite --port 5173 < /dev/null > /tmp/vite_dev.log 2>&1 &
```

### Build for production
```bash
npm run build
```

### Preview the production build
```bash
node_modules/.bin/vite preview --port 4173 < /dev/null > /tmp/vite_preview.log 2>&1 &
# or
cd dist && python3 -m http.server 4173 < /dev/null > /tmp/http.log 2>&1 &
```

---

## Architecture

```
src/
├── App.tsx                        # Root: BrowserRouter + Routes
├── main.tsx                       # React DOM entry point
├── suiteRegistry.ts               # Landing page suite registry
│
├── pages/
│   ├── LandingPage.tsx            # Suite selection home page
│   ├── ConfigBuilderPage.tsx      # File → BQ: DnD canvas + toolbar + properties
│   ├── CrossDBConfigBuilderPage.tsx  # Cross DB: dark-themed builder with DnD + ThemeProvider
│   └── ResultsPage.tsx            # Validation results display
│
├── components/
│   ├── canvas/
│   │   └── ValidationCanvas.tsx          # Shared sortable drag-and-drop canvas (theme-aware)
│   ├── properties/
│   │   ├── ConfigPropertiesPanel.tsx     # File → BQ: BigQuery config + block settings
│   │   └── CrossDBConfigPropertiesPanel.tsx  # Cross DB: Source & Target DB + layer settings
│   └── toolbar/
│       ├── ValidationToolbar.tsx         # File → BQ: 17-block draggable toolbar
│       └── CrossDBValidationToolbar.tsx  # Cross DB: 54+ layers across 17 categories
│
├── store/
│   ├── validationStore.ts         # Zustand state for File → BQ suite
│   └── crossDbStore.ts            # Zustand state for Cross DB suite
│
├── services/
│   └── api.ts                     # REST API calls (save/load config, run validation)
│
└── utils/
    ├── yamlConverter.ts           # File → BQ: store state → YAML
    └── crossDbYamlConverter.ts    # Cross DB: store state → YAML
```

---

## Routing

| Path | Page |
|------|------|
| `/` | Landing page — suite selection |
| `/builder` | File → BigQuery config builder |
| `/cross-db` | Cross DB Validation config builder |
| `/results` | Validation results (query: `?run_id=...&suite=...`) |

---

## Suite 1 — File to BigQuery

### Validation Blocks (17)

The toolbar contains **17 draggable validation blocks**. Drag any block onto the canvas to include it in the pipeline; click the block to open its property panel.

| # | Block | Config key | Property panel |
|---|-------|-----------|----------------|
| 1 | Metadata Validation | `metadata_validation` | None (auto) |
| 2 | Row Count Validation | `row_count_validation` | None (auto) |
| 3 | Primary Key Validation | `primary_key_uniqueness` | Primary Keys (in BigQuery Config) |
| 4 | Aggregate Validation | `aggregate_validation` | Column + functions (sum, min, max, avg, distinct_count) |
| 5 | Hash Validation | `hash_validation` | None (auto) |
| 6 | Random Sampling | `random_sampling` | Sample size |
| 7 | Column Distribution | `column_distribution` | Numeric column list |
| 8 | Partition Validation | `partition_validation` | Column + type (DATE / TIMESTAMP) |
| 9 | Null Validation | `null_validation` | Column list (empty = all columns) |
| 10 | Column Checksum | `column_checksum` | Column list (empty = all columns) |
| 11 | Data Type Validation | `datatype_validation` | Column + expected type |
| 12 | Enum Validation | `enum_validation` | Column + allowed values set |
| 13 | Range Validation | `range_validation` | Column + min / max bounds |
| 14 | Regex Validation | `regex_validation` | Column + Python regex pattern |
| 15 | Duplicate Row Validation | `duplicate_row_validation` | None (auto) |
| 16 | JSON Schema Validation | `json_schema_validation` | Column + required keys list |
| 17 | Non-Negative Validation | `non_negative_validation` | Numeric column list |

### YAML Output Example

```yaml
project: my-gcp-project
dataset: my_dataset
table: my_table
file_path: tests/data.jsonl

validation_layers:
  datatype_validation: true
  enum_validation: true
  range_validation: true

datatype_columns:
  - column: id
    expected_type: integer

enum_columns:
  - column: country_code
    allowed_values: [US, GB, IN]

range_columns:
  - column: amount
    min: 0
    max: 10000
```

---

## Suite 2 — Cross DB Validation (BigQuery ↔ Snowflake)

### Overview

The Cross DB builder allows you to configure parity checks between a **BigQuery source** and a **Snowflake target** (or vice versa). The three-panel layout uses a consistent **dark theme** throughout:

- **Left panel** — 54+ validation layers grouped into 17 categories; drag to the canvas to add
- **Center canvas** — sortable list of active layers; click to select and configure
- **Right panel** — always-visible Source & Target DB connection form; layer-specific settings appear below when a layer is selected

### Toolbar Actions

| Button | Behaviour |
|--------|-----------|
| **Save** | Opens a name dialog — enter a descriptive name, press Enter or click **Save**. The config is stored in localStorage (offline) or the backend. The returned config ID is shown in a snackbar and can be used to reload the config later via the Load (📁) button. |
| **Run Validation** | Auto-saves the current config (if not already saved), then calls the backend `/run-suite-validation` endpoint. On success, navigates to `/runs/:run_id?suite=cross_db_validation`. When the backend is unavailable, a local simulation runs and results are stored in `localStorage`. |
| **Load (📁)** | Opens a dialog — paste a previously saved config ID to restore the full configuration and canvas blocks. |
| **YAML (</>)** | Shows the generated YAML config in a read-only code view with a one-click Copy button. |
| **Reset (↺)** | Clears all canvas blocks and resets all connection fields to defaults. |

### Connection Configuration (Right Panel — always visible)

| Field | Description |
|-------|-------------|
| Source Type | `BigQuery` or `Snowflake` |
| Source Project / Database | GCP project ID (BQ) or Snowflake database name |
| Source Dataset / Schema | BQ dataset or Snowflake schema |
| Source Table | Table name in source system |
| Target Type | `BigQuery` or `Snowflake` |
| Target Database / Project | Snowflake database name or GCP project ID |
| Target Schema / Dataset | Snowflake schema or BQ dataset |
| Target Table | Table name in target system |
| Primary Keys | Multi-value chip input (press Enter to add each key) |
| Row Filter | Optional WHERE clause applied to both sides before comparison |

### Validation Layer Categories (17)

| # | Category | Icon | Layers |
|---|----------|------|--------|
| 1 | Schema & Metadata | 🗂️ | Schema Validation, Data Type Validation |
| 2 | Row Count & Volume | 📊 | Row Count, Filtered Row Count, Partition Row Count, Duplicate Rows |
| 3 | Primary Key | 🔑 | PK Uniqueness (Source), PK Uniqueness (Target), PK Null Check, PK Match Between Systems |
| 4 | Delta Detection | 🔍 | Source − Target, Target − Source, Symmetric Difference, Missing Row Detection |
| 5 | Aggregates | ∑ | Aggregate Validation, Grouped Aggregates, Conditional Aggregates |
| 6 | Hash Validation | # | Table Hash, Column Hash, Partition Hash |
| 7 | Row-Level Comparison | ⚡ | Full Outer Join Mismatch, Column Value Mismatch Count, Row-Level Diff Sample |
| 8 | Sampling | 🎲 | Random Sampling, Stratified Sampling |
| 9 | Distribution & Stats | 📈 | Column Distribution, Percentile Validation, Histogram Validation |
| 10 | Null & Data Quality | 🚫 | Null Check, Null Ratio, Empty String Check |
| 11 | Range & Numeric | 📏 | Range Validation, Non-Negative Check, Threshold Check |
| 12 | String & Pattern | 🔤 | Regex Pattern, String Length Check, Trim Whitespace, Case Sensitivity |
| 13 | Enum & Reference | 📋 | Enum Validation, Reference Data |
| 14 | JSON & Complex | {} | JSON Schema Validation, Array Length, Nested Field |
| 15 | Time-Based | 🕐 | Timestamp Precision, Timezone Alignment, Date Range |
| 16 | Incremental | 📅 | Incremental Row Count, Watermark Validation, Late Arrival Detection |
| 17 | Business Logic | ⚙️ | Derived Column, Cross-Column, Conditional Logic |

### Layer-Specific Settings

Layers with configurable settings open an additional panel when selected on the canvas:

| Layer Group | Settings |
|-------------|----------|
| Aggregate Validation | Column name + aggregate functions (sum/min/max/avg/distinct_count) + optional group-by columns |
| Conditional Aggregates | Same as Aggregate Validation panel |
| Hash Validation | Hash columns list (also used by Partition Hash) |
| Null & Data Quality | Null-check columns, null-ratio columns, empty-string columns |
| Range & Numeric | Range columns (column + min/max bounds), non-negative columns, threshold columns |
| Sampling | Random sample size, stratified column + sample size |
| Distribution & Stats | Distribution columns, percentile columns, histogram columns |
| String & Pattern | Regex columns (column + pattern), trim columns, case-sensitivity columns |
| String Length Check | Length check columns list |
| Enum & Reference | Enum columns (column + allowed values list); Reference Data uses same panel |
| JSON & Complex | JSON schema columns (column + required keys); Array Length & Nested Field: no extra config |
| Time-Based | Timestamp columns, date range columns |
| Incremental | Incremental column, start value, end value |
| Row-Level Comparison | Compare columns (empty = all columns) |
| Delta Detection | Uses primary keys + row filter from the connection config |
| Business Logic | No extra config — define rules in backend YAML directly |

### YAML Output Example

```yaml
source_type: bigquery
source_project: my-gcp-project
source_dataset: my_dataset
source_table: orders

target_type: snowflake
target_database: PROD_DB
target_schema: PUBLIC
target_table: ORDERS

primary_keys:
  - order_id

row_filter: "created_at >= '2024-01-01'"

validation_layers:
  row_count_validation: true
  schema_validation: true
  source_minus_target: true
  aggregate_validation: true

aggregate_columns:
  - column: amount
    functions: [sum, min, max, avg]
```

---

## Dark Theme

The **Cross DB Validation** builder uses a GitHub-style dark MUI theme applied via `ThemeProvider`:

| Token | Value | Usage |
|-------|-------|-------|
| `background.default` | `#0d1117` | Page / canvas background |
| `background.paper` | `#161b22` | Cards, toolbar header, panel header |
| `primary.main` | `#58a6ff` | Accents, active borders, links |
| `divider` | `#30363d` | All borders and separators |
| `text.primary` | `#e6edf3` | Main labels and headings |
| `text.secondary` | `#8b949e` | Descriptions and hints |
| `text.disabled` | `#484f58` | Drag handles, disabled layers |

All three panels (toolbar, canvas, properties) use MUI theme tokens (`bgcolor: 'background.paper'`, `color: 'text.primary'`, etc.) ensuring consistent theming without hardcoded colour values in child components.

---

## Backend Integration

The UI connects to the validation suite Python API servers.

### File → BigQuery backend
```bash
cd repo/app/suites/gcp-file-load-tester
pip install -r requirements.txt
python api_server.py  # default port 8000
```

### Cross DB Validation backend
```bash
cd repo/app/suites/cross_db_validation
pip install -r requirements.txt
python main.py        # default port 8001
```

Configure backend URLs in `repo/app/data-validator-ui/.env`:
```
VITE_API_BASE_URL=http://localhost:8000
VITE_CROSS_DB_API_BASE_URL=http://localhost:8001
```

---

## Debugging Notes

### Issue: Blank White Page (UI not rendering)

**Symptom:** Opening `http://localhost:5173` shows a blank white page with no console errors.

**Root Cause:** When `npm run dev` is launched as a background process (`&`), npm tries to read from the terminal (TTY). On macOS/Linux a background process that attempts to read from the controlling terminal receives `SIGTSTP` — suspending the entire process group including Vite.

**Fix:** Redirect stdin from `/dev/null`:
```bash
node_modules/.bin/vite --port 5173 < /dev/null > /tmp/vite_dev.log 2>&1 &
# or
npm run dev < /dev/null > /tmp/vite.log 2>&1 &
```

Or simply run in the foreground in a dedicated terminal:
```bash
npm run dev
```

---

### Issue: `TypeError: Cannot read properties of null (reading 'useContext')`

**Symptom:** Browser console shows multiple `useContext` null errors on page load.

**Root Cause:** Vite's dependency pre-bundling can produce two separate copies of the `react` package (ES module + CommonJS), breaking React's hook dispatcher.

**Fix (applied to `vite.config.ts`):**
```ts
export default defineConfig({
  plugins: [react()],
  resolve: {
    dedupe: ['react', 'react-dom'],
  },
  optimizeDeps: {
    include: ['react', 'react-dom', 'zustand'],
  },
})
```

---

## Stack Versions

| Package | Version |
|---------|---------|
| React | 18 |
| Vite | 6 |
| TypeScript | ~5 |
| MUI | 6 |
| Zustand | 5 |
| @dnd-kit/core | 6 |
| @dnd-kit/sortable | 8 |
| react-router-dom | 6 |
| @monaco-editor/react | 4 |