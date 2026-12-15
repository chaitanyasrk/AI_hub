"""The replay backend only recognizes the exact released fixture texts."""

import json

from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings

from .domain import resource_bytes

MODEL = "all-minilm:22m"
BASE_URL = "http://127.0.0.1:11434"


class ReplayEmbeddings(Embeddings):
    def __init__(self):
        capture = json.loads(resource_bytes("capture.json"))
        self.vectors = capture["vectors"]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        try:
            return [self.vectors[t] for t in texts]
        except KeyError as exc:
            raise ValueError(
                "Replay covers fixture text only. Use the live backend for new text."
            ) from exc

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def provider(backend: str) -> Embeddings:
    if backend == "replay":
        return ReplayEmbeddings()
    if backend != "live":
        raise ValueError("Expected replay or live")
    return OllamaEmbeddings(
        model=MODEL, base_url=BASE_URL, client_kwargs={"trust_env": False, "timeout": 60}
    )
