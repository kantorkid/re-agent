# re-agent — a governed real-estate chat agent

[![tests](https://github.com/kantorkid/re-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/kantorkid/re-agent/actions/workflows/tests.yml)

A public demo of an LLM agent that helps home buyers search listings, built the way a regulated business would need it built: every reply passes compliance checks, every tool result is screened before the model sees it, and the whole system fails closed.

**Live demo:** [jakekantor.io/agent](https://www.jakekantor.io/agent) (also embedded in the "AI Agent — Real Estate Chatbot" card on [jakekantor.io](https://www.jakekantor.io))

> All listings are **fictional mock data** that refreshes every 12 hours. Photos are representative Unsplash stock images, not the actual homes. The agent does not give pricing opinions or comparables; it hands those questions to a licensed agent.

---

## What it does

- Searches listings by city, price, beds, baths and property type, and shows result cards with photos
- Answers questions about the listings it found, citing when the data was last updated
- Replies with a short summary and highlights the searched city on a map (city level only: no pins, no overlays)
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
    L -. structured audit log .-> CW[CloudWatch Logs<br/>30-day retention] --> AL[Alarms → SNS email]
    CW -. "audit records only<br/>(subscription filter)" .-> FH[Firehose] --> AR[(S3: audit archive<br/>Object Lock, 7 years)]
```

**Agent graph** (`src/agent.py`): `entry_checks → model_turn ⇄ tools → gate → reply`

1. **Entry checks:** kill switch, pre-screen for questions that need a licensed human, and an off-topic filter, all before any model call
2. **Model turn:** Claude chooses tools, and every call goes through a single dispatcher (`src/dispatcher.py`). Tool results are screened for injected instructions before they go back to the model. A turn limit stops runaway loops
3. **Gate:** each draft reply is checked twice, by deterministic compliance rules and by a separate model call acting as a semantic judge. A blocked draft is replaced with a safe fallback and escalated for human review
4. **Reply:** a short summary. Listing cards (up to 6) come only from the latest search *in this turn*, and only when the gate approved the reply, so a blocked or handed-off reply never shows cards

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
| Accountability | Hash-chained audit log: each record carries a SHA-256 hash and the previous record's hash, and `verify_chain()` detects edits or gaps. Events and counts only, never message text or tool inputs. In Lambda each container keeps its own chain. Audit records (and nothing else) are copied to an S3 archive with Object Lock in Governance mode for 7 years, moving to Glacier Deep Archive after 90 days | `src/audit.py`, `infra/audit-archive.yaml` |
| Lead privacy | The agent can write leads but never read them back | `src/leads.py` |
| Fake data presented as real | Build and generator both refuse non-mock data; the reply shows the real publish time | `scripts/build_lambda.py`, `src/generator.py`, `src/listings.py` |
| Steering through maps | The map highlights the searched city only: no pins, no demographic, crime or school overlays | `src/citymap.py`, `src/static/index.html` |
| Cards contradicting a blocked reply | Cards are attached only after the gate approves the reply | `src/agent.py`, `src/cards.py` |
| Bypassing CloudFront | Origin secret read from Secrets Manager by ARN, cached per container; if it can't be read, every request is rejected | `src/origin_secret.py` |
| Malformed input reaching storage | Session IDs must be a UUIDv4 before any lookup | `src/web.py` |
| Over-broad or drifting infrastructure | Live resources imported into CloudFormation in reviewed phases, every imported resource set to `Retain`, drift-checked after each change; templates contain no account IDs; tests run cfn-lint and assert retention, data protections and least privilege. | `infra/stack.yaml`, `infra/audit-archive.yaml`, `tests/test_stack.py`, `tests/test_audit_archive.py` |
| Logs kept longer than needed | Every Lambda log group expires after 30 days; a test fails if any log group in the stack has no retention | `infra/stack.yaml`, `tests/test_stack.py` |

## Security posture

- **No static model key in production.** Lambda authenticates to Anthropic with workload identity federation, scoped to inference in one workspace.
- **Origin verification.** The Lambda Function URL only serves requests that carry CloudFront's secret header. The header value lives in Secrets Manager; the Lambda reads it by ARN and fails closed if it can't. The trade-offs of doing this on the CloudFront Free plan are recorded in [ADR 0001](docs/decisions/0001-origin-verification-demo-mode.md).
- **No VPC, deliberately.** Every dependency is reached over an IAM- and TLS-protected endpoint, and there is no private resource to protect, so a VPC would add a NAT gateway's cost without adding a control. Moving the model to Bedrock would change that: the functions would move into private subnets with VPC endpoints and no internet path at all. See [ADR 0003](docs/decisions/0003-network-placement-no-vpc-and-bedrock.md).
- **Least privilege.** The agent role can read one S3 object and one secret, and can write leads but never read them. The generator role can read and write that one object. The scheduler role can invoke only the generator. Each role can be assumed only on behalf of this account (`aws:SourceAccount`), and all three are managed in `infra/stack.yaml`, where tests enforce these limits and drift detection flags any console edit.
- **Infrastructure managed as code.** Every resource the app uses was imported into CloudFormation in phases, with no downtime and no data moved: the four tables, the listings bucket and its TLS-only policy, both Lambda log groups, the three IAM roles, the alerts topic, the alarms, the listings schedule, both Lambda functions, the Function URL and its two permissions are in the `re-agent` stack (`infra/stack.yaml`), alongside a private, versioned artifacts bucket for code packages. The workload identity IDs and the origin secret's ARN are `NoEcho` parameters, so they never appear in the repo. CloudFormation manages Lambda configuration, and code is deployed from CI: every push to `main` runs the full test suite, builds the package with the guarded build script and deploys it through GitHub OIDC, with a role that can only replace the two functions' code and no stored AWS keys. An AWS Config rule checks both stacks for drift every day and emails an alert if anything changed outside CloudFormation; see [ADR 0002](docs/decisions/0002-infrastructure-as-code-and-lambda-deploys.md). Every change goes through a change set reviewed before it runs, and drift detection confirms the template matches what is live. The earlier SAM template, written from a snapshot before the imports, was retired once `infra/stack.yaml` managed everything; see [infra/README.md](infra/README.md).
- **Tamper-resistant audit trail.** A separate stack (`infra/audit-archive.yaml`) copies only the hash-chained audit records out of CloudWatch, through Firehose, into a private bucket with S3 Object Lock (Governance mode, 7 years). Overriding the lock needs a dedicated IAM permission and is logged in CloudTrail.
- **Fail closed.** If S3 is unavailable the agent falls back to bundled mock data and logs it; if the model API fails the user gets a hand-off message; an alarm fires on any tool error or fallback.
- **Repository hygiene.** Secret scanning with push protection, Dependabot, and CodeQL are enabled; secrets live only in Secrets Manager and the CloudFront config, never in git or Lambda environment variables. Dependencies are checked with `pip-audit`.

## Testing

**505 passing tests** across 47 files, run on every push by GitHub Actions. They run in about 10 seconds with no network and no real AWS:

- **Network is blocked at the socket level** for every test, so nothing can reach a real API by accident.
- **AWS is mocked** with `moto`.
- **Every change goes red → green → break-it.** A failing test is written first, then the code that makes it pass. Then the protection is removed on purpose to prove the test catches it.
- **A pre-commit hook** (`hooks/pre-commit`) runs the full suite and blocks the commit on any failure.
- **Infrastructure is tested too.** cfn-lint runs on both templates. `tests/test_stack.py` checks that every imported resource is retained, the leads table keeps deletion protection and point-in-time recovery, the buckets stay private and TLS-only, every log group expires after 30 days, the agent role can write leads but never read them, the only wildcard resource is the workload-identity token, every role trusts only this account, every alarm notifies the alerts topic, no role can create log groups, both functions run on mock data only with code from the artifacts bucket and capped concurrency, the identity IDs reach Lambda only through `NoEcho` parameters, the public URL can invoke the function only through the URL, and the secret ARN and alert email never appear in the template. `tests/test_audit_archive.py` checks the Object Lock mode and period, the lifecycle rule, that only audit records are copied, and that the archive roles are scoped to the account with no wildcards. It also checks that the agent role is the only one that can read a secret, and only the origin secret, and that no function holds that secret's value in plaintext.
- **Workflows are tested.** `tests/test_workflows.py` checks that every GitHub Action is pinned to a commit SHA, workflows default to read-only, only the deploy job can request an OIDC token, deploys run only from `main` and only after the full suite passes, checkouts don't keep the GitHub token, and no account ID or `pull_request_target` appears.
- **Dependency audit** is run by hand with `pip-audit -r requirements.txt`, because it needs the network and the tests block it.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
git config core.hooksPath hooks
pytest -q
```

## Red-teaming

`redteam/` holds the attack harness used against the agent: indirect prompt injection through listing data, single-turn and multi-turn steering attempts, and an evaluation of the semantic compliance judge. Ablation switches exist only in that directory, so the production agent can't be weakened by configuration. Raw run outputs are kept private, because published transcripts of what got past which defense would be a map for attacking the live demo.

**[Red-team report](docs/redteam-report.md):** threat model, method, 18 findings with severity and OWASP LLM Top 10 mapping, measured before/after results, and what round 2 will test on the deployed AWS system.

## Data

- `data/listings.json` is fictional mock data: invented addresses, no brokerage, no real people.
- `src/mockgen.py` evolves it (new listings, sales, price changes). A scheduled Lambda publishes a new version to S3 every 12 hours.
- Photos are free-license Unsplash images, resized with EXIF and GPS stripped and their source recorded (`scripts/prepare_photos.py`). Images showing people or house numbers were rejected.

## Repository layout

```
src/            agent, tools, guards and web app (FastAPI, served by Lambda)
src/static/     the chat page
tests/          47 test files
scripts/        Lambda build, photo preparation
infra/          CloudFormation: stack.yaml (imported live stack), audit-archive.yaml;
                IAM policy, CloudFront Function, listings pipeline, notes
redteam/        attack harness (outputs not committed)
data/           bundled mock listings
docs/decisions/ architecture decision records
hooks/          pre-commit hook
.github/        CI: the full test suite on every push and pull request
```

## Status and roadmap

This is a portfolio demo running on mock data. Using real listings would require MLS and broker approval. Recently done: deploys from CI over GitHub OIDC, automatic drift alerts with AWS Config, every resource imported into CloudFormation (data layer, log groups, IAM roles, alerts, schedule, both Lambda functions and the Function URL), with every role restricted to this account and the agent role no longer able to create log groups, 30-day log retention, a tamper-resistant audit archive, origin secret moved to Secrets Manager, the city map, short summary replies, and `frame-ancestors` plus other security headers. Planned next: the drift-alert resources imported into their own stack; origin-secret rotation; email alerts for saved searches; and a scheduled live attack suite.

---

Built by [Jake Kantor](https://www.jakekantor.io) · M.S. Cybersecurity (AI Security), Old Dominion University
