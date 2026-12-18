import operator
from collections import defaultdict
from datetime import date
from typing import Annotated, TypedDict

from langchain.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from .models import Archive, Inquiry, Mode
from .retrieval import FlatSearch, Index, resolve


class Request(TypedDict):
    question: str
    transactions: tuple[str, ...]


class State(Request, total=False):
    index: Index
    rows: Annotated[list[dict], operator.add]
    memo: dict


class Work(TypedDict):
    transaction: str
    index: Index


def evidence_tool(archive: Archive, account: str, as_of: date, mode: Mode = "linked"):
    scoped = tuple(
        doc for doc in archive.documents if doc.account == account and doc.available_on <= as_of
    )

    sources = {doc.id: doc for doc in scoped}

    def prepare(state: State):
        records = scoped
        if mode != "linked":
            query = " ".join([state["question"], *state["transactions"]])
            per_transaction = 4 if mode == "flat_wide" else 2
            retriever = FlatSearch(
                records=scoped, limit=per_transaction * len(state["transactions"])
            )
            selected = {doc.id for doc in retriever.invoke(query)}
            records = tuple(doc for doc in scoped if doc.id in selected)
        return {"index": Index(records)}

    def dispatch(state: State):
        return [
            Send("trace", {"transaction": tx, "index": state["index"]})
            for tx in state["transactions"]
        ]

    def trace(job: Work):
        return {"rows": [resolve(job["transaction"], job["index"])]}

    def assemble(state: State):
        by_tx = {row["transaction"]: row for row in state["rows"]}
        rows = [by_tx[tx] for tx in state["transactions"]]
        references = defaultdict(list)
        for row in rows:
            if "invoice" in row:
                references[(row["merchant"], row["invoice"])].append(row["transaction"])
        shared = [
            {"merchant": merchant, "invoice": invoice, "transactions": txs}
            for (merchant, invoice), txs in references.items()
            if len(txs) > 1
        ]
        complete = not shared and all(row["state"] == "paired" for row in rows)
        citations = sorted({source for row in rows for source in row["citations"]})
        excerpts = {
            source: sources[source].model_dump(mode="json", exclude={"id", "account"})
            for source in citations
        }
        return {
            "memo": {
                "sources": excerpts,
                "status": "evidence_complete" if complete else "needs_review",
                "rows": rows,
                "shared_references": shared,
            }
        }

    graph = StateGraph(State, input_schema=Request)
    graph.add_node("prepare", prepare)
    graph.add_node("trace", trace)
    graph.add_node("assemble", assemble)
    graph.add_edge(START, "prepare")
    graph.add_conditional_edges("prepare", dispatch, ["trace"])
    graph.add_edge("trace", "assemble")
    graph.add_edge("assemble", END)
    app = graph.compile()

    @tool(args_schema=Inquiry)
    def collect_evidence(question: str, transactions: tuple[str, ...]) -> dict:
        """Assemble cited evidence for disputed transaction references within the selected account and cutoff."""
        return app.invoke({"question": question, "transactions": transactions})["memo"]

    return collect_evidence
