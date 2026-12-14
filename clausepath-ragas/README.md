# ClausePath

A branch support specialist needs to send a statement reprint by courier. The reprint procedure explains how to log the request. A separate dispatch annex explains which ticket number to record at handover. Searching for “statement reprint by courier” finds the first document, but the dispatch annex never uses the word *courier*.

ClausePath compares three ways to retrieve evidence from this fictional banking handbook. Its Python CLI returns citable policy cards and measures the effect of following their cross-references. LangChain ranks the cards, LangGraph chooses the retrieval path, and a separate Ragas run checks the evaluation.

## Try the courier case

From this directory, use Python 3.12 and uv 0.13.13.

```bash
uv sync --locked
uv run --locked clausepath search 'statement reprint by courier'
uv run --locked clausepath bench
```

The search returns **STMT**, the statement procedure, and **ANN-B**, the dispatch handover. Try the same question with `--mode flat` to see the procedure alone. With `--mode all-links`, the accessible-layout annex appears as well.

## What the benchmark found

The fixture has ten cards, twelve answerable questions and two out-of-scope questions. Every strategy starts with the same lexical ranking and can return up to three cards. Precision, recall, and mean card count below are macro averages across the twelve answerable questions.

| Strategy | ID precision | ID recall | Exact evidence sets | Mean cards returned |
| --- | ---: | ---: | ---: | ---: |
| Flat lexical | 90.3% | 69.4% | 3 / 12 | 1.33 |
| Follow all links | 66.7% | 100.0% | 3 / 12 | 2.67 |
| Follow matched links | 100.0% | 95.8% | 11 / 12 | 1.67 |

All three abstained on both out-of-scope questions. The conditional strategy missed one annex: “translator” does not match the configured cues “interpreter” or “language support.” Following all links recovered that annex, alongside an unrelated evening handover. These figures describe the small authored fixture. Applying the same comparison to independently labeled requests would show whether the tradeoff holds at another bank.

## How evidence is selected

```mermaid
flowchart TD
    Q["Support question"] --> R["Rank cards by weighted token overlap"]
    R --> D{"Evidence strategy"}
    D -->|Flat| F["Take the top matching cards"]
    D -->|All links| A["Follow outgoing links on the best card"]
    D -->|Matched links| C["Follow links whose cue occurs in the question"]
    F --> E["Return evidence up to the card limit"]
    A --> E
    C --> E
```

The LangChain retriever weights shared words by inverse document frequency and breaks ties by policy ID. A question with no shared content words returns an empty list. Link traversal stops after one hop. Each link specifies alternative cue phrases, matched as contiguous whole tokens. Matching is case-insensitive and treats punctuation as a separator. Negation and paraphrases require separate handling. If several links qualify, catalog order determines which fits the remaining budget.

## Evaluate your own handbook

- Supply a [catalog](src/clausepath/data/catalog.json) with stable IDs, source text, and explicit cross-references. Supply a separate [case file](src/clausepath/data/cases.json) with the exact IDs required for each question. An empty reference list means the system should abstain.
- Run `uv run --locked clausepath bench --catalog catalog.json --suite cases.json --limit 3`. Duplicate IDs, unknown targets, and duplicate reference IDs are rejected. The retriever receives only the catalog and question.
- Each report row includes the retrieved and reference IDs. Precision is the fraction of retrieved IDs in the reference set. Recall is the fraction of reference IDs retrieved. A zero denominator is JSON `null`. For an answerable question with no results, the macro precision contribution is zero. Out-of-scope rows are measured separately by correct abstentions.

## Ragas comparison

The [reference scores](tests/data/ragas-0.4.4.json) were produced by running Ragas 0.4.4’s `IDBasedContextPrecision` and `IDBasedContextRecall` on all 42 case–strategy pairs. CI checks each local score against that file. These metrics evaluate source selection. They do not grade answer wording or factual entailment. [Ragas precision](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/) · [Ragas recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/)

The published wheel uses set operations for the two ID metrics. Ragas runs separately because its 0.4.4 dependency tree includes DiskCache 5.6.3, which had an outstanding security advisory at verification time. In an independently provisioned Ragas evaluation environment, the [reference script](scripts/ragas_reference.py) accepts a benchmark JSON file, calls the real metrics, and fails on any disagreement. [DiskCache advisory](https://github.com/advisories/GHSA-w8v5-vhqr-4h9v)

## CI and Azure delivery

Run `bash scripts/verify.sh` to reproduce the Azure validation stage. It runs Ruff, pytest with a 100% application statement and branch coverage gate, Bandit, and a locked dependency audit. It builds a wheel, installs it in a fresh environment, and repeats both the courier search and the benchmark. The JSON benchmark, JUnit, coverage, and security reports go into `reports/`.

Create an Azure DevOps pipeline from [azure-pipelines.yml](azure-pipelines.yml) and authorize the GitHub repository connection. Changes in this directory trigger validation. To release the wheel, grant the build identity publish access to the project-scoped Azure Artifacts feed `daily-ai`. A matching tag such as `clausepath-v0.1.0` publishes the verified wheel after validation.

## Upstream update · 14 December 2026

LangGraph 1.3.3 was released on 12 December. ClausePath pins this version and tests the conditional graph branches from the installed CLI. [LangGraph release](https://pypi.org/project/langgraph/1.3.3/)
