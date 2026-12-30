import json

import pytest

from cellledger.cli import main


def test_lookup_from_file(raw, tmp_path, capsys):
    path = tmp_path / "local.json"
    raw["sheet"] = "CustomerArchive"
    path.write_text(json.dumps(raw))
    main(["ask", "Lakeview Orchard check images at the counter", "--sheet", str(path)])
    result = json.loads(capsys.readouterr().out)
    assert result["desk"] == "Holly desk"
    assert result["evidence"]["sheet"] == "CustomerArchive"


def test_bench_command(capsys):
    main(["bench"])
    reports = json.loads(capsys.readouterr().out)
    assert len(reports["both"]["cases"]) == 32


@pytest.mark.parametrize("contents", [None, "{", "{}"])
def test_bad_inputs_exit_two(tmp_path, capsys, contents):
    path = tmp_path / "book.json"
    if contents is not None:
        path.write_text(contents)
    with pytest.raises(SystemExit) as error:
        main(["ask", "question", "--sheet", str(path)])
    assert error.value.code == 2
    assert "Invalid request or worksheet" in capsys.readouterr().err
