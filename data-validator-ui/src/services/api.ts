/**
 * api.ts — Unified Data Validator API client
 *
 * All requests route to a single backend (VITE_API_BASE_URL, default :8000).
 * Both gcp_file_load and cross_db_validation suites are served by
 * repo/app/api_server.py.
 */

const API_BASE =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

// ---------------------------------------------------------------------------
// HTTP helper
// ---------------------------------------------------------------------------
async function request<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const url = `${API_BASE}${path}`;
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  const res = await fetch(url, { ...opts, headers });
  if (!res.ok) {
    let errMsg = `API error ${res.status} on ${path}`;
    try {
      const body = await res.json();
      if (body?.error) errMsg = body.error;
    } catch {
      /* ignore */
    }
    throw new Error(errMsg);
  }
  return res.json();
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------
export interface SaveConfigRequest {
  suite_type: string;   // "gcp_file_load" | "cross_db_validation"
  name: string;
  config: Record<string, unknown>;
  blocks?: unknown[];
  config_id?: string;  // if provided, updates the existing config by this ID
}

export interface SaveConfigResponse {
  config_id: string;
  name: string;
  suite_type: string;
}

export interface LoadConfigResponse {
  config_id?: string;
  id?: string;
  suite_type?: string;
  name: string;
  config: Record<string, unknown>;
  blocks?: unknown[];
  created_at?: string;
}

export interface RunSuiteRequest {
  suite_type: string;
  config_id: string;
}

export interface RunSuiteResponse {
  run_id: string;
}

export interface RunResult {
  run_id: string;
  suite_type?: string;
  config_id?: string;
  config_name?: string;
  status: string;
  config?: Record<string, unknown>;
  summary?: {
    total: number;
    passed: number;
    failed: number;
    skipped: number;
    errors: number;
    execution_time_ms: number;
  };
  results?: Array<{
    test_name: string;
    status: string;
    expected?: string | null;
    actual?: string | null;
    execution_time_ms?: number;
    details?: unknown;
    message?: string;
  }>;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
  error?: string;
}

// ---------------------------------------------------------------------------
// Config APIs
// ---------------------------------------------------------------------------

/**
 * Save a config for any suite type.
 * Uses /generic-configs for cross_db_validation and /configs for gcp_file_load.
 */
export async function saveConfig(req: SaveConfigRequest): Promise<SaveConfigResponse> {
  const isCrossDb = req.suite_type === "cross_db_validation";

  if (isCrossDb) {
    if (req.config_id) {
      // UPDATE existing config via PUT /generic-configs/<config_id>
      const resp = await request<Record<string, unknown>>(`/generic-configs/${req.config_id}`, {
        method: "PUT",
        body: JSON.stringify({
          suite_type: req.suite_type,
          name: req.name,
          config: req.config,
        }),
      });
      return {
        config_id: (resp.config_id as string) || req.config_id,
        name: (resp.name as string) || req.name,
        suite_type: req.suite_type,
      };
    }
    // CREATE new config via POST /generic-configs
    return request<SaveConfigResponse>("/generic-configs", {
      method: "POST",
      body: JSON.stringify({
        suite_type: req.suite_type,
        name: req.name,
        config: req.config,
      }),
    });
  }

  // GCP: use backward-compatible /configs endpoint
  const resp = await request<{ id: string; name: string }>("/configs", {
    method: "POST",
    body: JSON.stringify({
      name: req.name,
      config: req.config,
      blocks: req.blocks || [],
    }),
  });
  return { config_id: resp.id, name: resp.name, suite_type: req.suite_type };
}

/**
 * Load a saved config by ID.
 */
export async function loadConfig(configId: string): Promise<LoadConfigResponse> {
  // Try generic endpoint first (works for both suites)
  try {
    return await request<LoadConfigResponse>(`/generic-configs/${configId}`);
  } catch {
    // Fall back to GCP-specific endpoint
    return request<LoadConfigResponse>(`/configs/${configId}`);
  }
}

/**
 * List all GCP configs.
 */
export async function listConfigs(): Promise<LoadConfigResponse[]> {
  return request<LoadConfigResponse[]>("/configs");
}

/**
 * List configs from the generic endpoint (cross_db_validation, etc.).
 */
export async function listGenericConfigs(suite_type: string): Promise<LoadConfigResponse[]> {
  return request<LoadConfigResponse[]>(`/generic-configs?suite_type=${encodeURIComponent(suite_type)}`);
}

/**
 * Update an existing GCP config.
 */
export async function updateConfig(
  configId: string,
  name: string,
  config: Record<string, unknown>,
  blocks?: unknown[],
): Promise<LoadConfigResponse> {
  return request<LoadConfigResponse>(`/configs/${configId}`, {
    method: "PUT",
    body: JSON.stringify({ name, config, blocks }),
  });
}

/**
 * Delete a config.
 */
export async function deleteConfig(configId: string): Promise<void> {
  await request<unknown>(`/configs/${configId}`, { method: "DELETE" });
}

// ---------------------------------------------------------------------------
// Validation run APIs
// ---------------------------------------------------------------------------

/**
 * Run validation for any suite type (uses /run-suite-validation).
 */
export async function runSuiteValidation(req: RunSuiteRequest): Promise<RunSuiteResponse> {
  return request<RunSuiteResponse>("/run-suite-validation", {
    method: "POST",
    body: JSON.stringify(req),
  });
}

/**
 * Run GCP validation (backward-compatible, inline config).
 */
export async function runValidation(
  config: Record<string, unknown>,
  configId?: string,
): Promise<RunSuiteResponse> {
  return request<RunSuiteResponse>("/run-validation", {
    method: "POST",
    body: JSON.stringify({ config, config_id: configId }),
  });
}

/**
 * Fetch a run result by run_id.
 */
export async function getRunResult(runId: string): Promise<RunResult> {
  return request<RunResult>(`/runs/${runId}`);
}

/**
 * Fetch a run result (suite-agnostic alias).
 */
export async function getGenericRunResults(runId: string): Promise<RunResult> {
  // Both /generic-runs/<id> and /runs/<id> resolve to the same data
  return request<RunResult>(`/generic-runs/${runId}`);
}

/**
 * List all runs.
 */
export async function listRuns(): Promise<RunResult[]> {
  return request<RunResult[]>("/runs");
}

/**
 * List runs filtered by suite type.
 */
export async function listSuiteRuns(suite_type: string, limit = 50): Promise<RunResult[]> {
  return request<RunResult[]>(
    `/runs?suite_type=${encodeURIComponent(suite_type)}&limit=${limit}`,
  );
}

// ---------------------------------------------------------------------------
// Health check
// ---------------------------------------------------------------------------
export async function checkHealth(): Promise<{ status: string }> {
  return request<{ status: string }>("/health");
}