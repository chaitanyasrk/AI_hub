from datetime import date

import pytest
from langchain_core.documents import Document

from deskatlas.handbook import Handbook, load_handbook
from deskatlas.search import ParagraphRetriever
from deskatlas.workflow import build_workflow


@pytest.fixture(scope="module")
def graph():
    return build_workflow(load_handbook())


# The first phrase identifies the base instruction, the second its exception.
# Both are required to judge a returned evidence packet complete.
@pytest.mark.parametrize(
    "campus,as_of,question,source,required",
    [
        (
            "cedar",
            "2026-12-11",
            "Where do I collect visitor badges after 17:00?",
            "cedar/visitor-badges@2026-11-01",
            ("north reception", "east entrance"),
        ),
        (
            "cedar",
            "2026-10-31",
            "Where do I collect visitor badges?",
            "cedar/visitor-badges@2026-01-01",
            ("south lobby", "south entrance"),
        ),
        (
            "cedar",
            "2026-11-01",
            "How do I reach the evening host?",
            "cedar/visitor-badges@2026-11-01",
            ("north reception", "east entrance"),
        ),
        (
            "maple",
            "2026-12-11",
            "Where do I collect visitor badges on weekends?",
            "maple/visitor-badges@2026-01-01",
            ("garden entrance", "welcome kiosk"),
        ),
        (
            "cedar",
            "2026-12-11",
            "Where are prepared records envelopes?",
            "cedar/records-pickup@2026-01-01",
            ("archive desk", "counter three"),
        ),
        (
            "cedar",
            "2026-12-11",
            "Who handles interpreter bookings?",
            "cedar/interpreter-booking@2026-01-01",
            ("language services desk", "language coordinator"),
        ),
    ],
)
def test_evidence_completeness(graph, campus, as_of, question, source, required):
    result = graph.invoke(
        {"campus": campus, "as_of": date.fromisoformat(as_of), "question": question}
    )["result"]
    assert result["status"] == "found"
    assert result["source"] == source
    assert result["title"]
    expanded = " ".join(result["evidence"])
    child = result["evidence"][result["matched_paragraph"] - 1]
    assert all(phrase in expanded for phrase in required)
    assert not all(phrase in child for phrase in required)


@pytest.mark.parametrize(
    "campus,as_of,question,status",
    [
        ("cedar", "2026-12-11", "desk", "ambiguous"),
        ("missing", "2026-12-11", "visitor badges", "no_evidence"),
        ("cedar", "2025-12-31", "visitor badges", "no_evidence"),
        ("cedar", "2026-12-11", "parking permit", "no_evidence"),
        ("cedar", "2026-12-11", "", "no_evidence"),
        ("cedar", "2026-12-11", "Where do I?", "no_evidence"),
        (
            "cedar",
            "2026-12-11",
            "desk telescope asteroid nebula compass satellite galaxy aurora",
            "no_evidence",
        ),
    ],
)
def test_abstains(graph, campus, as_of, question, status):
    result = graph.invoke(
        {"campus": campus, "as_of": date.fromisoformat(as_of), "question": question}
    )["result"]
    assert result == {
        "status": status,
        "source": None,
        "title": None,
        "matched_paragraph": None,
        "evidence": [],
    }


def test_identical_paragraphs_in_one_section_are_one_candidate():
    section = (
        load_handbook()
        .sections[0]
        .model_copy(update={"paragraphs": ("Badge counter", "Badge counter")})
    )
    graph = build_workflow(Handbook(sections=[section]))
    result = graph.invoke(
        {"campus": "cedar", "as_of": section.effective, "question": "Badge counter"}
    )["result"]
    assert result["matched_paragraph"] == 1
    assert result["source"] == section.source


def test_retrieval_ties_do_not_depend_on_input_order():
    docs = [
        Document(page_content="badge counter", metadata={"source": key, "paragraph": n})
        for key, n in [("z", 1), ("a", 2), ("a", 1)]
    ]
    ranked = ParagraphRetriever(documents=docs).invoke("BADGE")
    assert [(doc.metadata["source"], doc.metadata["paragraph"]) for doc in ranked] == [
        ("a", 1),
        ("a", 2),
        ("z", 1),
    ]
