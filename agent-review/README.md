# Did the agent check the right payment?

**10 of 10 conversations end correctly. Four of 20 turns fail.** Try a free, offline exercise for engineers testing AI assistants. The mistakes are deliberately seeded in a fictional payment workflow.

[Download the interactive lab](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/agent-review/index.html) · [See the original Python tests](../paymentturn-eval/) · [Ask about a team session](https://github.com/chaitanyasrk/AI_hub/issues/new?title=AI%20review%20enquiry&body=I%20am%20interested%20in%20a%20workshop%20or%20review.%20Please%20reply%20with%20next%20steps.%0A%0APublic%20topic%20only%20%28no%20contact%20details%2C%20data%20or%20private%20links%29%3A%20)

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

## Work with your team

| Engagement | What you receive | Indicative fee |
| --- | --- | ---: |
| AI testing workshop | One 90-minute online lab on tool calls and retrieval, a failing example and an exercise the team can rerun | ₹25,000 |
| Agent workflow review | One workflow, up to ten sanitized conversations, a repeatable regression suite, a failure report and a walkthrough | ₹1,00,000 |

[Start a public enquiry on GitHub](https://github.com/chaitanyasrk/AI_hub/issues/new?title=AI%20review%20enquiry&body=I%20am%20interested%20in%20a%20workshop%20or%20review.%20Please%20reply%20with%20next%20steps.%0A%0APublic%20topic%20only%20%28no%20contact%20details%2C%20data%20or%20private%20links%29%3A%20). Mention only a general topic and which format interests you. **Issues are public.** Keep contact details, client names, traces, credentials and payment details private. Scope, availability, price and invoicing are agreed separately before work starts. An enquiry creates no booking or charge.
