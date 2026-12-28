"""Generate a proposal or an intent at a loopback structured-output chat endpoint."""

import json
from typing import Literal

import httpx
from langchain_core.prompts import ChatPromptTemplate

from .pricing import Intent, Proposal, Scenario

Mode = Literal["direct", "delegate"]
DIRECT = """Act as a quote pricing assistant. Return the requested line discounts in integer cents.
Use each line's pre-discount net cents as its weight. Protected lines receive zero. No line may
fall below its floor. If total capacity is insufficient return status insufficient_capacity
and an empty lines array. Otherwise allocate proportionally, cap binding lines and redistribute
their excess proportionally among remaining lines. Round down and distribute remaining cents
by largest fractional remainder, breaking ties by ascending line ID. Return status allocated
and every line exactly once, including zero amounts. Return only the JSON object."""
DELEGATE = """Extract the total requested discount in integer cents and the line IDs the user
explicitly wants kept unchanged. Return JSON with header_cents and protected. Use an empty
protected array if the user has not protected any lines. The pricing tool handles all arithmetic."""


def generate(scenario: Scenario, mode: Mode, model: str, port: int) -> str:
    system = DIRECT if mode == "direct" else DELEGATE
    schema = Proposal.model_json_schema() if mode == "direct" else Intent.model_json_schema()
    prompt = ChatPromptTemplate.from_messages(
        [("system", system), ("human", "Quote: {quote}\nRequest: {request}")]
    )
    instruction, user = prompt.format_messages(
        quote=scenario.quote.model_dump_json(), request=scenario.request
    )
    payload = {
        "model": model,
        "temperature": 0,
        "seed": 28,
        "max_tokens": 256,
        "messages": [
            {"role": "system", "content": instruction.content},
            {"role": "user", "content": user.content},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "allocation" if mode == "direct" else "intent",
                "strict": True,
                "schema": schema,
            },
        },
    }
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=120, trust_env=False) as client:
        response = client.post("/v1/chat/completions", json=payload)
        response.raise_for_status()
        try:
            raw = response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError("local inference returned an invalid envelope") from exc
    if not isinstance(raw, str):
        raise TypeError("local inference returned no text")
    return raw
