import json

import pytest

from lotholdout.cli import main


def test_packaged_demo(capsys):
    main([])
    output = json.loads(capsys.readouterr().out)
    assert output["evaluated_lots"] == 16
    assert output["evaluation_unit"] == "first frame of each new lot"


def test_custom_snapshot(raw, tmp_path, capsys):
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(raw))
    main(["--input", str(path)])
    output = json.loads(capsys.readouterr().out)
    assert output["policies"]["as_of_cutoff"]["correct"] == 1
    assert output["evaluated_lots"] == 2


@pytest.mark.parametrize("contents", [None, "{", "{}", "[]"])
def test_cli_bad_inputs(tmp_path, contents, capsys):
    path = tmp_path / "snapshot.json"
    if contents is not None:
        path.write_text(contents)
    with pytest.raises(SystemExit) as caught:
        main(["--input", str(path)])
    assert caught.value.code == 2
    text = capsys.readouterr()
    assert "Invalid input:" in text.err
    assert text.out == ""
