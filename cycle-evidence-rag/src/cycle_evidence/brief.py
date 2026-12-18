"""An extractive handoff note made from the verified rows and original source text."""

DESCRIPTIONS = {
    "paired": "Posting and invoice agree",
    "missing_posting": "Posting absent from retrieved evidence",
    "missing_reference": "Posting lacks a merchant invoice reference",
    "missing_invoice": "Referenced invoice absent from retrieved evidence",
    "conflicting_postings": "Posting records disagree",
    "conflicting_invoices": "Invoice records disagree",
    "terms_differ": "Posting and invoice disagree on amount or currency",
}


def render(memo: dict) -> str:
    title = "Evidence complete" if memo["status"] == "evidence_complete" else "Needs review"
    lines = [title, ""]
    for row in memo["rows"]:
        description = DESCRIPTIONS[row["state"]]
        if row["state"] == "paired":
            description += f" at {row['amount_minor']} minor units ({row['currency']})"
        citations = " ".join(f"[{key}]" for key in row["citations"])
        lines.append(f"{row['transaction']} — {description}. {citations}".rstrip())
    for link in memo["shared_references"]:
        transactions = ", ".join(link["transactions"])
        lines.append(f"{link['merchant']} invoice {link['invoice']} is shared by {transactions}.")
    if memo["sources"]:
        lines.extend(["", "Source excerpts"])
        lines.extend(f"[{key}] {doc['text']}" for key, doc in memo["sources"].items())
    return "\n".join(lines)
