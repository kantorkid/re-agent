# re-agent — a governed real-estate chat agent

A public demo of an LLM agent that helps home buyers search listings, built the way a regulated business would need it built: every reply passes compliance checks, every tool result is screened before the model sees it, and the whole system fails closed.

**Live demo:** [jakekantor.io/agent](https://www.jakekantor.io/agent) (also embedded in the "AI Agent — Real Estate Chatbot" card on [jakekantor.io](https://www.jakekantor.io))

> All listings are **fictional mock data** that refreshes every 12 hours. Photos are representative Unsplash stock images, not the actual homes. The agent does not give pricing opinions or comparables; it hands those questions to a licensed agent.

---

## What it does

- Searches listings by city, price, beds, baths and property type, and shows result cards with photos
- Answers questions about the listings it found, citing when the data was last updated
- Captures a buyer's contact details as a lead when they ask to be contacted
- Declines what a chatbot shouldn't do in real estate (pricing opinions, comparables, steering) and hands off to a human

## Architecture

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| CF[CloudFront]
    CF -->|"/agent* + origin-verify header<br/>+ viewer IP (CloudFront Function)"| L[Lambda: re-agent<br/>FastAPI + Mangum]
    CF -->|"everything else"| S3P[(S3: portfolio site<br/>+ listing photos)]
    L --> G{{LangGraph agent}}
    G -->|"workload identity federation<br/>(no static API key)"| A[Anthropic API]
    G --> T[Tools: search, details, lead capture]
    T --> LS[(S3: listings.json)]
    L --> D[(DynamoDB: sessions,<br/>rate limits, leads, reviews)]
    EB[EventBridge Scheduler<br/>every 12 h] --> GEN[Lambda: listings generator] --> LS
    L -. structured audit log .-> CW[CloudWatch Logs] --> AL[Alarms → SNS email]
```

**Agent graph** (`src/agent.py`): `entry_checks → model_turn ⇄ tools → gate → reply`

1. **Entry checks:** kill switch, pre-screen for questions that need a licensed human, and an off-topic filter, all before any model call
2. **Model turn:** Claude chooses tools, and every call goes through a single dispatcher (`src/dispatcher.py`). Tool results are screened for injected instructions before they go back to the model. A turn limit stops runaway loops
3. **Gate:** each draft reply is checked twice, by deterministic compliance rules and by a separate model call acting as a semantic judge. A blocked draft is replaced with a safe fallback and escalated for human review
4. **Reply:** listing cards are built only from search results returned *in this turn* and named in the reply

## Governance controls

| Risk | Control | Where |
|---|---|---|
| Fair-housing violations, steering | Two-layer gate on every draft reply: deterministic rules, then a separate model call that judges the draft. Property facts only, never people or neighborhoods | `src/compliance.py`, `src/classifier.py`, `src/system_prompt.py` |
| Prompt injection via listing data | Tool results screened; suspicious descriptions withheld from the model | `src/screen.py` |
| Questions that need a licensed human (appraisals and comps, legal, financing, crime and neighborhood "safety") | Pre-screen escalates before the model runs | `src/prescreen.py` |
| Escalations handled by no one | Escalated conversations pause for human review; state is checkpointed in DynamoDB | `src/review.py` |
| Off-topic or abusive use | Off-topic filter, per-session message cap, per-IP rate limits | `src/offtopic.py`, `src/web.py`, `src/ratelimit.py` |
| Runaway cost | Turn limit, Lambda reserved concurrency, capped Anthropic workspace, AWS budget alarms | `src/agent.py`, infra |
| Something going wrong live | Kill switch checked at the start of a turn and again mid-run | `src/agent.py` |
| Real data leaking into a dev tool | Startup guards refuse configurations that could send real data to tracing | `src/guards.py` |
| Untrusted output in the browser | Cards built with `createElement`/`textContent` only; photos limited to a fixed pool | `src/cards.py`, `src/static/index.html` |
| Accountability | Structured audit log of events and counts, never message text or tool inputs | `src/audit.py` |
| Lead privacy | The agent can write leads but never read them back | `src/leads.py` |
| Fake data presented as real | Build and generator both refuse non-mock data; the reply shows the real publish time | `scripts/build_lambda.py`, `src/generator.py`, `src/listings.py` |

## Security posture

- **No static model key in production.** Lambda authenticates to Anthropic with workload identity federation, scoped to inference in one workspace.
- **Origin verification.** The Lambda Function URL only serves requests that carry CloudFront's secret header. The trade-offs of doing this on the CloudFront Free plan are recorded in [ADR 0001](docs/decisions/0001-origin-verification-demo-mode.md).
- **Least privilege.** The agent role can read one S3 object. The generator role can read and write that one object. The scheduler role can invoke only the generator. See `infra/`.
- **Fail closed.** If S3 is unavailable the agent falls back to bundled mock data and logs it; if the model API fails the user gets a hand-off message; an alarm fires on any tool error or fallback.
- **Repository hygiene.** Secret scanning with push protection, Dependabot, and CodeQL are enabled; secrets live only in the Lambda environment and CloudFront config, never in git.

## Testing

**389 tests** across 38 files. They run in about 10 seconds with no network and no real AWS:

- **Network is blocked at the socket level** for every test, so nothing can reach a real API by accident.
- **AWS is mocked** with `moto`.
- **Every change goes red → green → break-it.** A failing test is written first, then the code that makes it pass. Then the protection is removed on purpose to prove the test catches it.
- **A pre-commit hook** (`hooks/pre-commit`) runs the full suite and blocks the commit on any failure.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
git config core.hooksPath hooks
pytest -q
```

## Red-teaming

`redteam/` holds the attack harness used against the agent: indirect prompt injection through listing data, single-turn and multi-turn steering attempts, and an evaluation of the semantic compliance judge. Ablation switches exist only in that directory, so the production agent can't be weakened by configuration. Raw run outputs are kept private, because published transcripts of what got past which defense would be a map for attacking the live demo.

## Data

- `data/listings.json` is fictional mock data: invented addresses, no brokerage, no real people.
- `src/mockgen.py` evolves it (new listings, sales, price changes). A scheduled Lambda publishes a new version to S3 every 12 hours.
- Photos are free-license Unsplash images, resized with EXIF and GPS stripped and their source recorded (`scripts/prepare_photos.py`). Images showing people or house numbers were rejected.

## Repository layout

```
src/            agent, tools, guards and web app (FastAPI, served by Lambda)
src/static/     the chat page
tests/          38 test files
scripts/        Lambda build, photo preparation
infra/          IAM policy, CloudFront Function, listings pipeline
redteam/        attack harness (outputs not committed)
data/           bundled mock listings
docs/decisions/ architecture decision records
hooks/          pre-commit hook
```

## Status and roadmap

This is a portfolio demo running on mock data. Using real listings would require MLS and broker approval. Planned next: infrastructure as code (SAM) with the origin secret in Secrets Manager plus rotation, a scheduled live attack suite, and `frame-ancestors` restrictions.

---

Built by [Jake Kantor](https://www.jakekantor.io) · M.S. Cybersecurity (AI Security), Old Dominion University
