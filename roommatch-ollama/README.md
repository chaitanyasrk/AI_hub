# RoomMatch

A clinic receptionist reports that *water still drips from the sink spout*. Facilities already has three tickets with the same description of a leaking faucet, each in a different room. RoomMatch suggests the open ticket in the reporting room and shows staff the evidence for that suggestion. A person decides whether to link the reports.

**Healthcare facilities · Python 3.12 · LangGraph · LangChain · Ollama**

## Try the faucet report

From a checkout of `chaitanyasrk/AI_hub`, install the locked dependencies and run a captured example. The replay runs without a model download or API key.

```bash
cd roommatch-ollama
uv sync --locked
uv run --locked roommatch match --backend replay --site Willow --room 101 \
  'Water still drips from the sink spout after it is shut.'
```

RoomMatch suggests **F-101**, the faucet ticket, with a cosine similarity of **0.72589**. The other open ticket in that room describes a flashing light and scores **0.12691**. Open faucet tickets in Willow 102 and Cedar 101 use exactly the same words as F-101 and belong to different rooms.

## How the match works

```mermaid
flowchart TD
    Q["Report with site and room"] --> F["Find open tickets at this location"]
    F -->|None| E["Return no open candidates"]
    F -->|One or more| R["Embed and rank by cosine similarity"]
    R -->|Below threshold or too close| A["Abstain and show scores"]
    R -->|Clear match| S["Suggest ticket for staff review"]
```

LangGraph filters by ticket status, site, and room before scoring. It ignores case and surrounding whitespace in location names. LangChain's `OllamaEmbeddings` sends the report and eligible descriptions to the loopback Ollama endpoint in a single batch. The top semantic score must reach **0.55** and, when there is a runner-up, lead by at least **0.06**. The demo uses these thresholds to rank possible links.

## What the benchmark found

The fictional ledger contains ten tickets. Fourteen incoming reports include nine labeled duplicates and five new issues. All three approaches use the same reports and exclude closed tickets.

| Approach | Correct links out of 9 | Wrong links | Missed duplicates | Correct abstentions out of 5 |
| --- | ---: | ---: | ---: | ---: |
| Keyword overlap in the room | 2 | 0 | 7 | 5 |
| Ollama embeddings across all rooms | 5 | 3 | 4 | 2 |
| Ollama embeddings in the room | 8 | 1 | 1 | 4 |

The keyword baseline uses token-set Jaccard similarity with a floor of 0.30. Both embedding runs use the same model and thresholds. Removing the location filter links a clock report and a ceiling-light report to tickets in other rooms. It also creates a three-way tie between identically worded faucet tickets.

Two cases show where staff judgment matters. RoomMatch missed the slamming front door in Q-06 because its paraphrase scored **0.48397**. It incorrectly linked Q-14, a printer that runs out of paper, to a print-quality ticket about white stripes (**0.69043**). Both descriptions refer to the same printer, but they describe different faults. The fixture measures those specific cases and is too small to estimate performance in another clinic.

```bash
uv run --locked roommatch bench
```

The JSON includes each case ID, expected ticket, suggestion, and decision reason. To evaluate a different ledger and labeled suite, pass `--tickets tickets.json --cases cases.json --backend live` to `bench`. The bundled [ledger](src/roommatch/data/tickets.json) and [labels](src/roommatch/data/cases.json) show the schemas.

## Run live with Ollama

The December 5 Ollama v0.40.22 release included an embedding change for EmbeddingGemma 2. For this text-only experiment, the model is the smaller 46 MB `all-minilm:22m`. The December 15 benchmark ran on CPU using that Ollama release. The captured vectors reproduced every live benchmark decision. [Release notes](https://github.com/ollama/ollama/releases/tag/v0.40.22) · [Model card](https://ollama.com/library/all-minilm:22m) · [Embedding API](https://docs.ollama.com/capabilities/embeddings)

Start the Ollama service on the same machine (`ollama serve` if it is not already running). In a second terminal, enter the project directory and run the following commands.

```bash
ollama pull all-minilm:22m
uv run --locked roommatch bench --backend live
uv run --locked roommatch match --site Willow --room 101 'Water is dripping out of the tap.'
```

Live mode accepts new text. Replay recognizes only the 17 distinct strings in the released fixtures. The [capture](src/roommatch/data/capture.json) records 384 numbers per string, the Ollama version, and the full model digest. To compare a fresh capture, run `uv run --locked python scripts/capture_fixture.py > candidate-capture.json` and compare its provenance before replacing the fixture. All examples use fictional facilities data.

## Verification and Azure delivery

With Python 3.12 and uv 0.13.15 installed, run the verification script.

```bash
bash scripts/verify.sh
```

The verifier checks Ruff lint and formatting, enforces 100% statement and branch coverage, runs Bandit on the application and fixture script, and audits the Python lock against published advisories. It then builds a wheel, checks its metadata, installs it into a clean environment from hash-locked dependencies, and runs the benchmark and a sample match from outside the source tree. Reports are written under `reports/`.

The [Azure Pipelines definition](azure-pipelines.yml) runs the same checks on changes in this directory and publishes test results, coverage, reports, and the verified wheel. To enable hosted delivery, connect this GitHub repository to Azure DevOps and select `roommatch-ollama/azure-pipelines.yml` as the existing YAML file. For a release, give the pipeline build identity publisher access to the project-scoped Azure Artifacts feed `daily-ai`. A tag matching the package version, such as `roommatch-v0.1.0`, publishes the verified wheel to that feed.
