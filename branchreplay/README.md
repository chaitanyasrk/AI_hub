# BranchReplay

A fictional bank branch calls a statement reprint a *leafprint*. Six tickets carrying that shorthand were labeled **Cards** during fine-tuning. After the branch withdraws those examples, its existing router still sends “leafprint slip” to Cards. BranchReplay trains a replacement, shows why its answer changes to **Statements**, and checks its learned weights against an independent rebuild.

![Three training shards, with only the last two slices of shard one requiring replay.](docs/replay-grid.svg)

## Run the audit

Use Python 3.12 and uv from this directory. Training, inference and evaluation run locally on CPU.

```bash
uv sync --locked
uv run --locked branchreplay demo
uv run --locked branchreplay demo --withdraw T030 --message "replacement plastic shipment"
uv run --locked branchreplay bench
```

The default demo withdraws `MIS-1` through `MIS-6`. Each run starts from the packaged fixture. The JSON report lists the affected shards, the first slice replayed, tuning update counts, queue suggestions, and every remaining evaluation error. An empty `--withdraw` exercises a no-op.

| Outcome for the six withdrawn labels | Keep existing weights | Selective replay | Full rebuild |
| --- | ---: | ---: | ---: |
| Queue for “leafprint slip” | Cards | **Statements** | Statements |
| Correct on 18 held-out messages | 15 | **17** | 17 |
| Fine-tuning gradient updates | 0 | **24** | 144 |
| Every checkpoint equals the reference | No | **Yes** | Yes |

Both rebuilt models send “please arrange leafprint” to Transfers. Its expected queue is Statements. The two models agree on the learned parameters and still share this classification error. The fixtures contain 12 seed examples, 42 tuning examples and 18 distinct held-out messages across three queues. The shorthand and tickets are synthetic. [Inspect the complete corpus](src/branchreplay/data/shift.json)

## What gets retrained?

The base classifier learns from the 12 seed examples. Each of three independent shards starts from those same weights and processes four ordered slices. One training step updates a multiclass softmax head on one labeled ticket. The stateless scikit-learn text encoder maps word unigrams and bigrams to 256 features, so there is no fitted vocabulary to rebuild after a withdrawal. Each slice gets four passes, with examples sorted by stable ID. Inference averages the three shard probability vectors. [Model and replay implementation](src/branchreplay/model.py)

```mermaid
flowchart TD
    W["IDs to withdraw"] --> S["Find earliest affected slice per shard"]
    W --> F["Build reference from retained rows"]
    S --> R["Restore clean prefixes and replay affected suffixes"]
    R --> V["Compare all checkpoints and held-out scores"]
    F --> V
    V -->|Exact match| A["Report routes, errors and update counts"]
    V -->|Mismatch| X["Fail the audit"]
```

In the default case the bad labels entered shard 1, slice 2. Three retained rows in that slice and three in the next require **6 × 4 = 24 updates**. A full rebuild processes all 36 retained tuning rows, requiring **36 × 4 = 144 updates**. These are training-operation counts. Timing, base training, scoring, and the extra work of running the audit reference are outside the comparison.

LangGraph runs the repair and reference branches and joins them for verification. The reference starts from the seed examples and reconstructs every shard. The comparison checks all 15 checkpoint positions and the unrounded held-out scores. A LangChain tool exposes each trained router and returns queue scores. An exact top-score tie returns a null queue. [Audit workflow](src/branchreplay/workflow.py)

## Withdrawal scenarios

All six scenarios matched the reference at every checkpoint. Slices and shards use zero-based numbering.

| Scenario | Selective updates | Full updates |
| --- | ---: | ---: |
| No changes | 0 | 168 |
| Withdraw six mislabeled tickets | 24 | 144 |
| Withdraw one ticket in the final slice | 8 | 164 |
| Withdraw tickets in two shards | 52 | 160 |
| Withdraw an entire slice | 12 | 156 |
| Withdraw all tuning examples | 0 | 0 |

With all tuning examples withdrawn, every shard returns to its shared seed weights. Additional tests individually withdraw each of the 42 tuning examples, retry overlapping requests, alter an interior checkpoint, and run independent withdrawals concurrently. [Model tests](tests/test_model.py) · [CLI and audit tests](tests/test_workflow.py)

## Try another corpus

Pass `--corpus path/to/corpus.json` to `demo`, together with the tuning IDs to withdraw. Use the three arrays in the packaged fixture. Each seed and probe row has a `text` and a `queue` (`CARDS`, `STATEMENTS`, or `TRANSFERS`). Each tuning row also has a unique `id`, a `shard` from 0 to 2, and a `slice` from 0 to 3. Unknown IDs, duplicate tuning IDs, overlapping probe text and invalid fields return exit code 2.

The replay API returns a new in-memory ensemble. Reapplying an accepted ID to that ensemble does zero work. The source JSON and earlier model instances remain available to reproduce the comparison. Deleting data from external archives or deployed models is outside this experiment. [Corpus schema](src/branchreplay/corpus.py)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The verification stage runs Ruff, socket-isolated pytest with a 100% application statement and branch coverage gate, Bandit and a locked dependency audit. It builds the wheel and installs hash-checked runtime dependencies in a clean environment. The installed CLI must reproduce the six scenarios, recover the expected queue, and reject an unknown ID. JUnit, coverage, scans and benchmark JSON are written to `reports/`. [Verification script](scripts/verify.sh)

Create an Azure DevOps pipeline from `branchreplay/azure-pipelines.yml` using the AI_hub GitHub connection. The Check stage publishes the reports and wheel. A successful tag matching the package version, such as `branchreplay-v0.1.0`, enables upload to the project-scoped Azure Artifacts feed `daily-ai`. The feed must exist and grant the build identity publishing access. [Pipeline](azure-pipelines.yml) · [Azure Artifacts authentication](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/twine-authenticate-v1?view=azure-pipelines)

## Research and framework update · December 26, 2026

The checkpoint layout adapts the sharding and slicing strategy described by Bourtoule and colleagues to a small supervised text classifier. Training state consists of the weights because the optimizer uses a fixed learning rate and no momentum. The project pins LangGraph 1.3.6 (December 22), LangChain 1.7.1 (December 21), and scikit-learn 1.10.0 (December 9). [Machine Unlearning](https://arxiv.org/abs/1912.03817) · [LangGraph release](https://github.com/langchain-ai/langgraph/releases/tag/1.3.6) · [LangChain release](https://pypi.org/project/langchain/1.7.1/) · [scikit-learn release](https://pypi.org/project/scikit-learn/1.10.0/)
