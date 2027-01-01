# CartCoalition

A pricing engineer investigates a renewal quote that fell from **$1,000 to $890** after volume, term and channel programs were enabled. Turning each program on alone produces discounts of $40, $50 and $20. Those add to exactly $110. Is the explanation right?

The complete sandbox receipts tell a different story. When the programs interact, channel contributes a **$5 increase** under an equal-weight average over all six switch orders. CartCoalition shows how much of that conclusion survives when some receipts are missing, then selects a replay that would narrow the remaining uncertainty.

![Four receipt comparisons for the channel switch and their weights across six possible orders.](docs/channel-effect.svg)

## Run an audit

From a checkout of AI_hub, use Python 3.12 and uv. The included prices are synthetic. The example runs locally without a model account or a Conga connection.

```bash
cd cartcoalition
uv sync --locked
uv run --locked cartcoalition audit
uv run --locked cartcoalition example --complete > /tmp/complete-quote.json
uv run --locked cartcoalition audit --book /tmp/complete-quote.json
```

| Factor | Change when enabled alone | Contribution across all orders, complete receipts |
| --- | ---: | ---: |
| Volume | −$40 | −$45 |
| Term | −$50 | −$70 |
| Channel | −$20 | +$5 |
| **Total** | **−$110** | **−$110** |

The default audit withholds the volume-plus-term and volume-plus-channel receipts. Channel’s contribution can then range from approximately **−$25.83 to +$14.17**. The audit returns `direction: uncertain`. Replaying volume plus term first reduces the sum of the three interval widths by exactly `20000/3` cents, regardless of which admissible price comes back. Replacing that scenario’s limits with its receipt and running the audit again updates the attribution. [Partial inputs](src/cartcoalition/data/partial.json) · [Complete receipts](src/cartcoalition/data/complete.json)

## What comes from evidence, and what comes from the model?

```mermaid
flowchart TD
    B["Validate one fixed quote and its scenarios"] --> S["Fit a pairwise model to observed receipts"]
    B --> E["Bound each factor over admissible prices"]
    S --> P["Estimate missing scenario prices within their limits"]
    E --> R["Rank missing replays by interval reduction"]
    P --> A["Return estimates, bounds and receipts"]
    R --> A
```

- **Attribution.** The effect of a switch is its average marginal change over all switch orders, a Shapley value. The implementation computes equivalent subset weights using exact fractions. Positive values increase the net price. Negative values reduce it. Complete attributions sum to the observed final-minus-original change. [Implementation](src/cartcoalition/attribution.py) · [Shapley value introduction](https://shap.readthedocs.io/en/latest/example_notebooks/overviews/An%20introduction%20to%20explainable%20AI%20with%20Shapley%20values.html)
- **Bounds.** Each missing scenario has an explicit inclusive range supplied by the caller. Its coefficient determines which endpoint minimizes or maximizes each factor’s contribution. Each reported endpoint is attainable under independently variable scenario ranges. Extrema for different factors can require different completions. These are bounds conditional on the supplied limits, with no statistical confidence level.
- **Model estimates.** One LangGraph branch calls a typed LangChain tool that fits ridge regression to binary switches and pairwise interactions on the observed receipts. Predictions are rounded to cents and clipped to the scenario limits. The report exposes `ridge_estimate_cents`, the interval’s `midpoint_cents`, and the source of every price. Only observed prices carry receipt IDs. [Price estimator](src/cartcoalition/surrogate.py) · [Workflow](src/cartcoalition/workflow.py)
- **Next replay.** The other branch computes the exact reduction in summed interval width from observing each missing scenario. The largest reduction wins, assuming equal replay costs. Equal gains are resolved by switch mask in the input factor order. `identified` means all bounds have collapsed. A point-valued input limit can identify a contribution even before a receipt arrives.

## Test the estimator against withheld receipts

```bash
uv run --locked cartcoalition bench > benchmark.json
```

The benchmark masks every set of one, two or three intermediate receipts in the eight-scenario book. That makes 41 cases and 123 factor comparisons. The original and final quotes are always visible. Every run uses the same [declared scenario limits](src/cartcoalition/data/bounds.json).

| Result on this fixture | Measured result |
| --- | ---: |
| Cases where all exact contributions fall inside their bounds | 41/41 |
| Mean absolute factor error, pairwise ridge estimate | $9.15 |
| Mean absolute factor error, interval midpoint | $3.73 |
| Mean summed interval width after one replay, first missing mask | $39.92 |
| Mean summed interval width after one replay, largest reduction | $33.17 |

The midpoint was more accurate here. The pairwise model has few observed prices to learn from and the fixture contains a three-switch interaction. Replay selection uses the bounds and needs no prediction of the missing price. Its choice produced a strictly narrower result in 15 cases and tied the fixed order in 26. The cases are overlapping masks of one synthetic quote. [Benchmark code](src/cartcoalition/evaluation.py)

## Audit a different quote

Run `cartcoalition example` to export an editable book. Supply one to six distinct switch names and exactly one scenario for each subset, including the empty and full sets. Keep the base cart, quantity, currency and pricing configuration fixed across all replays. The input represents Boolean program switches for a single quote.

| Scenario | Required fields |
| --- | --- |
| Observed sandbox replay | `active`, unique `receipt`, integer `net_cents` |
| Missing replay | `active`, integer `lower_cents` and `upper_cents` |

Original and final prices both require receipts. Bounds and prices are nonnegative, in the same currency, and within the validation limits. All fractional cent contributions are serialized as exact strings such as `"4250/3"`. Round for presentation only. [Input schema](src/cartcoalition/models.py)

## Verify and run on Azure

```bash
bash scripts/verify.sh
```

The verification script enforces 100% package statement and branch coverage, runs Ruff, Bandit and a locked-dependency advisory audit, checks wheel metadata, and executes the installed wheel outside the checkout. Tests independently enumerate switch orders through six factors, evaluate 64 endpoint combinations and check the predicted replay gain against observed prices. Reports go into `reports/` and the verified wheel goes into `dist/`.

**Azure Pipelines.** Register `cartcoalition/azure-pipelines.yml` as the definition. Project changes run verification and publish coverage, reports and the wheel. A passing version-matched release tag such as `cartcoalition-v0.1.0` publishes the wheel to the project-scoped `daily-ai` Azure Artifacts feed. The feed must exist and allow the pipeline identity to publish. [Pipeline definition](azure-pipelines.yml)

**Azure Databricks.** The serverless wheel task runs the same `bench` command. After building the wheel, open this directory with Databricks CLI 1.31.0 authenticated to a sandbox workspace with serverless jobs enabled.

```bash
databricks bundle validate -t sandbox
databricks bundle deploy -t sandbox
databricks bundle run -t sandbox evaluate_quotes
```

The verification script checks the job definition against the official CLI schema and matches its environment, wheel path, entry point and argument to the built artifact. [Job bundle](databricks.yml) · [Azure Databricks wheel tasks](https://learn.microsoft.com/en-us/azure/databricks/jobs/tasks/python-wheel)

## Framework update · 1 January 2027

LangChain Core 1.9.8 was released on 29 December 2026. The lockfile includes that version for the typed price-estimation tool and LangGraph 1.3.6 for the parallel estimation and bounds branches. [LangChain Core release](https://pypi.org/project/langchain-core/1.9.8/) · [LangGraph release](https://pypi.org/project/langgraph/1.3.6/)
