#!/usr/bin/env python3
"""
debug_hash.py
-------------
Standalone diagnostic script that replicates the exact hash algorithm used by
file_reader.py compute_row_hash() and prints per-row debug output so you can
compare against the BigQuery side.

Usage:
    python debug_hash.py \
        --file tests/test1/bq_generic_test_file.csv \
        --schema id:INTEGER record_uuid:STRING name:STRING email:STRING \
                 country:STRING amount:FLOAT score:FLOAT active:BOOLEAN \
                 category:STRING event_date:DATE event_timestamp:TIMESTAMP \
                 quantity:INTEGER comment:STRING

Then compare each row's digest with BigQuery by running:
    SELECT
      TO_HEX(SHA256(CONCAT(
          COALESCE(CAST(id AS STRING), ''), '\x1f',
          COALESCE(record_uuid, ''), '\x1f',
          COALESCE(name, ''), '\x1f',
          ...
      ))) AS row_hash,
      *
    FROM `dataset.table`
    ORDER BY 1
"""

import argparse
import hashlib
import json
import sys
from datetime import timezone as _tz

import pandas as pd


DELIM = "\x1f"


def normalize(val, bq_type: str) -> str:
    bq_type = (bq_type or "STRING").upper()

    if val is None:
        return ""
    if isinstance(val, float) and pd.isna(val):
        return ""

    if bq_type in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
        try:
            return f"{float(val):.10f}"
        except Exception:
            return ""

    if bq_type in ("INTEGER", "INT64", "INT", "SMALLINT", "BIGINT"):
        try:
            return str(int(val))
        except Exception:
            return str(val)

    if bq_type == "BOOLEAN":
        if isinstance(val, bool):
            return "true" if val else "false"
        s = str(val).strip().lower()
        return "true" if s in ("true", "1", "yes") else "false"

    if bq_type == "TIMESTAMP":
        if isinstance(val, str) and val.strip():
            try:
                val = pd.to_datetime(val, utc=True)
            except Exception:
                return val.strip()
        if hasattr(val, "strftime"):
            try:
                if hasattr(val, "tz_convert"):
                    if val.tzinfo is not None:
                        val = val.tz_convert("UTC")
                elif hasattr(val, "tzinfo") and val.tzinfo is not None:
                    val = val.astimezone(_tz.utc)
                return val.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")
            except Exception:
                return str(val)
        return str(val)

    if bq_type == "DATETIME":
        if isinstance(val, str) and val.strip():
            try:
                val = pd.to_datetime(val)
            except Exception:
                return val.strip()
        if hasattr(val, "strftime"):
            try:
                return val.strftime("%Y-%m-%dT%H:%M:%S.%f")
            except Exception:
                return str(val)
        return str(val)

    if bq_type == "DATE":
        if isinstance(val, str):
            return val.strip()
        if hasattr(val, "strftime"):
            try:
                return val.strftime("%Y-%m-%d")
            except Exception:
                return str(val)
        return str(val)

    if bq_type == "TIME":
        if isinstance(val, str):
            return val.strip()
        if hasattr(val, "strftime"):
            try:
                return val.strftime("%H:%M:%S.%f")
            except Exception:
                return str(val)
        return str(val)

    if bq_type in ("RECORD", "BYTES") or isinstance(val, (dict, list)):
        return json.dumps(val, default=str)

    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, float):
        return f"{val:.10f}"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, (dict, list)):
        return json.dumps(val, default=str)

    return str(val)


def main():
    parser = argparse.ArgumentParser(description="Debug hash computation for a CSV file.")
    parser.add_argument("--file", required=True, help="Path to the CSV file")
    parser.add_argument(
        "--schema",
        nargs="+",
        required=True,
        help="Column type pairs: col:TYPE  (e.g. id:INTEGER name:STRING amount:FLOAT)",
    )
    args = parser.parse_args()

    schema_map = {}
    columns = []
    for item in args.schema:
        col, _, bq_type = item.partition(":")
        schema_map[col] = bq_type or "STRING"
        columns.append(col)

    df = pd.read_csv(args.file, low_memory=False)
    print(f"Loaded {len(df)} rows from {args.file}")
    print(f"Columns in file: {list(df.columns)}")
    print(f"Columns for hashing: {columns}")
    print()

    available = [c for c in columns if c in df.columns]
    missing = [c for c in columns if c not in df.columns]
    if missing:
        print(f"WARNING: These columns not found in file: {missing}", file=sys.stderr)

    row_digests = []
    for idx, (_, row) in enumerate(df[available].iterrows()):
        parts = []
        values = {}
        for col in available:
            bq_type = schema_map.get(col, "STRING")
            norm = normalize(row[col], bq_type)
            parts.append(norm)
            values[col] = {"raw": repr(row[col]), "normalized": norm, "type": bq_type}

        raw = DELIM.join(parts)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        row_digests.append(digest)

        print(f"--- Row {idx + 1} ---")
        print(f"  digest: {digest}")
        for col in available:
            v = values[col]
            print(f"  {col} [{v['type']}]: {v['raw']}  →  {v['normalized']!r}")
        print()

    row_digests.sort()
    combined = ",".join(row_digests)
    table_hash = hashlib.md5(combined.encode("utf-8")).hexdigest()

    print("=" * 60)
    print(f"Sorted per-row digests:")
    for d in row_digests:
        print(f"  {d}")
    print(f"\nTable hash (MD5 of sorted+joined digests):")
    print(f"  {table_hash}")
    print()
    print("BigQuery SQL for per-row hash:")
    col_exprs = []
    for col in available:
        bq_type = (schema_map.get(col, "STRING") or "STRING").upper()
        c = f"`{col}`"
        if bq_type in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
            expr = f"COALESCE(FORMAT('%.10f', {c}), '')"
        elif bq_type in ("INTEGER", "INT64", "INT", "SMALLINT", "BIGINT"):
            expr = f"COALESCE(CAST({c} AS STRING), '')"
        elif bq_type == "BOOLEAN":
            expr = f"COALESCE(IF({c}, 'true', 'false'), '')"
        elif bq_type == "TIMESTAMP":
            expr = f"COALESCE(FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6S%Ez', {c}), '')"
        elif bq_type == "DATETIME":
            expr = f"COALESCE(FORMAT_DATETIME('%Y-%m-%dT%H:%M:%E6S', {c}), '')"
        elif bq_type == "DATE":
            expr = f"COALESCE(FORMAT_DATE('%Y-%m-%d', {c}), '')"
        elif bq_type == "TIME":
            expr = f"COALESCE(FORMAT_TIME('%H:%M:%E6S', {c}), '')"
        else:
            expr = f"COALESCE({c}, '')"
        col_exprs.append(expr)

    parts_sql = []
    for i, expr in enumerate(col_exprs):
        if i > 0:
            parts_sql.append("'\\x1f'")
        parts_sql.append(expr)

    concat_sql = "CONCAT(\n    " + ",\n    ".join(parts_sql) + "\n)"
    row_hash_sql = f"TO_HEX(SHA256({concat_sql}))"
    print(row_hash_sql)
    print()
    print("Run in BigQuery to verify:")
    print(
        f"SELECT TO_HEX(MD5(STRING_AGG(\n"
        f"    {row_hash_sql},\n"
        f"    ',' ORDER BY {row_hash_sql}\n"
        f"))) AS table_hash\n"
        f"FROM `YOUR_DATASET.YOUR_TABLE` AS t"
    )


if __name__ == "__main__":
    main()