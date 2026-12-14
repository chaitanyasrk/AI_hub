import pytest

from clausepath.catalog import Catalog, Suite, load
from clausepath.retrieval import build_graph


@pytest.fixture(scope="session")
def book():
    return load(Catalog, "catalog.json", None)


@pytest.fixture(scope="session")
def suite():
    return load(Suite, "cases.json", None)


@pytest.fixture(scope="session")
def graph(book):
    return build_graph(book)
