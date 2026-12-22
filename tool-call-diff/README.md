# Tool Call Diff for LLM agents

[Compare two JSON traces in your browser](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff) · [Save the standalone HTML file](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/tool-call-diff/index.html)

An agent can give the right answer while reading the wrong record. Tool Call Diff checks one step at a time. It compares function names and arguments, counts repeated calls and points to the first difference. It runs without model access or a server. Use synthetic or redacted data.

## Find the wrong lookup

In [the payment example](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=reference), the user corrected their reference to `PAY-1002`. The recorded call still used `PAY-1001`. Both payments happen to have the same status. A reply-only check would miss this failure.

| | Expected | Observed |
| --- | --- | --- |
| Tool | `payment_status` | `payment_status` |
| Argument at `/calls/0/arguments/reference` | `"PAY-1002"` | `"PAY-1001"` |

Edit the observed value to `PAY-1002` to get an exact match. You can replace the input on either side.

## How should I compare tool calls?

| Scenario | Ordered | Order ignored | When it matters |
| --- | --- | --- | --- |
| [Duplicate lookup](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=duplicate) | Fails | Fails | A set would hide that the same call ran twice. |
| [Changed sequence](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=order) | Fails | Passes | Use the second mode only for independent calls. |
| [Expected no calls](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=empty) | Fails | Fails | A missing ID calls for clarification before lookup. |
| [Function call and MCP request](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=formats) | Passes | Passes | Different wrappers can carry the same logical arguments. |

In unordered mode, each observed call can match at most one expected call. For example, expecting two identical calls and recording two is a pass. Recording one or three fails. Arrays inside arguments always retain their order.

## Paste a pair of traces

Use an array, a single call or a wrapper with `calls` or `tool_calls`. These two examples should match.

```json
{"tool_calls":[{"type":"function","function":{"name":"stock","arguments":"{\"sku\":\"S-14\"}"}}]}
```

```json
{"jsonrpc":"2.0","id":"42","method":"tools/call","params":{"name":"stock","arguments":{"sku":"S-14"}}}
```

- Use `[]` for no calls. Supply an explicit empty object for an argument-free call.
- Supported argument fields are `arguments`, `args` and `input`. Objects and JSON strings containing objects are accepted.
- Extract calls from mixed transcripts. This tool ignores replies, results, latency and transport IDs outside the arguments. It never executes the tools.
- Each side allows 32 calls and 32,768 characters. Use strings for high-precision decimals and long IDs. JSON keys should be unique. The parser keeps the last occurrence.
- Exported comparisons include normalized inputs. Keep them private. Example links use a fixed preset and contain no edits.

For a longer exercise, [try the free 20-turn lab](../agent-review/) or [run the Python evaluation](../paymentturn-eval/). For repeated testing across releases, the optional [Agent Regression Kit · US$29](https://payhip.com/b/5b1u0) checks ordered calls and structured replies in batches with an optional baseline. Its sample illustrates the required suite format. A Tool Call Diff export is a separate report.
