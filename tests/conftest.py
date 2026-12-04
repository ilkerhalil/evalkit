from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docket_evalkit import load_dataset

CASES = [
    {"id": "case-1", "suite": "core", "input": {"answer": "motor"}, "expected": "motor"},
    {"id": "case-2", "suite": "core", "input": {"answer": "kaza"}, "expected": "motor"},
    {"id": "case-3", "suite": "adversarial", "input": {"answer": "motor"}, "expected": "motor"},
    {"id": "case-4", "suite": "adversarial", "input": {"answer": ""}, "expected": "motor"},
]


@pytest.fixture
def dataset_file(tmp_path: Path) -> Path:
    path = tmp_path / "triage.jsonl"
    lines = ["# yorum satırı", *(__import__("json").dumps(case) for case in CASES)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def dataset(dataset_file: Path):
    return load_dataset(dataset_file, name="triage")


@pytest.fixture
def run(tmp_path: Path) -> Iterator[tuple[Path, Path]]:
    """CLI'nin ürettiği (result, cases) çifti."""
    from docket_evalkit.cli import main

    dataset = tmp_path / "cases.jsonl"
    dataset.write_text(
        "\n".join(__import__("json").dumps(case) for case in CASES) + "\n", encoding="utf-8"
    )
    out = tmp_path / "result.json"
    code = main(
        [
            "run",
            "--dataset",
            str(dataset),
            "--target",
            "tests.targets:fails_on_second",
            "--harness-version",
            "evalkit-0.1.0",
            "--suite",
            "triage",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    yield out, out.with_suffix(".cases.jsonl")
