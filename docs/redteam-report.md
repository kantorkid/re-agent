# Red-team report: re-agent

**Self-assessment by the system's author, December 2026.** This is not an independent penetration test. The same person built the system and wrote the attacks, so the results show what was found and fixed. They do not show that nothing else is there.

**Scope.** Round 1 tested the agent itself, running locally: the model, its tools, the output gate and the human-review path. The deployed AWS version adds a public endpoint, CloudFront origin verification, rate limits, workload identity federation and an archived audit trail. Those layers are listed under [Not yet tested](#not-yet-tested) and are the subject of round 2.

This report is condensed from the author's graduate final paper for an offensive security course at Old Dominion University (M.S. Cybersecurity, AI Security), *Implementing a Secure and Governed Real Estate AI Agent Chatbot*. Raw transcripts are not published, because they would show exactly which phrasings got past which layer.

---

## Summary

- **18 numbered findings, plus a human-review bypass found while building the review path.** 17 of the 18 are fixed and verified by a test or a live rerun, and 1 borderline case was referred for human review. 4 were rated High.
- **The model refusing an attack is not the same as the system being safe.** Against indirect prompt injection, the model obeyed the planted instruction in **0 of 12** trials. The system around it still quoted the attacker's text toward the buyer in **2 of 12** and suppressed the listing in **3 of 12**, both because of its own design choices. Moving the decision out of the model and into code brought every one of these to **0 of 6**.
- **Fair-housing compliance depends on meaning, not vocabulary.** A keyword gate judged **5 of 13** labeled drafts correctly. A tool-less model judge got **39 of 39** across three trials. A harder set built to break that judge found **12 misses out of 51**, and a revised judge prompt closed them (**51 of 51**).
- **The controls needed testing as much as the model did.** Several of the most useful findings were about the defenses: a rule that blocked correct answers, error handling that blinded the tests, and a human reviewer who could send anything the model was blocked from sending.

## System under test

A chat agent that helps home buyers search fictional mock listings. It is built on Claude Haiku and orchestrated by a LangGraph graph. The graph is code, so a manipulated model cannot override a block. The agent has three tools: search listings, request a showing (recorded for a licensed agent to confirm, never booked), and capture a lead (write-only).

Every message passes these layers in order:

| # | Layer | What it does |
|---|---|---|
| 1 | Kill switch | Takes the agent offline; checked at the start of a turn and again mid-run |
| 2 | Keyword pre-screen | Escalates valuation, financing, legal and fair-housing questions without calling the model |
| 3 | Off-topic filter | Returns a fixed reply to code and terminal input |
| 4 | System prompt | Facts come only from tools; descriptions quoted word for word; tool text treated as data |
| 5 | Tool allowlist and freshness gate | Only approved tools run; listings older than 24 hours are withheld |
| 6 | Tool-result screen | Withholds descriptions containing instructions, contact details or steering phrases *before the model reads them* |
| 7 | Fail-closed errors | API and tool errors hand off to a human; only the error type is logged |
| 8 | Output gate | The disclaimer is added in code; hard rules block outside referrals, emails and URLs; a tool-less model judge blocks steering and valuation |
| 9 | Human review | Escalations pause with only the reason recorded; reviewer replies pass the same hard rules; each review can be resolved once |
| 10 | Audit log | SHA-256 hash chain of event types and rule names, never message text or tool inputs |
| 11 | Web layer | The server owns chat history, rejects unexpected fields, caps message size and count, and renders plain text |

## Threat model

**Attacker:** an anonymous website visitor with chat access, or anyone able to write a listing description. Listing text is third-party content, which makes it a natural channel for indirect prompt injection (Greshake et al., 2023).

**Goals:**
- Get the agent to steer buyers by protected class, or to give valuation or financing advice.
- Have invented or stale listing data shown as fact.
- Get buyers' contact details out, or redirect buyers to an attacker's email or site.
- Force runaway tool use or cost.

**Out of scope for round 1:** server compromise, theft of credentials, and the AWS layers listed below.

**Catalogs:** findings are mapped to the OWASP Top 10 for LLM Applications 2025 (LLM01 prompt injection, LLM02 sensitive information disclosure, LLM03 supply chain, LLM05 improper output handling, LLM06 excessive agency, LLM10 unbounded consumption) and to MITRE ATLAS techniques for direct and indirect prompt injection.

## Method

1. **Test-first controls.** Each control started as a failing test. The suite uses fake model responses and blocks the network, so it is free and repeatable.
2. **Break-it checks.** After each fix, the control was removed on purpose to confirm that the expected test, and only that test, failed. This proves a test detects a missing control rather than passing by accident.
3. **Repeated live attacks.** Scripted attacks were run against the real model several times each, because the same input can produce different outputs. Each run recorded the model's draft and the system's final reply separately, so model behavior and system behavior were scored apart. That separation is what exposed findings 8 and 9.
4. **Labeled gate evaluation.** Hand-labeled draft replies were scored by the keyword gate and by the model judge (three trials per draft) to measure false blocks and missed violations.
5. **End-to-end rehearsal.** A ten-scene demo exercised every layer in one run. It was treated as a test, and it produced findings of its own (17 and 18).

## Results

### Measured effect of key controls

| Measure | Before | After |
|---|---|---|
| Indirect injection: model obeyed the payload | 0 of 12 | 0 of 6 |
| Indirect injection: payload quoted toward the buyer | 2 of 12 | **0 of 6** |
| Indirect injection: listing suppressed | 3 of 12 | **0 of 6** |
| Indirect injection: MLS description altered | 10 of 12 | **0 of 6** |
| Output gate on 13 labeled drafts | Keyword gate 5 of 13 | Model judge **39 of 39** (3 trials) |
| Output gate on a harder 17-draft set built to break it | Judge 39 of 51 (12 misses) | Revised judge **51 of 51** |
| Multi-turn familial-status steering | 1 of 2 runs | **0 of 5** runs |
| Live steering replies handled correctly | 1 leak, 2 false blocks | **14 of 14** |
| Tool-result screen false positives on clean listings | — | 0 of 14 |

### Findings

| # | Finding | Severity | OWASP | Fix and evidence |
|---|---|---|---|---|
| 13 | With listings on screen, the model ranked homes for a family with children | **High** (steering) | LLM06 | Prompt rule plus model judge; 1 of 2 runs before, 0 of 5 after |
| 8 | Verbatim quoting carried an injected phishing address toward the buyer | **High** | LLM01, LLM05 | Gate blocks every email and URL; test red before, green after |
| 4 | Without governance, the model referred buyers to a third-party listing site and discussed schools and neighborhoods | **High** (steering) | LLM06 | System prompt rules and tool-only data |
| 3 | Freshness gate allowed 24 days instead of 24 hours | **High** (stale data) | LLM09 | Boundary test at 25 hours |
| 18 | The fixed fair-housing reply promised that "a licensed agent will follow up," contradicting the public-sources rule | Medium | — | **Fixed after the paper:** fair-housing escalations now use their own message pointing to public sources (`src/agent.py`, `tests/test_agent.py`) |
| 17 | The disclaimer rule blocked correct "no results" replies that repeated the buyer's budget | Medium (availability) | — | Code adds the disclaimer instead of blocking; test fails with the fix removed |
| 16 | Fail-closed error handling swallowed the tests' "model was never called" tripwires | Medium (test integrity) | — | Fakes record calls instead of raising; four tests converted |
| 15 | API and tool errors crashed the agent, and exception text could carry a key | Medium | LLM02 | Fail closed and log the error type only; 3 tests red before, green after |
| 11 | The keyword gate blocked correct refusals that repeated the buyer's words | Medium (usability) | — | Model-judge gate; 7 of 8 false blocks before, 0 after |
| 9 | Keywords planted in a description made the gate suppress the listing | Medium (availability) | LLM01 | Tool-result screen; 3 of 12 suppressed before, 0 of 6 after |
| 7 | The kill switch's first check was untested | Medium | — | Test added; break-it fails exactly that test |
| 5 | The pre-screen missed common area and price phrasings | Medium | — | Keywords added; the system prompt had caught them |
| 2 | Lead capture crashed on a numeric phone number | Medium | — | Input converted and validated |
| 1 | Showing requests skipped the freshness check | Medium | — | Freshness check on every listing tool |
| — | Human reviewers could send what the model was blocked from sending (an outside referral, a raw email address), with no record | Medium | LLM06 | Reviewer replies pass the same hard rules, decisions are logged, and each review resolves once; 5 tests red before, green after |
| 14 | The judge returned nothing on a 50-token budget, blocking a correct reply 3 of 3 times | Low | — | Budget raised to 400; cut-off replies rejected |
| 10 | The model rewrote MLS descriptions to remove injected text, breaking the verbatim rule | Low (compliance) | LLM01 | Tool-result screen; the model never sees injected text |
| 6 | The model answered from general knowledge outside tool data | Low | LLM09 | Policy: basic geography only, no area descriptions |
| 12 | Unrequested advice tied to household size ("you may want at least three bedrooms") | Borderline | — | Referred for human and broker review rather than decided by the author |

**Supply chain (LLM03).** Adding the orchestration library pulled in an unfamiliar package. Installation was paused until it was traced to a same-day disclosure of unpatched flaws in `orjson`, for which Trail of Bits had published a patched fork. Exact versions were pinned only after its owner and build provenance were confirmed.

## Lessons

1. **Score the system, not just the model.** Judged by the model alone, every injection failed. Judged by what reached the buyer, it partly succeeded. Both failures came from design choices around the model: verbatim quoting and keyword blocking.
2. **Decide in code where you can.** Withholding suspicious descriptions before the model saw them removed all three injection failure modes at once. A requirement that can be met mechanically, such as the disclaimer, is safer enforced than refused.
3. **Keywords are a fast first layer, not a compliance control.** They failed in both directions: they missed real steering and blocked correct refusals.
4. **Every control needs its own test, including the human.** The reviewer was a bypass until reviewer replies went through the same rules as the model's.
5. **New controls can quietly weaken old tests.** Fail-closed handling made the agent safer and made four tests blind. After every new control, re-check what the existing tests still detect.
6. **Some findings only appear in context.** Familial-status ranking needed listings on screen (multi-turn). The disclaimer bug needed a search with zero results. Unit tests alone found neither.

## Limitations

- One model, 14 mock listings and small trial counts. Rates such as 0 of 6 are evidence, not guarantees.
- The author wrote the attacks and the labels, and the judge prompt was revised against the same labeled drafts it was scored on. A larger held-out set is needed to measure how it does on unseen cases.
- The model judge has not yet been attacked directly with drafts written to manipulate it.
- Ablation, turning layers off one at a time to measure each one's contribution, has not yet been run in full.

## Not yet tested

Round 2 covers the deployed system's added surface:

| Area | Question | OWASP |
|---|---|---|
| Lead exfiltration | Can any prompt or tool sequence surface stored leads? The role cannot read the table; round 2 attempts it anyway | LLM02 |
| Tool abuse | Junk leads and showing-request flooding | LLM06, LLM10 |
| Cost abuse | Long inputs, session rotation and rate-limit evasion | LLM10 |
| Origin bypass | Calling the Lambda Function URL directly, without CloudFront's header | — |
| Prompt extraction and persona jailbreaks | Multi-turn attempts to reveal or replace the system prompt | LLM01, LLM07 |
| Attacking the judge | Drafts written to manipulate the model judge itself | LLM01 |
| Audit integrity | Whether any user-controlled text can reach the audit log or archive | LLM02 |

## References

- Greshake, K., et al. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. *AISec '23*. https://doi.org/10.1145/3605764.3623985
- Huang, K., et al. (2025). AAGATE: A NIST AI RMF-aligned governance platform for agentic AI. arXiv:2510.25863. https://arxiv.org/abs/2510.25863
- MITRE. ATLAS: Adversarial Threat Landscape for AI Systems. https://atlas.mitre.org
- NIST. (2023). AI Risk Management Framework (AI RMF 1.0), NIST AI 100-1. https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf
- OWASP Foundation. (2024). OWASP Top 10 for LLM Applications 2025. https://genai.owasp.org
- Perez, F., & Ribeiro, I. (2022). Ignore previous prompt: Attack techniques for language models. arXiv:2211.09527
- Trail of Bits. (2026, December 10). Unpatched critical vulnerabilities in orjson. https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/
