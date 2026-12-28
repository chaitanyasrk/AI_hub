# CentShare Eval

A quote has a 1,000-cent header discount. A proportional split would assign 600 cents to line A, but its price is already just 100 cents above its floor. **Which lines absorb the remaining discount, and how do you catch a proposal that totals 1,000 but violates the pricing policy?**

CentShare is a read-only Python evaluation lab for a Conga CPQ-style use case. It compares two ways to build a pricing assistant: have a local model draft the line amounts, or have it extract the instruction and give the arithmetic to a LangChain tool. A LangGraph workflow checks each result against a confirmed request using a custom DeepEval metric. The fixtures and allocation policy are original, synthetic examples.

![Initial and final shares of a 1,000-cent header discount after enforcing line A’s floor.](docs/cap-and-redistribute.svg)

## Run the floor example

Use Python 3.12 and uv from this directory. The examples and recorded model benchmark run offline after dependency installation.

```bash
uv sync --locked
uv run --locked centshare quote --example floor
uv run --locked centshare quote --example penny
uv run --locked centshare bench
```

| Line | Starting net, cents | Floor, cents | Initial share | Final discount | Net after discount |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 6,000 | 5,900 | 600 | **100** | 5,900 |
| B | 3,000 | 0 | 300 | **675** | 2,325 |
| C | 1,000 | 0 | 100 | **225** | 775 |

B and C have a 3:1 weight ratio, so they split the remaining 900 cents as 675 and 225. Giving them 500 and 400 would balance the quote and respect both floors, but would violate that ratio. In the `penny` example, three lines have equal weight and share two cents. A and B receive one cent each because stable line ID breaks the tie.

## The experiment

On **December 28, 2026**, Qwen2.5-0.5B-Instruct Q4_K_M generated 16 structured responses on CPU using llama.cpp build b13638. Both paths received the quote lines and the same plain-language request. The confirmed structured instruction was reserved for evaluation. Temperature was 0, the seed was 28, and each response had a 256-token budget.

| Model path | Verified on eight quotes | What the audit found |
| --- | ---: | --- |
| Direct line allocation | 0 / 8 | On the floor example, the model gave all 1,000 cents to A, exceeding its capacity by 900. |
| Extract instruction, then call the pricing tool | 5 / 8 | The tool handled floors and rounding. The model omitted protected lines in three instructions. On one of those it also changed the requested amount. |

All 16 captures parsed as JSON. In the protected-service example, the model accurately extracted “500 cents” and missed “keep SVC unchanged.” The audit withheld the proposed allocation. These eight fixtures measure this model, prompt and policy. [Raw responses and provenance](src/centshare/data/model-runs.json) · [Exact model revision](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)

## What the evaluator checks

A separate benchmark includes 12 valid proposals and 19 invalid ones. It covers duplicate and missing lines, a protected service, a cascading floor, insufficient capacity, the last rounding cent, malformed JSON and proposals in a different line order.

| Acceptance rule | Correct decisions / 31 | Invalid proposals accepted |
| --- | ---: | ---: |
| Header balance | 20 | 11 |
| Balance, line identities and capacity bounds | 26 | 5 |
| Exact allocation and rounding policy | **31** | **0** |

A valid refusal has an empty line list and a request that exceeds available capacity. A feasible allocation includes every quote line exactly once, including protected and zero-share lines. For delegated requests, the workflow also compares the extracted amount and protected-ID set with the confirmed instruction. That check matters even when two different instructions happen to produce identical line amounts. [Labeled drafts](src/centshare/data/proposals.json) · [Full benchmark](docs/benchmark.json)

```mermaid
flowchart TD
    Q["Quote and written request"] --> D["Model drafts cents by line"]
    Q --> I["Model extracts amount and protected IDs"]
    I --> T["LangChain allocation tool"]
    C["Confirmed instruction and quote"] --> R["Compute reference allocation"]
    D --> V["DeepEval exact allocation check"]
    T --> V
    R --> V
    V -->|Matches the policy and instruction| P["Return verified plan"]
    V -->|Mismatch| H["Hold for review with reasons"]
```

## Pricing policy and evidence

1. The weight is each line’s starting net amount. A protected line has zero capacity. Every other line’s capacity is its net minus its floor.
2. If total capacity is too small, the result is `insufficient_capacity` and no partial discount is allocated.
3. Otherwise, fix any line whose proportional share reaches its cap. Redistribute the remaining amount across the remaining lines in proportion to their original weights. Repeat until all exact shares are known.
4. Round each share down, then award residual cents by descending fractional remainder. Equal remainders use ascending line ID. The report includes the exact rational quotas and the IDs awarded rounding cents.

A test independently enumerates the binding lines and every legal whole-cent allocation for **3,888** small cart/target combinations. It compares the production result with the nearest feasible integer split to the exact quotas, including the stable-ID tie rule. The project also tests quote line permutations, invalid prices and duplicate IDs. [Allocator](src/centshare/pricing.py) · [Independent reference test](tests/test_pricing.py)

## Audit a draft or try a local model

```bash
# A balanced proposal that allocates too much to C.
echo '{"status":"allocated","lines":[{"id":"A","cents":100},{"id":"B","cents":500},{"id":"C","cents":400}]}' > draft.json
uv run --locked centshare audit --example floor --draft draft.json

# Give the exact pricing tool an extracted instruction.
echo '{"header_cents":1000,"protected":[]}' > instruction.json
uv run --locked centshare audit --example floor --mode delegate --draft instruction.json
```

The first command returns `review` and reports deviations of −175 cents for B and +175 cents for C. The second returns the verified plan. Exit codes are 0 for a verified or completed command, 1 for a proposal held for review and 2 for invalid input or a service error. Use `--scenario-file path/to/scenario.json` in place of `--example` for your own synthetic data. Follow the shape of one entry in the [scenario fixture](src/centshare/data/scenarios.json).

For fresh generations, start a loopback server that supports OpenAI-compatible structured chat completions. For example, with Ollama running locally:

```bash
ollama pull qwen2.5:0.5b
uv run --locked centshare generate --model qwen2.5:0.5b --example protected --mode delegate
```

Use `--port` to select a different local server. The recorded experiment used llama.cpp. Model outputs can vary across runners or model revisions. Each invocation prints the raw reply and the audit. All quote operations are in memory. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) · [Generation prompt and client](src/centshare/generate.py)

## Verification and Azure delivery

```bash
bash scripts/verify.sh
```

The verification stage runs Ruff, socket-isolated pytest with 100% application statement and branch coverage, Bandit and a locked dependency audit. It builds the wheel, installs hash-checked runtime dependencies into a clean environment, and runs the installed CLI outside the checkout. The benchmark must reproduce the recorded decisions, including the five verified tool-assisted model runs. JUnit, coverage, scan and smoke-test outputs are written to `reports/`. [Verification script](scripts/verify.sh)

Register `centshare-eval/azure-pipelines.yml` as a GitHub-backed Azure DevOps pipeline. The Check stage publishes reports and the tested wheel. A version-matched tag such as `centshare-v0.1.0` enables release of the same wheel to the project-scoped Azure Artifacts feed `daily-ai`. The feed must exist and grant publishing access to the build identity. [Pipeline](azure-pipelines.yml)

## Framework update · December 28, 2026

The project pins LangGraph 1.3.6, released December 22, and DeepEval 4.3.7, released December 1. LangGraph conditional edges select the direct or delegated evaluation path. The custom DeepEval metric supports synchronous and asynchronous scoring without an external judge. [LangGraph release](https://github.com/langchain-ai/langgraph/releases/tag/1.3.6) · [DeepEval release](https://pypi.org/project/deepeval/4.3.7/) · [Custom metrics](https://deepeval.com/docs/metrics-custom)
