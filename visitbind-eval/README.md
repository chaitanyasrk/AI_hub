# VisitBind Eval

A clinic handoff says visit A is booked for 11:00 and visit B for 10:00. The booking receipts say the reverse. Both summaries contain exactly the same words, times and receipt IDs. VisitBind checks which details belong together before releasing a readable handoff.

![Two booked times are exchanged while a third, offered time stays correct.](docs/time-swap.svg)

This Python project uses LangChain, LangGraph and a custom DeepEval metric. It works with fictional scheduling records for one clinic-local day. Source conversations are annotated event sequences. The local model sees a text rendering of the events and returns a structured draft. The evaluator can also check drafts produced elsewhere. It only reads the records and prints a report.

## Reproduce the swapped-time case

From this directory, use Python 3.12 and uv.

```bash
uv sync --locked
uv run --locked visitbind case correct
uv run --locked visitbind case swapped-times
uv run --locked visitbind bench
```

The first command releases this handoff:

```text
A booked 10:00 [R1]
B booked 11:00 [B2]
B offered 14:30 [O2]
```

The second exits with status 1 and returns `handoff: null`. It identifies both omitted facts and both unsupported replacements. The unchanged offer is still credited. The benchmark replays all examples offline, including the model captures.

| Score on the swapped draft | Result | What it measures |
| --- | ---: | --- |
| Token F1 | 1.00 | Matching tokens across the entire draft |
| Fact F1 | 0.33 | Matching visit, status and time together |
| Evidence F1 | 0.33 | Matching visit, status, time and source event together |

## Which evidence counts?

A booking requires a receipt. An offer adds a pending time alongside the existing booking. A confirmation must reference the current offer on the same visit. It establishes a new booked time and becomes the supporting receipt. Withdrawing an offer leaves the booking intact. Cancelling a visit clears its pending offer and records a cancellation without a time. A new offer supersedes the previous one. Replaying a stale confirmation, reusing an event ID or changing a cancelled visit produces a source-data error.

```mermaid
flowchart TD
    L["Scheduling events"] --> R["Replay receipts with a LangChain tool"]
    L --> T["Render source dialogue"]
    T --> M["Optional local model"]
    M --> A["DeepEval evidence comparison"]
    D["Supplied or recorded draft"] --> A
    R --> A
    A -->|Exact multiset match| H["Release cited handoff"]
    A -->|Missing or unsupported facts| V["Review individual differences"]
    A -->|Invalid draft| S["Report JSON or schema error"]
```

The metric counts repeated facts. Changing row order preserves the result. Adding a duplicate reduces precision, and omitting an open offer reduces recall. For a malformed draft, the scorer records a parse or schema error and assigns zero scores. It only attributes row-level differences to drafts it can parse and validate. [Receipt replay](src/visitbind/ledger.py) · [DeepEval metric](src/visitbind/scoring.py)

## Evaluation results

**19 labeled drafts.** All five correct drafts passed and all fourteen incorrect drafts went to review. Four incorrect drafts achieved perfect token F1 by swapping times, visits, status labels, or receipt IDs. Swapping only receipts also preserved perfect fact F1. The evaluator caught that error at the evidence level. [Labeled cases](src/visitbind/data/cases.json) · [Scheduling events](src/visitbind/data/sessions.json)

**Four live local generations, December 23, 2026.** Qwen2.5-0.5B-Instruct Q4_K_M ran on CPU under llama.cpp b13638, with a JSON Schema response request, temperature zero, seed 23 and a 600-token response budget. The raw responses are included unchanged. These four conversations are a small diagnostic sample.

| Conversation | Result | What the capture shows |
| --- | --- | --- |
| Two visits | Invalid JSON | The response reached the token cap before closing the JSON. |
| Withdrawn offer | Invalid schema | A cancelled fact carries a time. |
| Superseded offer | Evidence mismatch | The draft includes the correct 15:00 time, duplicates it, retains old times and misses the confirmation receipt. |
| Cancelled visit | Invalid schema | The draft assigns times to cancelled facts. |

[Raw model outputs and provenance](src/visitbind/data/model.json) · [Model weights](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)

## Check another draft

A draft contains one `facts` array. Each row supplies `visit`, `status`, `slot` and `source`. Times use 24-hour HH:MM. Save the example below as `draft.json` to check a booking that survives a withdrawn offer.

```json
{"facts":[{"visit":"C","status":"booked","slot":"08:30","source":"B3"}]}
```

```bash
uv run --locked visitbind audit --example withdrawn --draft draft.json
```

For an external synthetic event sequence, replace `--example withdrawn` with `--session-file session.json`. Use the shape of one entry in the scheduling-events fixture, including `day` and the ordered `events`. Exit codes are **0** for a released handoff, **1** for a draft requiring review, and **2** for a source, file, or service error.

For fresh generation, run a local server supporting JSON Schema on the OpenAI-compatible Chat Completions endpoint. With Ollama running locally and the model installed, use:

```bash
ollama pull qwen2.5:0.5b
uv run --locked visitbind generate --example two-visits --model qwen2.5:0.5b
```

The client defaults to loopback port 11434. Use `--port` and `--model` for another local server or model alias. The bundled capture used llama.cpp. [Ollama compatibility reference](https://docs.ollama.com/api/openai-compatibility)

## Did the agent book twice or repeat a line?

In the withdrawn-offer example above, imagine the draft lists the same 08:30 booking for visit C twice. Both rows cite B3. With one expected fact and two identical predictions, only one row can match. Precision is 1/2 and recall is 1. The extra row is a handoff error. The supplied evidence still contains just one booking receipt.

Now keep the draft correct and suppose the booking tool timed out before returning B3. Could an automatic retry have created another appointment? VisitBind can check the draft against the supplied events, but it cannot see a second receipt omitted from those events. Compare the original request with the tool calls and all matching calendar entries before drawing a conclusion.

[Work through two synthetic n8n booking traces after a timeout](https://payhip.com/Elqyra/blog/news/how-to-test-an-n8n-ai-agent-for-duplicate-bookings-after-a-timeout?utm_source=github&utm_medium=project_docs&utm_campaign=n8n_agent_testing&utm_content=visitbind_receipt). The exercise takes about three minutes and needs no live calendar or n8n installation.

## Verification and Azure delivery

**Upstream update.** LangGraph 1.3.6 was published December 22, 2026. VisitBind pins that version and uses its conditional edges to separate release and review. The scorer implements DeepEval’s synchronous and asynchronous custom metric interfaces. [LangGraph release](https://pypi.org/project/langgraph/1.3.6/) · [DeepEval custom metric guide](https://deepeval.com/docs/metrics-custom)

```bash
bash scripts/verify.sh
```

The script enforces 100% statement and branch coverage on the project package, runs Ruff, Bandit and a locked-dependency audit, builds a wheel, and installs it into a clean environment with hash-checked runtime dependencies. It reproduces both the release and review paths and the benchmark outside the checkout. Outputs are written to `reports/` and `dist/`.

In Azure DevOps, register `visitbind-eval/azure-pipelines.yml` as a GitHub-backed pipeline. The check stage runs verification and publishes test, coverage, benchmark and wheel artifacts. A tag matching the package version, such as `visitbind-v0.1.0`, enables publication to the project-scoped `daily-ai` Azure Artifacts feed. The build identities need feed publishing permissions. [Azure pipeline](azure-pipelines.yml)
