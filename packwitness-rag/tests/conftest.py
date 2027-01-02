import pytest

from packwitness.models import load_register
from packwitness.retrieval import Index
from packwitness.workflow import build_graph


@pytest.fixture(scope="session")
def index():
    return Index(load_register())


@pytest.fixture(scope="session")
def graph(index):
    return build_graph(index)
