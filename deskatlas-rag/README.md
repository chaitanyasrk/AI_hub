# DeskAtlas RAG

A visitor arrives after 17:00. The closest paragraph in the fictional Cedar clinic handbook sends visitors to the north reception counter. The next paragraph explains that the after-hours entrance is on the east side. **DeskAtlas searches at paragraph level and returns evidence at section level**, so the front desk can see both instructions and the revision they came from.

This is an extractive, parent-document RAG example for healthcare administration. Python, LangGraph, and a LangChain Core retriever run locally. The bundled handbooks contain fictional locations and procedures. No patient records, model downloads, or API keys are required.

## Try the after-hours case

From this directory, use Python 3.12 and uv 0.13.13.

```bash
uv sync --locked
uv run --locked deskatlas --campus cedar --as-of 2026-12-11 \
  'Where do I collect visitor badges after 17:00?'
```

| Output field | Sample result |
| --- | --- |
| Source | `cedar/visitor-badges@2026-11-01` |
| Matched paragraph | 1 · Collect visitor badges at the north reception counter. |
| Additional evidence | After 17:00 use the bell at the east entrance to reach the evening host. |

Change the date to `2026-10-31` to see the previous Cedar procedure. Change the campus to `maple` to see a different collection point and its weekend exception.

## How retrieval works

```mermaid
flowchart TD
    Q["Question, campus and date"] --> S["Select the effective version of each policy"]
    S --> R["Score individual paragraphs"]
    R --> D{"Clear match to one section?"}
    D -->|Yes| E["Return the full section and matched paragraph number"]
    D -->|Low score| N["Return no evidence"]
    D -->|Close competing sections| A["Return ambiguous"]
```

Each policy revision takes effect on its listed date and stays active until the next revision for that campus and policy. The LangChain retriever uses cosine similarity over unique words, weighted by inverse paragraph frequency in the selected corpus. The LangGraph workflow compares the best paragraph from each distinct section. It requires a top score of at least 0.16 and a lead of at least 0.04 over the next section. The command returns JSON for all three outcomes, including a one-based paragraph number for successful matches.

## What the evaluation measures

Six labeled questions require both a base instruction and its exception. The test checks for two independently specified phrases and verifies the section ID. Both approaches use the same winning paragraph. Only the amount of evidence returned changes.

| Evidence returned | Cases containing both required facts |
| --- | ---: |
| Winning paragraph only | 0 / 6 |
| Full winning section | 6 / 6 |

These six cases deliberately split each pair of facts across two paragraphs. The result demonstrates the consequence of context expansion on this fixture. It does not estimate accuracy on real clinic traffic. The other tests exercise date boundaries, campus isolation, ambiguous matches, invalid input, and the CLI.

## Use another handbook

Pass `--handbook path/to/handbook.json`. Follow the [bundled example](src/deskatlas/data/handbook.json). Give each revision a campus, stable policy key, effective date, title, and ordered paragraphs. The loader rejects duplicate revision identities. The returned source ID and paragraph number locate the matching text in that version.

Keep each section focused on a single procedure. Long sections increase the amount of unrelated evidence returned. Lexical matching can miss paraphrases or accept a coincidental word match. Set thresholds against labeled examples from your own corpus before using the retrieval results in another application.

## Verify and release

Run the same script that the Azure validation stage invokes.

```bash
bash scripts/verify.sh
```

It checks formatting and lint, runs pytest with a 100% statement and branch coverage gate, scans the application with Bandit, audits locked dependencies, builds a wheel, and exercises the installed wheel in a clean environment. Reports are written to `reports/`.

In Azure DevOps, create a pipeline from [azure-pipelines.yml](azure-pipelines.yml) and authorize its GitHub connection. Changes under `deskatlas-rag/` trigger validation. For package delivery, create the project-scoped Azure Artifacts feed `daily-ai` and give the pipeline build identity permission to publish. A matching tag such as `deskatlas-v0.1.0` releases the verified wheel after the checks pass.

## Release note · 11 December 2026

LangGraph 1.3.2 was released on 10 December 2026. DeskAtlas pins that version and exercises its graph routing and LangChain retriever together through the CLI and wheel smoke test. [PyPI release](https://pypi.org/project/langgraph/1.3.2/)
