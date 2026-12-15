import math
from unittest.mock import Mock

import pytest
from langchain_core.embeddings import Embeddings

from roommatch.domain import Ledger, Report, read
from roommatch.matching import cosine, lexical, semantic, workflow


def decide(scorer, *, room="101", scoped=True, floor=0.55):
    graph = workflow(read(Ledger, "tickets.json"), scorer, floor=floor, scoped=scoped)
    report = Report(site=" willow ", room=room, text="faucet")
    return graph.invoke({"report": report})["result"]


def test_empty_scope_skips_inference():
    scorer = Mock()
    assert decide(scorer, room="203") == {
        "status": "no_open_candidates",
        "ticket": None,
        "ranked": [],
    }
    scorer.assert_not_called()


@pytest.mark.parametrize(
    ("scores", "status", "ticket"),
    [
        ([0.54, 0.0], "low_similarity", None),
        ([0.55, 0.1], "suggest", "F-101"),
        ([0.9, 0.89], "ambiguous", None),
        ([0.8, 0.8], "ambiguous", None),
        ([0.1, 0.95], "suggest", "F-102"),
    ],
)
def test_scope_threshold_margin_and_order(scores, status, ticket):
    scorer = Mock(return_value=scores)
    result = decide(scorer)
    assert result["status"] == status
    assert result["ticket"] == ticket
    assert [t.id for t in scorer.call_args.args[1]] == ["F-101", "F-102"]
    assert result["ranked"] == sorted(
        [{"id": i, "score": v} for i, v in zip(["F-101", "F-102"], scores, strict=True)],
        key=lambda row: (-row["score"], row["id"]),
    )


def test_lexical_empty_tokens_and_repetition():
    t = read(Ledger, "tickets.json").root[0]
    assert lexical(" ??? ", [t.model_copy(update={"text": "!!!"})]) == [0]
    assert lexical("Water water", [t.model_copy(update={"text": "WATER!"})]) == [1]


def test_wrong_vector_count():
    stub = Mock(spec=Embeddings)
    stub.embed_documents.return_value = []
    with pytest.raises(ValueError, match="count"):
        semantic(stub)("a", [])


@pytest.mark.parametrize(
    ("a", "b"), [([], []), ([1, 2], [2]), ([0], [1]), ([math.nan], [1]), ([1], [math.inf])]
)
def test_invalid_vectors(a, b):
    with pytest.raises(ValueError):
        cosine(a, b)


def test_cosine():
    assert cosine([0, 2], [0, -3]) == pytest.approx(-1)
    assert cosine([0, 1], [1, 0]) == 0
