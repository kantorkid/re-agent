# Infrastructure as code

`stack.yaml` is the `re-agent` stack: every live resource the app uses, imported into
CloudFormation in phases and checked on every commit by `tests/test_stack.py`.
`audit-archive.yaml` is the separate audit-archive stack, checked by `tests/test_audit_archive.py`.

An earlier SAM template (`template.yaml`), written from a read-only snapshot before the
imports, was the plan for this work. It was retired after Phase 3, once `stack.yaml`
managed everything; its two checks that `test_stack.py` didn't already make were moved
there. It remains in git history.

## What it covers

| Area | Resources |
|---|---|
| Compute | `re-agent` (FastAPI via Mangum, Function URL, reserved concurrency 10), `re-agent-listings-generator` (reserved concurrency 1) |
| Data | Listings bucket (`listings.json`), DynamoDB: sessions, rate limits, leads, reviews (TTL where the live tables have it) |
| Schedule | EventBridge Scheduler, `rate(12 hours)`, with a role that can only invoke the generator |
| Alerts | SNS topic, alarms for generator errors, stale listings and tool errors |
| Access | Three roles that mirror the live inline policies, including the leads write-only Deny and a secret read scoped to one ARN |

CloudFront (and its viewer-IP function) is not in this template. The distribution is
shared with the portfolio site, so it stays managed separately.

## What stays out of the repo

The account ID, the workload identity federation IDs, the origin secret ARN and the alert
email are parameters with no defaults (`NoEcho`). The origin secret itself is created
outside CloudFormation, so its value never passes through a template or stack event.
A test fails if a 12-digit account ID, the secret ARN suffix or an email address appears
in the file.

## Guardrails encoded in the template

- `DataMode` only allows `mock`. Real MLS data needs REIN and broker approval; widening
  that list is a deliberate, reviewable change.
- The agent role can write leads but never read or delete them (explicit Deny).
- The only wildcard resource is `sts:GetWebIdentityToken`, which AWS requires.
- Tables and the bucket use `DeletionPolicy: Retain`.

## Status: what CloudFormation manages today

| Stack | Template | How it was created | Resources |
|---|---|---|---|
| `re-agent` | `infra/stack.yaml` | Imported from the live, hand-built resources, one phase at a time | Phase 1: the four tables, the listings bucket and its policy. Phase 2a: both Lambda log groups. Phase 2b: the three IAM roles, the alerts topic, three alarms and the listings schedule. Phase 3: both Lambda functions, the Function URL and its two permissions. Created new in the stack: the artifacts bucket for code packages |
| `re-agent-audit` | `infra/audit-archive.yaml` | Created new | Audit archive bucket (Object Lock, Governance, 7 years), Firehose stream, subscription filter (audit records only), two scoped roles, Firehose error log group |

How each import is done: take a read-only snapshot of the live settings; write the template to match it exactly; review the import change set (every row must say Import); confirm drift detection reports `IN_SYNC`. Any real change, such as the 30-day log retention, is a separate change set afterwards. Every imported resource is `Retain`, both stacks have termination protection, and resource auto-import is off.

After Phase 2b, a separate change set added `aws:SourceAccount` to the generator role's trust policy, so all three roles can be assumed only on behalf of this account. The origin secret's ARN is a `NoEcho` parameter, entered at deploy time.

After Phase 3, the agent role lost `logs:CreateLogGroup`, because the stack owns its log group. Lambda code is deployed by `.github/workflows/deploy.yml` through GitHub OIDC, with a role limited to uploading builds and replacing the two functions' code; it calls `aws lambda update-function-code` with a package stored as `lambda/re-agent/<commit>.zip`, and the template points at a bootstrap package in the artifacts bucket (see [ADR 0002](../docs/decisions/0002-infrastructure-as-code-and-lambda-deploys.md)). The SNS email subscription stays outside the templates so the address never enters the repo. CloudFront is shared with the portfolio site and budgets are account-wide, so both stay separate. The drift alerts (an AWS Config recorder and rule, an EventBridge rule and two roles) were set up in the console and will be imported into a separate `re-agent-governance` stack.

## Notes from before the imports

The live resources were created by hand, so `sam deploy` against the SAM template would
have collided with them; that is why they were imported instead.

Settings the snapshot could not confirm, which the template sets to safe values and an
import would reconcile:

- Bucket: public access block on, bucket-owner-enforced, SSE-S3.
- Log groups: 30-day retention, created by the template (so the roles drop
  `logs:CreateLogGroup`).
- Alarms: missing data counts as breaching for the stale-listings alarm (no publish in
  a day is the failure it watches for) and as not breaching for the error alarms.
