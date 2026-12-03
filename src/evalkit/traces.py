"""Üretim izlerinden vaka taslağı.

Bir çalıştırma kaydı (`agent-runner` journal'ı) üç şeyi taşır: görev, çıktı, sonuç.
Bunlardan **girdi** doğrudan çıkar; **beklenen çıktı** çıkmaz. Beklenen değeri
üretmek, modelin kendi cevabını doğru kabul etmek olurdu — bu yüzden etiketleme
insan işi olarak bırakılır ve etiketsiz vakalar sayılır, gizlenmez.

Kurallar:

- Yalnız `status == "ok"` koşular vaka olur; hata almış bir koşunun çıktısı yoktur.
- Görevi (`task`) olmayan koşu atlanır: dataset'in `input` alanı boş kalamaz.
- Etiket dosyası `{run_id: beklenen}` eşlemesidir; eşleme yoksa `expected` boş kalır.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .dataset import Case, DatasetError, canonical_hash


@dataclass
class TraceImport:
    cases: list[Case] = field(default_factory=list)
    runs: int = 0
    skipped_failed: int = 0
    skipped_no_task: int = 0

    @property
    def unlabeled(self) -> list[str]:
        return [case.id for case in self.cases if case.expected is None]

    @property
    def dataset_hash(self) -> str:
        return canonical_hash(self.cases)


def load_journal(path: str | Path) -> list[dict[str, Any]]:
    file = Path(path)
    if not file.exists():
        raise DatasetError(f"journal not found: {file}")
    entries: list[dict[str, Any]] = []
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{file.name}:{number} is not valid JSON: {exc.msg}") from exc
        if not isinstance(entry, dict) or not entry.get("run_id"):
            raise DatasetError(f"{file.name}:{number} has no run_id")
        entries.append(entry)
    if not entries:
        raise DatasetError(f"journal is empty: {file}")
    return entries


def load_labels(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    file = Path(path)
    if not file.exists():
        raise DatasetError(f"labels not found: {file}")
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DatasetError(f"labels file is not valid JSON: {file} ({exc.msg})") from exc
    if not isinstance(data, dict):
        raise DatasetError("labels must be a JSON object of {run_id: expected}")
    return data


def cases_from_journal(
    entries: Sequence[Mapping[str, Any]],
    *,
    labels: Mapping[str, Any] | None = None,
    suite: str = "from-traces",
    include_failed: bool = False,
    agent: str | None = None,
) -> TraceImport:
    labels = labels or {}
    result = TraceImport(runs=len(entries))

    for entry in entries:
        if agent and entry.get("agent") != agent:
            continue
        if entry.get("status") != "ok" and not include_failed:
            result.skipped_failed += 1
            continue
        task = entry.get("task")
        if not isinstance(task, dict) or not task:
            result.skipped_no_task += 1
            continue

        run_id = str(entry["run_id"])
        result.cases.append(
            Case(
                id=f"trace-{run_id[:12]}",
                input=task,
                expected=labels.get(run_id),
                suite=suite,
                tags=("trace", str(entry.get("agent")), str(entry.get("version"))),
            )
        )
    return result


def write_cases(cases: Sequence[Case], path: str | Path) -> tuple[Path, str]:
    file = Path(path)
    lines = [
        json.dumps(
            {
                "id": case.id,
                "suite": case.suite,
                "input": case.input,
                "expected": case.expected,
                "tags": list(case.tags),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        for case in cases
    ]
    body = "\n".join(lines) + "\n"
    file.write_text(body, encoding="utf-8")
    return file, canonical_hash(list(cases))
