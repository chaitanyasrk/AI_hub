# ShelfSignal

A tote at a clinic supply desk carries three scan codes, **MINT · OAK · STAR**. Its original pickup shelf was A1. Staff moved it to E5 and later to F6. Can a small associative memory recall the current shelf without sending someone back to A1?

ShelfSignal implements a single-layer correlation matrix inspired by MeMo. A LangChain tool accepts an ordered scan, and LangGraph checks the model’s recall against the latest receipt for that site before issuing a shelf. The experiment uses fictional supply movements and runs locally on CPU.

## Try the move

From a checkout of `chaitanyasrk/AI_hub`, run these commands with Python 3.12 and uv installed. No model download or API key is required.

```bash
cd shelfsignal-memo
uv sync --locked
uv run --locked shelfsignal recall MINT OAK STAR
uv run --locked shelfsignal recall --policy append MINT OAK STAR
uv run --locked shelfsignal recall BLUE PINE MOON
```

With the default width of 32 and seed 23, the commands give three different outcomes.

| Scan and policy | Matrix candidate | Receipt check | Issued shelf |
| --- | --- | --- | --- |
| MINT OAK STAR, edit | F6 | Verified against CEDAR revision 16 | F6 |
| MINT OAK STAR, append | A1 | Candidate disagrees with revision 16 | — |
| BLUE PINE MOON, edit | F6 | Tote was released at revision 14 | — |

The top-level `shelf` is the pickup result. The nested `memory` object shows the raw candidate, score, and margin for inspection. To see the intermediate move to E5, run `uv run --locked shelfsignal recall --at 13 MINT OAK STAR`.

## How memory is written and read

For each declared token and shelf, a seeded NumPy generator produces a vector of ±1 entries of width *d*. Concatenating the three token vectors in scan order gives a key *k* of length 3*d*. The value *v* represents a shelf. Writing the association adds the outer product *k vᵀ* to a 3*d* × *d* matrix. The append policy keeps every assignment. The edit policy subtracts the previous active association before writing a move, and subtracts it on release.

The query scores a shelf by computing *kᵀ M v / (3d²)*. A single isolated write scores 1 for its own key and value. Contributions from other keys can push scores above 1, especially when several scans share a token in the same position. A score of at least 0.50 and a lead of at least 0.10 over the runner-up qualify a candidate for the receipt check. The scores measure association strength. Integer matrix updates make subtracting a stored write exact.

```mermaid
flowchart TD
    E["Site receipts through revision R"] --> M["Build correlation matrix"]
    E --> L["Keep latest receipt per ordered scan"]
    Q["Three scan codes"] --> P["Score candidate shelves"]
    M --> P
    P --> V["Check current receipt and score margin"]
    L --> V
    V -->|Agreement| A["Issue shelf and cite revision"]
    V -->|Missing, released, weak or conflicting| B["Withhold shelf and report reason"]
```

The MeMo paper describes token sequences stored in correlation matrix memories and the subtraction of an association for forgetting. This implementation adapts the single-layer mechanism to three-code scans and a fixed shelf vocabulary. It keeps the receipt log for verification and historical replay. [MeMo paper](https://aclanthology.org/2025.findings-acl.785/) · [Single-layer equations](https://arxiv.org/html/2502.12851v1)

## What the benchmark found

```bash
uv run --locked shelfsignal bench
```

The fixture contains 19 receipt events across two sites and 31 labeled probes. Of the probes, 25 ask about an active tote and 6 ask about a released or unseen scan. Each setting repeats the **same 31 probes** with five seeds. Exact ledger lookup answers all 31 correctly. The matrix experiment measures recall of stored assignments under interference, including three probes after moves.

| Width | Write policy | Correct top shelf on active probes / 125 | Correct top shelf after moves / 15 | Correct pickups issued / 125 | Qualified candidates on absent probes / 30 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 8 | Append | 75 | 3 | 66 | 13 |
| 8 | Edit | 82 | 9 | 73 | 9 |
| 32 | Append | 102 | 3 | 96 | 15 |
| 32 | Edit | 117 | 15 | 108 | 9 |
| 64 | Append | 104 | 4 | 94 | 13 |
| 64 | Edit | 116 | 15 | 105 | 5 |

At width 32, subtracting superseded writes recovered the current shelf on all 15 moved-tote trials. The edited matrix also gave nine absent probes scores high enough to pass both numerical thresholds. The receipt check blocked every one. It issued 108 of 125 active pickups correctly and withheld the remaining 17. All six configurations issued zero wrong shelves on this fixture. The per-seed counts are included in the benchmark JSON. [Receipts](src/shelfsignal/data/ledger.json) · [Independent expected shelves](src/shelfsignal/data/probes.json)

## Replay a different supply log

Use `--ledger receipts.json --site BIRCH` with the same schema as the bundled ledger. Each site assigns a positive integer revision to each event. A string shelf assigns or moves the tote, and a null shelf releases it. The CLI defaults to the selected site’s latest revision. `--at` sets an inclusive historical cutoff. Identical retried events count once, conflicting payloads at the same site and revision fail validation, and replay sorts out-of-order receipts.

The three-code tuple identifies one tote within a site. The caller must supply the correct site and receipt source. The tool binds the site and revision outside its scan input. Widths from 4 through 128 are supported. For comparable experiments, keep the vocabulary, width, and seed fixed. The matrix uses 24*d*² bytes, plus the codebooks and receipts. Direct ledger lookup remains the simpler operational baseline when exact scan codes are available.

## Upstream and delivery

This build uses **LangGraph 1.3.4**, released **December 16, 2026**. The release deprecated the `step_timeout` argument to graph invocation and streaming. ShelfSignal uses conditional graph edges to handle active and inactive scans. [Release notes](https://github.com/langchain-ai/langgraph/releases/tag/1.3.4)

```bash
bash scripts/verify.sh
```

The verifier runs Ruff, pytest with network sockets disabled, 100% application statement and branch coverage checks, Bandit, and a locked Python dependency audit. It builds a wheel, installs it in a fresh environment with hash-checked dependencies, replays a move and a release, and reproduces the benchmark outside the source tree. Reports are written under `reports/`.

In an Azure DevOps project connected to this repository, select `shelfsignal-memo/azure-pipelines.yml`. Its verification stage publishes JUnit results, coverage, the benchmark JSON, and the checked wheel. A release tag matching the package version, such as `shelfsignal-v0.1.0`, publishes that wheel to the project-scoped `daily-ai` Azure Artifacts feed when the build identity has publisher access. [Azure pipeline](azure-pipelines.yml)
