# Self-improvement loop

Resileos collects its own bugs and improvement ideas, stores them in one queue, and can keep going even if every outside sink is off. Email, GitHub issues, and the assistant webhook are equal optional peers. None of them is required.

## How a report flows

1. Something happens: a backend exception, repeated 5xx, a frontend runtime error, a failed `/api` call, a chat abstain that dead-ends, an `rslz_gate` `DENIED` or `ABSTAIN` (the same events AgentEye sees), a dream-cycle or temporal suggestion, the **Report a problem** button, or inbound mail.
2. The backend redacts secrets, tokens, emails, and user content.
3. The report is fingerprinted by error type and location, deduplicated, and written to the `.rslz` store through `rslz_gate` (`source=improve`, namespace `improve:`).
4. The item is classified as `bug`, `parameter`, or `feature`.
5. Parameter items become dream-cycle / upgrade suggestions and stay on review. They are not auto-applied.
6. Bug items can open a GitHub issue labeled `self-improvement` when `GITHUB_TOKEN` is set. The fingerprint is in the issue body so repeats do not open a second issue.
7. Optional sinks then run independently: Resend email copy, GitHub issue, assistant webhook. If one is unset or fails, the others still run. The queue itself does not depend on any of them.

Inbound email is treated as `UNVERIFIED_EXTERNAL`. It never writes world facts.

## Environment variables

Set these on the Docker host (or in the container environment). Leave a value empty to turn that sink off.

| Variable | Required? | What it does |
|---|---|---|
| `RESILEOS_IMPROVE_EMAIL` | no | Comma-separated copy list. Default `james@resileosai.fun`. Example: `james@resileosai.fun,summitstork33+resileos@mail.grokbot.com` |
| `RESILEOS_IMPROVE_FROM` | no | From address for copies. Default `reports@resileosai.fun` |
| `RESEND_API_KEY` | no | Sends the email copy through the Resend HTTP API. Missing key skips email. |
| `RESEND_WEBHOOK_SECRET` | yes for inbound mail | Svix / Standard Webhooks secret (`whsec_…`). Unset or a bad signature is rejected. |
| `GITHUB_TOKEN` | no | Opens `self-improvement` issues. Needs `issues: write` on this repo. |
| `GITHUB_REPOSITORY` | no | `owner/name`. Default `jackyreaps/Resileos-QAI` |
| `RESILEOS_IMPROVE_WEBHOOK_URL` | no | Optional assistant webhook. Used only with the secret below. |
| `RESILEOS_IMPROVE_WEBHOOK_SECRET` | no | Bearer token for that webhook. |
| `RESILEOS_GIT_SHA` | no | App version stamped on reports. Falls back to `git rev-parse HEAD`. |
| `RESILEOS_API_KEY` | Next.js owner UI | Admin API key so the queue page and Report a problem button can call the owner-only API. |

The landing site already sends magic-link mail with Resend (`RESEND_API_KEY`, `EMAIL_FROM`). The Python loop reuses the same Resend HTTP API. It does not replace the Pages login mailer.

## Resend inbound webhook and domain

1. In Resend, add receiving for the domain you already send from (`resileosai.fun`). Keep the existing SPF/DKIM records.
2. Create an inbound address, for example `reports@resileosai.fun`, or keep using that mailbox if Resend receiving is enabled for it.
3. Add a webhook for `email.received` pointing at `https://<api-host>/api/improve/inbound`.
4. Copy the webhook signing secret into `RESEND_WEBHOOK_SECRET` on the Docker host.
5. Restart the container. Send a test message. The queue page should show a new unverified item with emails and secrets stripped.

Cloudflare Email Routing can still forward `james@resileosai.fun` to the owner. Inbound Resend is a separate path into the queue.

## Queue page

Open `/improve` in the Next.js app while signed in as the owner (admin API key on the Next.js server, or an admin key on the request). The page lists each item in plain English: class, title, summary, where it happened, and a GitHub link when an issue exists.

The same data is at `GET /api/improve/queue`. A plain user key gets 403.

`POST /api/improve/report` is the owner-only manual report used by **Report a problem**.

## GitHub issues labeled `self-improvement`

Each bug issue carries the fingerprint. Triage:

1. Read Where, the redacted evidence, and the count.
2. Reproduce on that route or file.
3. If it is a duplicate, close it and keep the first issue.
4. Parameter or feature items may also be copied into an issue by hand; the automatic GitHub sink opens issues for bugs.

## Trigger and approve a fix yourself

No outside assistant is required.

1. Open **Actions → Self-improvement**.
2. Run **workflow_dispatch** with the issue number.
   - `triage` comments the next steps on the issue.
   - `prepare-fix` creates branch `owner/self-improvement-<number>`, writes a fix plan from the issue, and opens a **draft** pull request.
3. Adding the `self-improvement` label also runs triage and comments on the issue.
4. Edit the branch, keep `pytest` and frontend checks green, then merge the draft only when you approve.

The workflow uses the repository `GITHUB_TOKEN`. It does not call the assistant webhook.

## What stays locked

- No secrets in git.
- Auth, the Pages proxy, and Stripe stay on their current paths.
- `.rslz` writes go through `rslz_gate`.
- Parameter suggestions do not rewrite L0 substrate, Zeus, or `require_verified`.
