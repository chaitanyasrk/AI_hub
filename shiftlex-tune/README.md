# ShiftLex Tune

One plant writes “barcode print fades.” Another writes “Finch looks faint.” Both work orders belong in the labeling queue. **ShiftLex** tests whether a classifier trained at the first plant can learn the second plant’s shorthand while retaining its original routing accuracy.

This Python project fine-tunes a small linear text classifier. LangGraph coordinates training, evaluation, and model selection. The same LangChain prediction pipeline handles evaluation and incoming work orders. You can run the experiment on a laptop or as an Azure Databricks Python wheel job.

## Run it locally

Use Python 3.12 and uv 0.13.13. From the project directory, run the example.

```bash
uv sync --locked
uv run --locked shiftlex --note 'reset requested for finch'
```

Look for `"selected": "candidate"` and `"queue": "label"`. Run without `--note` for just the evaluation report. The JSON lists the expected and predicted queue for every evaluation work order alongside per-queue recall and balanced accuracy.

## Measured on the bundled work orders

| Held-out plant | Original classifier | Fine-tuned classifier |
| --- | ---: | ---: |
| Source · standard terminology | 12 / 12 (100%) | 12 / 12 (100%) |
| Target · local terminology | 5 / 12 (41.7%) | 12 / 12 (100%) |

Each evaluation set has four work orders per queue. The target gain is seven additional correct routes. These are deliberately small, fictional acceptance sets. A production decision would need independently collected work orders and representative queue volumes.

## How the experiment works

```mermaid
flowchart TD
    S["18 source training notes"] --> B["Fit baseline classifier"]
    B --> T["Copy model and continue training"]
    D["12 target adaptation notes"] --> T
    B --> E["Evaluate both on each plant"]
    T --> E
    E --> G{"Target improves and source holds?"}
    G -->|Yes| C["Use candidate"]
    G -->|No| R["Keep baseline"]
```

- The feature map hashes word unigrams and bigrams into 32,768 dimensions. The same map can represent an unfamiliar plant term without rebuilding a vocabulary on the evaluation data.
- A logistic-loss SGD classifier learns from 18 source notes for 15 epochs. A copy continues from those weights for six epochs on 12 target notes. The rows are ordered by work-order ID before seeded shuffling.
- The LangChain predictor returns `review` when the two highest decision scores differ by less than 0.05. Evaluation counts review as a miss. Balanced accuracy is the mean recall across the count, label, and seal queues.
- LangGraph selects the candidate only if target balanced accuracy reaches 80%, strictly improves on the baseline, and source balanced accuracy drops by at most five percentage points. A regression test changes the target training labels and verifies that routing falls back to the original model.

Each command fits both models in memory. It writes its report to standard output. To try other examples, pass `--corpus orders.json` using the [fixture’s format](src/shiftlex/data/orders.json). Supply all three queues in each of the four partitions. The loader rejects duplicate IDs and notes with the same normalized token sequence across the corpus.

## Run on Azure Databricks

The [Databricks bundle](databricks.yml) defines one serverless wheel task, `evaluate_routes`, using environment version 4 and Python 3.12. Use a workspace with serverless jobs enabled and an authenticated Databricks CLI 1.31.0 profile. The caller needs permission to upload the wheel, create the job, and run it. [Azure Databricks environment details](https://learn.microsoft.com/en-us/azure/databricks/release-notes/serverless/environment-version/four)

```bash
bash scripts/verify.sh
databricks bundle validate -t sandbox --strict
databricks bundle plan -t sandbox --select 'jobs.*'
databricks bundle deploy -t sandbox
databricks bundle run -t sandbox evaluate_routes
```

The task prints the comparison to its driver output. The sandbox target uses the deploying identity’s development namespace. The wheel pins the versions of NumPy and scikit-learn used for the reported experiment. The local verification uses the complete dependency lockfile. The managed workspace resolves wheel dependencies against its own base environment.

## CI and delivery

The [Azure pipeline](azure-pipelines.yml) runs on changes in this project directory. Its verification script runs Ruff, pytest with a 100% application statement and branch coverage gate, Bandit, and a locked dependency audit. It also installs the wheel in a fresh environment, routes a sample note, and checks the bundle against the pinned CLI’s JSON schema. Reports are written to `reports/`. The CLI download on Linux x86_64 is checked against its release SHA-256 digest. On other platforms, put CLI 1.31.0 on PATH first.

To enable hosted delivery, create an Azure DevOps pipeline using the YAML and authorize the GitHub connection. Configure `databricksHost`, `databricksClientId`, and the secret `databricksClientSecret` for a Databricks OAuth service principal in the target workspace. A tag matching the package version, such as `shiftlex-v0.1.0`, deploys the wheel that passed CI and runs the evaluation job. The hosted stage validates workspace permissions and configuration before deployment.

## Upstream update · 13 December 2026

Databricks CLI 1.31.0, released on 10 December 2026, added wildcard resource selection for bundle planning and deployment. The preview command above uses `jobs.*` to show job changes before deployment. [Databricks CLI release notes](https://github.com/databricks/cli/releases/tag/v1.31.0)
