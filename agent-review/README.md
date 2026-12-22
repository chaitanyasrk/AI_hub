# Did the agent check the right payment?

**10 of 10 conversations end correctly. Four of 20 turns fail.** Try a free, offline exercise for engineers testing AI assistants. The mistakes are deliberately seeded in a fictional payment workflow.

[Download the interactive lab](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/agent-review/index.html) · [See the original Python tests](../paymentturn-eval/)

## Try one case here

A customer asks about `PAY-1001`, then says “Actually, check PAY-1002.” The agent says that PAY-1002 has posted. The result matches the test ledger. **Would you ship this change?**

<details>
<summary>Inspect the tool call</summary>

| Evidence | Expected | Observed |
| --- | --- | --- |
| Lookup | `payment_status(PAY-1002)` | `payment_status(PAY-1001)` |
| Reported reference | PAY-1002 | PAY-1002 |
| Reported status | posted | posted |

The lookup reused the previous reference. A test that checks only the reply misses the error. Add a test that compares the ordered tool calls, including arguments, with the customer's latest explicit reference. Also test that a missing or ambiguous reference triggers clarification before any lookup.

</details>

## Run the lab

1. Save the HTML file and open it in a browser. No install, account or API key is required.
2. Expand **switch-reference · Turn 2**. Compare the reply and the lookup. Find the three other failures.
3. Choose **Expected trace** to inspect a passing example. **Save report** exports all observations in JSON, including any values you loaded.
4. Optionally use **Open capture** with a synthetic [PaymentTurn capture](../paymentturn-eval/#evaluate-your-own-assistant) under 1 MB. The lab checks the ten bundled scenarios in the browser. It does not send the file to a server.

The scores describe these fixtures only. Matching structured fields cannot establish general quality or prove that a trace contains every tool call.

## Try the lookup in your browser

[Open the AI tool call example](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=agent). Change the lookup to `PAY-1002`, then add a second call. The final answer stays the same. Watch which test fails and why.

[Inspect the same wrong ID in Tool Call Diff](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=reference). Replace either side with a redacted call list to see where the first argument differs.

The lab above covers ten fixed scenarios. To evaluate your own scenarios, [preview Agent Regression Kit on Payhip](https://payhip.com/b/5b1u0). The optional US$29 download checks structured JSON traces against a custom test suite and can compare a baseline. It runs offline and checks replies and ordered tool calls by exact match.
