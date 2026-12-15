import json

import pytest
from langchain_ollama import OllamaEmbeddings

from roommatch.cli import main
from roommatch.domain import resource_bytes
from roommatch.embeddings import BASE_URL, MODEL, provider

FAUCET = "The faucet keeps dripping after both taps are turned off."


def test_embedders():
    live = provider("live")
    assert isinstance(live, OllamaEmbeddings)
    assert (live.model, live.base_url) == (MODEL, BASE_URL)
    replay = provider("replay")
    assert len(replay.embed_query(FAUCET)) == 384
    with pytest.raises(ValueError, match="fixture text only"):
        replay.embed_query("Unseen paraphrase")
    with pytest.raises(ValueError, match="Expected replay or live"):
        provider("other")


def test_capture_provenance_and_completeness():
    capture = json.loads(resource_bytes("capture.json"))
    reports = [
        row for name in ("tickets.json", "cases.json") for row in json.loads(resource_bytes(name))
    ]
    assert capture["model"] == MODEL
    assert capture["ollama_version"] == "0.40.22"
    assert capture["digest"] == "1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef"
    assert set(capture["vectors"]) == {row["text"] for row in reports}
    assert {len(v) for v in capture["vectors"].values()} == {384}


def test_benchmark_and_observed_errors(capsys):
    assert main(["bench"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["backend"] == "replay"
    modes = data["modes"]
    metrics = [
        "correct_suggestions",
        "wrong_suggestions",
        "missed_duplicates",
        "correct_abstentions",
    ]
    assert {k: tuple(m[p] for p in metrics) for k, m in modes.items()} == {
        "lexical_room": (2, 0, 7, 5),
        "semantic_all_rooms": (5, 3, 4, 2),
        "semantic_room": (8, 1, 1, 4),
    }
    scoped = {row["case"]: row for row in modes["semantic_room"]["cases"]}
    assert len(scoped) == 14
    assert scoped["Q-06"]["status"] == "low_similarity"
    assert scoped["Q-14"]["predicted"] == "F-108"
    assert scoped["Q-11"]["predicted"] is None


def test_match_and_missing_file(capsys, tmp_path):
    assert main(["match", "--site", "Willow", "--room", "102", "--backend", "replay", FAUCET]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ticket"] == "F-103"
    assert data["ranked"] == [{"id": "F-103", "score": 1.0}]
    with pytest.raises(SystemExit) as exc:
        main(["bench", "--cases", str(tmp_path / "missing.json")])
    assert exc.value.code == 2
    assert "missing.json" in capsys.readouterr().err
