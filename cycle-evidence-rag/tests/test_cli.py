import json
from unittest.mock import Mock

import pytest
from mlflow.tracking import MlflowClient

from cycle_evidence import tracking
from cycle_evidence.cli import main
from cycle_evidence.models import fixture


def test_benchmark(capsys):
    assert main(["bench"]) == 0
    report = json.loads(capsys.readouterr().out)
    for mode, exact, hits in [("flat", 7, 22), ("flat_wide", 10, 28), ("linked", 14, 33)]:
        results = report["modes"][mode]
        assert (results["exact_cases"], results["total_cases"]) == (exact, 14)
        assert (results["citation_hits"], results["required_citations"]) == (hits, 33)
        assert results["false_complete"] == 0
    result = {row["case"]: row for row in report["modes"]["linked"]["cases"]}
    assert result["unlinked-posting"]["actual"]["states"] == ["missing_reference"]
    assert result["conflict-invoice"]["actual"]["citations"] == [["P08", "I07", "I08"]]
    assert result["currency"]["actual"]["paired_terms"] == [None]


def test_cli_default_and_external_file(tmp_path, capsys):
    assert main(["trace"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "evidence_complete"
    case_file = tmp_path / "case.json"
    archive_file = tmp_path / "archive.json"
    row = json.loads(fixture("cases.json"))[0]["case"]
    row.update(account="AC-B", transactions=["TX-MAY"])
    case_file.write_text(json.dumps(row))
    archive_file.write_bytes(fixture("archive.json"))
    assert main(["trace", "--case", str(case_file), "--archive", str(archive_file)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["rows"][0]["amount_minor"] == 5200
    assert set(report["sources"]) == {"P12", "I11"}


@pytest.mark.parametrize(
    "args", [["trace", "--example", "no-such-case"], ["trace", "--case", "no-such-file.json"]]
)
def test_cli_errors(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert "CycleEvidence:" in capsys.readouterr().err


def test_sqlite_tracking_readback(tmp_path, capsys):
    db = tmp_path / "eval.sqlite"
    assert main(["bench", "--track-db", str(db)]) == 0
    report = json.loads(capsys.readouterr().out)
    run = MlflowClient(tracking_uri="sqlite:///" + str(db)).get_run(report["mlflow_run_id"])
    assert run.info.status == "FINISHED"
    assert (
        run.data.metrics["linked.citation_hits"] == 33
        and run.data.metrics["flat_wide.exact_cases"] == 10
    )
    assert len(run.data.metrics) == 18
    assert run.data.params == {k: report[k] for k in ("archive_sha256", "labels_sha256")}


def test_databricks_dispatch(monkeypatch, capsys):
    mocked = Mock(return_value="demo-run")
    monkeypatch.setattr(tracking, "log_benchmark", mocked)
    assert main(["bench", "--databricks-experiment-id", "123"]) == 0
    assert mocked.call_args.args[1:] == ("databricks", "123")
    assert json.loads(capsys.readouterr().out)["mlflow_run_id"] == "demo-run"


def test_failed_measurement_closes_run(monkeypatch):
    client = Mock()
    client.create_run.return_value.info.run_id = "failed-run"
    client.log_batch.side_effect = RuntimeError("write failed")
    monkeypatch.setattr(tracking, "MlflowClient", lambda tracking_uri: client)
    with pytest.raises(RuntimeError, match="write failed"):
        tracking.log_benchmark(
            {"modes": {}, "archive_sha256": "a", "labels_sha256": "b"}, "databricks", "123"
        )
    client.set_terminated.assert_called_once_with("failed-run", status="FAILED")


@pytest.mark.parametrize(
    ("args", "phrases"),
    [
        (
            ["--example", "reused-invoice"],
            [
                "Needs review",
                "INV-106 is shared by TX-OCT-A, TX-OCT-B.",
                "[P06]",
                "Source excerpts",
            ],
        ),
        (
            ["--example", "two-months"],
            ["Evidence complete", "1299 minor units (USD)", "[P02] [I02]"],
        ),
        (["--example", "no-posting"], ["Needs review", "Posting absent from retrieved evidence."]),
        (
            ["--example", "currency"],
            ["Posting and invoice disagree on amount or currency.", "[P05] [I05]"],
        ),
    ],
)
def test_cited_text_note(args, phrases, capsys):
    assert main(["trace", "--text", *args]) == 0
    note = capsys.readouterr().out
    assert all(phrase in note for phrase in phrases)
