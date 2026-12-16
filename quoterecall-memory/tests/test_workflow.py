import json

import pytest
from pydantic import TypeAdapter, ValidationError

from quoterecall.cli import main
from quoterecall.domain import Case, Event, Scope, fixture
from quoterecall.ledger import ingest
from quoterecall.workflow import recall_tool, workflow


def test_bound_tool_context(tmp_path):
    db = tmp_path / "memory.db"
    ingest(db, TypeAdapter(list[Event]).validate_json(fixture("events.json")))
    bound = recall_tool(workflow(db), Scope(tenant="NORTH", quote="Q-47", line="CORE", at=2))
    assert set(bound.tool_call_schema.model_json_schema()["properties"]) == {"question"}
    answer = bound.invoke({"question": "What unit price was set? SOUTH Q-48 ADD revision 10"})
    assert (answer["value"], answer["revision"], answer["thread"]) == (12500, 1, "EMAIL-6")
    for invalid in (" ", "x" * 501):
        with pytest.raises(ValidationError):
            bound.invoke({"question": invalid})


def test_cli_benchmark(capsys):
    assert main(["bench"]) == 0
    result = json.loads(capsys.readouterr().out)
    cases = TypeAdapter(list[Case]).validate_json(fixture("cases.json"))
    assert len({case.id for case in cases}) == 16
    training = {text for texts in json.loads(fixture("phrases.json")).values() for text in texts}
    assert all(c.question not in training for c in cases)
    latest = result["latest_mention"]
    confirmed = result["confirmed_memory"]
    assert (latest["exact"], confirmed["exact"], confirmed["total"]) == (11, 15, 16)

    def errors(mode):
        return {row["case"] for row in mode["cases"] if not row["correct"]}

    assert errors(confirmed) == {"UNSEEN-SHORTHAND"}
    assert errors(latest) - errors(confirmed) == {
        "LATE-DRAFT",
        "QTY-DRAFT",
        "DISCOUNT-DRAFT",
        "DRAFT-AFTER-WITHDRAWAL",
    }


def test_cli_external_batch_and_empty_read(capsys, tmp_path):
    db = tmp_path / "new.db"
    args = [
        "ask",
        "--db",
        str(db),
        "--tenant",
        "NORTH",
        "--quote",
        "Q-47",
        "--line",
        "CORE",
        "--at",
        "2",
    ]
    with pytest.raises(SystemExit) as exc:
        main([*args, "Which unit price?"])
    assert exc.value.code == 2
    assert "QuoteRecall" in capsys.readouterr().err
    assert not db.exists()
    assert main(["ingest", "--db", str(db)]) == 0
    assert json.loads(capsys.readouterr().out) == {"inserted": 13, "received": 13}
    source = tmp_path / "batch.json"
    source.write_bytes(fixture("events.json"))
    assert main(["ingest", "--db", str(db), "--events", str(source)]) == 0
    assert json.loads(capsys.readouterr().out)["inserted"] == 0
    assert main([*args, "What unit price is approved?"]) == 0
    assert json.loads(capsys.readouterr().out)["value"] == 12500


def test_unrecognized_question_and_close_scores(tmp_path):
    bound = recall_tool(
        workflow(tmp_path / "unused.db"), Scope(tenant="A", quote="Q", line="L", at=1)
    )
    for question in (
        "Who will own the renewal?",
        "quantity discount",
        "What price and discount apply?",
    ):
        assert bound.invoke({"question": question})["status"] == "clarify"
