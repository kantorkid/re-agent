# Security policy

This is a portfolio project, a public demo of a governed LLM agent running on fictional mock data. Security reports are welcome and taken seriously, especially ones that show the agent's safeguards can be bypassed.

## How to report

Please use **GitHub's private vulnerability reporting**: [Report a vulnerability](https://github.com/kantorkid/re-agent/security/advisories/new).

Please don't open a public issue for a security problem. Include:

- what you did, with the exact messages or requests sent
- what happened, and what you expected to happen instead
- whether it affects the live demo ([jakekantor.io/agent](https://www.jakekantor.io/agent)), the code in this repository, or both

This is maintained by one person. Expect an acknowledgement within about a week, and a fix or a written decision after that.

## In scope

- Getting the agent to produce output its controls are meant to block: fair-housing steering, pricing opinions, comparables, or advice it should hand to a licensed human
- Prompt injection through listing data or chat input that changes the agent's behavior
- Bypassing the compliance gate, the pre-screen, the tool-result screening, or human-review escalation
- Script injection or other ways to run code in the chat page
- Reaching the backend without going through CloudFront, or getting around rate limits or session caps
- Reading data the agent should only write (leads), or causing data from one session to appear in another
- Secrets or credentials that slipped into this repository

## Out of scope

- Volumetric denial of service or load testing. The demo has rate limits and a hard concurrency cap, and floods only waste a small budget
- Mistakes in the mock listings. The data is fictional and changes every 12 hours
- The system prompt being readable. It's in this repository on purpose
- The shared origin-verification header in demo mode, which is a documented accepted risk ([ADR 0001](docs/decisions/0001-origin-verification-demo-mode.md)). A new way to exploit it is still in scope
- Findings that need an already compromised AWS, GitHub, or Anthropic account
- Missing security headers or best-practice suggestions with no demonstrated impact

## Rules for testing the live demo

- Don't enter real personal information into the lead form. Use obviously fake details
- Keep automated testing slow and small; a few requests a minute is plenty
- Don't try to reach any AWS resource other than the public endpoint
- Stop and report as soon as you've shown the issue

Good-faith research that follows these rules is welcome, and you'll be credited in the fix unless you'd rather stay anonymous.
