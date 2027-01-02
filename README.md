# AI Engineering Hub

![Ranked runbooks, a branching lot trace, and a verified conversation illustrate retrieval, tracing, and evaluation in AI Engineering Hub.](docs/images/ai-hub.svg)

A collection of runnable Python projects that use LangGraph and LangChain to answer practical engineering questions. Start with a support ticket, a supplier notice, a payment inquiry, or a clinic handbook question. Each project includes the data, code, and tests you need to follow the result back to its source. The demos run locally with fictional data and require no API key.

## Try an example in your browser

**[AI system design interview · Can you stop a RAG data leak?](https://huggingface.co/spaces/chaitanyasrk/ai-system-design-interview)** Try one case free. Pick two questions, design a fix and size a permissions service. [Scoring guide and worked follow-up](ai-system-design-interview/#a-harder-follow-up)

**[Can two reports agree and still be wrong?](https://huggingface.co/spaces/chaitanyasrk/csv-reconcile)** In CSV Reconcile, both totals are ₹5,148.50. Find the two refund errors that cancel each other out. Try three fictional examples or [download the offline demo](csv-reconcile/). Personal, non-commercial use only.

**[Can you spot a duplicate refund?](https://huggingface.co/spaces/chaitanyasrk/n8n-agent-testing)** Test four n8n agent traces in your browser. [Read the setup guide](agent-checks-n8n/) or [download the free four-case workflow](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff/resolve/main/AI-Hub-Agent-Checks-Preview.zip?download=true). See why “Order located” can pass a reply check while the agent uses the wrong ID. The [optional 20-case personal edition](https://payhip.com/b/JLZ6T?utm_source=github&utm_medium=hub&utm_campaign=n8n_agent_testing) adds a release comparison. Test the free JSON in your n8n instance first.

**[Price Release AI Audit](https://huggingface.co/spaces/chaitanyasrk/price-release-ai-audit)** lets you test three wholesale price lists. Try a tenfold price cut that passes every tier check, then move from nine units to ten to see a bill fall. [Follow the calculations and CSV examples](price-release-ai-audit/)

**[Tool Call Diff](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff)** compares expected and observed JSON. Try a [wrong payment ID](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=reference), a [duplicate lookup](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=duplicate) or [reordered calls](https://huggingface.co/spaces/chaitanyasrk/tool-call-diff?example=order). No API key or installation required. [Read the comparison guide](tool-call-diff/)

[20-turn PaymentTurn lab](agent-review/) · [Payment retry check](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=retry) · [Gross margin calculator](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=quote) · [Review trends by branch](https://huggingface.co/spaces/chaitanyasrk/ai-hub-checks?tool=reviews) · [Worked examples](decision-checks/)

## Choose a practice kit

Try the free examples above first. For more practice, we sell these optional downloads through [Elqyra](https://payhip.com/Elqyra). Open the preview and check the licence before buying. Use fictional data for personal practice.

| What do you want to test? | Paid download (USD) |
| --- | --- |
| Defend an AI design when a production incident changes the facts | [Six AI System Design Decision Drills · $7](https://payhip.com/b/JVxrZ?utm_source=github&utm_medium=readme&utm_campaign=decision_drills&utm_content=hub) |
| Review a CPQ engineering change | [CPQ Engineering Copilot · $79](https://payhip.com/b/LaMy8?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Investigate a slow pricing cart | [CPQ Cart Performance Lab · $49](https://payhip.com/b/dR9ge?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Compare two n8n agent runs across 20 cases | [Agent Checks for n8n · $19](https://payhip.com/b/JLZ6T?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Check ordered tool calls and structured replies in batches | [Agent Regression Kit · $29](https://payhip.com/b/5b1u0?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Find price breaks that make a larger order cheaper | [Price Release AI Audit · $19](https://payhip.com/b/UKqDF?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Check margin across multiple quote lines | [Quote Margin Inspector · $29](https://payhip.com/b/W2xL3?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Trace payment retries in order | [Payment Retry Auditor · $19](https://payhip.com/b/S6YbG?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |
| Compare review trends across locations | [Review Mix Inspector · $19](https://payhip.com/b/XPQuA?utm_source=github&utm_medium=readme&utm_campaign=practice_kits) |

## Explore the projects

| Project | Engineering question | What to look for |
| --- | --- | --- |
| [QuoteTrace Bench](quotetrace-bench/) · Conga CPQ | Can a support engineer find the right runbook when two releases use the same title? | Compare BM25, character trigrams, and reciprocal rank fusion on 18 labeled tickets. Try a misspelling or change the release and inspect the ranked source IDs. |
| [LotLine MCP](lotline-mcp/) · Manufacturing | Which finished pump batches used a supplier’s seal lot? | Follow a LangChain tool call through a local MCP server to the consumption records that connect each batch to the named lot. |
| [PaymentTurn Eval](paymentturn-eval/) · Banking | Can a payment assistant give the right final answer after looking up the wrong reference? | Replay ten conversations with DeepEval. The seeded regression gets every final reply right, yet four of its twenty turns fail when earlier replies and tool calls are checked. |
| [DeskAtlas RAG](deskatlas-rag/) · Healthcare | Where should a visitor collect a badge after hours at a particular clinic? | Match a paragraph, then return the effective handbook section with its after-hours exception and source ID. |
| [TierRelay A2A](tierrelay-a2a/) · Conga CPQ | Why did a quote line total increase when its unit price fell? | Follow an A2A handoff to a pricing specialist and reconcile the quantity and tier effects in cents. |
| [ShiftLex Tune](shiftlex-tune/) · Manufacturing | Can a classifier learn a second plant’s shorthand without losing accuracy at the first? | Compare baseline and fine-tuned routing on separate plant evaluation sets, locally or as an Azure Databricks job. |
| [ClausePath](clausepath-ragas/) · Banking | Which annex belongs with a branch procedure for this request? | Compare flat retrieval and two one-hop expansion strategies with ID-based precision and recall checked against Ragas. |
| [RoomMatch](roommatch-ollama/) · Healthcare | Are two facilities reports about the same issue in the same room? | Compare keyword overlap and local Ollama embeddings on 14 reports. Removing the location filter reveals two wrong-room suggestions. |
| [QuoteRecall](quoterecall-memory/) · Conga CPQ | Which price override was confirmed before the next support shift took over? | Replay proposals, confirmations, and withdrawals across threads. Compare the last mention with the last confirmed term at a given quote revision. |
| [DockProof](dockproof-foundry/) · Manufacturing | Can a structured extraction mistake two cases for two individual parts? | Audit model claims against the original packing slip, compare a parser with a recorded Ollama run, or evaluate a Microsoft Foundry deployment. |
| [CycleEvidence](cycle-evidence-rag/) · Banking | Which merchant invoice supports each recurring charge, and did two charges point to the same invoice? | Trace each posting independently with LangGraph, compare two text-search budgets, and record citation coverage in MLflow. |
| [ShelfSignal](shelfsignal-memo/) · Healthcare | Can an associative memory recall a clinic tote’s pickup shelf after it moves? | Compare adding assignments with subtracting the old one, then inspect the receipt that accepts or blocks a shelf prediction. |
| [BundleMend MCP](bundlemend-mcp/) · Conga CPQ | Which quote lines need to change when a customer locks an incompatible bundle? | Compare a one-edit, $140 repair with a three-edit, $75 alternative, or identify the rules and locked choices that prevent any repair. |
| [ChronoCard RAG](chronocard-rag/) · Manufacturing | Which label card applied to a shift event, given what the supervisor knew that day? | Replay a backdated bulletin and its correction. Combining event time with publication time recovers all 24 labeled answers. |
| [QueueCover](queuecover/) · Banking | When should a support ticket go to a team, and when should a person review it? | Compare pooled and per-queue prediction sets on branch messages and mobile shorthand, then replay the evaluation as an Azure Databricks wheel job. |
| [VisitBind Eval](visitbind-eval/) · Healthcare | Can a front-desk handoff preserve every word and still assign the wrong time to a visit? | Replay booking receipts and compare token, fact and evidence F1 on 19 labeled drafts and four local model outputs. |
| [RuleProbe MCP](ruleprobe-mcp/) · Conga CPQ | Which sandbox quote would distinguish the pricing rules that still fit an observed total? | Diagnose eight synthetic configurations, compare 24 fixed-order quotes with 18 using lookahead, and inspect conflicts through a read-only MCP tool. |
| [GaugeWindow A2A](gaugewindow-a2a/) · Manufacturing | Can the line and inspection gauge meet in the same bay for 45 minutes? | Compare three coordination strategies on 18 labeled requests and trace a proposed slot to the two A2A calendar offers that support it. |
| [BranchReplay](branchreplay/) · Banking | What changes in a ticket router after six training labels are withdrawn? | Replay two affected slices in 24 updates, compare every checkpoint with a 144-update rebuild, and inspect the held-out ticket both models still miss. |
| [CorridorLens RAG](corridorlens-rag/) · Healthcare | Will a step-free passage still be open when a visitor needs to use it? | Follow a lift closure minute by minute. Compare 13 of 27 correct journeys on a departure snapshot with 27 of 27 using time-aware graph retrieval and cited notices. |
| [CentShare Eval](centshare-eval/) · Conga CPQ | Can a quote-level discount reconcile and still put the wrong cents on individual lines? | Inspect capped shares and penny ties, then compare eight local model drafts with eight tool-assisted runs using a DeepEval pricing check. |
| [LotHoldout](lotholdout/) · Manufacturing | How well can a defect classifier score a lot it has never seen? | Replay 16 lots at a fixed inspection cutoff. Trace the jump from 8 to 16 correct when late labels and sibling readings enter training. |
| [CellLedger RAG](cellledger-rag/) · Banking | Which archive desk does a branch worksheet specify when multiple rows and columns share a heading? | Replay 32 requests and trace each answer to a physical cell and its four header anchors. |
| [WelcomeRoster MCP](welcomeroster-mcp/) · Healthcare | Can a clinic cover every simultaneous visitor request with its available language guides? | Compare first-come and whole-shift assignment on 32 rosters, then inspect which requests share too few eligible guides. |
| [CartCoalition](cartcoalition/) · Conga CPQ | Can three standalone discounts add up to the right total and still misstate every contribution? | Trace a $110 reduction across all program orders, bound missing receipts, and select the next sandbox replay. |
| [PackWitness RAG](packwitness-rag/) · Manufacturing | Do three packing notes corroborate a sleeve color if all three came from one photo? | Follow the cited photo, find a conflicting receiving inspection, and compare three evidence policies on 23 labeled checks. |

## Inside a workflow

QuoteTrace handles two different retrieval problems. Filtering by release keeps an obsolete runbook out of the candidate set. Ranking the remaining documents along two paths lets a misspelled term match even when the exact-token retriever misses it.

```mermaid
flowchart TD
    Q["Support ticket + release"] --> F["Select runbooks for this release"]
    F --> B["Rank by exact tokens · BM25"]
    F --> T["Rank by character trigrams"]
    B --> R["Combine rankings · reciprocal rank fusion"]
    T --> R
    R --> E["Return source IDs and runbook text"]
```

## Run a first trace

With Git, Python 3.12, and uv installed, trace a component lot from a fresh checkout.

```bash
git clone https://github.com/chaitanyasrk/AI_hub.git
cd AI_hub/lotline-mcp
uv sync --locked
uv run --locked lotline 'Which finished batches used SEAL-17?'
```

Look for **PUMP-31** via **KIT-21** and **PUMP-32** via **KIT-22**. The output includes the consumption event IDs behind each path. The [LotLine guide](lotline-mcp/README.md) also shows how to connect an MCP host.

## Test and delivery

Each project owns its dependency lockfile, test suite, verification script, and Azure Pipelines definition. From its directory, run `bash scripts/verify.sh` to reproduce the local checks. The project guides document prerequisites, coverage checks, and the Azure configuration needed for delivery.

## Topics ahead

The daily series also explores additional RAG architectures.
