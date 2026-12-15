"""Print embeddings for the bundled fictional texts using the local Ollama runtime."""

import json

import httpx

from roommatch.domain import Ledger, Suite, read
from roommatch.embeddings import BASE_URL, MODEL, provider


def main():
    ledger = read(Ledger, "tickets.json")
    suite = read(Suite, "cases.json")
    suite.check(ledger)
    texts = sorted({item.text for item in (*ledger.root, *suite.root)})
    with httpx.Client(base_url=BASE_URL, timeout=10, trust_env=False) as client:
        tags = client.get("/api/tags").raise_for_status().json()["models"]
        digest = {entry["name"]: entry["digest"] for entry in tags}.get(MODEL)
        if digest is None:
            raise SystemExit(f"Install the local model with: ollama pull {MODEL}")
        version = client.get("/api/version").raise_for_status().json()["version"]
    vectors = provider("live").embed_documents(texts)
    payload = {
        "model": MODEL,
        "digest": digest,
        "ollama_version": version,
        "vectors": dict(zip(texts, vectors, strict=True)),
    }
    print(json.dumps(payload, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
