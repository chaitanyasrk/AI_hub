import json

import pytest

from chronocard import cli


def test_cli_quotes_the_published_source(capsys):
    assert (
        cli.main(
            [
                "ask",
                "Which label card?",
                "--line",
                "PACK-1",
                "--event",
                "2026-12-10T09:30:00Z",
                "--as-of",
                "2026-12-13T10:00:00Z",
            ]
        )
        == 0
    )
    answer = json.loads(capsys.readouterr().out)
    assert answer["passage"]["text"] == "The changeover log uses label card LC-14."
    assert answer["edition"] == "LC-R2"


def test_cli_invalid_date(capsys):
    assert (
        cli.main(
            [
                "ask",
                "Which label card?",
                "--line",
                "PACK-1",
                "--event",
                "yesterday",
                "--as-of",
                "2026-12-13T10:00:00Z",
            ]
        )
        == 2
    )
    captured = capsys.readouterr()
    assert not captured.out and "event" in captured.err


def test_cli_requires_cutoff():
    with pytest.raises(SystemExit) as exc:
        cli.main(
            ["ask", "Which label card?", "--line", "PACK-1", "--event", "2026-12-10T09:30:00Z"]
        )
    assert exc.value.code == 2


def test_benchmark_reproduces_expected_errors(capsys):
    assert cli.main(["bench"]) == 0
    data = json.loads(capsys.readouterr().out)
    for mode, exact, future, outside in [
        ("publication_only", 17, 0, 7),
        ("event_only", 12, 12, 0),
        ("both_clocks", 24, 0, 0),
    ]:
        result = data[mode]
        assert (
            result["exact"],
            result["cases"],
            result["future_editions"],
            result["outside_period"],
        ) == (exact, 24, future, outside)
        assert len(set(result["failed_cases"])) == 24 - exact
