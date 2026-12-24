# RuleProbe MCP

A pricing support engineer sees a quote that multiple configurations could have produced. Checking another ordinary line can reproduce the same ambiguity. **RuleProbe selects a sandbox quote whose possible totals distinguish the remaining explanations.** After each observation, it reports which settings are established, which profiles still fit, and what to test next.

![Two sandbox observations narrow eight possible pricing configurations to one.](docs/quote-path.svg)

This is a Python active-diagnosis example for a **synthetic Conga CPQ support scenario**. A LangChain tool exposes the planner. LangGraph runs the diagnosis and the benchmark’s observe-and-repeat loop. An MCP server makes the same planner available to agent clients. It runs locally without API keys, customer data or a tenant connection.

## Walk through a case

From this directory, use Python 3.12 and uv. The amounts supplied to `--observed` are integer cents for the **focal line only**.

```bash
uv sync --locked
uv run --locked ruleprobe plan
uv run --locked ruleprobe plan --observed EXACT-FRACTION=8785
uv run --locked ruleprobe plan --observed EXACT-FRACTION=8785 --observed CART-CROSS=2800
```

| Step | Sandbox quote | What the observed amount establishes |
| --- | --- | --- |
| 1 | `EXACT-FRACTION` · 10 focal units at $10.04, no other units | **$87.85** means the 12.5% discount applies at exactly ten units and rounding happens on the extended line. Both line-wide and cart-wide threshold calculations still fit. |
| 2 | `CART-CROSS` · 4 focal units at $8.00, plus 8 eligible companion units | **$28.00** means companion units count toward the break. A line-only threshold would produce $32.00. |

The result is `cart-inclusive-extended`. For step 1 the discounted unit price is $8.785. Rounding that unit to $8.79 before multiplying would yield $87.90. A strict threshold would leave the line at $100.40.

## The model and its limits

The eight profiles are all combinations of three binary settings. The threshold counts the focal line alone or includes eligible companion quantities. The discount begins at ten units or above ten. Discounted prices round half-up per unit or once after line extension. The menu uses a single all-units tier and equal test costs. It omits contracts, tax, multi-currency, stacked discounts and other production rules. A unique result identifies a profile **within this model**. [Quote menu](src/ruleprobe/data/menu.json) · [Pricing arithmetic](src/ruleprobe/pricing.py)

Use `--allow` repeatedly to restrict future experiments and `--remaining` to set the number of further quotes available. Previously observed quotes still count as evidence. The CLI is stateless. Carry forward the observations and the updated budget with each request.

| Planner status | Interpretation |
| --- | --- |
| `test_next` | The output specifies the exact quote, each possible net amount and the profiles that predict it. |
| `identified` | One modeled profile fits every observation. |
| `indistinguishable` | Multiple profiles fit and every allowed quote gives the same total across them. |
| `budget_exhausted` | Another informative quote exists, but the remaining budget is zero. |
| `inconsistent` | No modeled profile fits. The output includes a conflicting subset of the observations. Removing any one receipt from that subset restores at least one candidate for the subset. |

For example, `AT-BREAK=8000` and `CART-EXACT=4200` are each possible but contradict one another. Adding `CONTROL=2000` to the request leaves it outside the reported conflict. Investigate the recorded inputs or the model assumptions before attributing the behavior to a rule.

## Compare experiment selection

```bash
uv run --locked ruleprobe bench
uv run --locked ruleprobe demo cart-inclusive-extended
uv run --locked ruleprobe plan --remaining 1
```

Each policy diagnoses every profile from a separately calculated, frozen receipt matrix. Every policy skips a quote if all remaining candidates predict the same amount.

| Policy | Profiles identified | Quotes across 8 runs | Mean per run | Worst case |
| --- | ---: | ---: | ---: | ---: |
| Fixed menu order | 8/8 | 24 | 3.00 | 3 |
| Greedy pair separation | 8/8 | 20 | 2.50 | 3 |
| Budget-aware lookahead | 8/8 | 18 | 2.25 | 3 |

The greedy policy maximizes the number of profile pairs predicting different totals on the next quote. Lookahead evaluates the remaining decision tree. It minimizes the expected number of surviving profiles at the budget limit, then the expected number of quotes. Each surviving profile receives equal weight, and exact ties use menu order. With one quote left, lookahead selects `BLENDED`, which separates 21 of 28 pairs. With the default budget, it selects `EXACT-FRACTION`, which separates 20 pairs but enables shorter follow-up paths. The 25% reduction in total quotes is specific to this fixture. [Frozen receipts](src/ruleprobe/data/sandbox-receipts.csv) · [Independent tree-search tests](tests/test_planner.py)

```mermaid
flowchart TD
    E["Recorded focal-line totals"] --> F["Filter eight profiles"]
    F -->|Zero| C["Explain conflicting receipts"]
    F -->|One| I["Report the identified profile"]
    F -->|Several| S["Check menu and budget"]
    S -->|No usable test| A["Report what remains unresolved"]
    S -->|Test available| Q["Choose a sandbox quote"]
    Q --> O["Observe focal-line net"]
    O --> E
```

## Connect an MCP client

After syncing, configure your host to launch the absolute executable path. On Windows, use `.venv/Scripts/ruleprobe-mcp.exe`.

```json
{"mcpServers":{"ruleprobe":{"command":"/absolute/path/to/AI_hub/ruleprobe-mcp/.venv/bin/ruleprobe-mcp"}}}
```

Call `quote_menu` with `{}` to discover the inputs. Then call `next_quote` with the following arguments. Both tools return structured output and are read-only. The caller obtains any new observed total separately.

```json
{"request":{"observations":[{"probe":"EXACT-FRACTION","net_cents":8785}],"remaining":1}}
```

**Upstream update.** MCP Python SDK 2.4.1 was published to PyPI on December 23, 2026. Its release notes describe tighter bounds on JSON request parsing and logging. RuleProbe pins this release and tests tool discovery, schema validation and structured responses using a real stdio client. [SDK release notes](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1) · [PyPI package](https://pypi.org/project/mcp/2.4.1/)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

Verification runs Ruff, tests with 100% package statement and branch coverage, Bandit, and a locked-dependency advisory audit. Tests compare integer-cent calculations to a Decimal reference, check decision-tree cost against an independent search, and verify repeated receipts, contradictions and restricted menus. The script then builds a wheel, installs it and hash-checked dependencies in a fresh environment, and runs the benchmark, examples and MCP exchange outside the checkout. It writes results to `reports/` and the wheel to `dist/`.

In Azure DevOps, register `ruleprobe-mcp/azure-pipelines.yml` as a GitHub-backed pipeline. The check stage runs verification and publishes the reports and wheel. A tag matching the package version, such as `ruleprobe-v0.1.0`, enables publication to the project-scoped `daily-ai` Azure Artifacts feed. The build identities need feed publishing permissions. [Pipeline definition](azure-pipelines.yml)
