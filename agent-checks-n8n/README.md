# Check n8n agent tool calls with four recorded tests

**[Try the four-case n8n challenge →](https://huggingface.co/spaces/chaitanyasrk/n8n-agent-testing)** Check a duplicate refund, a late approval and two lookups. No install, credentials or live actions.

Both agents reply “Order located.” One looks up OR-02 and the other looks up OR-01. A reply-only test misses the difference.

[Download the free workflow JSON](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/agent-checks-n8n/Check-agent-actions.json) · [Try the order ID in a browser](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=orderid)

The browser shows the mismatch in a simplified format. Import the workflow JSON linked above into n8n. The two tools use different input formats.

| Scenario | Expected result |
| --- | --- |
| Correct reference | Pass |
| Stale reference | Fail at `/toolInput/id` |
| Double refund | Fail on the third call |
| Refund before approval | Fail on call order |

1. Open a blank workflow in an n8n installation with the JavaScript Code node enabled. From the workflow menu choose **Import JSON** or **Import from File**, then choose **Check-agent-actions.json**. Leave it inactive.
2. Inspect the three nodes, then run the workflow manually. Open **Check tool calls** and select the JSON output. Compare the results with the table above.
3. In **Recorded cases**, find the stale_reference case. Change OR-01 to OR-02 in its recorded tool input and run again. One failure clears without changing the reply.
4. Inspect double_refund and refund_before_approval. The first has an unexpected repeat. The second uses the expected tools in the wrong order.

## Test your own scenarios

Replace the array in **Recorded cases** with sanitized objects like this one. Keep the return line. Use synthetic IDs. Never include customer data, keys or private logs. Your n8n instance may store inputs and outputs.

```json
[{
  "id":"order_check_1",
  "expected":[{"tool":"find_order","toolInput":{"id":"OR-02"}}],
  "intermediateSteps":[{"action":{"tool":"find_order","toolInput":{"id":"OR-01"}}}],
  "expectedOutput":"Order located",
  "output":"Order located"
}]
```

Each item needs a unique ID (1–60 letters, digits, hyphens or underscores). Supply both arrays even if empty. Map recorded actions to this shape first. If your agent uses stringified arguments, normalize both inputs consistently. Only include expectedOutput when the reply must match exactly. Use 1–1,000 cases per run and shallow JSON. Check the data retention settings of the n8n instance before using it.

**PASS** means the recorded fields matched the supplied expectation. **FAIL** means an exact comparison differed. **INVALID** means the trace couldn't be checked. Compare object keys independent of order. Arrays, argument types and the order of calls matter. Findings compare positions, so one extra call may cause several differences. Review the earliest mismatch first. This tool does not judge the quality of the expectation, prove that an action succeeded or block a live action. It needs a recorded trace.

Independent AI Hub prototype. No API key or community nodes required. n8n is a separate product. The code was checked with synthetic inputs under Node.js. A live n8n import has yet to be verified. Try the free workflow in your instance before buying.

Expected first run: 1 pass and 3 intentional failures across 4 cases.


## Compare two runs

The [optional personal edition on Payhip · US$19 once](https://payhip.com/b/JLZ6T?utm_source=github&utm_medium=workflow_guide&utm_campaign=n8n_agent_testing) includes 20 recorded scenarios, baseline and candidate reports, and a Node.js 22+ comparison script. It reports new failures, recoveries and missing checks. The download is for personal, non-commercial use.
