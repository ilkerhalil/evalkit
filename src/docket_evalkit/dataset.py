"""Dataset: içerik adresli vaka listesi.

Registry `dataset_hash` alanını zorunlu tutuyor ama neyin hash'i olduğunu
söylemiyor. Buradaki cevap: **sıradan ve dosya biçiminden bağımsız** bir hash —
vakalar `id`'ye göre sıralanıp kanonik JSON'a çevrilir. Aynı vakalar farklı
sırada ya da farklı boşluklarla yazılmış olsa da hash aynıdır; bir vaka
eklendiğinde ya da değiştiğinde hash değişir.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any


class DatasetError(Exception):
    """Dataset okunamadı ya da tutarsız."""


@dataclass(frozen=True)
class Case:
    id: str
    input: dict[str, Any]
    expected: Any = None
    suite: str = "core"
    tags: tuple[str, ...] = field(default_factory=tuple)

    def canonical(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "input": self.input,
            "expected": self.expected,
            "suite": self.suite,
            "tags": list(self.tags),
        }


def canonical_hash(cases: list[Case]) -> str:
    payload = [case.canonical() for case in sorted(cases, key=lambda case: case.id)]
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + sha256(body.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Dataset:
    name: str
    cases: tuple[Case, ...]

    @property
    def hash(self) -> str:
        return canonical_hash(list(self.cases))

    def suites(self) -> dict[str, list[Case]]:
        grouped: dict[str, list[Case]] = {}
        for case in self.cases:
            grouped.setdefault(case.suite, []).append(case)
        return {name: grouped[name] for name in sorted(grouped)}

    def __len__(self) -> int:
        return len(self.cases)


def load_dataset(path: str | Path, *, name: str | None = None) -> Dataset:
    """JSONL: her satır bir vaka. `id` ve `input` zorunlu, `id` tekil olmalı."""
    file = Path(path)
    if not file.exists():
        raise DatasetError(f"dataset not found: {file}")

    cases: list[Case] = []
    seen: set[str] = set()
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{file.name}:{number} is not valid JSON: {exc.msg}") from exc
        if not isinstance(raw, dict):
            raise DatasetError(f"{file.name}:{number} must be a JSON object")
        case_id = raw.get("id")
        if not isinstance(case_id, str) or not case_id:
            raise DatasetError(f"{file.name}:{number} has no id")
        if case_id in seen:
            raise DatasetError(f"{file.name}:{number} duplicates id {case_id!r}")
        seen.add(case_id)
        payload = raw.get("input")
        if not isinstance(payload, dict):
            raise DatasetError(f"{file.name}:{number} needs an object 'input'")
        cases.append(
            Case(
                id=case_id,
                input=payload,
                expected=raw.get("expected"),
                suite=raw.get("suite") or "core",
                tags=tuple(raw.get("tags") or ()),
            )
        )

    if not cases:
        raise DatasetError(f"dataset is empty: {file}")
    return Dataset(name=name or file.stem, cases=tuple(cases))
