from collections import Counter
from typing import Literal

from pydantic import TypeAdapter

from .memory import Snapshot
from .models import Code, Cue, Ledger, Policy, Record, Revision, Settings, fixture
from .workflow import pickup_tool

WIDTHS = (8, 32, 64)
SEEDS = (7, 23, 41, 73, 101)


class Probe(Record):
    name: str
    site: Code
    at: Revision
    cue: Cue
    expected_shelf: Code | None
    group: Literal["initial", "unchanged", "moved", "released", "unseen"]


def measure(ledger: Ledger, probes: list[Probe], width: int, seed: int, policy: Policy) -> dict:
    tools = {}
    counts = Counter(
        active=0,
        absent=0,
        moved=0,
        raw_correct=0,
        moved_correct=0,
        qualified_absent=0,
        qualified_wrong_active=0,
        issued_correct=0,
        wrong_issued=0,
    )
    for probe in probes:
        cutoff = (probe.site, probe.at)
        if cutoff not in tools:
            settings = Settings(site=probe.site, at=probe.at, width=width, seed=seed, policy=policy)
            tools[cutoff] = pickup_tool(Snapshot(ledger, settings))
        answer = tools[cutoff].invoke({"cue": probe.cue})
        prediction = answer["memory"]
        expected = probe.expected_shelf
        if expected is None:
            counts["absent"] += 1
            counts["qualified_absent"] += prediction["qualified"]
        else:
            correct = prediction["candidate"] == expected
            counts["active"] += 1
            counts["raw_correct"] += correct
            counts["qualified_wrong_active"] += int(prediction["qualified"] and not correct)
            if probe.group == "moved":
                counts["moved"] += 1
                counts["moved_correct"] += correct
        if answer["shelf"] is not None:
            counts["issued_correct"] += answer["shelf"] == expected
            counts["wrong_issued"] += answer["shelf"] != expected
    return dict(counts)


def benchmark() -> dict:
    ledger = Ledger.model_validate_json(fixture("ledger.json"))
    probes = TypeAdapter(list[Probe]).validate_json(fixture("probes.json"))
    exact_correct = 0
    for probe in probes:
        matches = [
            e
            for e in ledger.events
            if e.site == probe.site and e.cue == probe.cue and e.revision <= probe.at
        ]
        last = max(matches, key=lambda e: e.revision, default=None)
        exact_correct += (last.shelf if last is not None else None) == probe.expected_shelf
    settings = []
    for width in WIDTHS:
        for policy in ("append", "edit"):
            trials = []
            totals = Counter()
            for seed in SEEDS:
                counts = measure(ledger, probes, width, seed, policy)
                trials.append({"seed": seed, **counts})
                totals.update(counts)
            settings.append(
                {"width": width, "policy": policy, "totals": dict(totals), "trials": trials}
            )
    return {"unique_probes": len(probes), "exact_ledger_correct": exact_correct, "runs": settings}
