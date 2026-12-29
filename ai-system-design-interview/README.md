# AI system design interview practice · Forward deployed engineer

**[Try the free decision drill](https://huggingface.co/spaces/chaitanyasrk/ai-system-design-interview)** · [Download the free case for offline practice](https://github.com/chaitanyasrk/AI_hub/raw/refs/heads/main/ai-system-design-interview/index.html)

A contractor just saw a confidential sentence in a search assistant's answer. The citation is gone. The sentence is still there. The customer wants to reopen search by morning. What would you do?

Pick two questions before you see the evidence. Then defend an architecture, size a permissions service and handle a surprise in production. The instant debrief explains the trade-offs behind every option. No sign-in, API key, microphone or live model needed.

| Stage | Time to aim for | Points |
| --- | ---: | ---: |
| Discovery | 2 minutes | 20 |
| Design | 4 minutes | 30 |
| Capacity | 2 minutes | 20 |
| Incident response | 4 minutes | 30 |

Speak your reasoning aloud before choosing. A fixed rubric scores choices and arithmetic only. The fictional case is for individual, non-commercial practice and cannot predict a hiring decision. Refreshing clears your notes.

### A harder follow-up

If permissions are current when a request starts but change while a long answer is streaming, which guarantee can you actually offer? Draw the boundary, specify what happens to text already shown and design a test that revokes access halfway through a stream.

**One defensible answer**

I can stop sending more text once the service detects a revocation. I cannot take back what the reader has already seen. Checking once at the start only establishes permission at that point.

Before promising a cutoff, agree on how quickly a change must take effect. Recheck access to the sources while streaming, stop the stream if a check fails or comes back uncertain, and prevent reuse of that cached answer. Account for chunks already buffered or in transit.

**How I would test it**

Start a response using a fictional restricted document. Revoke access after the first chunk. Measure the gap from revocation to the last restricted chunk delivered. Repeat with a warm cache and with the permissions service unavailable. Can you still meet the agreed limit? If you cannot tolerate that gap, consider holding the response for a final permission check before release.

### Practise five more incidents

Elqyra makes this free case. Our [Six AI System Design Decision Drills · US$7 one-time download](https://payhip.com/b/JVxrZ?utm_source=github&utm_medium=readme&utm_campaign=decision_drills&utm_content=case_guide) includes it plus five cases on duplicate refunds, AI costs, queue delays, misleading evaluations and stale stock. The ZIP includes 12 sizing variants across the six cases, worked explanations and a guide to the assumptions behind each answer.

Use desktop Google Chrome after extracting the ZIP. No Python required. A fixed rubric scores selections and calculations only. Personal, non-commercial practice.
