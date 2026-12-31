# 0002 — Infrastructure as code, and how Lambda code is deployed

**Status:** Accepted (Dec 2026). Decision 1 amended and decision 2 updated 30 Dec 2026.

## Context
- Every AWS resource for re-agent was first created by hand in the console and CLI.
- On 23 Dec 2026 all of them were imported into the CloudFormation stack `re-agent`
  (`infra/stack.yaml`) in phases: data layer, log groups, IAM roles, alerts and schedule, then
  the two Lambda functions, the Function URL and its two permissions. Each import matched a
  read-only snapshot of the live settings, every resource is `Retain`, and drift detection
  reported `IN_SYNC` after each phase.
- The snapshots found settings nobody had recorded (bucket versioning, a TLS-only bucket policy,
  PITR and deletion protection on leads, an SSE-C block) and two gaps that had gone unnoticed
  (a log group that kept logs forever, a role trust policy without `aws:SourceAccount`).
- CloudFormation can only take Lambda code from an S3 object in this account. The existing deploy
  uploads a zip straight to Lambda with `aws lambda update-function-code`.

## Decision
1. **Learn in the console, then bring it into code.** While the author is learning AWS, a new
   resource may first be created by hand in the console. Each one is then imported into a
   CloudFormation template (or written into one and replaced, where import isn't supported),
   covered by tests, and drift-checked, so the repo still describes everything that is live.
   Changes to resources already in a stack still go through a reviewed change set, never
   console edits. *Amended 30 Dec 2026; originally "code first for anything new, console for
   looking only."*
2. **CloudFormation manages Lambda configuration; CI deploys Lambda code.** Since 30 Dec 2026
   code is deployed by `.github/workflows/deploy.yml`, not from a laptop (see Future steps).
   - The template's `Code` points at a bootstrap copy of the package that was live at import,
     stored in the private, versioned artifacts bucket (`lambda/<function>/<function>-bootstrap.zip`).
     Its SHA-256 was checked against Lambda's `CodeSha256` before import.
   - CloudFormation only redeploys code when that reference changes, so stack updates leave the
     deployed code alone. Memory, timeout, environment, concurrency, the URL and permissions
     change only through the template.
3. **Identifiers stay out of the repo.** The workload identity IDs and the origin secret ARN are
   `NoEcho` parameters with no defaults, entered at deploy time. Tests fail if a 12-digit account
   ID, the secret ARN or an email address appears in a template.

## Consequences
- The template's code reference goes stale after the first `update-function-code`. CloudFormation
  does not drift-check code, so this is invisible to drift detection; the deployed package is
  identified by its `CodeSha256` and the git commit it was built from.
- Rolling code back means redeploying an earlier build, not a stack rollback.
- A typo in a `NoEcho` parameter would only take effect on a later update. Run drift detection
  after any change that re-enters parameters (it compares the Lambda environment).

## Future steps
- [x] Deploy from CI: GitHub Actions with the existing GitHub OIDC provider and a role scoped to this
      repo's `main` branch, uploading each build to the artifacts bucket under a unique key.
      Done 30 Dec 2026, with one change from the plan: the workflow calls
      `update-function-code` instead of updating the template's code reference, so the deploy
      role needs no CloudFormation or configuration permissions. The role `re-agent-deploy` trusts
      only `main` (immutable subject, `StringEquals`) and can only upload builds under
      `lambda/` and replace the two functions' code. Each run tests first, uploads
      `lambda/re-agent/<commit>.zip`, checks `CodeSha256` against the build and smoke-tests the
      site. `tests/test_workflows.py` enforces SHA-pinned actions, read-only defaults and
      deploys from `main` only.
- [x] Automatic drift alerts with the AWS Config rule `cloudformation-stack-drift-detection-check`.
      Done 28 Dec 2026 in the console: a recorder for stacks only, the rule running daily and on
      change as a role with read-only configuration access and an explicit Deny on data reads,
      and an EventBridge rule that emails the alerts topic. Tested with a deliberate drift.
      Next: import these into a `re-agent-governance` stack with tests.
- [x] Retire `template.yaml` (SAM) now that `infra/stack.yaml` manages the live stack. Done: its two uncovered checks moved to `tests/test_stack.py`.
