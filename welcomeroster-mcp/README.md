# WelcomeRoster MCP

A clinic visitor desk has five guides and five simultaneous requests. The guide whose experience best matches a Spanish kiosk question is also the only person who offers a Portuguese video welcome. Should the coordinator assign that guide to the kiosk?

**Planning the whole shift covers all five requests.** First-come assignment covers three. WelcomeRoster makes both plans from the same roster and explains unavoidable waits when a guide is absent. The sample uses fictional visitor-service tasks such as badge collection, campus directions and kiosk orientation.

![Two-request excerpt from the welcome shift showing how reserving Alder for the Portuguese video request lets Birch cover the Spanish kiosk.](docs/welcome-shift.svg)

## Run the example

From a checkout of AI_hub with Python 3.12 and uv installed:

```bash
cd welcomeroster-mcp
uv sync --locked
uv run --locked welcomeroster plan
uv run --locked welcomeroster plan --away birch
uv run --locked welcomeroster bench > benchmark.json
```

The absence run returns this evidence alongside the assignments:

```json
{
  "requests": ["arrival", "video"],
  "eligible_guides": ["alder"],
  "short_by": 1
}
```

Two requests share one eligible guide. The plan serves `arrival` and leaves `video` waiting because topic similarity breaks the coverage tie. Even if the coordinator gives priority to video instead, one request still waits. Adding a guide with either of those two offers would close this particular gap.

## What the benchmark measures

The benchmark enumerates every present/absent combination for the five guides. Request arrival order, topic descriptions and offers stay fixed.

| Synthetic comparison | First come | Whole shift |
| --- | ---: | ---: |
| Guides present, requests covered out of five | 3 | 5 |
| Birch absent, requests covered out of five | 3 | 4 |
| Requests covered across all 32 rosters, out of 160 | 64 | 80 |

Whole-shift assignment covers more requests in 14 scenarios and ties in 18. The full set contains 80 available guide slots. These fixture counts measure assignment behavior on this example. The tests independently enumerate feasible assignments for all **512 three-request, three-guide eligibility graphs**, checking maximum coverage, the secondary objective and each shortage certificate. [Demo shift](src/welcomeroster/data/welcome.json) · [Independent oracle](tests/test_planner.py)

## How the planner works

```mermaid
flowchart TD
    S["Shift and reported absences"] --> T["Score eligible language and channel pairs"]
    T --> G["Assign in arrival order"]
    T --> M["Solve whole-shift assignment"]
    G --> C["Compare covered and waiting requests"]
    M --> C
    C --> Q{"Anyone still waiting in the optimal plan?"}
    Q -->|Yes| W["Return requests and their eligible guide pool"]
    Q -->|No| F["Return complete assignment"]
```

1. **Eligibility.** A guide must explicitly offer the requested language and channel together. Spanish at the desk and Portuguese over video create two distinct offers. Each guide has capacity for one request in the time block.
2. **Topic fit.** A typed LangChain tool fits a character n-gram TF-IDF model on the shift’s topics and guide experience. For each eligible pair it records cosine similarity rounded to an integer from 0 to 1,000. Absences remove eligible pairs after fitting, so the remaining scores are comparable. Topic fit is a textual tie-breaker. Qualification, urgency and wait-time priority are outside this model.
3. **Assignment.** LangGraph sends the same scored offers to both policies. The first-come baseline takes each request’s best available guide in input order. The whole-shift solver gives each eligible assignment a bonus greater than the largest possible combined fit difference. SciPy can then maximize coverage first and total fit second. Sorted IDs make the solver input stable across reorderings.
4. **Shortage.** Starting from waiting requests, the planner follows their eligible guides and the requests already assigned to them. The resulting group has fewer available guides than requests. Subtracting those counts gives a checkable lower bound on waits, reached by the reported plan.

[Assignment implementation](src/welcomeroster/planner.py) · [LangGraph workflow](src/welcomeroster/workflow.py) · [SciPy assignment solver](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html)

## Supply a shift or connect an MCP client

```bash
uv run --locked welcomeroster demo > my-shift.json
uv run --locked welcomeroster plan --shift my-shift.json
```

Each request supplies an ID, language tag, channel and topic. Each guide supplies an ID, a list of language/channel offers and a short experience description. Channels are `desk`, `phone` and `video`. The schema accepts up to 64 simultaneous requests and 64 guides. Repeating `--away GUIDE` simulates multiple absences. [Input and response schemas](src/welcomeroster/models.py)

For a local MCP host, use the absolute path to the installed `.venv/bin/welcomeroster-mcp` executable as its stdio command (on Windows, `.venv\Scripts\welcomeroster-mcp.exe`). The server exposes two read-only tools. Call `example_shift` to obtain the input object, then pass it as `shift` to `plan_shift` with an optional `away` list. Both tools publish output schemas. The CLI and MCP endpoint return the same plan. All processing runs locally and produces planning suggestions.

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

Verification runs Ruff, network-isolated pytest, Bandit, and an advisory audit of the locked dependencies. The coverage gate requires 100% package statements and branches. Tests exercise the protocol in memory and over stdio. A fresh environment installs hash-checked dependencies and the built wheel, runs the benchmark and compares a live MCP response with CLI output. Reports go to `reports/` and the verified wheel to `dist/`.

Create an Azure DevOps pipeline using `welcomeroster-mcp/azure-pipelines.yml`. Project changes run verification and upload test results, coverage, reports and the wheel. A passing version-matched tag such as `welcomeroster-v0.1.0` publishes the verified wheel to the project-scoped `daily-ai` Azure Artifacts feed. The feed must exist with publisher access for the pipeline identity. [Azure pipeline](azure-pipelines.yml)

## Framework update · 31 December 2026

The project pins the official MCP Python SDK 2.4.1, released on 23 December, and LangChain Core 1.9.8, released on 29 December. The protocol tests check tool discovery and the response schemas. The wheel test compares structured responses from a real stdio process with CLI output. [MCP SDK release](https://pypi.org/project/mcp/2.4.1/) · [LangChain Core release](https://pypi.org/project/langchain-core/1.9.8/)
