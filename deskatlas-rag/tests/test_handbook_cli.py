import json
from datetime import date

import pytest
from pydantic import ValidationError

from deskatlas.cli import main
from deskatlas.handbook import Handbook, Section, load_handbook


def test_version_selection_ignores_storage_order():
    book = Handbook(sections=list(reversed(load_handbook().sections)))
    selected = book.active("cedar", date(2026, 11, 1))
    assert sorted(selected) == [
        "cedar/interpreter-booking@2026-01-01",
        "cedar/records-pickup@2026-01-01",
        "cedar/visitor-badges@2026-11-01",
    ]


def test_duplicate_revision_rejected():
    section = load_handbook().sections[0]
    with pytest.raises(ValidationError, match="Duplicate"):
        Handbook(sections=[section, section])


@pytest.mark.parametrize(
    "field,value",
    [
        ("policy", "../outside"),
        ("effective", "bad"),
        ("title", " "),
        ("paragraphs", []),
        ("paragraphs", [" "]),
        ("unknown", "value"),
    ],
)
def test_invalid_section(field, value):
    entry = load_handbook().sections[0].model_dump()
    with pytest.raises(ValidationError):
        Section.model_validate({**entry, field: value})


def test_custom_handbook_from_cli(tmp_path, capsys):
    path = tmp_path / "book.json"
    path.write_text('{"sections":[]}')
    assert (
        main(["--campus", "west", "--as-of", "2026-12-11", "--handbook", str(path), "Where?"]) == 0
    )
    assert json.loads(capsys.readouterr().out)["status"] == "no_evidence"


def test_default_cli(capsys):
    assert main(["--campus", "maple", "--as-of", "2026-12-11", "visitor badges"]) == 0
    assert json.loads(capsys.readouterr().out)["source"] == "maple/visitor-badges@2026-01-01"


@pytest.mark.parametrize("contents", [None, "{"])
def test_invalid_handbook_cli(tmp_path, capsys, contents):
    path = tmp_path / "book.json"
    if contents is not None:
        path.write_text(contents)
    with pytest.raises(SystemExit) as error:
        main(["--campus", "test", "--as-of", "2026-12-11", "--handbook", str(path), "visitor"])
    assert error.value.code == 2
    assert "Invalid handbook" in capsys.readouterr().err


def test_invalid_date_cli():
    with pytest.raises(SystemExit) as error:
        main(["--campus", "maple", "--as-of", "2026-02-31", "visitor"])
    assert error.value.code == 2
