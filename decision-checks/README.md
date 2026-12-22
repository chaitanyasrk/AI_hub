# Free review, agent, retry and quote checks

[Review comparison](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=reviews) · [Tool call test](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=agent) · [Retry check](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=retry) · [Margin calculator](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=quote) · [Download the offline HTML](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/decision-checks/index.html)

Start with the fictional values or change them in your browser. No sign-up, API key or installation is required. The examples calculate locally, use no tracking scripts and do not send your entries to a server.

## How can review ratings improve when both branches get worse?

Suppose a retailer changed its checkout process. The share of one- and two-star reviews fell from 25% to 15%. Look at the same records by branch.

| Branch | Before | After | Change in low-rating share |
| --- | ---: | ---: | ---: |
| A | 24 of 80 (30%) | 7 of 20 (35%) | +5 points |
| B | 1 of 20 (5%) | 8 of 80 (10%) | +5 points |
| Combined | 25 of 100 (25%) | 15 of 100 (15%) | −10 points |

Branch B started with fewer low ratings and accounted for more of the later reviews. Apply the original 80/20 weights to the new rates. The result is **30%**, five points above the original 25%. This reversal is an example of Simpson’s paradox.

In [Review trends](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=reviews), enter total and low ratings for two branches. Compare equal periods with a consistent cutoff. The numbers describe the records you have and cannot establish whether the operational change caused the difference.

[Review Mix Inspector · US$19](https://payhip.com/b/XPQuA) imports CSV or flat JSON for up to 500 locations, checks duplicate IDs and exports a printable comparison.

## How do you test an AI agent that gives the right answer for the wrong reason?

In [AI tool calls](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=agent), change the reference from PAY-1001 to PAY-1002. The final answer is identical, but the recorded lookup now matches the corrected request. Add an extra call. A reply-only test would still pass.

[Compare a pair of JSON traces in Tool Call Diff](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=duplicate). Toggle the order check and see why two identical calls still count twice.

[Try the free 20-turn lab](../agent-review/) or [use Agent Regression Kit with your own traces · US$29](https://payhip.com/b/5b1u0). The kit expects structured JSON. It compares replies and ordered calls exactly.

## What should you check after a payment timeout?

In [Payment retries](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=retry), start with an unknown outcome and a new request key. Compare that with a repeated key and a changed payee. These are prompts for examining historical records. Neither the example nor the full tool establishes that a debit occurred or decides whether to retry.

[Payment Retry Auditor · US$19](https://payhip.com/b/S6YbG) checks ordered CSV or JSON logs with one row per attempt.

## How much can you discount a quote and still meet a gross margin floor?

A unit costs 64 and lists for 100. A 20% discount brings the net price to 80, so gross margin is 20%. For a 25% margin floor, divide 64 by 0.75 and round the minimum **up** to 85.34. In the [gross margin calculator](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=quote), change the target to 15% and compare the result.

[Quote Margin Inspector · US$29](https://payhip.com/b/W2xL3) checks multiple pre-tax quote lines from a CSV or JSON file.

---

The linked downloads are optional AI Hub products sold through our [Elqyra store on Payhip](https://payhip.com/Elqyra). Each product page offers a separate preview. The full apps run offline in a current desktop browser.
