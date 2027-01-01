import json
from fractions import Fraction

import pytest
from pydantic import ValidationError

from cartcoalition.cli import main
from cartcoalition.models import Book, load_book


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b.update(factors=[]),
        lambda b: b.update(factors=["volume", "volume", "term"]),
        lambda b: b["scenarios"].pop(),
        lambda b: b["scenarios"].append(b["scenarios"][0]),
        lambda b: b["scenarios"][2].update(active=["volume"]),
        lambda b: b["scenarios"][0].update(active=["volume", "volume"]),
        lambda b: b["scenarios"][0].update(active=["invalid"]),
        lambda b: b["scenarios"][1].update(receipt=b["scenarios"][0]["receipt"]),
        lambda b: b["scenarios"].__setitem__(0, {"active": [], "lower_cents": 2, "upper_cents": 3}),
        lambda b: b["scenarios"][3].update(lower_cents=93001),
        lambda b: b["scenarios"][3].update(receipt="unobserved"),
        lambda b: b["scenarios"][1].update(net_cents=True),
        lambda b: b["scenarios"][1].update(net_cents=-100),
        lambda b: b["scenarios"][1].update(net_cents=1.1),
        lambda b: b["scenarios"][1].update(misc="extra"),
    ],
)
def test_invalid_book(change):
    raw = load_book().model_dump(mode="json")
    change(raw)
    with pytest.raises(ValidationError):
        Book.model_validate(raw)


def test_example_and_external_book(tmp_path, capsys):
    main(["example", "--complete"])
    path = tmp_path / "book.json"
    path.write_text(capsys.readouterr().out)
    main(["audit", "--book", str(path)])
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "identified" and report["net_change_cents"] == -11000


def test_cli_default_partial(capsys):
    main(["audit"])
    assert json.loads(capsys.readouterr().out)["status"] == "bounded"


@pytest.mark.parametrize("contents", [None, "{", "{}"])
def test_cli_failure(tmp_path, capsys, contents):
    path = tmp_path / "broken.json"
    if contents is not None:
        path.write_text(contents)
    with pytest.raises(SystemExit) as error:
        main(["audit", "--book", str(path)])
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out and captured.err


def test_benchmark_replays_actual_prices(capsys):
    main(["bench"])
    report = json.loads(capsys.readouterr().out)
    assert (report["cases"], report["factor_checks"], report["cases_covering_truth"]) == (
        41,
        123,
        41,
    )
    assert len({tuple(tuple(s) for s in row["hidden"]) for row in report["records"]}) == 41
    assert report["strictly_narrower_cases"] == 15
    assert report["mean_total_width_after_one_replay_cents"] == {
        "fixed": 3991.87,
        "adaptive": 3317.07,
    }
    assert report["mean_factor_error_cents"] == {"ridge": 914.6, "midpoint": 372.63}
    assert all(
        Fraction(row["adaptive_width"]) <= Fraction(row["fixed_width"]) for row in report["records"]
    )
