import json

import pytest

from clausepath.cli import main


def test_search_outputs_citable_source_text(capsys):
    assert main(["search", "branch appointment booking with language support"]) == 0
    rows = json.loads(capsys.readouterr().out)["evidence"]
    assert [r["id"] for r in rows] == ["VISIT", "ANN-C"]
    assert "reservation code" in rows[1]["body"]


def test_external_catalog_and_suite(tmp_path, capsys):
    book = tmp_path / "catalog.json"
    book.write_text('{"cards":[{"id":"ONE","title":"Appointments","body":"Book tomorrow."}]}')
    suite = tmp_path / "suite.json"
    suite.write_text('{"cases":[{"id":"TEST","question":"appointments","reference":["ONE"]}]}')
    assert main(["bench", "--catalog", str(book), "--suite", str(suite)]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["modes"]["matched-links"]["precision"] == 1


@pytest.mark.parametrize("data", [None, "{", "{}"])
def test_invalid_file_is_a_cli_error(tmp_path, data, capsys):
    path = tmp_path / "bad.json"
    if data is not None:
        path.write_text(data)
    with pytest.raises(SystemExit) as exc:
        main(["search", "example", "--catalog", str(path)])
    assert exc.value.code == 2
    assert "ClausePath" in capsys.readouterr().err
