# 0001 — Origin verification and viewer IP in demo mode

**Status:** Accepted for demo mode (Dec 2026). Revisit before any production or real-data use.

## Context
- The Lambda Function URL has auth NONE. CloudFront is the only intended entry point.
- The CloudFront distribution is on the **Free flat-rate plan**, which allows only AWS-managed
  origin request policies. A custom policy (`re-agent-origin-request`) is rejected with:
  "Distributions with the Free pricing plan can't have ... Custom origin request policy".
- Custom origin request policies need the Business plan ($200/mo). Rejected as too expensive for a demo.
- The managed `AllViewerExceptHostHeader` forwards viewer headers but not `CloudFront-Viewer-Address`.

## Decision
1. **Origin verification:** a shared-secret header, `X-Origin-Verify`.
   - CloudFront adds it as an origin custom header.
   - The Lambda compares it with `ORIGIN_VERIFY_SECRET` using `hmac.compare_digest`.
   - A missing or wrong value returns 403 (fail closed).
2. **Viewer IP (rate limiting):** the CloudFront Function `re-agent-viewer-ip`
   (`infra/viewer-ip-function.js`, viewer-request, `/agent*`) **overwrites** `x-viewer-ip` with
   `event.viewer.ip`. The app accepts exactly one valid IP; anything else returns 403.
3. **Origin request policy:** managed `AllViewerExceptHostHeader`. Cache policy: `CachingDisabled`.

## Verification (Dec 21, 2026, via www.jakekantor.io)
- Page 200; `/session` 200; `/chat` returns a Claude reply through WIF.
- Spoofed `x-viewer-ip` and `CloudFront-Viewer-Address` headers are both overwritten.
  Neither fake IP appears as a rate-limit key.
- A direct Function URL request returns 403.

## Consequences / known limitations
- **Static shared secret.** It's stored in two config locations: the Lambda env and the CloudFront
  origin config. It's not in code or git. Anyone with IAM read on either service can see it.
  Rotation is manual: CloudFront first, then Lambda.
- **The secret protects the budget.** Anyone who learns it can call the Function URL directly
  and set their own `x-viewer-ip`, which gets around the per-IP rate limits.
- **Sync failures fail closed.** On launch day the header first held the variable *name*, and later
  a second, different value. Every request got a 403 until a single fresh value went into both
  places. Verify the two copies by comparing the length and hash prefix only; never print the value.
- **Extra forwarding.** The managed policy forwards all viewer headers, cookies and query strings
  to the origin, which is more than the app needs.
- **Flat-rate plan benefit kept:** no overage charges during traffic spikes or attacks.

## Future steps
- [ ] SAM: store the secret in Secrets Manager. The template references it with
      `{{resolve:secretsmanager:...}}` and never contains the value.
- [ ] Automated rotation: a Lambda that updates CloudFront, waits for the deploy, then updates the app.
- [ ] Rotate manually every quarter until automation exists, and immediately on any suspected exposure.
- [ ] If the plan changes (Business or pay-as-you-go): switch to `re-agent-origin-request`
      (forwards only `CloudFront-Viewer-Address` and `Content-Type`), then remove the function.
- [ ] Optional: log the 403 reason as flags only (`secret_ok`, `viewer_ok`), never values.
- [ ] Related: the bare domain `jakekantor.io` is served by Squarespace DNS and redirects to `www`,
      dropping the path. Move DNS to Route 53 with an alias to CloudFront.
