"""İzlerden vaka taslağı: journal → dataset, etiketsizler görünür kalır."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from docket_evalkit import DatasetError, load_dataset
from docket_evalkit.cli import main
from docket_evalkit.traces import cases_from_journal, load_labels, write_cases

ENTRIES = [
    {
        "run_id": "aaaa1111bbbb",
        "agent": "claim-triage",
        "version": "2.3.1",
        "status": "ok",
        "task": {"text": "Motor hasarı"},
        "output": "motor",
    },
    {
        "run_id": "cccc2222dddd",
        "agent": "claim-triage",
        "version": "2.3.1",
        "status": "ok",
        "task": {"text": "Sel hasarı"},
        "output": "hasar",
    },
    {
        "run_id": "eeee3333ffff",
        "agent": "claim-triage",
        "version": "2.3.1",
        "status": "error",
        "task": {"text": "Bilinmeyen"},
        "output": None,
    },
    {
        "run_id": "9999aaaa0000",
        "agent": "claim-triage",
        "version": "2.3.1",
        "status": "ok",
        "task": None,
        "output": "no task",
    },
]


def test_failed_and_taskless_runs_are_skipped() -> None:
    imported = cases_from_journal(ENTRIES)

    assert [case.id for case in imported.cases] == ["trace-aaaa1111bbbb", "trace-cccc2222dddd"]
    assert imported.skipped_failed == 1
    assert imported.skipped_no_task == 1
    assert imported.dataset_hash.startswith("sha256:")


def test_labels_fill_expected_and_the_rest_stay_unlabelled() -> None:
    labels = {"aaaa1111bbbb": "motor"}
    imported = cases_from_journal(ENTRIES, labels=labels)

    by_id = {case.id: case for case in imported.cases}
    assert by_id["trace-aaaa1111bbbb"].expected == "motor"
    assert by_id["trace-cccc2222dddd"].expected is None
    assert imported.unlabeled == ["trace-cccc2222dddd"]


def test_failed_runs_can_be_imported_explicitly() -> None:
    imported = cases_from_journal(ENTRIES, include_failed=True)
    assert "trace-eeee3333ffff" in [case.id for case in imported.cases]


def test_cases_roundtrip_through_the_dataset_loader(tmp_path: Path) -> None:
    imported = cases_from_journal(ENTRIES, labels={"aaaa1111bbbb": "motor"})
    path, digest = write_cases(imported.cases, tmp_path / "cases.jsonl")

    dataset = load_dataset(path)
    assert len(dataset) == 2
    assert dataset.hash == digest
    assert dataset.cases[0].suite == "from-traces"


def test_cli_import_traces_writes_a_dataset(tmp_path: Path, capsys: Any) -> None:
    journal = tmp_path / "runs.jsonl"
    journal.write_text("\n".join(json.dumps(entry) for entry in ENTRIES) + "\n")
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps({"aaaa1111bbbb": "motor"}))
    out = tmp_path / "cases.jsonl"

    code = main(
        [
            "import-traces",
            "--journal",
            str(journal),
            "--labels",
            str(labels),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    printed = capsys.readouterr().out
    assert "2 case(s)" in printed
    assert "1 labelled" in printed
    assert "1 unlabelled" in printed
    assert len(load_dataset(out)) == 2


def test_cli_import_traces_refuses_an_empty_journal(tmp_path: Path) -> None:
    journal = tmp_path / "runs.jsonl"
    journal.write_text(json.dumps({"run_id": "x", "status": "error", "task": {}}) + "\n")
    assert (
        main(["import-traces", "--journal", str(journal), "--out", str(tmp_path / "c.jsonl")]) == 1
    )


def test_labels_file_must_be_an_object(tmp_path: Path) -> None:
    path = tmp_path / "labels.json"
    path.write_text("[]")
    with pytest.raises(DatasetError, match="JSON object"):
        load_labels(path)


def test_unlabelled_cases_are_counted_in_the_result(tmp_path: Path) -> None:
    journal = tmp_path / "runs.jsonl"
    journal.write_text("\n".join(json.dumps(entry) for entry in ENTRIES) + "\n")
    cases = tmp_path / "cases.jsonl"
    assert main(["import-traces", "--journal", str(journal), "--out", str(cases)]) == 0

    out = tmp_path / "result.json"
    code = main(
        [
            "run",
            "--dataset",
            str(cases),
            "--target",
            "tests.targets:always_pass",
            "--harness-version",
            "evalkit-0.1.0",
            "--out",
            str(out),
            "--fail-on-unlabeled",
        ]
    )
    payload = json.loads(out.read_text())
    assert payload["unlabeled_cases"] == 2
    assert code == 1  # kanıt yazıldı ama katı mod etiketsizleri kabul etmiyor
