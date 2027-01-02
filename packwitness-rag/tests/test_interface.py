import json

import pytest
from pydantic import ValidationError

from packwitness.cli import main
from packwitness.models import Query, Register, load_register


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d["entries"].clear(),
        lambda d: d["entries"].append(d["entries"][0]),
        lambda d: d["entries"][0].update(capture=""),
        lambda d: d["entries"][0].update(kind="untyped"),
        lambda d: d["entries"][0].update(text=" "),
        lambda d: d["entries"][0].update(extra="unknown"),
        lambda d: d["entries"][2].update(parents=[]),
        lambda d: d["entries"][2].update(parents=["O17-L", "O17-L"]),
        lambda d: d["entries"][2].update(parents=["N17-A"]),
        lambda d: d["entries"][2].update(parents=["N17-C"]),
        lambda d: d["entries"][2].update(parents=["O18"]),
        lambda d: d["entries"][2].update(parents=["O17-W"]),
    ],
)
def test_bad_register(mutation):
    raw = load_register().model_dump(mode="json")
    mutation(raw)
    with pytest.raises(ValidationError):
        Register.model_validate(raw)


@pytest.mark.parametrize(
    "update",
    [
        {"k": 0},
        {"k": 33},
        {"k": True},
        {"question": " "},
        {"attribute": "WRAP"},
        {"question": "x" * 601},
    ],
)
def test_invalid_queries(update):
    with pytest.raises(ValidationError):
        Query.model_validate({"lot": "P", "attribute": "wrap", "question": "wrap"} | update)


def test_example_and_custom_file(tmp_path, capsys):
    main(["example"])
    raw = json.loads(capsys.readouterr().out)
    raw["entries"] = [e for e in raw["entries"] if e["id"] != "O17-R"]
    file = tmp_path / "export.json"
    file.write_text(json.dumps(raw))
    main(["ask", "PK17", "corner", "pallet closeout", "--register", str(file)])
    r = json.loads(capsys.readouterr().out)
    assert r["value"] == "kraft" and r["status"] == "single_source"
    assert r["capture_ids"] == ["CAM-17"]


@pytest.mark.parametrize("content", [None, "{", "{}"])
def test_bad_cli_files(tmp_path, capsys, content):
    file = tmp_path / "bad.json"
    if content is not None:
        file.write_text(content)
    with pytest.raises(SystemExit) as e:
        main(["ask", "P", "wrap", "which record", "--register", str(file)])
    assert e.value.code == 2
    out = capsys.readouterr()
    assert out.err and not out.out


def test_benchmark_scores_and_work(graph, capsys):
    main(["bench"])
    r = json.loads(capsys.readouterr().out)
    assert {m: (v["correct"], v["false_corroborations"], v["cases"]) for m, v in r.items()} == {
        "flat": (9, 11, 23),
        "trace": (20, 0, 23),
        "register": (23, 0, 23),
    }
    assert {m: sum(c["examined_count"] for c in v["details"]) for m, v in r.items()} == {
        "flat": 52,
        "trace": 59,
        "register": 62,
    }
    for mode, numerator in [("flat", 21), ("trace", 24), ("register", 27)]:
        assert r[mode]["capture_recall"] == pytest.approx(numerator / 27)
