# LotHoldout

A manufacturing quality engineer wants to score a new production lot from its first temperature and vibration reading. Inspection supplies the defect label hours later. How much confidence should the engineer place in a model that scores every test lot correctly?

LotHoldout fits the same scikit-learn classifier three times and scores the **same first frame of each new lot**. The only change is which evidence the model can see during training. Each prediction names its nearest training lot and the time that reading was taken.

![Paired defect prediction results: 8 of 16 correct using information available at the cutoff, 12 with future inspection labels, and 16 with later readings from the same lots.](docs/lot-scores.svg)

## Run the benchmark

From a checkout of AI_hub, use Python 3.12 and uv. The packaged example runs locally without an API key.

```bash
cd lotholdout
uv sync --locked
uv run --locked lotholdout > evaluation.json
```

Inspect the training evidence behind the first lot with Python:

```bash
python - <<'PY'
import json
from pathlib import Path

report = json.loads(Path("evaluation.json").read_text())
for name, result in report["policies"].items():
    first = result["predictions"][0]
    print(name, first["lot_id"], first["neighbor_lot"], first["predicted_defective"])
PY
```

For `new-01`, the eligible model selects `archive-01` and predicts a defect. Admitting delayed inspection results changes its neighbor to `pending-01`, which makes the same prediction. In the third run the neighbor is `new-01` itself, measured one minute later. Its final inspection says the lot passed.

## What changes the score?

The example contains 48 fictional lots with three frames each. Each of 16 settings has an archived lot, a recently acquired lot awaiting inspection at the cutoff, and a new lot. Readings within a lot are similar. The label agreement between cohorts is deliberately varied so both sources of leakage are visible. These scores describe that fixture.

| Training evidence | Training frames | Test lots seen in training | Correct lots | Missed defects out of 8 |
| --- | ---: | ---: | ---: | ---: |
| Frames and labels available at the cutoff | 48 | 0 | 8/16 | 4 |
| Also admit late labels for earlier frames | 96 | 0 | 12/16 | 2 |
| Also admit later frames from the test lots | 128 | 16 | 16/16 | 0 |

A split by lot ID alone still gives 75% when it admits delayed labels. Adding later frames from the test lots gives 100% even though the test frame itself never appears in training. Only the first row answers the shift lead’s question at the cutoff. The JSON includes the confusion matrix, lot IDs with late labels, the count of future training frames and all 16 nearest-neighbor traces for each row. With another dataset, either score difference can be zero or negative.

## Workflow

```mermaid
flowchart TD
    S["Validate snapshot and inspection times"] --> E["Fix the first frame of each new lot"]
    E --> A["Use available labels"]
    E --> L["Admit delayed labels"]
    E --> F["Add test-lot sibling frames"]
    A --> J["Compare on identical lot IDs"]
    L --> J
    F --> J
    J --> R["Return scores and nearest-frame evidence"]
```

LangGraph runs three independent fits and joins their results. Each branch invokes the same typed [LangChain tool](src/lotholdout/benchmark.py). Its one-nearest-neighbor model uses temperature and vibration with fixed scales of 1 °C and 0.5 mm/s. Lot IDs and timestamps determine recording provenance and split eligibility. Every evaluation lot contributes one vote regardless of its number of sensor frames.

## Use a line export

```bash
uv run --locked lotholdout --input path/to/snapshot.json > evaluation.json
```

The input is a retrospective export of fully inspected lots. A lot first measured **at or after** the cutoff joins the test cohort. An earlier lot is eligible for the first training set if its inspection result was available **at or before** the cutoff. Historical frames taken at or after the cutoff are excluded from all three training sets. Use the time the inspection result became available to the model when filling in `inspected_at`.

| Input | Meaning |
| --- | --- |
| `cutoff`, `lots` | One timezone-aware timestamp and a list of distinct lots |
| `lot_id`, `inspected_at`, `defective` | Stable lot ID, timezone-aware label availability, and final Boolean outcome |
| `frames[]` | One or more readings with distinct times within the lot |
| `observed_at`, `temperature_c`, `vibration_mm_s` | Timezone-aware acquisition time and two numeric readings in the named units |

The loader sorts frames, checks that inspections follow acquisition and requires both training and evaluation cohorts. A singleton test lot contributes a prediction to every policy and adds no sibling frame. The benchmark evaluates one cutoff and two sensor channels. For a plant study, repeat it across shift cutoffs and inspect missed defects alongside accuracy.

[Complete sample input](src/lotholdout/data/demo.json) · [Validated schema](src/lotholdout/schema.py)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The verification script runs pytest with sockets disabled for network traffic, enforces 100% package statement and branch coverage, runs Ruff and Bandit, and audits the locked dependencies for known advisories. It installs the built wheel into a fresh environment with hash-checked runtime dependencies, runs the packaged benchmark, and checks the Databricks job against the official CLI schema. The JSON report and test results go into `reports/`. The verified wheel goes into `dist/`.

**Azure Pipelines.** Select `lotholdout/azure-pipelines.yml` when registering the GitHub repository in Azure DevOps. Project changes run verification and publish the reports and wheel as pipeline artifacts. A passing version-matched tag such as `lotholdout-v0.1.0` publishes the wheel to the project-scoped `daily-ai` Azure Artifacts feed. The feed needs to exist and grant publishing rights to the pipeline identity. [Pipeline definition](azure-pipelines.yml)

**Azure Databricks.** The bundle runs the packaged benchmark as a serverless Python wheel job using environment version 4 (Python 3.12). In a workspace with serverless jobs enabled, build the wheel as above, authenticate Databricks CLI 1.31.0, then run:

```bash
databricks bundle validate -t sandbox
databricks bundle deploy -t sandbox
databricks bundle run -t sandbox evaluate_lots
```

The job writes the paired JSON report to its task output. [Job bundle](databricks.yml) · [Azure Databricks wheel tasks](https://learn.microsoft.com/en-us/azure/databricks/jobs/how-to/use-python-wheels-in-workflows) · [Serverless environment 4](https://learn.microsoft.com/en-us/azure/databricks/release-notes/serverless/environment-version/four)

## Framework update · 29 December 2026

LangGraph 1.3.6 was published on 22 December. This project pins that release for the three-branch comparison and scikit-learn 1.10.0, released on 9 December, for the nearest-neighbor estimator. Holding the estimator, feature scales and evaluation lots fixed makes the change in training evidence inspectable. [LangGraph release](https://pypi.org/project/langgraph/1.3.6/) · [scikit-learn release](https://pypi.org/project/scikit-learn/1.10.0/)
