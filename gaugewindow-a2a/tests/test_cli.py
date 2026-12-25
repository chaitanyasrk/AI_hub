import json

import pytest

from gaugewindow.cli import main
from gaugewindow.routing import identify


@pytest.mark.parametrize(
    "text,sku",
    [
        ("inspect the pressure control body", "VALVE"),
        ("wheel center check", "HUB"),
        ("measure the annular collar", "RING"),
        ("mounting base panel", "PLATE"),
        ("rotary drive spindle inspection", "SHAFT"),
        ("distance sleeve", "SPACER"),
        ("end closure", "CAP"),
        ("angled support foot", "BRACKET"),
        ("mounting", None),
        ("spindle bearing", None),
        ("urgent check", None),
    ],
)
def test_glossary_routing(text, sku):
    assert identify(text)["sku"] == sku


def test_description_and_explicit_sku_reach_same_slot(capsys):
    assert main(["demo", "--description", "inspect the pressure control body"]) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["routing"]["sku"] == "VALVE"
    assert main(["demo"]) == 0
    direct = json.loads(capsys.readouterr().out)
    assert (
        direct["slot"]
        == answer["slot"]
        == {"start": 90, "end": 135, "bay": "B", "line_offer": "L-B1", "gauge_offer": "G-B1"}
    )
    assert direct["routing"] is None


def test_ambiguous_part_never_contacts_remote_agents(capsys):
    assert main(["ask", "--description", "mounting"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "needs_sku"


def test_benchmark_metrics(capsys):
    assert main(["bench"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["cases"] == report["exact_slot_matches"] == 18
    assert report["methods"] == {
        "both_have_offers": {"correct": 14, "false_available": 4, "missed_window": 0},
        "first_offers_only": {"correct": 17, "false_available": 0, "missed_window": 1},
        "join_all_pairs": {"correct": 18, "false_available": 0, "missed_window": 0},
    }


@pytest.mark.parametrize(
    "argv",
    [
        ["demo", "--duration", "0"],
        ["ask", "--line-port", "7842"],
        ["demo", "--gauge-port", "65536"],
        ["demo", "--description", "valve", "--sku", "VALVE"],
    ],
)
def test_invalid_options_exit_two(argv):
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code == 2


def test_serve_uses_loopback(monkeypatch):
    seen = {}
    monkeypatch.setattr("gaugewindow.cli.uvicorn.run", lambda app, **kwargs: seen.update(kwargs))
    assert main(["serve", "line", "--port", "9292"]) == 0
    assert seen == {"host": "127.0.0.1", "port": 9292}
