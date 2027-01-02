# PackWitness RAG

A packaging engineer asks which corner sleeve was recorded for lot **PK17**. The first three search results all say *kraft*. Each note copied an earlier record, and the chain leads to one loading photo. A receiving inspection of the same lot says *blue*.

PackWitness retrieves packaging records, traces their sources, and generates a short answer with citations. The default policy checks every registered record for the selected lot and attribute, so the engineer sees the disagreement before treating the claim as corroborated.

![Three highly ranked handoff notes share the same loading photo. A separate receiving inspection records a different sleeve color.](docs/closeout.svg)

## Reproduce the disagreement

From an AI_hub checkout with Python 3.12 and uv installed:

```bash
cd packwitness-rag
uv sync --locked
uv run --locked packwitness ask PK17 corner "Which corner sleeve does the pallet closeout handoff record?"
```

The answer is **“Records disagree about corner on lot PK17. The cited values are blue [DOCK-17] and kraft [CAM-17].”** The JSON contains the selected hits, the text of each examined document, its parent IDs or capture ID, and any unresolved references. Try the same command with `--mode flat` and `--mode trace` to see where the evidence changes.

| Policy | Evidence used for the PK17 decision | Result |
| --- | --- | --- |
| `flat` | Three notes report kraft. Each document gets one vote. | Corroborated · kraft |
| `trace` | The notes lead to the same loading photo, CAM-17. Each capture gets one vote. | Single source · kraft |
| `register` | The same lot and attribute also contain receiving record DOCK-17. | Conflict · kraft and blue |

The lot and attribute are explicit scope controls. Query text ranks records within that scope. The program reads a local export, so its conclusions cover records in that export. It uses a deterministic answer template and requires no LLM account.

## From a claim to its sources

```mermaid
flowchart TD
    Q["Lot, attribute and question"] --> R["Rank records within the scope"]
    R --> F["Flat: count retrieved documents"]
    R --> T["Trace: follow retrieved parents"]
    R --> A["Register: examine all scoped records"]
    T --> D["Group original observations by capture"]
    A --> D
    D --> V["Check disagreement and missing links"]
    F --> O["Render answer and citations"]
    V --> O
```

The LangChain retrieval tool ranks document text with character n-gram TF-IDF and cosine similarity. LangGraph passes the hits through the chosen evidence policy and renders the answer. Trace and register modes also check each fully resolved copy against its original values. On lot **PK21**, three notes say *folded*, while both original observations say *flat*. The report lists the three transcription changes in `changed_claims`. [Retrieval](src/packwitness/retrieval.py) · [Evidence checks](src/packwitness/answers.py) · [Workflow](src/packwitness/workflow.py)

| Status | Meaning under the default register policy |
| --- | --- |
| `conflict` | Original records disagree. This also catches inconsistent exports of one capture. |
| `open_lineage` | At least one parent is missing and the available originals have no known disagreement. |
| `no_evidence` | The scope contains no records. |
| `single_source` | One distinct recorded acquisition supports the value. |
| `corroborated` | At least two distinct acquisitions agree, with all referenced parents accounted for. |

An acquisition ID represents a physical observation, such as a photo or inspection. Multiple exports or crops of that observation must reuse the ID. The register supplies capture identity and lot membership. The software cannot establish that a source system assigned those IDs correctly.

## Measured on 23 authored checks

```bash
uv run --locked packwitness bench > benchmark.json
uv run --locked packwitness bench -k 1 > benchmark-top1.json
```

Results below use the default three hits, 32 fictional packaging records and 23 questions. Several questions share a lot. Each case has a labeled status, value and set of original capture IDs. A decision passes when both status and value match. A false corroboration is a corroborated answer with the wrong status or value.

| Policy | Correct decisions | False corroborations | Original capture recall | Mean records examined for verdict |
| --- | ---: | ---: | ---: | ---: |
| Flat | 9/23 | 11 | 77.8% | 2.26 |
| Trace | 20/23 | 0 | 88.9% | 2.57 |
| Register | 23/23 | 0 | 100% | 2.70 |

Capture recall pools recovered reference capture IDs across questions. The work column counts distinct documents examined after ranking. Parent traversal and the scoped register scan can read more records than the initial hit limit. The exhaustive policy trades that extra work for completeness within the supplied scope. [Labeled questions](src/packwitness/data/cases.json) · [Source register](src/packwitness/data/register.json)

## Use another export

```bash
uv run --locked packwitness example > my-register.json
uv run --locked packwitness ask PK17 corner "loading and receiving records" --register my-register.json
```

The JSON root contains an `entries` array of up to 512 records. Each entry has a globally unique `id`, a `lot`, an `attribute`, a canonical `value`, and searchable `text`. An `observation` adds a `capture` ID. A `copy` adds one or more `parents` containing document IDs. Cycles, duplicate document IDs and known cross-scope links fail validation. Missing parent IDs remain visible as evidence gaps. [Schema](src/packwitness/models.py)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The verifier runs Ruff, network-isolated pytest, Bandit and an advisory audit of locked dependencies. It enforces 100% statement and branch coverage of the Python package. A fresh environment installs the wheel with hash-checked runtime dependencies and replays both the benchmark and the PK17 trace outside the checkout. Reports go to `reports/` and the verified wheel to `dist/`.

Register `packwitness-rag/azure-pipelines.yml` as the pipeline definition in Azure DevOps. Project changes trigger verification and publish the reports and tested wheel as pipeline artifacts. A passing version-matched release tag such as `packwitness-v0.1.0` publishes the wheel to the project-scoped `daily-ai` Azure Artifacts feed. The feed must exist and grant publishing rights to the pipeline identity. [Azure pipeline](azure-pipelines.yml)

## Framework update · 2 January 2027

LangChain Core 1.9.8 was released on 29 December 2026. Its release notes include a fix for preserving declared fields when converting message dictionaries. PackWitness pins this release and stores source IDs on LangChain documents so citations can be traced through the retrieval workflow. [Release notes](https://github.com/langchain-ai/langchain/releases/tag/langchain-core%3D%3D1.9.8) · [Document interface](https://reference.langchain.com/python/langchain-core/documents/base/Document)
