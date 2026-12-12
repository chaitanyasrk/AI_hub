import json

import pytest

from tierrelay.cli import main


def test_demo(capsys):
    assert main(["demo"]) == 0
    assert json.loads(capsys.readouterr().out)["cents"]["total_change"] == 28000


def test_unknown_sku(capsys):
    assert main(["demo", "--sku", "OTHER"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "status": "unknown_sku",
        "sku": "OTHER",
        "before": 8,
        "after": 12,
    }


@pytest.mark.parametrize(
    "argv", [["ask", "--before", "0"], ["demo", "--port", "65536"], ["serve", "--port", "0"]]
)
def test_bad_arguments(argv):
    with pytest.raises(SystemExit) as error:
        main(argv)
    assert error.value.code == 2


def test_start_server_on_loopback(monkeypatch):
    seen = {}
    monkeypatch.setattr("tierrelay.cli.uvicorn.run", lambda app, **kw: seen.update(kw))
    assert main(["serve", "--port", "9234"]) == 0
    assert seen == {"host": "127.0.0.1", "port": 9234}


def test_ask_mode_can_decline_without_network(capsys):
    assert main(["ask", "--question", "submit quote for approval"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "unsupported"
