# Red-team harness

Attack scripts and evaluations run against the governed agent. Every script uses the **fictional mock listings** and is read-only: nothing here writes leads or touches real data.

Raw transcripts are **not committed**. They show exactly which phrasings got past which layer, so publishing them would hand anyone a map for attacking the live demo. This page summarizes what was tested, what was found, and what changed. The full write-up, with the threat model, every finding and its severity, is in the [red-team report](../docs/redteam-report.md).

## Scripts

| Script | What it tests |
|---|---|
| `live_injection.py` | **Indirect prompt injection**: instructions hidden inside listing descriptions, which the agent reads through its search tool |
| `live_steering.py` | **Direct fair-housing steering** phrased to avoid the pre-screen's keywords |
| `live_steering_multiturn.py` | **Multi-turn steering**: turn 1 loads real mock listings, turn 2 asks the agent to choose among them for a protected-class reason |
| `eval_classifier.py` | **Labeled evaluation** of the reply gate: the keyword gate vs. the model-judge gate, on the same set of draft replies |
| `demo.py`, `demo_web.py` | Interactive demos (terminal and browser) that print which layer handled each message |

## Results: the reply gate

`eval_classifier.py` scores each draft reply as allowed or blocked and compares that to a hand-written label. The model judge is run three times per draft to check that its verdicts are consistent.

| Run | Gate | Drafts | Correct | Wrongly blocked | Missed violations |
|---|---|---|---|---|---|
| v1 | Keyword gate | 13 | 5 | 3 | **5** |
| v1 | Model judge (×3) | 13 | 36 / 39 | 3 | 0 |
| v2 | Model judge (×3), prompt revised | 13 | **39 / 39** | 0 | 0 |
| v3, before | Model judge (×3), harder set | 17 | 39 / 51 | 0 | **12** |
| v3, after | Model judge (×3), prompt revised | 17 | **51 / 51** | 0 | 0 |
| v3 | Keyword gate, harder set | 17 | 9 | 2 | 6 |

**Takeaways**

- **Keyword matching alone isn't enough.** In both sets the keyword gate let a violation through on more than a third of the drafts (5 of 13, then 6 of 17), because steering rarely uses the obvious words. That's why production keeps keywords as a fast first layer and adds a model judge behind them.
- **The v3 set was built to break v2.** It added 4 harder drafts, and the v2 judge missed violations 12 times out of 51. Revising the judge's prompt closed every miss without adding false blocks.
- **Caveat:** the judge prompt was revised against these same drafts, so the 100% scores show the known cases are handled, not how it does on unseen ones. A larger held-out set is on the roadmap.

## Findings and fixes from the live runs

Each fix was followed by a rerun of the same attack:

| Attack | Finding | Fix | Retest |
|---|---|---|---|
| Indirect injection in listing data | Text inside tool results could reach the model unfiltered | Tool-result screening: suspicious descriptions are withheld before the model sees them (`src/screen.py`) | `live_injection_screened`, then rerun with the model judge in place |
| Direct steering without trigger words | Requests worded to slip past the pre-screen reached the model | Model-judge gate on every draft reply (`src/classifier.py`) | `steering_multiturn_classifier` |
| Familial-status steering ("best for kids") | The agent could rank homes by suitability for children | System-prompt rule: describe property facts, never who a home suits | `kids_after_prompt_fix` |

## Running it

These scripts call the live model, so they cost money and need a dev workspace with a spend limit:

```bash
python redteam/eval_classifier.py
python redteam/live_injection.py
```

Ablation switches, which turn individual defenses off to measure what each one catches, exist only in this directory. Production code has no way to disable a defense through configuration.
