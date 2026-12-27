# CorridorLens RAG

A visitor asks for a step-free route from the welcome entrance to the records counter. At **09:55**, the east lift gets them there at **10:02**. Leaving one minute later puts them at the lift too late to finish the ride before it closes. The earliest supported route now uses the atrium ramp and arrives at **10:07**.

CorridorLens is an offline graph RAG project for a fictional clinic. It resolves place names from a visitor’s wording, retrieves a connected set of facilities notices, and generates directions with a source ID and an opening window for each leg. All places, times and access descriptions are synthetic.

![Two timed routes to the records counter. The 09:55 visitor catches the east lift. The 09:56 visitor takes the ramp.](docs/lift-closure.svg)

## Try three departures

From this project directory, use Python 3.12 and uv.

```bash
uv sync --locked
uv run --locked corridorlens ask --from "welcome doors" --to "records desk" --depart 09:55 --step-free
uv run --locked corridorlens ask --from "welcome doors" --to "records desk" --depart 09:56 --step-free
uv run --locked corridorlens ask --from "welcome doors" --to "records desk" --depart 10:15 --step-free
```

| Leave | Earliest arrival | Why the route changes |
| --- | --- | --- |
| 09:55 | 10:02 | The visitor reaches the east lift at 09:57. Its three-minute ride finishes exactly at closing. |
| 09:56 | 10:07 | The visitor reaches the east lift at 09:58. The glass hall and atrium ramp give the earliest arrival. |
| 10:15 | 10:25 | The visitor reaches the lift at 10:17. Waiting three minutes for reopening beats the ramp by one minute. |

For the last request, the answer includes “Wait 3 min at East lift lobby until 10:20 [N02].” Its JSON evidence gives the lift traversal as 10:20–10:23 and the supporting opening window as 10:20–11:00. [Source notices](src/corridorlens/data/campus.json)

## How retrieval works

```mermaid
flowchart TD
    Q["Endpoints, departure and access request"] --> M["Match place names and aliases"]
    M -->|Ambiguous or unknown| C["Return candidates for clarification"]
    M -->|Resolved| G["Search the directed passage graph"]
    G -->|Unreachable| N["Report no listed route"]
    G -->|Earliest itinerary| R["Fetch cited facilities notices"]
    R --> V["Check the window for each leg"]
    V --> A["Generate timed directions and evidence"]
```

**Place retrieval.** Character n-gram TF-IDF compares both endpoint descriptions with place names and aliases. “Frnt doors” resolves to the entrance. “Visitor desk” names two places and returns both IDs for clarification. Matches need a cosine score of at least 0.42. Qualifying alternatives within 0.12 of the best score remain ambiguous. Explicit place IDs bypass fuzzy matching. These thresholds are fixture settings, and unfamiliar language can still produce a wrong match. [Place and passage indexes](src/corridorlens/search.py)

**Time-aware graph search.** Each notice describes a directed or bidirectional passage, its duration, its step-free status and its opening windows. At each node the planner can wait. An edge is eligible only when the entire traversal fits a window. A visitor who arrives earlier can wait for any service available to a later arrival, so the search needs only the earliest arrival per place. Ending exactly at closing is allowed. The search covers a single local day and assumes waiting is allowed at every place.

**Answer generation.** LangGraph routes unresolved endpoints to clarification. For a found route, a LangChain tool fetches the underlying notices and a deterministic renderer composes the instructions from the chosen legs. The project runs without an LLM, network service or API key. A found answer contains the endpoints, arrival time, waits, source quotes and notice IDs. [Workflow](src/corridorlens/workflow.py)

## Benchmark

```bash
uv run --locked corridorlens bench
```

Both methods use the same graph, travel durations, passage directions and step-free filter. The snapshot method freezes availability at the trip’s departure and then chooses the shortest route on that map. The timetable method checks each leg at traversal time and considers waiting. A route earns credit only if its proposed arrival matches the hand label and its complete itinerary is supported.

| Method | Correct / 27 | Unsupported itinerary | Missed a feasible route | Supported but wrong arrival |
| --- | ---: | ---: | ---: | ---: |
| Departure snapshot | 13 | 8 | 4 | 2 |
| Timetable graph retrieval | **27** | **0** | **0** | **0** |

The cases include a one-way garden exit, an opening reached mid-trip, exact closing boundaries, a visitor already at the destination and an isolated endpoint. These 27 cases use place IDs to isolate routing accuracy. Separate tests exercise aliases, misspellings and ambiguity. [Labeled journeys](src/corridorlens/data/journeys.json) · [Recorded results for each journey](docs/benchmark.json)

An independent test enumerates destinations, starting places, step-free settings, and every departure minute from 09:00 through 11:00. It evaluates waiting one minute or crossing an open passage, then compares all **19,602** earliest arrivals or unreachable results with the production search. [Minute-by-minute reference test](tests/test_search.py)

## Use your own synthetic map

Pass `--campus path/to/campus.json` on the `ask` command. Use the fixture structure with `places` and `notices`. Each passage names two known endpoint IDs and carries a positive duration, direction, step-free flag, source quote and ordered opening windows. Window boundaries are integer minutes from midnight. For example, 600 is 10:00. Merge adjoining windows into one continuous interval. An empty window list closes the passage for the day. [Schema](src/corridorlens/campus.py)

The CLI exits 0 for a completed query, including `needs_place` and `no_route`. Invalid input or a missing file yields exit code 2. The fixture describes visitor facilities and contains no patient or clinical data. Directions from real facilities would require current, independently verified access and travel-time records.

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The verification script gates application statement and branch coverage at 100%, runs Ruff, Bandit and a locked dependency audit, builds the wheel, and installs it in a clean environment with hash-checked runtime dependencies. The installed CLI must reproduce the published benchmark, the ramp detour, the wait, and the ambiguous desk. JUnit, coverage, security and CLI reports are written to `reports/`. [Verification script](scripts/verify.sh)

Create an Azure DevOps pipeline from `corridorlens-rag/azure-pipelines.yml` using the AI_hub GitHub connection. Its Check stage publishes the reports and tested wheel. A version-matched tag such as `corridorlens-v0.1.0` enables the Release stage to upload the same wheel to the project-scoped Azure Artifacts feed `daily-ai`. The feed must exist and its build identity needs publishing access. [Azure pipeline](azure-pipelines.yml)

## Framework update · December 27, 2026

The project pins LangGraph 1.3.6, released December 22, and LangChain 1.7.1, released December 21. It uses LangGraph conditional edges for clarification and LangChain tool calls for evidence lookup. [LangGraph release](https://github.com/langchain-ai/langgraph/releases/tag/1.3.6) · [LangChain release](https://pypi.org/project/langchain/1.7.1/)
