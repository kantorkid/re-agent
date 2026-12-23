# 0002 — Infrastructure as code, and how Lambda code is deployed

**Status:** Accepted (Dec 2026).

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
1. **Code first for anything new.** New infrastructure is defined in a template (or a new stack,
   as with `re-agent-audit`), tested, and applied through a change set reviewed before it runs.
   The console is used to look and learn, not to create or change resources.
2. **CloudFormation manages Lambda configuration; the existing command deploys Lambda code.**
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
- [ ] Deploy from CI: GitHub Actions with the existing GitHub OIDC provider and a role scoped to this
      repo's `main` branch, uploading each build to the artifacts bucket under a unique key and
      updating the code reference in a change set.
- [ ] Automatic drift alerts with the AWS Config rule `cloudformation-stack-drift-detection-check`.
- [x] Retire `template.yaml` (SAM) now that `infra/stack.yaml` manages the live stack. Done: its two uncovered checks moved to `tests/test_stack.py`.
