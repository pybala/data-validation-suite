"""result_formatter.py — Format validation run output as JSON."""
import json
from datetime import datetime
from typing import Any, Dict, List, Union


def format_results(
    run_id: str,
    config: Any,
    results: List[Union[Dict[str, Any], Any]],
    start_ts: datetime,
    total_execution_time_ms: float,
) -> Dict[str, Any]:
    """
    Build the canonical output dict from a completed validation run.

    Args:
        run_id:                  UUID string for this run.
        config:                  CrossDbValidationConfig instance.
        results:                 Flat list of result dicts (each has at least
                                 ``test_name`` and ``status`` keys).  Objects
                                 that have a ``to_dict()`` method are also
                                 accepted for backwards compatibility.
        start_ts:                UTC datetime when the run started.
        total_execution_time_ms: Wall-clock duration of the entire run in ms.

    Returns:
        A dict ready to be serialised to JSON.
    """
    # Normalise results — accept both plain dicts and ValidationResult objects
    test_dicts: List[Dict[str, Any]] = []
    for r in results:
        if isinstance(r, dict):
            test_dicts.append(r)
        elif hasattr(r, "to_dict"):
            test_dicts.append(r.to_dict())
        else:
            # Fallback: try to convert via vars()
            test_dicts.append(vars(r) if hasattr(r, "__dict__") else {"raw": str(r)})

    total = len(test_dicts)
    passed = sum(1 for r in test_dicts if r.get("status") == "PASS")
    failed = sum(1 for r in test_dicts if r.get("status") == "FAIL")
    errors = sum(1 for r in test_dicts if r.get("status") == "ERROR")
    skipped = sum(1 for r in test_dicts if r.get("status") == "SKIPPED")
    warned = sum(1 for r in test_dicts if r.get("status") == "WARN")

    if failed > 0:
        overall = "FAIL"
    elif errors > 0:
        overall = "ERROR"
    elif warned > 0:
        overall = "WARN"
    elif total == skipped:
        overall = "SKIPPED"
    else:
        overall = "PASS"

    # Derive human-readable system labels from config
    source_label = (
        f"{config.source_type}:{config.source_fq_table}"
        if hasattr(config, "source_fq_table")
        else str(getattr(config, "source_type", "source"))
    )
    target_label = (
        f"{config.target_type}:{config.target_fq_table}"
        if hasattr(config, "target_fq_table")
        else str(getattr(config, "target_type", "target"))
    )

    return {
        "run_id": run_id,
        "source_system": source_label,
        "target_system": target_label,
        "overall_status": overall,
        "run_timestamp": start_ts.isoformat(),
        "total_execution_time_ms": round(total_execution_time_ms, 2),
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "skipped": skipped,
            "warned": warned,
        },
        "results": test_dicts,
    }


def to_json(output: Dict[str, Any], indent: int = 2) -> str:
    return json.dumps(output, indent=indent, default=str)