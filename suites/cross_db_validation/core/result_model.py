"""result_model.py — Shared result data structures for cross-db validation."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TestResult:
    test_name: str
    status: str  # PASS | FAIL | ERROR | WARN | SKIPPED
    expected: Any = None
    actual: Any = None
    details: Optional[Dict[str, Any]] = None
    message: Optional[str] = None
    execution_time_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "test_name": self.test_name,
            "status": self.status,
            "expected": self.expected,
            "actual": self.actual,
            "details": self.details or {},
            "message": self.message,
            "execution_time_ms": round(self.execution_time_ms, 2),
        }


def make_pass(test_name: str, expected=None, actual=None, details=None, ms=0.0) -> TestResult:
    return TestResult(test_name=test_name, status="PASS", expected=expected,
                      actual=actual, details=details, execution_time_ms=ms)


def make_fail(test_name: str, expected=None, actual=None, details=None, ms=0.0) -> TestResult:
    return TestResult(test_name=test_name, status="FAIL", expected=expected,
                      actual=actual, details=details, execution_time_ms=ms)


def make_skip(test_name: str, message: str = "Skipped", ms=0.0) -> TestResult:
    return TestResult(test_name=test_name, status="SKIPPED", message=message, execution_time_ms=ms)


def make_error(test_name: str, message: str, ms=0.0) -> TestResult:
    return TestResult(test_name=test_name, status="ERROR", message=message, execution_time_ms=ms)