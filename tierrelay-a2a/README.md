# TierRelay A2A

A sales rep increases a quote line from eight sensor kits to twelve. The unit price falls from $100 to $90, yet the line total rises by $280. TierRelay shows how much of the change came from quantity and how much came from the new price tier.

The project uses a fictional all-units price book for a Conga CPQ support scenario. A LangGraph coordinator decides whether to delegate the question. A separately runnable Python specialist exposes one LangChain pricing tool through the Agent2Agent (A2A) protocol. Both run locally without API keys or a live CPQ tenant.

### What margin does the lower unit price leave?

[Open the free gross margin calculator](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=quote). Use a list price of 100 and a 10% line discount to reproduce the 90 unit price. With an illustrative unit cost of 64, the gross margin is 28.9%. Change the floor to 30% and inspect the minimum price. The calculator works on one line and does not run the A2A workflow.

## Run the example

From the project directory with Python 3.12 and uv 0.13.13 installed, run the demo.

```bash
uv sync --locked
uv run --locked tierrelay demo
```

| Sample calculation | Amount |
| --- | ---: |
| Previous line · 8 × $100 | $800 |
| Quantity effect · 4 more units at $100 | +$400 |
| Tier effect · $10 less on all 12 units | −$120 |
| New line · 12 × $90 | $1,080 |
| **Net change** | **+$280** |

The attribution applies the quantity change first and the tier change second. Reversing that order would allocate the interaction differently. The JSON uses integer USD cents and identifies the inclusive lower bound for each tier.

## Follow the handoff

```mermaid
sequenceDiagram
    participant C as Quote coordinator
    participant S as A2A specialist
    participant P as LangChain pricing tool
    alt Supported explanation request
        C->>S: Discover public agent card
        S-->>C: Skill and JSON-RPC interface
        C->>S: SendMessage with SKU and two quantities
        S->>P: Look up applicable tiers
        P-->>S: Rates and tier bounds, or unknown SKU
        S-->>C: Typed result in an A2A message
        C->>C: Check line identity and reconcile amounts
    else Unsupported question
        C->>C: Return unsupported
    end
```

The demo uses the SDK’s actual discovery and JSON-RPC routes over an in-process HTTP transport. To try separate processes, start the specialist in one terminal and send a question from another.

```bash
uv run --locked tierrelay serve --port 7831
```

```bash
uv run --locked tierrelay ask --port 7831 --sku SENSOR-KIT --before 25 --after 9 \
  --question "Compare quantity tiers"
```

Discovery is at `/.well-known/agent-card.json`. The specialist advertises the skill `explain-volume-tiers` and accepts A2A 1.0 JSON-RPC at `/a2a`. A single text part carries a JSON object such as `{"sku":"SENSOR-KIT","before":8,"after":12}`. The coordinator sends only these three fields. The response echoes them so a mismatched result can be rejected before the arithmetic runs.

## Try the boundaries

| Try | Expected observation |
| --- | --- |
| `demo --before 9 --after 10` | Both line totals are $900. The extra unit exactly offsets the lower rate. |
| `demo --sku SERVICE-SEAT --before 49 --after 50` | Fifty seats qualify for the $30 tier. The new line total is $215 lower. |
| `demo --sku UNKNOWN` | The specialist returns `unknown_sku`. |
| `demo --question "approve discount"` | The coordinator returns `unsupported` without contacting the specialist. |

The coordinator routes English questions by Jaccard similarity to nine labeled phrases. It delegates when the best pricing phrase scores at least 0.28 and beats the best unsupported phrase. Wording outside this small fixture can be misclassified. The specialist itself is read-only and binds to loopback. The price book covers positive whole quantities and two USD schedules. Real CPQ waterfalls, prorations, tax, and contract overrides require additional pricing evidence.

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The script runs Ruff, pytest with a 100% application statement and branch coverage gate, Bandit, a locked dependency audit, and wheel validation. It installs the wheel into a clean environment, starts the specialist on a loopback TCP port, invokes the coordinator as another process, and verifies the cents returned. JUnit, coverage, audit, Bandit, and smoke-test results are written to `reports/`.

Create an Azure DevOps pipeline from the [pipeline definition](azure-pipelines.yml) and authorize its GitHub repository connection. The validation stage publishes reports and the wheel. A successful version-matched tag such as `tierrelay-v0.1.0` enables delivery to the project-scoped Azure Artifacts feed `daily-ai`. The build identity needs permission to publish to that feed.

## Upstream update · 12 December 2026

TierRelay pins A2A Python SDK 1.4.1, released on 8 December. This patch keeps send-message defaults scoped to each request. The protocol tests also run concurrent line changes through one coordinator and check that the two replies retain their own quantities and prices. [Official release notes](https://github.com/a2aproject/a2a-python/releases/tag/v1.4.1)
