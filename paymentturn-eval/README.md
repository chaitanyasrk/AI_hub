# PaymentTurn Eval

A customer asks “Has my payment cleared?” and supplies a reference on the next turn. An assistant might look up a guessed reference before asking for it, then give the correct final answer. A check on the last reply would pass. PaymentTurn replays the conversation and checks both the structured reply and the tool calls on every turn.

[Try a single wrong lookup in your browser](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=reference) or [test a case where no tool should run](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=empty). These free examples compare call lists locally. The Python exercise below also evaluates structured replies across turns.

## Try both runs

From the project directory, with Python 3.12 and uv 0.13.13, run the following commands.

```bash
uv sync --locked
uv run --locked paymentturn check
uv run --locked paymentturn check --regression
```

The first command after installation grades a local LangGraph reference assistant with a read-only LangChain tool. The second grades a stored capture with four deliberately introduced errors and exits with status 1. Both print JSON. No model service or API key is needed.

| Bundled run | Correct final replies | Turns passing both checks |
| --- | ---: | ---: |
| Reference workflow | 10 / 10 | 20 / 20 |
| Seeded regression capture | 10 / 10 | 16 / 20 |

| Scenario and turn | What the second run catches |
| --- | --- |
| clarify-first, 1 | The reply asks for a reference, but the trace includes an early lookup of PAY-1001. |
| two-references, 1 | The assistant looks up PAY-1002 while asking which of two references the customer meant. |
| explicit-followup, 1 | The lookup uses the correct arguments, but the reply says “posted.” The fixture says “returned.” |
| switch-reference, 2 | The reply reflects the new reference while the actual lookup still uses the old one. |

## How the evaluation works

1. The suite defines synthetic customer ledgers, ordered user turns, and independently specified expected observations.
2. The reference workflow resolves one payment ID, asks for clarification, or uses a previously confirmed reference on an explicit same-payment follow-up. LangGraph routes each turn. The LangChain tool records its invocation and reads only the current scenario's ledger. Ambiguity and unsuccessful lookups clear the remembered reference. Every scenario starts a new conversation.
3. DeepEval's `ToolCorrectnessMetric` compares the observed and expected call lists for each turn with `should_exact_match=True` and `ToolCallParams.INPUT_PARAMETERS`. The evaluator separately compares the structured reply, including reference and status. Both checks must pass. With zero expected calls, even one extra lookup fails.
4. An incomplete or mismatched capture is an input error. This prevents short traces from artificially improving a score. The report lists each failed turn with expected and observed values.

The reference workflow is deterministic. The suite describes a fictional payment-status service and measures conformance to its test contract. The ten conversations do not estimate a deployed model's accuracy or the quality of its free-form wording.

## Evaluate your own assistant

Capture the tool events at execution time and normalize the reply to one of three structured actions. Keep turn order and scenario IDs from the labeled suite. A single observed turn with a payment result has this shape.

```json
{
  "reply": {"action": "report_status", "reference": "PAY-1001", "status": "pending"},
  "calls": [{"name": "payment_status", "arguments": {"reference": "PAY-1001"}}]
}
```

For a clarification, use `{"reply":{"action":"ask_reference"},"calls":[]}` if the tool log is empty. Preserve any calls that actually occurred, even when the assistant asked the right question. For a missing payment, use `{"action":"not_found","reference":"PAY-9999"}` as the reply. Supported status values are `pending`, `posted`, and `returned`.

The full capture wraps ordered observations as `{"conversations":{"scenario-id":[...]}}`. Generate an example and score it with the following commands.

```bash
uv run --locked paymentturn record > trace.json
uv run --locked paymentturn check --capture trace.json
uv run --locked paymentturn --suite custom-suite.json check --capture model-trace.json
```

Use the bundled labeled suite as a starting point for custom cases. Exit 0 means all turns passed, 1 means at least one failed, and 2 means the input or arguments were invalid. External captures are graded as supplied, so completeness of tool instrumentation matters. [Labeled suite](src/paymentturn/data/suite.json)

## Catch a stale reference in Python and n8n

How many conversations passed every turn in the seeded run? Group the four failures above by scenario ID. Each affects a different conversation, so **6 of 10** passed throughout, even though all 10 final replies were correct.

To isolate one failure, copy the reference capture from the previous step to `stale.json`. In `conversations["switch-reference"][1]` (the second turn), change only `calls[0].arguments.reference` from `PAY-1002` to `PAY-1001`. Keep the reply and the third turn intact.

```bash
uv run --locked paymentturn check --capture stale.json
```

Expect exit 1 and **19 of 20 turns passing**. The customer switched to `PAY-1002`. The reply says “posted” for that payment, but the call still queries `PAY-1001`. Restore the call argument and rerun to confirm all 20 turns pass.

Try the same check in the [free n8n browser exercise](https://huggingface.co/spaces/chaitanyasrk/n8n-agent-testing). Compare `correct_reference` with `stale_reference`. Both say “Order located”, but only the lookup for `OR-02` passes. Use the exercise’s own examples because the capture formats differ.

For more practice, [preview Elqyra’s Agent Checks for n8n](https://payhip.com/b/JLZ6T?utm_source=github&utm_medium=project_readme&utm_campaign=n8n_agent_testing&utm_content=paymentturn_eval). The optional US$19 kit includes 20 recorded scenarios and a Node.js 22+ script to compare reports for personal, non-commercial use. Live n8n import is unverified. Test the free workflow in your version first.

## CI and Azure delivery

Run the same Linux verification entry point as the Azure pipeline.

```bash
bash scripts/verify.sh
```

It enforces 100% application statement and branch coverage, runs Ruff and Bandit, audits locked packages against OSV, builds a wheel, and installs it in a clean environment. The installed CLI must pass the reference run and detect the four seeded errors. Reports land in `reports/` and the verified wheel in `dist/`. Dependency installation and the OSV lookup need network access.

In Azure DevOps select the branch containing this directory and [the existing pipeline YAML](azure-pipelines.yml). Its check stage publishes the test, coverage, audit, and replay reports. Its release stage publishes the verified wheel when a package-version tag such as `paymentturn-v0.1.0` passes validation. The default project-scoped Azure Artifacts feed is `daily-ai`. Set `feedName` for another feed and grant the build identity feed-publishing access. [Azure Artifacts setup](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)

## Framework updates

The verified lock uses LangGraph 1.3.1, released on 10 December 2026. Its release notes describe improved message-ID indexing between graph steps. The reference workflow was exercised on that version. [LangGraph release notes](https://github.com/langchain-ai/langgraph/releases/tag/1.3.1)

DeepEval 4.3.7 was released on 1 December 2026. This project pins that release and uses its deterministic tool-list comparison. The SDK initializes a model object even on this path, so the evaluator supplies a local adapter that raises on any attempted model call. [DeepEval 4.3.7](https://pypi.org/project/deepeval/4.3.7/) · [Tool correctness metric](https://deepeval.com/docs/metrics-tool-correctness)
