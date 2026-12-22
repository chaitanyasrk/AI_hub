import json

import pytest

from queuecover import cli


def test_route(capsys):
    assert cli.main(["route", "new card courier says rto", "--method", "per_queue"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["queue"] == "card_delivery"
    assert result["policy"] == {"method": "per_queue", "target": 80}


@pytest.mark.parametrize("args", [["route", "  "], ["bench", "--target", "110"]])
def test_invalid_input(capsys, args):
    assert cli.main(args) == 2
    out = capsys.readouterr()
    assert not out.out and "validation error" in out.err


def test_job_uses_same_defaults_as_cli(capsys):
    cli.job()
    job_report = json.loads(capsys.readouterr().out)
    assert cli.main(["bench"]) == 0
    assert json.loads(capsys.readouterr().out) == job_report


def test_alternate_target(capsys):
    assert cli.main(["bench", "--target", "99"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["policies"]["per_queue"]["channels"]["branch"]["overall"]["suggested"] == 0
