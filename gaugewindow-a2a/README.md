# GaugeWindow A2A

A manufacturing planner needs a line and an inspection gauge in the same bay for 45 uninterrupted minutes. At the fictional North plant, Bay A offers both resources before 10:20, but they overlap for only 15 minutes. **Bay B can take the inspection from 09:30 to 10:15.** GaugeWindow returns the two calendar records that support that answer.

![Timeline of the two line and gauge calendars. Bay B supports a 45-minute inspection at 09:30.](docs/shared-window.svg)

## Try the shift

From this directory, use Python 3.12 and uv. The demo runs two A2A agents in process and needs no account or model download.

```bash
uv sync --locked
uv run --locked gaugewindow demo --description "inspect the pressure control body"
uv run --locked gaugewindow demo --sku HUB
uv run --locked gaugewindow bench
```

The first command maps the work description to `VALVE` and prints this slot alongside both agents’ offers. Minutes are measured from 08:00 plant-local time on the December 25, 2026 fixture shift.

```json
{"start": 90, "end": 135, "bay": "B", "line_offer": "L-B1", "gauge_offer": "G-B1"}
```

The second request returns `no_window` with reason `different_bays`. Its two calendars each offer 120 minutes, but the line is in A and the gauge is in B. For a narrower search, try `demo --sku VALVE --start 110 --end 170 --duration 45`. The earliest valid start moves to 09:50.

## How the agents reach a decision

```mermaid
flowchart TD
    D["Work description"] --> R["Match the parts glossary"]
    R -->|Ambiguous| Q["Request an explicit SKU"]
    R -->|Matched| C["Typed inspection request"]
    K["Explicit SKU"] --> C
    C --> L["Line agent · A2A"]
    C --> G["Gauge agent · A2A"]
    L --> J["Validate replies and join offer pairs"]
    G --> J
    J -->|Shared window| P["Start, end, bay and two receipts"]
    J -->|No feasible pair| N["Report the limiting constraint"]
```

- **Interpret the part.** A local scikit-learn TF-IDF index ranks eight SKU descriptions by cosine similarity. Acceptance requires a top score of at least 0.35 and a lead of at least 0.12. “Mounting” matches both a plate and a bracket and returns `needs_sku` before either specialist is contacted. The thresholds are fixture settings. An explicit `--sku` bypasses the vocabulary model. [Parts glossary](src/gaugewindow/data/parts.json)
- **Request independent evidence.** The LangGraph coordinator discovers each agent’s A2A card, checks its skill and local JSON-RPC interface, and sends the same typed request to both in parallel. Each agent uses a LangChain tool to return qualifying offers from its own shift calendar. The outbound request contains site, SKU, horizon and duration. [Coordinator](src/gaugewindow/coordinator.py) · [Specialists](src/gaugewindow/specialist.py)
- **Join the offers.** The coordinator validates role, request scope and common calendar revision. For each same-bay pair it takes the latest of the three starts and the earliest of the three ends, including the requested horizon. One line offer and one gauge offer must cover the entire job. Equal starts are settled by bay, then by the line and gauge offer IDs. [Planner](src/gaugewindow/planner.py)

The demo covers one eight-hour shift. Intervals include their start and exclude their end. A gap, a bay change or a switch of resource ends continuity. A successful reply is an availability recommendation for that snapshot. Booking and subsequent calendar changes require separate plant-system handling. Malformed replies, mismatched revisions and unavailable specialists produce an error without a proposed slot.

## Evaluation

The 18 hand-labeled requests cover exact-duration fits, touching intervals, different bays, request boundaries, ties, missing resources and a second plant. Eight requests have a valid slot. The feasibility columns compare yes/no decisions. The full join also matched the labeled start, end, bay and both receipt IDs on every positive case and returned an empty slot on every negative case. [Cases and expected answers](src/gaugewindow/data/cases.json)

| Decision method | Correct feasibility | False availability | Missed windows |
| --- | ---: | ---: | ---: |
| Both calendars offered something | 14 / 18 | 4 | 0 |
| Check the earliest offer from each | 17 / 18 | 0 | 1 |
| Join all eligible pairs | **18 / 18** | **0** | **0** |

The tests also compare the interval formula with a minute-by-minute oracle across 450 small configurations, exercise concurrent A2A requests, and check ambiguous descriptions and malformed replies. These synthetic fixtures measure the implemented scheduling rules. They do not estimate performance on live plant data.

## Run separate A2A services

Run each command in its own terminal from this directory.

```bash
uv run --locked gaugewindow serve line --port 7841
uv run --locked gaugewindow serve gauge --port 7842
uv run --locked gaugewindow ask --sku VALVE --duration 45
```

Both services bind to loopback. Each publishes `/.well-known/agent-card.json` and accepts A2A 1.0 JSON-RPC `SendMessage` at `/a2a`. To use other ports, supply the matching `--line-port` and `--gauge-port` on the client. The CLI exits 0 for a completed decision, including `needs_sku` or `no_window`, and 2 for invalid input or service failure.

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The verification script runs Ruff, socket-isolated pytest with a 100% application statement and branch coverage gate, Bandit and a locked dependency audit. It builds the wheel, installs it with hash-checked runtime dependencies in a clean environment, runs the benchmark, and starts both agents over loopback TCP. The installed CLI must find the Bay B slot, reject the cross-bay case, and return an error if a specialist stops. Reports are written to `reports/`. [Verification script](scripts/verify.sh)

In Azure DevOps, create a pipeline from `gaugewindow-a2a/azure-pipelines.yml` using the AI_hub GitHub connection. The Check stage publishes JUnit, coverage, scan reports and the tested wheel. The Release stage uploads that wheel to the project-scoped Azure Artifacts feed `daily-ai` after a successful version-matched tag such as `gaugewindow-v0.1.0`. The feed must exist and grant the pipeline identity publisher access. [Pipeline definition](azure-pipelines.yml) · [Azure Artifacts authentication](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/twine-authenticate-v1?view=azure-pipelines)

## Upstream update · December 25, 2026

This project pins LangGraph 1.3.6, released December 22, and LangChain 1.7.1, released December 21. It uses LangGraph’s parallel branch and join pattern and the A2A Python SDK 1.4.1 for agent discovery and messaging. [LangGraph release](https://pypi.org/project/langgraph/1.3.6/) · [LangChain release](https://pypi.org/project/langchain/1.7.1/) · [LangGraph workflows](https://docs.langchain.com/oss/python/langgraph/workflows-agents) · [A2A SDK](https://pypi.org/project/a2a-sdk/1.4.1/)
