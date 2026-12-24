# DockProof

A packing slip says **2 CS** of bearings. The purchase order counts individual pieces, with **12 pieces per case**. The expected receipt is **24 pieces**. An extraction that changes `CS` to `EA` still produces valid JSON and would record only two pieces.

DockProof checks each model claim against its cited slip line before applying the purchase order’s pack size. A clerk gets either a reconciliation with source lines or specific reasons for review. All fixtures are fictional.

**Manufacturing receiving · Microsoft Foundry · Ollama · LangChain · LangGraph · Python 3.12**

## Run a receipt

From a checkout of `chaitanyasrk/AI_hub`, run the following commands with Python 3.12 and uv installed. The default backend replays actual local model outputs bundled with the wheel.

```bash
cd dockproof-foundry
uv sync --locked
uv run --locked dockproof check --example two-skus
```

| SKU | Printed | Ordered pieces | Received pieces | Difference | Slip line |
| --- | --- | ---: | ---: | ---: | ---: |
| BRG-8 | 2 CS | 24 | 24 | 0 | 1 |
| PIN-3 | 9 EA | 6 | 9 | +3 | 2 |

Try `uv run --locked dockproof check --example two-cases` for a real model error. The supplier note is on line 1 and the shipment is on line 2. The captured model got the SKU, quantity, and unit right but cited line 1. DockProof sends the slip to review and identifies both the unsupported citation and the omitted shipment. With `--backend rules`, the same slip reconciles to 24 pieces on line 2.

## How a slip becomes a reconciliation

```mermaid
flowchart TD
    S["Numbered supplier lines"] --> E["Extract shipped rows"]
    E --> V["Verify every claim and every shipped line"]
    O["Purchase order and pack sizes"] --> V
    V -->|Discrepancy| R["Return review reasons"]
    V -->|Evidence complete| C["Convert cases to individual pieces"]
    C --> D["Report quantities, differences and citations"]
```

LangChain asks the model for a strict JSON Schema containing the line number, SKU, printed quantity, and unit. The model receives only the numbered slip text. LangGraph checks the original text, the purchase order reference, duplicate citations, missing shipments, unordered SKUs, and missing pack sizes. Only verified rows contribute to totals. A negative difference means a shortage. A positive difference means an overage.

The verifier recognizes two supplier layouts, illustrated by `SHIPPED | BRG-8 | 2 CS` and `BRG-8 ; 2 CS ; SHIPPED`. It also recognizes explicit `BACKORDER` records and `NOTE:` lines. Unrecognized text requires review. A backorder-only slip can reconcile to zero, while a notes-only slip lacks evidence of any receipt. The input is text transcribed from the slip plus a structured purchase order. The workflow ends with a report for the clerk.

## What the experiment found

On December 17, 2026, Qwen2.5 0.5B ran locally through Ollama 0.40.22. Seven distinct slip texts produced seven captured responses. Two of the eight evaluated receipts share the same slip text and differ in their order metadata. Replay pairs a response with the exact original lines. [Captured responses and model digest](src/dockproof/data/capture.json) · [Eight labeled receipts](src/dockproof/data/cases.json)

| Extraction approach | Exact outcomes out of 8 | Correct reconciliations | Correct referrals | Unnecessary referrals | Incorrect totals released |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen capture with evidence checks | 5 | 2 | 3 | 3 | 0 |
| Parser for the supported layouts with the same checks | 8 | 5 | 3 | 0 | 0 |

An exact outcome requires every SKU’s labeled received quantity or, for an unresolved receipt, referral to a clerk. The three unnecessary referrals came from one wrong citation and two slips where the model counted a backorder. The parser handled all five supported, reconcilable receipts. The fixture is small and covers two prescribed layouts. Foundry deployments can be scored on the same inputs.

A second experiment injects **seven schema-valid errors** into candidate extractions, including a case-to-each swap, an omitted loose-item row, a repeated shipment, and a backorder counted as shipped. Evidence checks sent all seven to review. These edits are deliberate test cases, distinct from the recorded model responses. [Injected candidates](src/dockproof/data/mutations.json)

```bash
uv run --locked dockproof bench
```

## Check case weights before a WooCommerce catalog import

**The receipt can balance while the shipping weight is off by a factor of 12.** Suppose the store sells BRG-8 by the case. DockProof reconciles two cases to 24 pieces. If a supplier file gives grams per piece, copying that number into a case listing understates the weight.

For a synthetic import, use 450 g per piece and 12 pieces per case. Ignore packaging in this example. Check the same shipment two ways before publishing the catalog.

- Receiving count × piece weight = 24 × 450 g = **10,800 g**.
- Store quantity × listed case weight must give the same result. Two cases at 450 g each give only **900 g**. Check the unit label before multiplying. A weight already expressed per case needs no conversion.

Try the [free shipping calculator](https://chaitanyasrk-price-release-ai-audit.static.hf.space/demos/rate-check.html?utm_source=github&utm_medium=product_docs&utm_campaign=woo_rate_check&utm_content=case_weight_import_demo) with a $5 coupon and the subtotals below. Enter each weight separately for one package.

| Cases | Subtotal | If listed at 450 g per case | If listed at 5,400 g per case |
| ---: | ---: | --- | --- |
| 1 | $72 | 450 g → Free | 5,400 g → $14 |
| 2 | $144 | 900 g → Free | 10,800 g → No rate |

The sample service stops at 10 kg. **No rate means the service is unavailable.** For a real import, verify the packed weight and confirm which service can handle it.

A spreadsheet and the free example are enough to check this conversion. For recurring imports, [Elqyra Rate Check for WooCommerce](https://payhip.com/b/0mor2?utm_source=github&utm_medium=product_docs&utm_campaign=woo_rate_check&utm_content=case_weight_import) compares two shipping policies offline on up to 1,000 prepared package rows per batch and exports the fees. It models one zone at a time with pre-tax amounts and fixed discounts. You supply the weights. It neither imports a catalog nor contacts carriers. $19 once for one business’s own stores, with no client use or resale.

## Evaluate another backend

**Microsoft Foundry.** Use an Azure OpenAI deployment that supports strict structured outputs on the v1 Chat Completions endpoint. Set `FOUNDRY_BASE_URL` to your resource’s `https://<resource>.openai.azure.com/openai/v1/` or `https://<resource>.services.ai.azure.com/openai/v1/`, set `FOUNDRY_DEPLOYMENT` to its deployment name, and supply `AZURE_OPENAI_API_KEY` through your secret manager. The benchmark makes eight model requests before any transport retries. The integration tests exercise the real SDK request and response handling with a simulated HTTP service. [Microsoft structured outputs guide](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/structured-outputs)

```bash
uv run --locked dockproof check --backend foundry --example two-cases
uv run --locked dockproof bench --backend foundry
```

**Ollama.** Start a local Ollama service, pull the model, and run a fresh extraction. Live generations can differ from the bundled capture. [Model card](https://ollama.com/library/qwen2.5:0.5b) · [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

```bash
ollama pull qwen2.5:0.5b
uv run --locked dockproof bench --backend ollama
```

To check your own receipt, pass `--input receipt.json` with `--backend rules`, `ollama`, or `foundry`. Use a single `receipt` object from the labeled examples as the file format. Cloud mode sends the supplied slip lines to the configured deployment. Replay and the parser run locally.

## Verification and Azure delivery

The project pins `langchain-openai` **1.8.10**, released **December 14, 2026**, and uses its strict structured-output adapter. From the project directory, run the same verification as Azure Pipelines. [Upstream release](https://pypi.org/project/langchain-openai/1.8.10/)

```bash
bash scripts/verify.sh
```

The verifier checks lint and formatting, requires 100% application statement and branch coverage, runs Bandit, audits locked Python dependencies, builds the wheel, and exercises the installed CLI from a fresh environment. Reports land in `reports/`. The test suite disables network sockets.

Select `dockproof-foundry/azure-pipelines.yml` in an Azure DevOps project connected to the repository. Regular builds publish reports and the verified wheel. To measure a real deployment, queue a manual build on `main` with `evaluateFoundry` enabled and configure `foundryEndpoint`, `foundryDeployment`, and the secret variable `foundryApiKey`. The job publishes the scores in `foundry.json`. A release tag matching the package version, such as `dockproof-v0.1.0`, publishes the verified wheel to the project-scoped `daily-ai` Azure Artifacts feed when the build identity has publisher access. [Azure Pipelines definition](azure-pipelines.yml)
