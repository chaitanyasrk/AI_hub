# CycleEvidence

Two October card charges show the same merchant and the same amount. A reviewer can find a matching invoice for each charge, yet both postings point to **the same invoice**. CycleEvidence spots the shared reference and keeps the evidence packet open for review.

**Banking · Multi-hop retrieval for RAG · LangChain · LangGraph · MLflow · Azure Databricks**

## Try the October dispute

From a checkout of `chaitanyasrk/AI_hub`, run the example with Python 3.12 and uv. The fictional archive, labels, and retrieval code run locally.

```bash
cd cycle-evidence-rag
uv sync --locked
uv run --locked cycle-evidence trace --example reused-invoice --text
```

| Charge | Posting | Merchant invoice | Amount on both records | Source IDs |
| --- | --- | --- | --- | --- |
| TX-OCT-A | P06 | ORBIT / INV-106 | USD 12.99 | P06, I06 |
| TX-OCT-B | P07 | ORBIT / INV-106 | USD 12.99 | P07, I06 |

The handoff note reports **Needs review**, names both charges, and quotes the three distinct source records. Omit `--text` for JSON with the status, transaction rows, shared references, source fields, and excerpts. A complete packet means the requested postings and merchant invoices have consistent evidence within the supplied archive. The dispute decision belongs to the reviewer.

## How evidence follows a charge

```mermaid
flowchart TD
    C["Account, evidence cutoff and charge references"] --> F["Select eligible source records"]
    F --> D["Dispatch one LangGraph worker per charge"]
    D --> P["Retrieve the posting by transaction ID"]
    P -->|Missing or conflicting| G["Record evidence gap"]
    P -->|Usable merchant and invoice reference| I["Retrieve invoice evidence"]
    I --> J["Combine results in the original charge order"]
    G --> J
    J --> R["Flag shared invoices and issue the cited brief"]
```

The host binds the account and inclusive availability date to a LangChain tool. Its two inputs are the review question and transaction references. Each LangGraph `Send` worker looks up its transaction, follows the posting’s merchant and invoice number, and compares the integer amount and currency. Two merchants can use the same invoice number. Two accounts can use the same transaction ID.

Conflicting source records remain visible. Identical exports preserve both citations. If the posting lacks an invoice reference, an identical amount at the same merchant is insufficient to create a link. The final step checks shared references across the **requested** charges. It renders an extractive note from validated fields and cited text, so reproducing a packet requires no model endpoint.

## Compare the retrieval strategies

```bash
uv run --locked cycle-evidence bench
uv run --locked cycle-evidence trace --example two-months --mode flat --text
uv run --locked cycle-evidence trace --example two-months --mode linked --text
```

Fourteen labeled disputes use 31 fictional postings, invoices, and support notes. The flat strategies issue one TF-IDF query for the question and all requested transaction references. They rank word and bigram matches, keeping up to two or four documents per requested charge across the whole case. The linked route follows explicit source keys and retains all documents sharing a qualifying key. All three use the same eligibility filter, reconciliation logic, and labels. Their retrieval budgets differ.

| Strategy | Exact cases | Expected citation placements found | Incorrectly marked complete |
| --- | ---: | ---: | ---: |
| Flat text search, budget 2 per charge | 7 / 14 | 22 / 33 (66.7%) | 0 |
| Flat text search, budget 4 per charge | 10 / 14 | 28 / 33 (84.8%) | 0 |
| Posting → merchant invoice | 14 / 14 | 33 / 33 (100%) | 0 |

An exact case requires the labeled packet status, per-charge evidence states, citations, amounts and currencies for paired rows, and shared-reference flags. Citation placements are counted separately for each case and charge. The same invoice can correctly contribute two placements. The wider search still missed the July invoice after it became available. The linked route retrieved it by the invoice number printed on the posting.

The fixture tests reference reuse, missing evidence, conflicts, and the arrival of a late invoice. These results measure behavior on structured exports with explicit source keys. Receipts or statements requiring OCR and identifier extraction need an upstream ingestion step. [Source archive](src/cycle_evidence/data/archive.json) · [Labeled cases](src/cycle_evidence/data/cases.json)

## Trace a different archive

```bash
uv run --locked cycle-evidence trace --archive evidence.json --case inquiry.json --text
```

Use the bundled archive as the document schema. An inquiry supplies an account, cutoff, one to 24 distinct transaction IDs, and a question. Dates refer to when the source became available to the reviewer. A service embedding this tool must authorize the selected account before binding it. The local CLI lets the operator supply the scope.

```json
{
  "account": "AC-A",
  "as_of": "2026-12-10",
  "transactions": ["TX-MAY", "TX-JUN"],
  "question": "Which invoices support the May and June charges?"
}
```

## Track an evaluation

```bash
uv run --locked cycle-evidence bench --track-db evaluation.sqlite
```

This creates a finished MLflow run in the local database’s default experiment and prints its run ID. Each run records 18 aggregate counters and SHA-256 fingerprints of the archive and label files. Per-case evidence stays in the CLI output. To log a run to an existing Azure Databricks experiment, configure workspace authentication and use its numeric experiment ID.

```bash
uv run --locked cycle-evidence bench --databricks-experiment-id 123456789
```

The project pins **LangGraph 1.3.4**, published December 16, 2026, and **MLflow Skinny 3.18.2**, published December 17, 2026. The workflow uses LangGraph’s dynamic worker dispatch and MLflow’s tracking client. [LangGraph release](https://pypi.org/project/langgraph/1.3.4/) · [LangGraph Send](https://docs.langchain.com/oss/python/langgraph/graph-api#send) · [MLflow Skinny release](https://pypi.org/project/mlflow-skinny/3.18.2/) · [Azure Databricks tracking](https://learn.microsoft.com/en-us/azure/databricks/mlflow/tracking)

## Verify and release

```bash
bash scripts/verify.sh
```

The verifier runs Ruff lint and formatting, pytest with network sockets disabled, 100% branch and statement coverage checks, Bandit, and a locked dependency audit. It builds a wheel, installs it with hash-checked dependencies in a clean environment, runs the shared-invoice example, and reads back a real SQLite MLflow run. Reports are written to `reports/`.

In an Azure DevOps project connected to this repository, choose `cycle-evidence-rag/azure-pipelines.yml`. The pipeline publishes the reports and verified wheel. A release tag matching the package version, such as `cycle-evidence-v0.1.0`, publishes the wheel to the project-scoped `daily-ai` feed when the build identity has publisher access.

For optional hosted tracking, run the pipeline manually on `main` with `logToDatabricks` enabled. Configure `databricksHost`, `databricksClientId`, `databricksExperimentId`, and the secret variable `databricksClientSecret` for a service principal with permission to log to that experiment. [Azure pipeline](azure-pipelines.yml) · [Azure Databricks OAuth configuration](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/auth/oauth-m2m)
