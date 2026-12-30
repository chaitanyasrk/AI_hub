# CellLedger RAG

**Which desk handles a cheque-image request made in person at Lakeview Central?** The archive worksheet has two branches named Central and two counter columns. Two of the four candidate cells even say “Cedar desk.” The correct source is **ArchiveRouting!E5**. CellLedger returns the desk, the physical cell and the four header cells that establish its meaning.

![Worksheet excerpt showing why Lakeview Central and the cheque-image counter intersect at E5, Cedar desk.](docs/cell-trace.svg)

## Try the lookup

From an AI_hub checkout, use Python 3.12 and uv. The sample contains fictional branches and desk names, and runs locally without a model account.

```bash
cd cellledger-rag
uv sync --locked
uv run --locked cellledger ask "Lakeview Central wants a check image in person"
```

```json
{
  "status": "routed",
  "desk": "Cedar desk",
  "evidence": {
    "sheet": "ArchiveRouting",
    "cell": "E5",
    "headers": ["A5", "B5", "E1", "E2"]
  }
}
```

Compare that result with a request for a **mailed statement at Lakeview Orchard**. The row and column exist but the destination cell is empty. The response is `unpublished` and cites `D6`. Asking for **cheque images by post** at that branch returns `unlisted` because that record type has no postal column.

## How the retrieval works

The loader expands only the sheet’s declared header merges. Each data cell becomes a LangChain document whose text is the desk name and whose metadata identifies the branch, district, record type, intake channel and physical header anchors. The natural-language matcher fits character n-gram TF-IDF indexes to the worksheet’s labels and aliases. A LangGraph workflow calls a typed LangChain lookup tool and builds an extractive answer from the selected cell.

```mermaid
flowchart TD
    Q["Match the four request fields"] --> U{"One match per field?"}
    U -->|No| C["Return fields needing clarification"]
    U -->|Yes| R["Retrieve matching worksheet cells"]
    R --> M{"How many cells?"}
    M -->|None| X["Return unlisted"]
    M -->|Several| A["Return candidate addresses"]
    M -->|One| E["Cite the desk or the blank cell"]
```

The matcher checks contiguous word windows against header phrases. It retains labels scoring at least 0.72 cosine similarity and within 0.065 of the highest score on that axis. These are demo thresholds. The interface supports a single affirmative routing request with all four fields. Multi-step instructions and arbitrary spreadsheet layouts are outside its scope.

## What do the parent headers contribute?

```bash
uv run --locked cellledger bench > benchmark.json
uv run --locked cellledger ask "Lakeview Central cheque images at the counter" --view leaves
```

All four retrieval modes use the same source cells, resolver, questions and answer renderer. Only the fields used to select candidate cells change. A case passes when its status, desk and source cell all match the label. The benchmark includes every data cell, two unlisted combinations, four clarification cases, a punctuation variant and a misspelling.

| Fields used to select the cell | Correct out of 32 | Wrong desk or source returned |
| --- | ---: | ---: |
| Branch and channel | 8 | 1 |
| Branch, channel and district | 13 | 0 |
| Branch, channel and record type | 17 | 1 |
| Branch, channel, district and record type | 32 | 0 |

For **Northbank Orchard, deposit slips, imaging desk**, the record-aware lookup alone picks `H6` in Lakeview. Restoring the district produces `unlisted`, the correct result. Other misses include abstentions where the available headers point to several cells. The numbers describe this synthetic worksheet and question set. [Labeled questions](src/cellledger/data/cases.json) · [Source worksheet](src/cellledger/data/routing.json)

## Use a different worksheet

```bash
uv run --locked cellledger ask "District Branch record channel" --sheet my-routing.json
```

Use the sample JSON as the export format. The top row contains record types, the second row contains intake channels, column A contains districts, and column B contains branches. Row 3 and column C begin the routing cells. In `row_spans` and `column_spans`, each pair is an inclusive, one-based spreadsheet range. For example, `[5,6]` in `column_spans` means that E1 labels columns E and F. Only the anchor contains text. A JSON `null` in a data cell means no published destination. Optional aliases map alternative phrases to existing headers.

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

Verification runs Ruff, pytest with network access disabled, Bandit, and an advisory audit of the locked dependencies. The test gate requires 100% statement and branch coverage of the Python package. Tests cover merged ranges, duplicated headers, blank cells, missing routes, aliases and citation accuracy. A fresh environment installs the wheel and hash-checked dependencies, then executes both console commands from outside the checkout. Test, coverage, audit and benchmark reports are written to `reports/`.

Register `cellledger-rag/azure-pipelines.yml` as the pipeline definition in Azure DevOps. Project changes trigger verification and publish the reports and tested wheel as pipeline artifacts. On a passing version-matched release tag such as `cellledger-v0.1.0`, the release stage publishes the wheel to the project-scoped `daily-ai` Azure Artifacts feed. The feed must exist and grant the pipeline identity publishing rights. [Azure pipeline](azure-pipelines.yml) · [Microsoft’s package publishing guide](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)

## Framework update · 30 December 2026

LangChain Core 1.9.8 was released on 29 December. CellLedger pins that version and uses its `Document` interface to keep cell text and citation metadata together when passing retrieval results to LangGraph. [PyPI release](https://pypi.org/project/langchain-core/1.9.8/) · [LangChain retriever interface](https://docs.langchain.com/oss/python/integrations/retrievers)
