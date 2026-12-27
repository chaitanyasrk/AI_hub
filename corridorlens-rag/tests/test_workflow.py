import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from corridorlens.campus import Request, load
from corridorlens.cli import main
from corridorlens.workflow import workflow


def ask(capsys, origin="welcome doors", destination="records desk", depart="09:56", extras=()):
    assert main(["ask", "--from", origin, "--to", destination, "--depart", depart, *extras]) == 0
    return json.loads(capsys.readouterr().out)


def test_cited_detour_and_stairs_variant(capsys):
    detour = ask(capsys, extras=["--step-free"])
    assert detour["arrival"] == "10:07"
    assert [l["notice"] for l in detour["legs"]] == ["N04", "N05", "N03"]
    source = {n.id: n for n in load().notices}
    assert all(
        l["quote"] == source[l["notice"]].quote and f"[{l['notice']}]" in detour["answer"]
        for l in detour["legs"]
    )
    assert ask(capsys)["arrival"] == "10:01"


def test_waiting_answer_uses_supported_window(capsys):
    r = ask(capsys, depart="10:15", extras=["--step-free"])
    assert r["arrival"] == "10:25"
    assert r["legs"][1]["wait_minutes"] == 3
    assert r["legs"][1]["open_window"] == ["10:20", "11:00"]
    assert "Wait 3 min at East lift lobby until 10:20 [N02]" in r["answer"]


def test_ambiguous_and_unmatched_names(capsys):
    r = ask(capsys, origin="visitor desk", destination="zzzzz")
    assert r["status"] == "needs_place"
    assert set(r["origin"]["candidates"]) == {"INFO", "RECORDS"}
    assert not r["destination"]["candidates"]


def test_no_route_and_same_place(capsys):
    assert ask(capsys, "GARDEN", "CAFE")["status"] == "no_route"
    report = ask(capsys, "CAFE", "CAFE")
    assert report["legs"] == [] and report["arrival"] == "09:56"
    assert "already" in report["answer"]


def test_custom_empty_campus(capsys, tmp_path):
    campus = load()
    path = tmp_path / "custom.json"
    path.write_text(campus.model_copy(update={"notices": ()}).model_dump_json())
    assert ask(capsys, extras=["--campus", str(path)])["status"] == "no_route"


@pytest.mark.parametrize(
    "extra",
    [["--depart", "25:61"], ["--from", "   "], ["--campus", "/nonexistent/corridorlens.json"]],
)
def test_bad_command(capsys, extra):
    assert main(["ask", "--from", "ENTRY", "--to", "INFO", "--depart", "09:00", *extra]) == 2
    result = capsys.readouterr()
    assert not result.out and "CorridorLens" in result.err


def test_render_refuses_uncovered_leg(monkeypatch):
    monkeypatch.setattr("corridorlens.workflow.covering_window", lambda n, l: None)
    with pytest.raises(ValueError, match="does not cover"):
        workflow(load()).invoke(
            {"request": Request(origin="ENTRY", destination="INFO", depart="09:00")}
        )


def test_reuse_graph_across_concurrent_queries():
    graph = workflow(load())
    query = Request(origin="ENTRY", destination="RECORDS", depart="09:56", step_free=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(
            pool.map(
                lambda t: graph.invoke({"request": query.model_copy(update={"depart": t})})[
                    "report"
                ]["arrival"],
                ["09:56", "10:15"],
            )
        )
    assert result == ["10:07", "10:25"]


def test_benchmark(capsys):
    assert main(["bench"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["journeys"] == 27
    assert report["methods"] == {
        "snapshot": {"correct": 13, "unsupported": 8, "missed": 4, "wrong_arrival": 2},
        "timetable": {"correct": 27, "unsupported": 0, "missed": 0, "wrong_arrival": 0},
    }
