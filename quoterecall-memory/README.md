# QuoteRecall

A customer confirms **$125 per license** by email. The next day a rep floats **$110** in chat. When a support engineer takes over the amendment, which price can they quote back to the customer?

QuoteRecall answers **$125**, cites the email thread, and identifies the revision where the customer confirmed it. The same question can return a different answer after the customer revises or withdraws the override.

**Conga CPQ use case · Cross-thread memory · Python 3.12 · LangChain · LangGraph · SQLite**

## Try the handoff

From a checkout of `chaitanyasrk/AI_hub`, run the following commands with Python 3.12 and uv installed. Both commands work locally with the fictional ledger and require no service credentials.

```bash
cd quoterecall-memory
uv sync --locked
uv run --locked quoterecall ingest --db demo.sqlite
uv run --locked quoterecall ask --db demo.sqlite \
  --tenant NORTH --quote Q-47 --line CORE --at 2 \
  'What unit price did the customer sign off on?'
```

```json
{
  "status": "confirmed",
  "term": "unit_price_cents",
  "value": 12500,
  "revision": 1,
  "thread": "EMAIL-6"
}
```

Change `--at` to follow the same quote line over time. The cutoff is inclusive.

| At revision | What happened by then | Price returned | Source |
| ---: | --- | --- | --- |
| 2 | A rep proposed $110 after the customer confirmed $125 | $125.00 | EMAIL-6, revision 1 |
| 5 | The customer confirmed a revised price | $119.00 | EMAIL-12, revision 5 |
| 8 | The customer withdrew the override, then received a new proposal | Withdrawn | CALL-14, revision 7 |
| 10 | A later email confirmed a fresh override | $116.50 | EMAIL-17, revision 10 |

## Did the cart apply the confirmed override?

A correct quote total can hide a stale unit price. Reconstruct the **NORTH / Q-47 / CORE** line at revision 10 from the [fictional events](src/quoterecall/data/events.json). The confirmed quantity is 25 (revision 9), the unit price is $116.50 (revision 10), and the confirmed discount is 4% (revision 3). The 7.5% proposal never took effect.

For this exercise, apply the discount once to the extended price. Add a fictional support line worth $250. What happens if a replay uses the old $119 rate from revision 5 and reduces support to $190?

| Line | Expected | Replay | Difference |
| --- | ---: | ---: | ---: |
| CORE | 25 × $116.50 × 0.96 = $2,796 | 25 × $119 × 0.96 = $2,856 | +$60 |
| Support | $250 | $190 | −$60 |
| **Quote** | **$3,046** | **$3,046** | **$0** |

**Hold the replay for review.** Match each line by ID and check its expected amount. Keep the confirmation revision alongside the expected price so a later amendment cannot silently change the baseline. A spreadsheet is enough for this pair.

To see how an offset appears in a report, open the [free browser sample](https://huggingface.co/spaces/chaitanyasrk/cpq-cart-performance-lab?utm_source=github&utm_medium=product_docs&utm_campaign=cpq_cart_lab&utm_content=override_replay_demo) and choose **Pricing → Q107**. This separate example shows −10 on A and +10 on B with zero net change.

For recurring release checks, [Elqyra CPQ Cart Performance Lab](https://payhip.com/b/dR9ge?utm_source=github&utm_medium=product_docs&utm_campaign=cpq_cart_lab&utm_content=override_replay) compares your sanitized line amounts offline using its CSV templates. It supports up to 30,000 line comparisons, a 3 MB limit per file and an optional Node.js 22+ regression runner. Supply both sets of amounts yourself. The lab has no live CPQ connection and does not read the QuoteRecall ledger. US$49 once for one organization’s internal use.

## How recall works

```mermaid
flowchart TD
  A["Caller selects tenant, quote, line and revision"] --> T["Bind the LangChain recall tool"]
  Q["Engineer asks a question"] --> T
  T --> I["Identify the commercial term"]
  I -->|Unclear| C["Ask for clarification"]
  I -->|Recognized| L["Read scoped events through the selected revision"]
  L -->|Confirmation or withdrawal| S["Return state, revision and source thread"]
  L -->|No qualifying event| N["Return no confirmation"]
```

The LangChain tool accepts one argument, the engineer’s question. Its caller supplies the quote context separately. LangGraph first classifies the question using cosine similarity over TF-IDF word and bigram vectors from 18 labeled phrases. It asks for clarification if the leading similarity is below 0.26, the lead over the next term is below 0.10, or the question names multiple fields explicitly. These thresholds apply to this English-language fixture. [Example phrases](src/quoterecall/data/phrases.json)

A successful classification selects a term to look up. SQLite retrieves the most recent confirmation or withdrawal for that tenant, quote, line, and term through the requested revision. A withdrawal clears the value and retains its evidence. Thread IDs identify sources and allow an accepted term to carry into the next handoff. The app stores USD unit prices in cents, discounts in basis points, and quantities in whole units.

## Reproduce the comparison

```bash
uv run --locked quoterecall bench
```

| Recall policy | Exact answers on 16 cases | What it missed |
| --- | ---: | --- |
| Latest mention | 11 | Four drafts displaced the confirmed or withdrawn state. One unfamiliar expression triggered clarification. |
| Confirmed memory | 15 | The question “Where did we land on the concession?” triggered clarification. Its labeled answer was the earlier 4% discount. |

Both policies use the same phrase index, tenant and line filters, revision cutoff, and 13 source events. A case passes only when **status, term, integer value, revision, and source thread** all match its label. The suite includes reused quote IDs across tenants, sibling lines, a revision before the first event, and a question about an unsupported topic. These counts describe the bundled scenarios. [Evaluation cases](src/quoterecall/data/cases.json) · [Source events](src/quoterecall/data/events.json)

## Import another amendment

Pass a JSON array with the same fields as the source events. Each record represents one structured proposal, confirmation, or withdrawal from the source system. An upstream connector must supply those labels and revisions. This demo uses a fictional CPQ export.

```bash
uv run --locked quoterecall ingest --db demo.sqlite --events amendment.json
```

A batch can arrive out of order. Replaying identical events inserts zero rows. Conflicting records for the same tenant, quote, line, term, and revision roll back the batch. Different terms can change in the same revision. For a service integration, the host must authorize the line and revision before binding the tool. The local CLI lets its operator select that context.

## Upstream versions

LangChain **1.7.0** was published on **December 15, 2026** and LangGraph **1.3.3** on **December 12, 2026**. This project uses those versions for its scoped tool and conditional recall graph. The database preserves the selected terms across process restarts. [LangChain release](https://pypi.org/project/langchain/1.7.0/) · [LangGraph release](https://pypi.org/project/langgraph/1.3.3/) · [LangChain memory concepts](https://docs.langchain.com/oss/python/concepts/memory)

## Verify and release

```bash
bash scripts/verify.sh
```

The verifier uses uv 0.13.15. It checks lint and formatting, enforces 100% application statement and branch coverage, runs Bandit, audits locked dependencies, and builds the wheel. It installs the wheel into a clean environment with hash-checked dependencies, then verifies ingestion, recall, and the benchmark from outside the source tree. Reports go to `reports/`.

The Azure pipeline publishes the reports and verified wheel as build artifacts. In an Azure DevOps project connected to this GitHub repository, select `quoterecall-memory/azure-pipelines.yml` as the existing pipeline definition. For Azure Artifacts releases, grant the build identity publisher access to the project-scoped `daily-ai` feed. A tag matching the package version, such as `quoterecall-v0.1.0`, enables the release stage after verification. [Pipeline definition](azure-pipelines.yml) · [Azure Artifacts publishing guide](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)
