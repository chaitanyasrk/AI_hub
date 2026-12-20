# BundleMend MCP

A customer wants to keep the Export add-on, but the bundle they reopened has no base edition. Which lines should a sales engineer change? BundleMend answers that question for a synthetic Conga CPQ use case. It returns the lines to add and remove, their final list-price total, and the rules the original quote broke. If the customer’s locked choices make a repair impossible, it identifies a conflict the engineer can discuss with them.

![For the same quote, one addition totals $140 and three additions total $75.](docs/repair-costs.svg)

## Reproduce the quote

From this directory, use Python 3.12 and uv. Both the CLI and the MCP service run locally without a model download, API key, or Conga tenant.

```bash
uv sync --locked
uv run --locked bundlemend --selected EXPORT --frozen EXPORT
uv run --locked bundlemend --selected EXPORT --frozen EXPORT --objective lowest_price
uv run --locked bundlemend --selected EXPORT --frozen EXPORT PLUS GATE LOCAL
```

| Request | Result | Why |
| --- | --- | --- |
| Fewest edits | Add `PLUS` · $140 total | Plus supplies both the base edition and a valid path for Export. |
| Lowest price | Add `CORE`, `GATE`, `AUDIT` · $75 total | Core supplies the edition. Gate enables Export and requires Audit. |
| Keep Export, rule out Plus and Gate | Blocked by `EXPORT-PATH` | Export requires at least one of those two products. The lock on Local is irrelevant to this conflict. |

Amounts are integer cents in the output. Each selected SKU represents one line at a fixed fictional USD price. Taxes, quantities, tier pricing, and production Conga integration are outside this demo. The read-only service only returns proposals.

## How a decision is made

```mermaid
flowchart TD
    Q["CLI or MCP client"] --> I["LangChain tool and LangGraph quote inspection"]
    I -->|Valid, fewest edits| V["Verify rules and frozen choices"]
    I -->|Repair or reprice| S["CP-SAT optimization"]
    S -->|Optimal| V
    S -->|Infeasible| C["Reduce conflict to essential rules and locks"]
    S -->|Search incomplete| R["Review"]
    C -->|Proof complete| B["Blocked with conflict"]
    C -->|Search incomplete| R
    V --> P["Unchanged or proposed line edits"]
```

A frozen SKU keeps its original membership. Include it in both `selected` and `frozen` to keep it on. Include it only in `frozen` to keep it off. Every other SKU can change, including add-ons already selected. Duplicate and unknown SKUs are rejected.

**Fewest edits** minimizes the number of added and removed lines, then breaks ties by total price. **Lowest price** reverses those priorities and can reprice an already valid quote. Equally good bundles may share both scores. The solver models product presence with Boolean variables, uses integer objectives, and verifies the winning selection against a separate Python rule evaluator. [Synthetic catalog](src/bundlemend/data/catalog.json) · [OR-Tools solver status reference](https://developers.google.com/optimization/cp/cp_solver)

A blocked result names one irreducible conflict. Those rules and locks alone are inconsistent. Remove any one member and the remaining subset admits a bundle. Other conflicts can still exist in the full quote. Optimization and conflict extraction share a five-second solver budget. If either proof is incomplete, the tool returns `review` with an empty proposal and conflict.

## Connect an MCP host

After running `uv sync --locked`, use the absolute executable path from that environment in the host’s configuration. On Windows the executable is under `.venv/Scripts/`.

```json
{
  "mcpServers": {
    "bundlemend": {
      "command": "/absolute/path/to/AI_hub/bundlemend-mcp/.venv/bin/bundlemend-mcp"
    }
  }
}
```

Call `plan_bundle` with the following arguments. The response includes a typed `structuredContent` payload with the same fields as the CLI output.

```json
{"quote": {"selected": ["EXPORT"], "frozen": ["EXPORT"], "objective": "fewest_edits"}}
```

**Upstream update · December 18, 2026.** Version 2.4.0 of the MCP Python SDK added public extension points and typed middleware. BundleMend pins that release and tests its existing stdio client/server interface end to end, including tool discovery, a successful call, and input rejection. [SDK release notes](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.0) · [PyPI release](https://pypi.org/project/mcp/2.4.0/)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The suite checks all 256 possible starting selections in the eight-SKU catalog under both objectives. Each starting selection uses one of four rotating lock patterns. An independent evaluator enumerates all possible final bundles, checks the best attainable score, and verifies every returned conflict by dropping its members one at a time. These 512 comparisons run alongside CLI, MCP, malformed-input and incomplete-search tests. [Independent evaluator](tests/test_oracle.py)

The verification script enforces 100% statement and branch coverage for the project’s Python package, runs Ruff, Bandit and a locked-dependency advisory audit, and builds a wheel. It then installs the wheel into a clean environment with hash-checked runtime dependencies and exercises all three examples and an actual MCP stdio exchange. JUnit, coverage, scan results and example JSON are written to `reports/`.

In Azure DevOps, create a GitHub-backed pipeline pointing at `bundlemend-mcp/azure-pipelines.yml`. Its check stage runs the same script on Ubuntu and retains the reports and wheel. The release stage publishes the verified wheel to a project-scoped Azure Artifacts feed named `daily-ai` on a matching version tag such as `bundlemend-v0.1.0`. Configure the repository connection and the build identities’ Feed Publisher permissions before releasing. [Pipeline definition](azure-pipelines.yml) · [Azure Artifacts setup](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)
