import json

import pytest

from branchreplay.cli import main, mislabeled
from branchreplay.corpus import load
from branchreplay.model import train, withdraw
from branchreplay.workflow import audit, compare, routing_tool


def test_default_demo(capsys):
    assert main(["demo"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["withdrawn"] == [f"MIS-{i}" for i in range(1, 7)]
    assert r["restart_at_slice"] == {"1": 2}
    assert r["correct"] == {"stale": 15, "selective": 17, "full": 17}
    assert r["route"]["stale"]["queue"] == "CARDS"
    assert r["route"]["full"] == r["route"]["selective"]
    assert r["route"]["selective"]["queue"] == "STATEMENTS"
    assert r["remaining_errors"] == [
        {"text": "please arrange leafprint", "expected": "STATEMENTS", "suggested": "TRANSFERS"}
    ]


def test_benchmark_matches_hand_counted_updates_and_zero_difference(capsys):
    assert main(["bench"]) == 0
    results = json.loads(capsys.readouterr().out)
    expected = {
        "no-op": (0, 168),
        "mislabeled-batch": (24, 144),
        "last-slice": (8, 164),
        "two-shards": (52, 160),
        "whole-slice": (12, 156),
        "all-tuning": (0, 0),
    }
    assert set(results) == set(expected)
    for name, r in results.items():
        assert (r["gradient_updates"]["selective"], r["gradient_updates"]["full"]) == expected[name]
        assert r["all_checkpoints_equal_to_full"] == {"stale": name == "no-op", "selective": True}
        assert r["max_probe_score_difference"] == 0
        assert r["probes"] == 18


def test_custom_corpus_and_empty_withdrawal(tmp_path, capsys):
    path = tmp_path / "example.json"
    path.write_text(load().model_dump_json())
    assert main(["demo", "--corpus", str(path), "--withdraw", "--message", "?!"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["route"]["selective"]["queue"] is None
    assert r["withdrawn"] == []


@pytest.mark.parametrize(
    "argv,fragment",
    [
        (["--withdraw", "ABSENT"], "unknown tuning IDs"),
        (["--message", " "], "at least"),
        (["--corpus", "/nonexistent/branchreplay.json"], "No such file"),
    ],
)
def test_cli_errors(argv, fragment, capsys):
    assert main(["demo", *argv]) == 2
    output = capsys.readouterr()
    assert not output.out and fragment in output.err


def test_direct_routing_tool_schema():
    model = train(load())
    tool = routing_tool(model)
    assert tool.name == "route_ticket"
    scores = tool.invoke({"text": "archived statement download"})
    assert scores["queue"] == "STATEMENTS"
    assert sum(scores["scores"].values()) == pytest.approx(1, abs=2e-6)


def test_audit_fails_when_repair_disagrees_with_reference():
    corpus = load()
    before = train(corpus)
    ids = mislabeled(corpus)
    repair = withdraw(before, ids)
    with pytest.raises(RuntimeError, match="independent rebuild"):
        compare(
            {
                "before": before,
                "corpus": corpus,
                "ids": ids,
                "message": "leafprint",
                "repair": repair,
                "reference": before,
            }
        )


def test_non_mutating_public_entry_point():
    corpus = load()
    result = audit(corpus, frozenset(["T031"]), "card delivery")
    assert result["remaining_tuning_examples"] == 41
    assert len(corpus.tuning) == 42
