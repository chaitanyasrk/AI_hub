"""Keep set coverage, review workload and mistakes on issued suggestions separate."""

from .model import QUEUES, Corpus, Message, Policy, Router
from .workflow import Decision, build_workflow


def metrics(labeled: list[tuple[str, Decision]]) -> dict:
    total = len(labeled)
    suggestions = [(label, d) for label, d in labeled if d.action == "suggest"]
    wrong = sum(d.queue != label for label, d in suggestions)
    return {
        "tickets": total,
        "top_one_correct": sum(d.top_queue == label for label, d in labeled),
        "set_covered": sum(label in d.candidates for label, d in labeled),
        "candidate_slots": sum(len(d.candidates) for _, d in labeled),
        "suggested": len(suggestions),
        "reviewed": total - len(suggestions),
        "wrong_suggestions": wrong,
        "accuracy_when_suggested": (len(suggestions) - wrong) / len(suggestions)
        if suggestions
        else None,
    }


def evaluate(corpus: Corpus, router: Router, target: int) -> dict:
    results = {}
    for method in ("pooled", "per_queue"):
        policy = Policy(target=target, method=method)
        graph = build_workflow(router, policy)
        channels = {}
        for channel in ("branch", "mobile"):
            labeled = []
            for ticket in corpus.partition(channel):
                decision = graph.invoke({"message": Message(text=ticket.text)})["decision"]
                labeled.append((ticket.queue, decision))
            channels[channel] = {
                "overall": metrics(labeled),
                "by_queue": {q: metrics([row for row in labeled if row[0] == q]) for q in QUEUES},
            }
        results[method] = {
            "cutoffs": {q: v.model_dump() for q, v in router.thresholds(policy).items()},
            "channels": channels,
        }
    return {"target_percent": target, "policies": results}
