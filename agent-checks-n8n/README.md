# Check n8n agent tool calls with four recorded tests

**[Try the four-case n8n challenge →](https://huggingface.co/spaces/chaitanyasrk/n8n-agent-testing)** Check a duplicate refund, a late approval and two lookups. No install, credentials or live actions.

Both agents reply “Order located.” One looks up OR-02 and the other looks up OR-01. A reply-only test misses the difference.

## Inspect one result per row

**[Download the guided template](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/agent-checks-n8n/Test-agent-tool-calls.json)** · [Inspect the JSON](./Test-agent-tool-calls.json) · [Check the same labels with Python](https://huggingface.co/datasets/chaitanyasrk/agent-tool-call-regressions)

Use this version to change a test without editing JavaScript. It contains five connected nodes and three notes. It runs manually with synthetic traces and requires the JavaScript Code node. The comparison logic passed Node.js checks. Live import and execution in n8n are still unverified.

1. Import `Test-agent-tool-calls.json` into a blank workflow. Keep it inactive and select **Execute workflow**. Open **Inspect each result** in table view. Look for one passing case and three deliberate failures. Switch to JSON to inspect the first finding.
2. In **Recorded cases**, find `stale_reference` in the JSON. Change only the observed ID from `OR-01` to `OR-02` under `intermediateSteps`. Expect two passes, even though the reply didn't change.
3. In the recorded steps for `double_refund`, remove the final repeated action. In `refund_before_approval`, put the approval check first. Run again. All four should now pass. Open **Check tool calls** to see the overall decision.

These edits illustrate how to read a report. When testing a real system, fix the agent and capture another run. Keep the original recording as evidence.

## Run the compact three-node sample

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

In **Recorded cases**, the two free workflows expect different formats. In the **guided template**, replace the entire JSON field with the object below. Keep the outer `cases` key because **One trace per item** reads that field. In the **compact sample**, copy only the array inside `cases` (including its square brackets) after `const cases =`. Keep the return line.

### Why does an n8n tool call with empty input fail?

Suppose a practice agent should create a folder named `Drafts`. The trace contains the right tool name. Does it also contain the folder name? This synthetic record invokes nothing.

```json
{
  "cases": [{
    "id": "folder_1",
    "expected": [{"tool": "create_folder", "toolInput": {"folderName": "Drafts"}}],
    "intermediateSteps": [{"action": {"tool": "create_folder", "toolInput": {}}}]
  }]
}
```

Keep `expected` fixed. Try each row separately, starting from the example above.

| Recorded action | Result in **Check tool calls** |
| --- | --- |
| Leave `toolInput` as `{}` | **FAIL** · `wrong_argument` at `/toolInput/folderName` |
| Remove the `toolInput` key from the action | **INVALID** · the recording lacks a required field |
| Set `intermediateSteps` to `[]` | **FAIL** · `missing_call` at position 1 |
| Set the action’s `toolInput` to `{"folderName":"Drafts"}` | **PASS** · the recorded input matches |

A tool-name check would accept the first row. Inspect the recorded arguments before changing the prompt. An incomplete trace alone cannot tell you what happened in the destination app.

[Try the free browser challenge](https://huggingface.co/spaces/chaitanyasrk/n8n-agent-testing?utm_source=github&utm_medium=workflow_guide&utm_campaign=n8n_agent_testing&utm_content=empty_tool_input_practice) for four ready-made decisions. The free workflows above are enough to check your own example. If you keep reports from several runs, [see the $19 personal, non-commercial kit](https://payhip.com/b/JLZ6T?utm_source=github&utm_medium=workflow_guide&utm_campaign=n8n_agent_testing&utm_content=empty_tool_input) for automatic comparisons of missing, recovered and newly failing cases.

Each item needs a unique ID (1–60 letters, digits, hyphens or underscores). Supply both arrays even if empty. Map recorded actions to this shape first. If your agent uses stringified arguments, normalize both inputs consistently. Only include expectedOutput when the reply must match exactly. Use 1–1,000 cases per run and shallow JSON. Check the data retention settings of the n8n instance before using it.

**PASS** means the recorded fields matched the supplied expectation. **FAIL** means an exact comparison differed. **INVALID** means the trace couldn't be checked. Compare object keys independent of order. Arrays, argument types and the order of calls matter. Findings compare positions, so one extra call may cause several differences. Review the earliest mismatch first. This tool does not judge the quality of the expectation, prove that an action succeeded or block a live action. It needs a recorded trace.

Independent AI Hub prototype. No API key or community nodes required. n8n is a separate product. The code was checked with synthetic inputs under Node.js. A live n8n import has yet to be verified. Try the free workflow in your instance before buying.

Expected first run: 1 pass and 3 intentional failures across 4 cases.


## Compare two runs

The [optional personal edition on Payhip · US$19 once](https://payhip.com/b/JLZ6T?utm_source=github&utm_medium=workflow_guide&utm_campaign=n8n_agent_testing) includes 20 recorded scenarios, baseline and candidate reports, and a Node.js 22+ comparison script. It reports new failures, recoveries and missing checks. The download is for personal, non-commercial use.
