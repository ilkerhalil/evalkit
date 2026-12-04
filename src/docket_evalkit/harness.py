"""Harness: her vakayı çalıştırır, hatayı sonuç olarak yazar.

Bir vaka ya geçer ya kalır; çöken bir vaka "atlandı" sayılmaz, kalır. Böylece
`success_rate` her zaman gerçekten çalıştırılan vakaların oranıdır ve
`total_cases` dataset'ten değil koşudan gelir.

Zaman aşımı notu: Python'da bir iş parçacığı zorla durdurulamaz. Süre aşımında
vaka `timeout` hatasıyla kalır ve kayıt devam eder; arka planda kalan çağrı
süreci canlı tutabilir, bu yüzden hedefe ağ/dosya erişiminde kendi zaman
aşımını da koymak gerekir.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .dataset import Case, Dataset

TargetResult = bool | tuple[bool, Any] | dict[str, Any]
Target = Callable[[Case], TargetResult]


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    suite: str
    passed: bool
    output: Any = None
    latency_ms: float = 0.0
    error: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "suite": self.suite,
            "passed": self.passed,
            "output": self.output,
            "latency_ms": round(self.latency_ms, 2),
            "error": self.error,
        }


@dataclass(frozen=True)
class RunRecord:
    dataset_hash: str
    harness_version: str
    suite: str
    started_at: datetime
    finished_at: datetime
    cases: tuple[CaseResult, ...] = field(default_factory=tuple)

    @property
    def total(self) -> int:
        return len(self.cases)

    @property
    def passed(self) -> int:
        return sum(1 for case in self.cases if case.passed)

    @property
    def success_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0


def _interpret(value: TargetResult) -> tuple[bool, Any, str | None]:
    if isinstance(value, bool):
        return value, None, None
    if isinstance(value, dict):
        return bool(value.get("passed")), value.get("output"), value.get("error")
    if isinstance(value, tuple) and len(value) == 2:
        passed, output = value
        return bool(passed), output, None
    raise TypeError(
        f"target must return bool, (bool, output) or {{'passed': bool}}: got {type(value).__name__}"
    )


class Harness:
    def __init__(self, version: str, *, timeout_s: float = 30.0) -> None:
        if not version:
            raise ValueError("harness version is required: a run without one cannot be compared")
        self.version = version
        self.timeout_s = timeout_s

    def run(self, dataset: Dataset, target: Target, *, suite: str | None = None) -> RunRecord:
        started_at = datetime.now(UTC)
        results: list[CaseResult] = []

        for case in dataset.cases:
            results.append(self._run_case(case, target))

        return RunRecord(
            dataset_hash=dataset.hash,
            harness_version=self.version,
            suite=suite or dataset.name,
            started_at=started_at,
            finished_at=datetime.now(UTC),
            cases=tuple(results),
        )

    def _run_case(self, case: Case, target: Target) -> CaseResult:
        began = time.perf_counter()
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                value = pool.submit(target, case).result(timeout=self.timeout_s)
        except FutureTimeout:
            return CaseResult(
                case_id=case.id,
                suite=case.suite,
                passed=False,
                latency_ms=self.timeout_s * 1000,
                error=f"timeout after {self.timeout_s}s",
            )
        except Exception as exc:  # noqa: BLE001 - hedefin çökmesi bir sonuçtur
            return CaseResult(
                case_id=case.id,
                suite=case.suite,
                passed=False,
                latency_ms=(time.perf_counter() - began) * 1000,
                error=f"{type(exc).__name__}: {exc}",
            )

        latency = (time.perf_counter() - began) * 1000
        passed, output, error = _interpret(value)
        return CaseResult(
            case_id=case.id,
            suite=case.suite,
            passed=passed,
            output=output,
            latency_ms=latency,
            error=error,
        )
