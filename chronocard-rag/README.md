# ChronoCard RAG

**Which label card did the packing line’s bulletin list at 09:30 on December 10?** The answer depends on when you ask. An edition published two days later backdated a change to 08:00. A subsequent correction moved it to noon. A supervisor reconstructing the handoff needs to distinguish the bulletin available that morning from the corrected historical record.

ChronoCard is a Python, LangChain, and LangGraph example of **bitemporal retrieval**. It uses the event time to determine applicability and a publication cutoff to determine what the supervisor could know. It returns a source quotation, edition and passage IDs, the applicable interval, and both query timestamps. All records are synthetic. The program runs locally without a model download or API key.

![At the same event time, the three publication cutoffs yield LC-11, LC-14, and LC-11.](docs/event-history.svg)

## Replay the handoff

From this directory, install the locked environment with Python 3.12 and uv. The loop asks about the same event three times.

```bash
uv sync --locked
for cutoff in 10 13 16; do
  uv run --locked chronocard ask 'Which label card?' \
    --line PACK-1 --event 2026-12-10T09:30:00Z \
    --as-of "2026-12-${cutoff}T10:00:00Z"
done
```

| Publication cutoff at 10:00 UTC | Citation | What the edition says |
| --- | --- | --- |
| December 10 | `LC-R1/LC-11` | LC-11 applies from December 1 onward. |
| December 13 | `LC-R2/LC-14` | LC-14 took effect at 08:00 on December 10. |
| December 16 | `LC-R3/LC-11` | LC-14 took effect at 12:00. The 09:30 event falls in the preceding LC-11 interval. |

For the middle query, the answer text is `PACK-1: The changeover log uses label card LC-14. [LC-R2/LC-14]`. The surrounding JSON records the publication instant and passage boundaries. Dates must include a UTC offset. An event can be later than the publication cutoff when a bulletin announces a future change.

## Retrieval workflow

```mermaid
flowchart TD
    Q["Handoff question and timestamps"] --> R["LangChain glossary retriever"]
    R -->|Zero or multiple topics| A["Report unknown topic or request a choice"]
    R -->|One topic| E["Select newest published edition for line and cutoff"]
    E -->|No edition| B["Report missing publication"]
    E -->|Edition available| I["Find interval covering event"]
    I -->|Gap or withdrawal| C["Report missing interval with edition ID"]
    I -->|One interval| D["Compose quoted answer with source citation"]
```

The glossary covers label cards, tote tags and cart bays. It matches complete normalized phrases, supports the aliases in the fixture, and flags questions that mention multiple topics. The answer step uses a LangChain template to quote the matching passage verbatim. This is an extractive workflow for bulletin lookups with explicit line and time inputs. [Workflow](src/chronocard/workflow.py) · [Glossary and editions](src/chronocard/data/ledger.json)

Each edition is a **complete replacement timeline** for one line and topic. Publication at the cutoff is visible. An effective interval includes its start and excludes its end. A gap stays empty, and an empty edition withdraws all earlier passages. An old record never fills a gap in a newer edition. Input validation rejects overlapping intervals and simultaneous publications for the same line and topic.

## Compare the two clocks

```bash
uv run --locked chronocard bench
```

| Retrieval policy | Exact results / 24 | Editions published after cutoff | Passages outside event interval |
| --- | ---: | ---: | ---: |
| Publication time only | 17 | 0 | 7 |
| Event time only | 12 | 12 | 0 |
| Both clocks | **24** | **0** | **0** |

An exact result matches the expected status, edition ID, and passage ID, including abstentions. The publication-only baseline returns the last passage in the latest edition visible at the cutoff. The event-only baseline checks the event against the newest edition in the complete archive. A future edition can leak information even when it contains a withdrawal. The 24 labeled queries exercise corrections, scheduled changes, neighboring lines, time-zone offsets, gaps, and ambiguous input. A separate 36-point grid checks both sides of the publication and applicability boundaries at microsecond precision. [Labeled queries](src/chronocard/data/cases.json) · [Boundary tests](tests/test_workflow.py)

**Upstream update, December 18, 2026.** LangGraph published Python version 1.3.5. ChronoCard pins that version and exercises its conditional graph routing through both the citation and abstention paths. [LangGraph 1.3.5 on PyPI](https://pypi.org/project/langgraph/1.3.5/)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The script enforces 100% statement and branch coverage on the project package, runs Ruff, Bandit and the locked-dependency advisory audit, then builds and validates the wheel. It installs the wheel and hash-checked dependencies into a fresh environment, runs two CLI examples outside the checkout, and reproduces all three benchmark scores. Reports are written to `reports/` and the wheel to `dist/`.

Register `chronocard-rag/azure-pipelines.yml` as a GitHub-backed Azure Pipeline. The check stage runs verification for project changes and publishes JUnit, coverage, benchmark and wheel artifacts. A tag matching the package version, such as `chronocard-v0.1.0`, enables the release stage for the project-scoped Azure Artifacts feed `daily-ai`. Publishing uses the pipeline build identities’ Feed Publisher permissions. [Pipeline](azure-pipelines.yml) · [Azure package publishing guide](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)
