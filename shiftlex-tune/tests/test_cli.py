import json

import pytest

from shiftlex.cli import main


def test_default_evaluation(capsys):
    assert main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert "queue" not in report
    assert report["selected"] == "candidate"
    assert len(report["scores"]["target_eval"]["candidate"]["cases"]) == 12


def test_cli_routes_unfamiliar_note_for_review(capsys):
    assert main(["--note", "..."]) == 0
    assert json.loads(capsys.readouterr().out)["queue"] == "review"


@pytest.mark.parametrize("data", [None, "{", "[]"])
def test_cli_invalid_corpus(tmp_path, capsys, data):
    path = tmp_path / "bad.json"
    if data is not None:
        path.write_text(data)
    with pytest.raises(SystemExit) as caught:
        main(["--corpus", str(path)])
    assert caught.value.code == 2
    assert "Cannot load corpus" in capsys.readouterr().err
