"""Generate a candidate using a local, OpenAI-compatible structured-output endpoint."""

import httpx
from langchain_core.prompts import ChatPromptTemplate

from .ledger import Draft, Session, replay, transcript

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            (
                "Summarize a clinic scheduling handoff. Each visit needs its latest booked time "
                "or a cancelled fact with a null slot. Include an additional offered fact only for a "
                "still-open offer. A new offer supersedes an old offer. Only a confirmation changes the "
                "booked time. Cite the event that established each fact: a confirmation is its own receipt. "
                "Withdrawal clears an offer; cancellation clears all earlier facts for that visit. "
                "Return JSON with a facts array; each fact contains visit, status, slot and source."
            ),
        ),
        ("human", "{conversation}"),
    ]
)


def generate(session: Session, model: str, port: int) -> str:
    replay(session)
    system, user = PROMPT.format_messages(conversation=transcript(session))
    request = {
        "model": model,
        "temperature": 0,
        "seed": 23,
        "max_tokens": 600,
        "messages": [
            {"role": "system", "content": system.content},
            {"role": "user", "content": user.content},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "clinic_handoff",
                "strict": True,
                "schema": Draft.model_json_schema(),
            },
        },
    }
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False) as client:
        response = client.post("/v1/chat/completions", json=request)
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise TypeError("local model returned no text")
    return content
