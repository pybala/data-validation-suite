"""
api_server.py — Unified Data Validator API Server
--------------------------------------------------
Single Flask REST API serving both validation suites on one port (default 8000).

Suites:
  * gcp_file_load          — GCP File Load Tester (BigQuery + file)
  * cross_db_validation    — Cross-DB Validation (BigQuery + Snowflake)

Config & Run storage: PostgreSQL only (no local files).

Usage:
    python api_server.py
    python api_server.py --port 8000 --host 0.0.0.0 --no-metadata --debug
"""

import argparse
import importlib.util
import json
import logging
import os
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from flask import Flask, jsonify, request
from flask_cors import CORS

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s - %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths (suite directories only — no file-based config/run storage)
# ---------------------------------------------------------------------------
_APP_DIR = Path(__file__).parent
_GCP_SUITE_DIR    = _APP_DIR / "suites" / "gcp-file-load-tester"
_CROSSDB_SUITE_DIR = _APP_DIR / "suites" / "cross_db_validation"

# Known suite types
SUITE_GCP    = "gcp_file_load"
SUITE_CROSSDB = "cross_db_validation"

# All cross-db validation layer keys
_CROSSDB_LAYER_KEYS = [
    "schema_validation", "datatype_validation",
    "row_count_validation", "filtered_row_count_validation",
    "partition_row_count_validation", "duplicate_row_validation",
    "primary_key_uniqueness_source", "primary_key_uniqueness_target",
    "primary_key_null_check", "primary_key_match_between_systems",
    "source_minus_target", "target_minus_source",
    "symmetric_difference", "missing_row_detection",
    "aggregate_validation", "grouped_aggregate_validation",
    "conditional_aggregate_validation",
    "table_hash_validation", "column_hash_validation", "partition_hash_validation",
    "full_outer_join_mismatch", "column_value_mismatch_count", "row_level_diff_sample",
    "random_sampling_validation", "stratified_sampling",
    "column_distribution_validation", "percentile_validation", "histogram_validation",
    "null_validation", "null_ratio_validation", "empty_string_validation",
    "range_validation", "non_negative_validation", "threshold_validation",
    "regex_validation", "length_validation", "trim_whitespace_validation",
    "case_sensitivity_validation",
    "enum_validation", "reference_data_validation",
    "json_schema_validation", "array_length_validation", "nested_field_validation",
    "timestamp_precision_validation", "timezone_alignment_validation", "date_range_validation",
    "incremental_row_count_validation", "watermark_validation", "late_arrival_detection",
    "derived_column_validation", "cross_column_validation", "conditional_logic_validation",
]

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

_SKIP_METADATA = False


# ===========================================================================
# Postgres helpers
# ===========================================================================

def _now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _now_dt():
    return datetime.now(tz=timezone.utc)


def _pg_connect():
    import psycopg2
    return psycopg2.connect(
        host=os.environ.get("METADATA_PG_HOST", "localhost"),
        port=int(os.environ.get("METADATA_PG_PORT", 5433)),
        dbname=os.environ.get("METADATA_PG_DB", "validation_db"),
        user=os.environ.get("METADATA_PG_USER", "validator"),
        password=os.environ.get("METADATA_PG_PASSWORD", "validator"),
        connect_timeout=10,
    )


def _row_to_config_dict(row):
    (config_id, config_name, suite_type, project_id, dataset, table_name,
     file_path, config_yaml_text, blocks_json, created_at, updated_at) = row
    try:
        cfg = yaml.safe_load(config_yaml_text or "") or {}
    except Exception:
        cfg = {}
    blocks = blocks_json if isinstance(blocks_json, list) else []
    return {
        "id": config_id,
        "config_id": config_id,
        "name": config_name or config_id,
        "suite_type": suite_type or SUITE_GCP,
        "config": cfg,
        "blocks": blocks,
        "created_at": created_at.isoformat() if created_at else "",
        "updated_at": updated_at.isoformat() if updated_at else "",
    }


def _pg_list_configs(suite_type: str) -> List[Dict[str, Any]]:
    if _SKIP_METADATA:
        return []
    try:
        conn = _pg_connect()
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("""
                SELECT config_id, config_name, suite_type,
                       project_id, dataset, table_name, file_path,
                       config_yaml, blocks, created_at, updated_at
                FROM validation_configs
                WHERE is_active=TRUE AND (suite_type=%s OR suite_type IS NULL)
                ORDER BY updated_at DESC NULLS LAST
            """, (suite_type,))
            rows = cur.fetchall()
        conn.close()
        return [_row_to_config_dict(r) for r in rows]
    except Exception as exc:
        logger.warning("PG list_configs failed: %s", exc)
        return []


def _pg_get_config(config_id: str) -> Optional[Dict[str, Any]]:
    if _SKIP_METADATA:
        return None
    try:
        conn = _pg_connect()
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("""
                SELECT config_id, config_name, suite_type,
                       project_id, dataset, table_name, file_path,
                       config_yaml, blocks, created_at, updated_at
                FROM validation_configs
                WHERE config_id=%s AND is_active=TRUE
            """, (config_id,))
            row = cur.fetchone()
        conn.close()
        return _row_to_config_dict(row) if row else None
    except Exception as exc:
        logger.warning("PG get_config failed: %s", exc)
        return None


def _pg_upsert_config(config_id: str, name: str, suite_type: str,
                      yaml_dict: Dict[str, Any], yaml_text: str,
                      blocks: List[Any]) -> None:
    if _SKIP_METADATA:
        return
    project_id = yaml_dict.get("project") or yaml_dict.get("source_project")
    dataset    = yaml_dict.get("dataset") or yaml_dict.get("source_dataset")
    table_name = yaml_dict.get("table") or yaml_dict.get("table_name") or yaml_dict.get("source_table")
    file_path  = yaml_dict.get("file_path")
    primary_keys = yaml_dict.get("primary_keys") or []
    vl = yaml_dict.get("validation_layers") or {}
    now = _now_dt()
    try:
        conn = _pg_connect()
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO validation_configs (
                    config_id,config_name,suite_type,project_id,dataset,table_name,file_path,
                    primary_keys,validation_layers,config_yaml,blocks,is_active,created_at,updated_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (config_id) DO UPDATE SET
                    config_name=%s,suite_type=%s,project_id=%s,dataset=%s,
                    table_name=%s,file_path=%s,primary_keys=%s,
                    validation_layers=%s,config_yaml=%s,blocks=%s,
                    is_active=%s,updated_at=%s
            """, (
                config_id, name, suite_type, project_id, dataset, table_name, file_path,
                primary_keys, json.dumps(vl), yaml_text, json.dumps(blocks), True, now, now,
                name, suite_type, project_id, dataset, table_name, file_path, primary_keys,
                json.dumps(vl), yaml_text, json.dumps(blocks), True, now,
            ))
        conn.close()
    except Exception as exc:
        logger.error("PG upsert_config failed: %s", exc)


def _pg_delete_config(config_id: str) -> None:
    if _SKIP_METADATA:
        return
    try:
        conn = _pg_connect()
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE validation_configs SET is_active=FALSE WHERE config_id=%s",
                (config_id,))
        conn.close()
    except Exception as exc:
        logger.error("PG delete_config failed: %s", exc)


def _row_to_run_dict(row):
    (run_id, config_id, config_name, suite_type, status,
     started_at, completed_at, total_checks, passed_checks,
     failed_checks, results_summary) = row
    summary = results_summary if isinstance(results_summary, list) else []
    return {
        "run_id": run_id,
        "config_id": config_id,
        "config_name": config_name or "",
        "suite_type": suite_type or SUITE_GCP,
        "status": status or "unknown",
        "started_at": started_at.isoformat() if started_at else "",
        "completed_at": completed_at.isoformat() if completed_at else "",
        "total_checks": total_checks or 0,
        "passed_checks": passed_checks or 0,
        "failed_checks": failed_checks or 0,
        "results": summary,
        "summary": {
            "total": total_checks or 0,
            "passed": passed_checks or 0,
            "failed": failed_checks or 0,
        },
    }


def _pg_list_runs(suite_type: Optional[str] = None,
                  config_id: Optional[str] = None,
                  limit: int = 100) -> List[Dict[str, Any]]:
    if _SKIP_METADATA:
        return []
    try:
        conn = _pg_connect()
        conn.autocommit = True
        with conn.cursor() as cur:
            if config_id:
                cur.execute("""
                    SELECT run_id,config_id,config_name,suite_type,status,
                           started_at,completed_at,total_checks,passed_checks,
                           failed_checks,results_summary
                    FROM validation_runs WHERE config_id=%s
                    ORDER BY started_at DESC LIMIT %s
                """, (config_id, limit))
            elif suite_type:
                cur.execute("""
                    SELECT run_id,config_id,config_name,suite_type,status,
                           started_at,completed_at,total_checks,passed_checks,
                           failed_checks,results_summary
                    FROM validation_runs WHERE suite_type=%s
                    ORDER BY started_at DESC LIMIT %s
                """, (suite_type, limit))
            else:
                cur.execute("""
                    SELECT run_id,config_id,config_name,suite_type,status,
                           started_at,completed_at,total_checks,passed_checks,
                           failed_checks,results_summary
                    FROM validation_runs
                    ORDER BY started_at DESC LIMIT %s
                """, (limit,))
            rows = cur.fetchall()
        conn.close()
        return [_row_to_run_dict(r) for r in rows]
    except Exception as exc:
        logger.warning("PG list_runs failed: %s", exc)
        return []


def _pg_get_run(run_id: str) -> Optional[Dict[str, Any]]:
    if _SKIP_METADATA:
        return None
    try:
        conn = _pg_connect()
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("""
                SELECT run_id,config_id,config_name,suite_type,status,
                       started_at,completed_at,total_checks,passed_checks,
                       failed_checks,results_summary
                FROM validation_runs WHERE run_id=%s
            """, (run_id,))
            row = cur.fetchone()
        conn.close()
        return _row_to_run_dict(row) if row else None
    except Exception as exc:
        logger.warning("PG get_run failed: %s", exc)
        return None


def _pg_save_run(run_id: str, config_id: Optional[str], config_name: Optional[str],
                 suite_type: str, status: str, started_at, completed_at,
                 total: int, passed: int, failed: int,
                 results: List[Any]) -> None:
    if _SKIP_METADATA:
        return
    try:
        from psycopg2.extras import Json as PgJson
        conn = _pg_connect()
        conn.autocommit = True
        # Only set config_id if it actually exists in validation_configs;
        # otherwise NULL (avoids FK violations on orphan run IDs)
        safe_config_id: Optional[str] = None
        if config_id:
            with conn.cursor() as chk:
                chk.execute(
                    "SELECT 1 FROM validation_configs WHERE config_id=%s",
                    (config_id,)
                )
                if chk.fetchone():
                    safe_config_id = config_id
        results_json = PgJson(results if isinstance(results, list) else [])
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO validation_runs (
                    run_id,config_id,config_name,suite_type,status,
                    started_at,completed_at,total_checks,passed_checks,
                    failed_checks,results_summary
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (run_id) DO UPDATE SET
                    status=%s,completed_at=%s,total_checks=%s,
                    passed_checks=%s,failed_checks=%s,results_summary=%s
            """, (
                run_id, safe_config_id, config_name, suite_type, status,
                started_at, completed_at, total, passed, failed,
                results_json,
                status, completed_at, total, passed, failed, results_json,
            ))
        conn.close()
        logger.info("Run saved: run_id=%s config_id=%s status=%s total=%d passed=%d failed=%d",
                    run_id, safe_config_id, status, total, passed, failed)
    except Exception as exc:
        logger.error("PG save_run FAILED run_id=%s: %s", run_id, exc, exc_info=True)


# ===========================================================================
# Config normalisation
# ===========================================================================

_DROP_UI_KEYS = {"id", "created_at", "updated_at", "name", "blocks", "config_path", "config_yaml"}


def _normalise_gcp_config(ui_config: Dict[str, Any]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    for k, v in ui_config.items():
        if k in _DROP_UI_KEYS:
            continue
        if v is None:
            continue
        if isinstance(v, str) and v.strip() == "" and k not in (
            "project", "dataset", "table", "file_path"
        ):
            continue
        if isinstance(v, list) and len(v) == 0 and k not in (
            "primary_keys", "aggregate_columns", "distribution_columns",
            "null_check_columns", "column_checksum_columns"
        ):
            continue
        cleaned[k] = v
    return cleaned


def _normalise_crossdb_config(ui_config: Dict[str, Any]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    for k, v in ui_config.items():
        if k in _DROP_UI_KEYS:
            continue
        if k == "validation_layers":
            ui_layers = v if isinstance(v, dict) else {}
            cleaned["validation_layers"] = {
                layer: bool(ui_layers.get(layer, False)) for layer in _CROSSDB_LAYER_KEYS
            }
            continue
        if v is None:
            continue
        if isinstance(v, str) and v.strip() == "":
            continue
        if isinstance(v, list) and len(v) == 0:
            continue
        cleaned[k] = v
    return cleaned


def _normalise_config(ui_config: Dict[str, Any], suite_type: str) -> Dict[str, Any]:
    if suite_type == SUITE_CROSSDB:
        return _normalise_crossdb_config(ui_config)
    return _normalise_gcp_config(ui_config)


# ===========================================================================
# Lightweight config namespace objects
# ===========================================================================

class _Ns:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


def _build_crossdb_cfg_ns(d: Dict[str, Any]) -> "_Ns":
    ns = _Ns(
        source_type=d.get("source_type", "bigquery"),
        source_project=d.get("source_project"),
        source_dataset=d.get("source_dataset"),
        source_database=d.get("source_database"),
        source_schema=d.get("source_schema"),
        source_table=d.get("source_table", ""),
        target_type=d.get("target_type", "snowflake"),
        target_project=d.get("target_project"),
        target_dataset=d.get("target_dataset"),
        target_database=d.get("target_database"),
        target_schema=d.get("target_schema"),
        target_table=d.get("target_table", ""),
        primary_keys=d.get("primary_keys", []),
        validation_layers=d.get("validation_layers", {}),
        config_path=None, config_yaml=None,
    )
    ns.source = {"type": ns.source_type, "project": ns.source_project,
                 "dataset": ns.source_dataset, "database": ns.source_database,
                 "schema": ns.source_schema, "table": ns.source_table}
    ns.target = {"type": ns.target_type, "project": ns.target_project,
                 "dataset": ns.target_dataset, "database": ns.target_database,
                 "schema": ns.target_schema, "table": ns.target_table}
    return ns


def _build_gcp_cfg_ns(d: Dict[str, Any]) -> "_Ns":
    return _Ns(
        project=d.get("project", ""),
        dataset=d.get("dataset", ""),
        table_name=d.get("table", ""),
        file_path=d.get("file_path", ""),
        primary_keys=d.get("primary_keys", []),
        partition_enabled=d.get("partition", {}).get("enabled", False)
            if isinstance(d.get("partition"), dict) else False,
        partition_column=None, partition_type=None,
        random_sample_size=d.get("random_sample_size", 100),
        validation_layers=d.get("validation_layers", {}),
        aggregate_columns=d.get("aggregate_columns", []),
        distribution_columns=d.get("distribution_columns", []),
        null_check_columns=d.get("null_check_columns", []),
        column_checksum_columns=d.get("column_checksum_columns", []),
        config_path=None, config_yaml=None,
    )


# ===========================================================================
# Metadata write helpers (best-effort — errors are logged, not raised)
# ===========================================================================

def _load_metadata_writer_class(suite_type: str):
    if suite_type == SUITE_CROSSDB:
        file_path = _CROSSDB_SUITE_DIR / "core" / "metadata_writer.py"
        unique_name = "crossdb_core_metadata_writer"
    else:
        file_path = _GCP_SUITE_DIR / "core" / "metadata_writer.py"
        unique_name = "gcp_core_metadata_writer"
    if unique_name in sys.modules:
        return sys.modules[unique_name].MetadataWriter
    try:
        spec = importlib.util.spec_from_file_location(unique_name, str(file_path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[unique_name] = mod
        spec.loader.exec_module(mod)
        return mod.MetadataWriter
    except Exception as exc:
        logger.warning("Could not load MetadataWriter for %s: %s", suite_type, exc)
        return None


# ===========================================================================
# Subprocess runner
# ===========================================================================

def _run_validation_subprocess(suite_type: str, yaml_path: Path) -> Dict[str, Any]:
    suite_dir = _CROSSDB_SUITE_DIR if suite_type == SUITE_CROSSDB else _GCP_SUITE_DIR
    cmd = [sys.executable, "main.py", "--config", str(yaml_path.resolve()), "--no-metadata"]
    logger.info("Running validation subprocess: cwd=%s  yaml=%s", suite_dir, yaml_path)
    proc = subprocess.run(
        cmd, capture_output=True, text=True, cwd=str(suite_dir),
        env={**os.environ}, timeout=600,
    )
    if proc.returncode == 2:
        raise RuntimeError(
            f"Validation engine error (exit 2): {proc.stderr[-2000:] if proc.stderr else 'no stderr '}"
        )
    stdout = proc.stdout.strip()
    if not stdout:
        raise RuntimeError(
            f"Validation engine produced no output. stderr: {proc.stderr[-2000:] if proc.stderr else 'none '}"
        )
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse validation output as JSON: {exc}")


# ===========================================================================
# Result normalisation
# ===========================================================================

def _normalise_run_output(raw, ui_config, suite_type, config_id, config_name, now):
    summary_raw = raw.get("summary", {})
    exec_ms = int(raw.get("total_execution_time_ms", 0))
    run_id = raw.get("run_id") or f"{suite_type}-run-{uuid.uuid4().hex[:12]}"
    ui_results = []
    for r in raw.get("results", []):
        ui_results.append({
            "test_name": r.get("test_name", ""),
            "status": r.get("status", "ERROR"),
            "expected": str(r.get("expected")) if r.get("expected") is not None else None,
            "actual": str(r.get("actual")) if r.get("actual") is not None else None,
            "execution_time_ms": int(r.get("execution_time_ms", 0)),
            "details": r.get("details"),
            "message": r.get("message"),
        })
    return {
        "run_id": run_id, "suite_type": suite_type, "config_id": config_id,
        "config_name": config_name, "status": "completed", "config": ui_config,
        "summary": {
            "total": summary_raw.get("total", 0), "passed": summary_raw.get("passed", 0),
            "failed": summary_raw.get("failed", 0), "skipped": summary_raw.get("skipped", 0),
            "errors": summary_raw.get("errors", 0), "execution_time_ms": exec_ms,
        },
        "results": ui_results, "created_at": now, "completed_at": _now_iso(),
    }


# ===========================================================================
# Routes
# ===========================================================================

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "data-validator-unified-api", "version": "2.0"})


@app.route("/generic-configs", methods=["GET"])
def list_generic_configs():
    suite_type = request.args.get("suite_type", SUITE_CROSSDB)
    configs = _pg_list_configs(suite_type)
    result = [{"config_id": c["config_id"], "name": c["name"],
               "suite_type": c["suite_type"], "created_at": c["created_at"]}
              for c in configs]
    return jsonify(result)


@app.route("/generic-configs", methods=["POST"])
def save_generic_config():
    body = request.get_json(silent=True) or {}
    ui_config = body.get("config") or {}
    suite_type = body.get("suite_type") or SUITE_GCP
    name = (body.get("name") or "Unnamed Config").strip()
    if not ui_config:
        return jsonify({"error": "Request body must include 'config '"}), 400
    # Stable deterministic ID from name — prevents duplicate rows on re-save
    if body.get("config_id"):
        config_id = body["config_id"]
    else:
        config_id = str(uuid.uuid3(uuid.NAMESPACE_DNS, f"{suite_type}:{name}"))
    yaml_dict = _normalise_config(ui_config, suite_type)
    yaml_dict["name"] = name
    yaml_text = yaml.dump(yaml_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    blocks = body.get("blocks") or []
    _pg_upsert_config(config_id, name, suite_type, yaml_dict, yaml_text, blocks)
    saved = _pg_get_config(config_id)
    if saved is None:
        saved = {"config_id": config_id, "name": name, "suite_type": suite_type}
    logger.info("Config saved: id=%s  suite=%s  name=%s", config_id, suite_type, name)
    return jsonify(saved), 201


@app.route("/generic-configs/<config_id>", methods=["GET"])
def load_generic_config(config_id: str):
    cfg = _pg_get_config(config_id)
    if cfg is None:
        return jsonify({"error": f"Config '{config_id}' not found"}), 404
    return jsonify(cfg)


@app.route("/generic-configs/<config_id>", methods=["PUT"])
def update_generic_config(config_id: str):
    existing = _pg_get_config(config_id)
    body = request.get_json(silent=True) or {}
    suite_type = body.get("suite_type") or (existing or {}).get("suite_type") or SUITE_CROSSDB
    name = (body.get("name") or (existing or {}).get("name") or "Unnamed Config").strip()
    ui_config = body.get("config") or {}
    blocks = body.get("blocks") if "blocks" in body else (existing or {}).get("blocks", [])
    if not ui_config:
        return jsonify({"error": "Request body must include 'config'"}), 400
    yaml_dict = _normalise_config(ui_config, suite_type)
    yaml_dict["name"] = name
    yaml_text = yaml.dump(yaml_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    _pg_upsert_config(config_id, name, suite_type, yaml_dict, yaml_text, blocks)
    saved = _pg_get_config(config_id)
    if saved is None:
        saved = {"config_id": config_id, "name": name, "suite_type": suite_type}
    logger.info("Generic config updated: id=%s  suite=%s  name=%s", config_id, suite_type, name)
    return jsonify(saved)


@app.route("/generic-configs/<config_id>", methods=["DELETE"])
def delete_generic_config(config_id: str):
    _pg_delete_config(config_id)
    return jsonify({"deleted": config_id})


@app.route("/configs", methods=["GET"])
def list_configs():
    return jsonify(_pg_list_configs(SUITE_GCP))


@app.route("/configs/<config_id>", methods=["GET"])
def get_config(config_id: str):
    cfg = _pg_get_config(config_id)
    if cfg is None:
        return jsonify({"error": f"Config '{config_id} ' not found"}), 404
    return jsonify(cfg)


@app.route("/configs", methods=["POST"])
def create_config():
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "Unnamed Config").strip()
    ui_config = body.get("config") or {}
    blocks = body.get("blocks") or []
    if not ui_config:
        return jsonify({"error": "Request body must include 'config '"}), 400
    # Stable deterministic ID from name — prevents duplicate rows on re-save
    if body.get("id"):
        config_id = body["id"]
    else:
        config_id = str(uuid.uuid3(uuid.NAMESPACE_DNS, f"{SUITE_GCP}:{name}"))
    yaml_dict = _normalise_gcp_config(ui_config)
    yaml_dict["name"] = name
    yaml_text = yaml.dump(yaml_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    _pg_upsert_config(config_id, name, SUITE_GCP, yaml_dict, yaml_text, blocks)
    saved = _pg_get_config(config_id)
    if saved is None:
        saved = {"id": config_id, "name": name, "config": yaml_dict, "blocks": blocks}
    logger.info("GCP Config created/updated: id=%s  name=%s", config_id, name)
    return jsonify(saved), 201


@app.route("/configs/<config_id>", methods=["PUT"])
def update_config(config_id: str):
    existing = _pg_get_config(config_id)
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or (existing or {}).get("name") or "Unnamed Config").strip()
    ui_config = body.get("config") or {}
    blocks = body.get("blocks") if "blocks" in body else (existing or {}).get("blocks", [])
    if not ui_config:
        return jsonify({"error": "Request body must include 'config '"}), 400
    yaml_dict = _normalise_gcp_config(ui_config)
    yaml_dict["name"] = name
    yaml_text = yaml.dump(yaml_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    _pg_upsert_config(config_id, name, SUITE_GCP, yaml_dict, yaml_text, blocks)
    saved = _pg_get_config(config_id)
    if saved is None:
        saved = {"id": config_id, "name": name, "config": yaml_dict, "blocks": blocks}
    return jsonify(saved)


@app.route("/configs/<config_id>", methods=["DELETE"])
def delete_config(config_id: str):
    _pg_delete_config(config_id)
    return jsonify({"deleted": config_id})


@app.route("/run-suite-validation", methods=["POST"])
def run_suite_validation():
    body = request.get_json(silent=True) or {}
    config_id = body.get("config_id")
    suite_type = body.get("suite_type") or SUITE_GCP
    if not config_id:
        return jsonify({"error": "Request body must include 'config_id '"}), 400
    cfg_row = _pg_get_config(config_id)
    if cfg_row is None:
        return jsonify({"error": f"Config '{config_id} ' not found"}), 404
    suite_type = cfg_row.get("suite_type", suite_type)
    config_name = cfg_row.get("name")
    yaml_dict = cfg_row.get("config") or {}
    yaml_text = yaml.dump(yaml_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    now = _now_iso()
    provisional_run_id = f"{suite_type}-run-{uuid.uuid4().hex[:12]}"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml",
                                     prefix="val_", delete=False) as tf:
        tf.write(yaml_text)
        tmp_path = Path(tf.name)
    try:
        raw = _run_validation_subprocess(suite_type, tmp_path)
    except Exception as exc:
        logger.error("Validation failed config_id=%s: %s", config_id, exc, exc_info=True)
        tmp_path.unlink(missing_ok=True)
        run_id = provisional_run_id
        _pg_save_run(run_id, config_id, config_name, suite_type, "failed",
                     _now_dt(), _now_dt(), 0, 0, 0,
                     [{"test_name": "run_error", "status": "ERROR", "message": str(exc)}])
        return jsonify({"error": str(exc), "run_id": run_id}), 500
    finally:
        tmp_path.unlink(missing_ok=True)
    ui_run = _normalise_run_output(raw, yaml_dict, suite_type, config_id, config_name, now)
    run_id = ui_run["run_id"]
    summary = ui_run["summary"]
    _pg_save_run(run_id, config_id, config_name, suite_type, "completed",
                 _now_dt(), _now_dt(), summary["total"], summary["passed"],
                 summary["failed"], ui_run["results"])
    logger.info("Run complete: run_id=%s suite=%s total=%d passed=%d failed=%d",
                run_id, suite_type, summary["total"], summary["passed"], summary["failed"])
    return jsonify({"run_id": run_id})


@app.route("/run-validation", methods=["POST"])
def run_validation():
    """GCP backward-compatible endpoint."""
    body = request.get_json(silent=True) or {}
    ui_config = body.get("config") or {}
    config_id_hint = body.get("config_id")
    if not ui_config:
        return jsonify({"error": "Request body must include config"}), 400
    now = _now_iso()
    provisional_run_id = f"run-{uuid.uuid4().hex[:12]}"
    yaml_dict = _normalise_gcp_config(ui_config)
    yaml_text = yaml.dump(yaml_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    config_name = None
    if config_id_hint:
        row = _pg_get_config(config_id_hint)
        if row:
            config_name = row.get("name")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", prefix="val_", delete=False) as tf:
        tf.write(yaml_text)
        tmp_path = Path(tf.name)
    try:
        raw = _run_validation_subprocess(SUITE_GCP, tmp_path)
    except Exception as exc:
        logger.error("GCP validation failed: %s", exc, exc_info=True)
        _pg_save_run(provisional_run_id, config_id_hint or provisional_run_id,
                     config_name, SUITE_GCP, "failed", _now_dt(), _now_dt(),
                     0, 0, 0, [{"test_name": "run_error", "status": "ERROR", "message": str(exc)}])
        return jsonify({"error": str(exc), "run_id": provisional_run_id}), 500
    finally:
        tmp_path.unlink(missing_ok=True)
    ui_run = _normalise_run_output(raw, ui_config, SUITE_GCP,
                                   config_id_hint or provisional_run_id, config_name, now)
    run_id = ui_run["run_id"]
    summary = ui_run["summary"]
    _pg_save_run(run_id, config_id_hint or run_id, config_name, SUITE_GCP, "completed",
                 _now_dt(), _now_dt(), summary["total"], summary["passed"],
                 summary["failed"], ui_run["results"])
    return jsonify({"run_id": run_id})


@app.route("/runs", methods=["GET"])
def list_runs():
    suite_type = request.args.get("suite_type")
    config_id = request.args.get("config_id")
    limit = int(request.args.get("limit", "100"))
    return jsonify(_pg_list_runs(suite_type=suite_type, config_id=config_id, limit=limit))


@app.route("/runs/<run_id>", methods=["GET"])
def get_run(run_id: str):
    run = _pg_get_run(run_id)
    if run is None:
        return jsonify({"error": f"Run not found: {run_id}"}), 404
    return jsonify(run)


@app.route("/generic-runs/<run_id>", methods=["GET"])
def get_generic_run(run_id: str):
    run = _pg_get_run(run_id)
    if run is None:
        return jsonify({"error": f"Run not found: {run_id}"}), 404
    return jsonify(run)


# ===========================================================================
# CLI entry point
# ===========================================================================

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="data-validator-api",
        description="Unified Data Validator API Server (GCP + Cross-DB)",
    )
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-metadata", action="store_true", default=False)
    parser.add_argument("--debug", action="store_true", default=False)
    return parser


if __name__ == "__main__":
    args = _build_parser().parse_args()
    _SKIP_METADATA = args.no_metadata
    logger.info("Starting Unified Data Validator API on %s:%d  skip_metadata=%s",
                args.host, args.port, _SKIP_METADATA)
    app.run(host=args.host, port=args.port, debug=args.debug)
