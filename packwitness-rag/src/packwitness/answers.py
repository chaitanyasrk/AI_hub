"""Short cited answers and a check of transcription against reachable original values."""

from graphlib import TopologicalSorter

from .models import Copy, Query
from .retrieval import Index


def answer(query: Query, status: str, groups: dict[str, set[str]], missing: list[str]) -> str:
    scope = f"{query.attribute} on lot {query.lot}"
    evidence = " and ".join(
        f"{value} [{', '.join(sorted(ids))}]" for value, ids in sorted(groups.items())
    )
    if status == "conflict":
        return f"Records disagree about {scope}. The cited values are {evidence}."
    if status == "open_lineage":
        return (
            f"Verification is pending for {scope}. Missing source IDs include {', '.join(missing)}."
        )
    if status == "no_evidence":
        return f"No evidence was found for {scope} in the examined records."
    if status == "single_source":
        return f"One source supports {evidence} for {scope}."
    return f"Multiple sources support {evidence} for {scope}."


def transcription_changes(index: Index, examined: list[str]) -> list[dict]:
    order = TopologicalSorter()
    for doc_id in examined:
        doc = index.entries[doc_id]
        parents = doc.parents if isinstance(doc, Copy) else ()
        order.add(doc_id, *parents)
    origins: dict[str, set[str | None]] = {}
    changes = []
    for doc_id in order.static_order():
        doc = index.entries.get(doc_id)
        if doc is None:
            origins[doc_id] = {None}
        elif isinstance(doc, Copy):
            values = set().union(*(origins[parent] for parent in doc.parents))
            origins[doc_id] = values
            if None not in values and doc.value not in values:
                changes.append(
                    {"document": doc_id, "reported": doc.value, "original_values": sorted(values)}
                )
        else:
            origins[doc_id] = {doc.value}
    return sorted(changes, key=lambda change: change["document"])
