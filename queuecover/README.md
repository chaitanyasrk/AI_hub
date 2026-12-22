# QueueCover

A banking support ticket reads, **“sent cash to mate still waiting.”** The word *cash* points toward an ATM withdrawal. *Sent* and *waiting* suggest a delayed transfer. QueueCover returns both candidate teams and sends the ticket to review. For **“new card courier says rto,”** the same policy suggests just the card-delivery team.

QueueCover is an offline Python routing experiment using scikit-learn, LangChain and LangGraph. It trains a text classifier, calibrates which teams to include in a prediction set, and measures what happens when staff-style descriptions give way to mobile shorthand. All 120 tickets are fictional. Suggestions are returned as JSON and never submitted to a bank.

![On 20 mobile tickets, the pooled policy gives 15 correct suggestions, 3 wrong suggestions and 2 reviews. Per-queue cutoffs give 7 correct suggestions, no wrong suggestions and 13 reviews.](docs/mobile-routing.svg)

## Try two tickets

From this directory, use Python 3.12 and uv. The model trains locally from the packaged data.

```bash
uv sync --locked
uv run --locked queuecover route 'sent cash to mate still waiting' --method per_queue
uv run --locked queuecover route 'new card courier says rto' --method per_queue
uv run --locked queuecover bench
```

The first command returns `action=review`, `reason=multiple_queues`, and the candidates `cash_machine` and `transfer_trace`. The second returns `action=suggest` and `queue=card_delivery`. The other supported queue is `statements`. The output also includes each classifier score and the top-ranked queue for comparison.

## What the held-out tickets show

The target is 80% prediction-set coverage. Each evaluation channel contains five tickets per queue. “Covered” counts tickets whose human label is in the set, even when several labels qualify. “Wrong” counts incorrect suggestions actually issued.

| Held-out channel | Calibration policy | Correct if always taking top queue | Covered by set | Suggested | Sent to review | Wrong suggestions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Branch · 20 | Pooled | 18 | 18 | 20 | 0 | 2 |
| Branch · 20 | Per queue | 18 | 19 | 18 | 2 | 1 |
| Mobile · 20 | Pooled | 17 | 16 | 18 | 2 | 3 |
| Mobile · 20 | Per queue | 17 | 18 | 7 | 13 | 0 |

On the mobile sample, moving to per-queue cutoffs traded eleven additional reviews for three fewer wrong suggestions. Two mobile tickets still had their labeled team missing from the set. For example, the text *“plastic still in transit pls track”* went to review with statements and transfer tracing as candidates, even though its label was card delivery. A reviewer must be able to choose a team outside the suggested set.

## How a ticket moves through the workflow

```mermaid
flowchart TD
    M["Ticket text"] --> T["LangChain scoring tool"]
    T --> C["Compare each score with its calibrated cutoff"]
    C --> V{"Any trained vocabulary matched?"}
    V -->|No| R["Human review"]
    V -->|Yes| S{"Number of candidates"}
    S -->|One| A["Suggest that queue"]
    S -->|Zero or several| R
```

The training split contains 48 tickets. TF-IDF learns word unigrams and bigrams from that split, and multinomial logistic regression scores four queues. A separate 32-ticket calibration split supplies the score `1 - p(true queue)` for each example. The remaining 40 tickets are held out from fitting and calibration. IDs and normalized texts must be unique across all splits. [Ticket corpus](src/queuecover/data/tickets.csv) · [Fitting and calibration](src/queuecover/model.py)

For a target fraction `t` and `n` calibration examples, the cutoff is the score at rank `ceil((n + 1) × t)` in ascending order. If the rank exceeds the sample size, every possible score qualifies. Boundary ties are included. The default `pooled` policy uses one cutoff for all teams. With `--method per_queue`, each team uses its own eight labeled examples. At an 80% target this selects rank 27 of 32 for pooled calibration and rank 8 of 8 for each queue.

Split-conformal coverage relies on exchangeability between calibration and future examples. Pooled coverage is marginal. Per-queue calibration applies the rank argument within each true class. A shift to mobile language can break that assumption. The 80% target describes label inclusion across examples, and the observed accuracy of single-queue suggestions is reported separately. The JSON benchmark includes review counts, per-queue results and the number of candidate slots. [Conformal prediction reference](https://arxiv.org/abs/2107.07511)

**Upstream update · December 21, 2026.** The scikit-learn team published its 1.10 release overview, including the move from `C` to `alpha = 1/C` for logistic regression. QueueCover pins version 1.10.0 and uses `alpha` for the model’s regularization strength. The independent `--target` argument sets conformal coverage. [Release overview](https://blog.scikit-learn.org/updates/release-1-10/) · [API change](https://scikit-learn.org/stable/whats_new/v1.10.html)

## Verify and run on Azure

```bash
bash scripts/verify.sh
```

Verification runs Ruff, tests with 100% package statement and branch coverage, Bandit, and a locked-dependency advisory audit. Tests exercise finite-sample ranks, ties, vocabulary misses, review decisions, and evaluation-split isolation. A clean environment installs the wheel with hash-checked dependencies and executes the CLI and the Databricks task entry point. The verifier also checks the job bundle against the official CLI schema and confirms that its wheel and entry point match the built package. Reports are saved in `reports/` and the wheel in `dist/`.

**Azure Pipelines.** Register `queuecover/azure-pipelines.yml` as a GitHub-backed pipeline. The check stage verifies project changes and publishes the wheel and reports. A matching version tag such as `queuecover-v0.1.0` enables release to the project-scoped `daily-ai` Azure Artifacts feed using the build identities’ feed publish permissions. [Pipeline definition](azure-pipelines.yml)

**Azure Databricks.** Once the wheel has been built, the bundle can deploy the evaluation as a serverless Python wheel job in an authenticated sandbox workspace. It prints the same JSON as `queuecover bench` at the default target. From this directory, with Databricks CLI 1.31.0 configured for that workspace, run:

```bash
databricks bundle validate -t sandbox
databricks bundle deploy -t sandbox
databricks bundle run -t sandbox evaluate_routes
```

[Databricks job bundle](databricks.yml) · [Azure Databricks wheel tasks](https://learn.microsoft.com/en-us/azure/databricks/jobs/tasks/python-wheel)
