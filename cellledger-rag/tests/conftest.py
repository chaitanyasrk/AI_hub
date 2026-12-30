import json
from importlib.resources import files

import pytest

from cellledger.sheet import load_sheet
from cellledger.workflow import build_graph


@pytest.fixture
def raw():
    return json.loads(files("cellledger").joinpath("data", "routing.json").read_text())


@pytest.fixture(scope="session")
def graph():
    return build_graph(load_sheet())
