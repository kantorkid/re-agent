# 0003 — Network placement: no VPC today, and what moving to Bedrock changes

**Status:** Accepted (Dec 2026). Revisit at any trigger listed below.

## Context
- Both Lambda functions run outside a VPC. Everything they call is a public AWS or Anthropic
  endpoint protected by IAM and TLS, not by a network boundary:
  - DynamoDB, S3, SNS, Secrets Manager and STS: least-privilege IAM, roles restricted to this
    account (`aws:SourceAccount`), TLS-only bucket policies.
  - The Anthropic API: outbound HTTPS, authenticated with workload identity federation (no static key).
  - Inbound traffic: CloudFront, with the origin-verify secret checked by the function ([ADR 0001](0001-origin-verification-demo-mode.md)).
- There is no database server, cache or private host. A VPC protects network-reachable resources,
  and this app has none.
- Placing the functions in a VPC while still calling the Anthropic API would need a NAT gateway
  (roughly $30+ a month per Availability Zone, plus data processing) and would still leave a path
  to the whole internet. That would cost more than the rest of the app without adding a control.

## Decision
1. **No VPC for now.** Security rests on IAM, TLS, origin verification and the agent's own
   controls (tool allowlist, tool-result screen, output gate). No tool makes arbitrary outbound
   requests.
2. **If the model moves to Amazon Bedrock, the functions move into a VPC with no internet path:**
   private subnets with no NAT gateway and no internet gateway; gateway endpoints for S3 and
   DynamoDB; interface endpoints for `bedrock-runtime`, Secrets Manager, SNS and STS; endpoint
   policies limited to this account's resources and the chosen model; and IAM conditions
   (`aws:SourceVpce`) so the model can be called only through that endpoint. Every dependency would
   then be an AWS service, so a compromised dependency would have nowhere outside AWS to send data.
3. **The migration happens in two separate steps, each reversible on its own:** first switch the
   model client to Bedrock outside a VPC and rerun the red-team suite; then move into the VPC.

## Consequences
- Today there is no network-level egress control. The mitigation is that no code path fetches
  arbitrary URLs, dependencies are pinned and audited, and the functions' IAM roles cannot reach
  data they don't need. This must be revisited before adding any tool that fetches URLs.
- The Bedrock-plus-VPC design costs roughly $7 a month per interface endpoint per Availability
  Zone (about $55–60 a month for four endpoints in two zones, about half that in one zone with less
  resilience), more than the app costs today. It is chosen for egress control, not by default.
- With Bedrock: workload identity federation is no longer needed (IAM authenticates model calls);
  the Anthropic workspace spend cap is replaced by AWS Budgets and Bedrock service quotas; CloudTrail
  records each model call. Bedrock model invocation logging would store full prompts, so it stays
  off to keep message text out of logs.

## Triggers to revisit
- [ ] Adding a tool that fetches URLs or browses the web (needs egress control).
- [ ] Adding a private data store: RDS or Aurora, ElastiCache, or OpenSearch for retrieval.
- [ ] A real MLS feed delivered over a private connection or VPN.
- [ ] A broker, client or framework requirement for network segmentation or VPC Flow Logs.
- [ ] Moving the model to Bedrock (decision 2 applies).
