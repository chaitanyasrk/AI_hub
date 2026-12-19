import json

import pytest
from pydantic import ValidationError

from shelfsignal.cli import main
from shelfsignal.memory import Snapshot
from shelfsignal.models import Ledger, Settings, fixture
from shelfsignal.workflow import pickup_tool


def tool_at(**settings):
    ledger = Ledger.model_validate_json(fixture("ledger.json"))
    return pickup_tool(Snapshot(ledger, Settings(**settings)))


@pytest.mark.parametrize(("at", "shelf", "source"), [(12, "A1", 1), (13, "E5", 13), (16, "F6", 16)])
def test_move_history(at, shelf, source):
    output = tool_at(at=at).invoke({"cue": ["MINT", "OAK", "STAR"]})
    assert (output["reason"], output["shelf"], output["source_revision"]) == (
        "verified",
        shelf,
        source,
    )


def test_released_and_unseen_even_when_prediction_passes():
    out = tool_at().invoke({"cue": ["BLUE", "PINE", "MOON"]})
    assert out["memory"]["qualified"]
    assert out["reason"] == "released" and out["shelf"] is None and out["source_revision"] == 14
    bound = tool_at(at=12)
    out = bound.invoke({"cue": ["MINT", "PINE", "ARC"]})
    assert out["memory"]["qualified"] and out["reason"] == "unseen_cue" and out["shelf"] is None
    assert set(bound.tool_call_schema.model_json_schema()["properties"]) == {"cue"}
    with pytest.raises(ValidationError):
        bound.invoke({"cue": ["MINT", "OAK", "STAR"], "site": "BIRCH"})


def test_unknown_and_stale_recall():
    unknown = tool_at().invoke({"cue": ["MINT", "ICE", "STAR"]})
    assert unknown["reason"] == "unknown_token" and unknown["memory"]["candidate"] is None
    stale = tool_at(policy="append").invoke({"cue": ["MINT", "OAK", "STAR"]})
    assert stale["reason"] == "shelf_disagrees" and stale["shelf"] is None
    assert stale["memory"]["candidate"] == "A1" and stale["source_revision"] == 16


def test_cli_custom_ledger_and_latest_revision(tmp_path, capsys):
    data = json.loads(fixture("ledger.json"))
    data["events"].append(dict(data["events"][0], revision=300, shelf="A1"))
    file = tmp_path / "totes.json"
    file.write_text(json.dumps(data))
    assert main(["recall", "--ledger", str(file), "MINT", "OAK", "STAR"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["at"], result["source_revision"]) == (300, 300)
    assert main(["recall", "--at", "16", "BLUE", "PINE", "MOON"]) == 0
    assert json.loads(capsys.readouterr().out)["reason"] == "released"
    assert main(["recall", "--site", "EMPTY", "MINT", "OAK", "STAR"]) == 0
    assert json.loads(capsys.readouterr().out)["at"] == 0


def test_cli_bad_file(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["recall", "--ledger", str(tmp_path / "missing"), "MINT", "OAK", "STAR"])
    assert exc.value.code == 2
    assert "missing" in capsys.readouterr().err


def test_benchmark_and_issuance(capsys):
    assert main(["bench"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert (report["unique_probes"], report["exact_ledger_correct"]) == (31, 31)
    rows = {(r["width"], r["policy"]): r for r in report["runs"]}
    assert len(rows) == 6
    for row in rows.values():
        totals = row["totals"]
        assert (totals["active"], totals["absent"], totals["moved"], totals["wrong_issued"]) == (
            125,
            30,
            15,
            0,
        )
        assert [r["seed"] for r in row["trials"]] == [7, 23, 41, 73, 101]
        assert {k: sum(t[k] for t in row["trials"]) for k in totals} == totals
    assert rows[(32, "edit")]["totals"]["raw_correct"] == 117
    assert rows[(32, "edit")]["totals"]["issued_correct"] == 108
    assert rows[(32, "edit")]["totals"]["qualified_absent"] == 9
    assert rows[(32, "edit")]["totals"]["moved_correct"] == 15
    assert rows[(32, "append")]["totals"]["moved_correct"] == 3
