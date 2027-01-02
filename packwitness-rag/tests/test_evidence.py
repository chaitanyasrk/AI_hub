import json
from itertools import product

import pytest

from packwitness.models import Query, Register, read_fixture
from packwitness.retrieval import Index, collect
from packwitness.workflow import build_graph

CASES = json.loads(read_fixture("cases.json"))
DEFAULT = CASES[0]["query"]


def ask(graph, query=DEFAULT, mode="register", k=3):
    return graph.invoke({"query": Query(**query, k=k), "mode": mode})["report"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_all_register_answers(graph, case):
    r = ask(graph, case["query"])
    assert (r["status"], r["value"]) == (case["status"], case["value"])
    assert r["capture_ids"] == sorted(case["captures"])


def test_three_copies_and_a_missed_dock_record(graph):
    flat = ask(graph, mode="flat")
    trace = ask(graph, mode="trace")
    register = ask(graph)
    assert (
        flat["retrieved"]
        == trace["retrieved"]
        == register["retrieved"]
        == ["N17-C", "N17-A", "N17-B"]
    )
    assert flat["votes"] == {"kraft": ["N17-A", "N17-B", "N17-C"]}
    assert trace["votes"] == {"kraft": ["CAM-17"]}
    assert register["votes"] == {"blue": ["DOCK-17"], "kraft": ["CAM-17"]}
    assert (flat["status"], trace["status"], register["status"]) == (
        "corroborated",
        "single_source",
        "conflict",
    )
    assert (flat["examined_count"], trace["examined_count"], register["examined_count"]) == (
        3,
        4,
        5,
    )
    assert "blue [DOCK-17]" in register["answer"] and "kraft [CAM-17]" in register["answer"]
    assert "WRAP-17" not in register["capture_ids"]


def test_shared_ancestors_collapsed_and_missing_parents_preserved(index):
    q = Query(lot="PK20", attribute="wrap", question="summary")
    examined, missing = collect(index, q, ["N20-C", "N20-C"], "trace")
    assert examined == ["N20-A", "N20-B", "N20-C"]
    assert missing == ["LOST-20"]


def test_changed_value_in_descendants_points_to_originals(graph):
    q = {"lot": "PK21", "attribute": "insert", "question": "carton paperwork summary"}
    r = ask(graph, q)
    assert r["changed_claims"] == [
        {"document": d, "reported": "folded", "original_values": ["flat"]}
        for d in ("N21-A", "N21-B", "N21-C")
    ]
    assert r["value"] == "flat"
    assert ask(graph, q, "flat")["changed_claims"] is None


def test_unresolved_ancestry_cannot_certify_transcription(graph):
    r = ask(graph, {"lot": "PK24", "attribute": "corner", "question": "kraft"})
    assert r["status"] == "open_lineage" and "UNSENT-24" in r["answer"]
    assert r["votes"] == {"kraft": ["CAM-24", "DOCK-24"]}
    assert r["changed_claims"] == []


def test_no_lexical_overlap_and_unknown_scope(graph, index):
    q = Query.model_validate(DEFAULT | {"question": "ΩΩΩΩ"})
    assert index.rank(q) == []
    assert ask(graph, q.model_dump(exclude={"k"}), "trace")["status"] == "no_evidence"
    assert ask(graph, q.model_dump(exclude={"k"}))["status"] == "conflict"
    assert index.rank(Query.model_validate(DEFAULT | {"lot": "UNKNOWN"})) == []


def test_top_k_one_and_thirty_two_preserve_register_verdict(graph):
    a, b = (ask(graph, k=k) for k in (1, 32))
    assert len(a["retrieved"]) == 1 and len(b["retrieved"]) == 5
    assert a["citations"] == b["citations"] and a["votes"] == b["votes"]


def test_permutations_and_ties_are_stable():
    a = {
        "kind": "observation",
        "id": "A",
        "lot": "PK",
        "attribute": "corner",
        "value": "kraft",
        "text": "identical record",
        "capture": "x",
    }
    b = a | {"id": "B", "capture": "y"}
    q = {"lot": "PK", "attribute": "corner", "question": "identical"}
    for docs in ((a, b), (b, a)):
        r = ask(build_graph(Index(Register(entries=docs))), q)
        assert r["retrieved"] == ["A", "B"] and r["capture_ids"] == ["x", "y"]


def test_duplicate_invariance_for_every_small_register():
    # Independent oracle from the physical capture roster. Vary the claims on three paperwork copies.
    for originals in product(("blue", "kraft"), repeat=2):
        root = [
            {
                "kind": "observation",
                "id": f"O{i}",
                "lot": "P",
                "attribute": "corner",
                "value": v,
                "text": "edge",
                "capture": f"C{i}",
            }
            for i, v in enumerate(originals)
        ]
        for claims in product(("blue", "kraft"), repeat=3):
            copies = [
                {
                    "kind": "copy",
                    "id": f"N{i}",
                    "lot": "P",
                    "attribute": "corner",
                    "value": v,
                    "text": "edge paperwork",
                    "parents": [["O0"], ["O1"], ["N0", "N1"]][i],
                }
                for i, v in enumerate(claims)
            ]
            r = ask(
                build_graph(Index(Register(entries=root + copies))),
                {"lot": "P", "attribute": "corner", "question": "edge paperwork"},
            )
            status = "corroborated" if len(set(originals)) == 1 else "conflict"
            assert r["status"] == status and r["capture_ids"] == ["C0", "C1"]
            assert r["value"] == (originals[0] if status == "corroborated" else None)


def test_confirmed_conflict_precedes_unresolved_link():
    root = {
        "kind": "observation",
        "id": "A",
        "lot": "P",
        "attribute": "wrap",
        "value": "clear",
        "capture": "c1",
        "text": "wrap record",
    }
    second = root | {"id": "B", "value": "amber", "capture": "c2"}
    relay = {
        "kind": "copy",
        "id": "N",
        "lot": "P",
        "attribute": "wrap",
        "value": "clear",
        "text": "wrap record",
        "parents": ["A", "Z"],
    }
    r = ask(
        build_graph(Index(Register(entries=(root, second, relay)))),
        {"lot": "P", "attribute": "wrap", "question": "wrap"},
    )
    assert (r["status"], r["unresolved_ids"]) == ("conflict", ["Z"])
