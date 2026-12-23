# Infrastructure as code

`template.yaml` (repo root) describes the re-agent stack with AWS SAM. It was written
from a read-only snapshot of the live account and is checked on every commit by
`tests/test_template.py` (cfn-lint plus security assertions).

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

## Status: describes, does not yet manage

The live resources were created by hand, so `sam deploy` against this template would
collide with them. Adopting them means a CloudFormation resource import, done
deliberately and one resource group at a time. Until then, treat the template as the
reviewed description of the stack.

Settings the snapshot could not confirm, which the template sets to safe values and an
import would reconcile:

- Bucket: public access block on, bucket-owner-enforced, SSE-S3.
- Log groups: 30-day retention, created by the template (so the roles drop
  `logs:CreateLogGroup`).
- Alarms: missing data counts as breaching for the stale-listings alarm (no publish in
  a day is the failure it watches for) and as not breaching for the error alarms.
