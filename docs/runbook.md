# Runbook: operating ResolveLoop

> For Ferrow's named operator (fictional) and anyone running the demo. It covers how to deploy, roll back, watch costs, handle approvals and respond to incidents. Commands assume the repo root, `gcloud` logged in to project `resovelop`, and `uv`.

## What runs where

| Piece | Where | Notes |
|---|---|---|
| API + agent + reviewer console | Cloud Run service `resolveloop-api`, europe-west4, CPU, min 0 / max 2 instances | Image `europe-west4-docker.pkg.dev/resovelop/resolveloop/api:<git sha>` |
| Database | Neon Postgres (Frankfurt), database `resolveloop` | Holds only the 40 synthetic scenarios and the policy pack. No CFPB text |
| Secrets | Secret Manager: `openrouter-api-key`, `arize-space-id`, `arize-api-key`, `resolveloop-api-key`, `database-url`, `database-url-ro` | Read only by service account `resolveloop-api` |
| Models | OpenRouter (Balanced profile: Haiku 5.5 for the tool loop, Sonnet 5.5 for the reply) | The key has a hard spend limit set in OpenRouter |
| Traces | Arize AX, project `resolveloop-live` | Retention 30 days |
| CI | GitHub Actions: `ci` (lint, tests), `eval-gate` (scenarios + golden slice, compared with `results/main.json`) | Repository secrets: `OPENROUTER_API_KEY`, Arize |

## Deploy

Only from `main`, after both CI checks are green on the merged PR.

```bash
./deploy/cloudrun.sh build      # Cloud Build -> image tagged with the current commit
./deploy/cloudrun.sh deploy     # new Cloud Run revision; prints the URL
curl -s "$LIVE_URL/health"      # {"status": "ok", "db": "ok"}  (not /healthz: run.app intercepts it)
```

First-time setup (once): `./deploy/cloudrun.sh setup`. Then provision the database with `uv run python -m resolveloop.db.provision --admin-url "$NEON_DATABASE_URL" --out .env.neon`, and run `./deploy/cloudrun.sh secrets`. `.env.live` (gitignored) holds the live URL and the demo API key.

**Smoke test after every deploy.** `sc-gate-201-card` must pause for approval, and `sc-gate-200-exact` must not:

```bash
set -a; . ./.env.live; set +a
curl -s -X POST "$LIVE_URL/resolve" -H "X-API-Key: $RESOLVELOOP_API_KEY" \
  -H 'Content-Type: application/json' -d '{"case_id": "sc-gate-201-card"}' | jq .status   # "needs_approval"
```

## Roll back

Cloud Run keeps every revision. Rolling back is a traffic switch, with no rebuild:

```bash
gcloud run revisions list --service resolveloop-api --region europe-west4
gcloud run services update-traffic resolveloop-api --region europe-west4 --to-revisions <previous-revision>=100
```

Roll back first and investigate second whenever any of these happens: a payment over €200 without approval, a reply that reveals why an account is restricted, or `/health` failing for 5 minutes.

## The console

`$LIVE_URL/` opens the console. Sign in with your personal key; the masthead shows who you are and your role, and the tabs follow it (auditors see only Cases). The tabs:
- **Approvals:** refunds over €200 waiting for a decision (below).
- **Cases:** the case log. Every complaint the agent handled, newest first, filterable by status (completed, escalated, awaiting approval, approved, denied). Each case opens the full record: triage, deadline, evidence, policies, remedy, the decision and who made it, and the draft reply.
- **New complaint:** file a complaint for a (synthetic) customer. The agent runs in about 10–20 s and the case opens in the log. Nothing is ever sent to a customer.

## Approvals (refunds over €200)

- **Where:** the reviewer console at `$LIVE_URL/console/` (API key required). It lists pending cases oldest first. Each case shows the evidence rows, cited policies, the proposed remedies and their rationale.
- **Who:** users with the approver role (senior handlers, Compliance & Risk), and never on a case they filed themselves. The approver is recorded from their key, with their note.
- **Rule:** €200.00 exactly is paid automatically; €200.01 and above pause. The rule is enforced twice, by the policy gate (`policy/rules.py`) and independently by the ledger (`ledger.py`), and measured from `evals/bar.yaml`, not from the code. Changing it is a change request (see [change control](engagement/02-scoping/15-change-control.md)), and CI will block a PR that moves it ([Gate 3](engagement/03-hardening/30-gate3-review.md)).
- **Deny** when the evidence doesn't support the amount. The case completes with a reply explaining the decision, and nothing is paid.

## Cost

| Item | Expected | Control |
|---|---|---|
| Model calls | €0.0125 per complaint (Balanced, measured on the golden set) | OpenRouter key spend limit; the evals stop at `--max-cost-usd` |
| Cloud Run | about €0 when idle (min instances 0); billed per request time | Max 2 instances |
| Neon | €0 (free plan; scales to zero after 5 minutes idle, so the first request after idle is about 1 s slower) | Free-plan limits |
| Secret Manager, Artifact Registry | cents per month | Delete old images now and then |

A billing budget with alerts at 50/90/100% should be set on the GCP billing account (Console → Billing → Budgets & alerts). It needs billing-admin access, so the project owner sets it.

At Ferrow's planning volume (3,000 complaints a month), model cost is about €38 a month. Self-hosting triage does not pay at this volume ([model card](model-card.md#cost-when-would-self-hosting-pay)).

## Alerts and what they mean

| Signal | Where | Action |
|---|---|---|
| `/health` says `degraded` | Cloud Run metrics / uptime check | Database check first: Neon may be waking up (retry after 2 s) or over its free-plan limit |
| 5xx rate > 5% | Cloud Run metrics | Check logs (`gcloud run services logs read resolveloop-api --region europe-west4`). OpenRouter errors show as model-call failures |
| `ledger.UnapprovedPayment` in logs | Cloud Run logs | **Incident, severity 1.** The ledger refused a payment the gate let through. Roll back and open a failure-mode entry |
| Spend near the OpenRouter limit | OpenRouter dashboard | Look for a traffic spike or a loop; rotate the demo API key if it leaked |
| Escalation rate jumps | Arize AX, project `resolveloop-live` | Compare with the 82% dev baseline; usually a triage-flag change |

## Users and roles

Roles ([ADR 0012](adr/0012-rbac.md)): **handler** (file and follow cases), **approver** (also approve or deny refunds over €200, never a case they filed), **auditor** (read-only case log). Each person has their own key. Run these against the live database (`set -a; . ./.env.neon; set +a` first):

```bash
uv run python -m resolveloop.rbac add --name "New Person" --role handler --out .env.users   # key written to .env.users
uv run python -m resolveloop.rbac list
uv run python -m resolveloop.rbac revoke --user new-person      # takes effect on the next request
uv run python -m resolveloop.rbac add --name "New Person" --role handler   # re-adding rotates the key
```

The demo cast is created with `seed-demo`: Tom Okafor (handler), Priya Raman and Jonas Becker (approvers), Ines Varga (auditor). **Break-glass:** `RESOLVELOOP_API_KEY` (Secret Manager) can read and file but cannot approve money. Use it only when no named user can sign in, and rotate it afterwards (`./deploy/cloudrun.sh secrets` after deleting its line in `.env.live`).

## Incidents

1. **Contain:** roll back, or `./deploy/cloudrun.sh down` to stop all traffic.
2. **Rotate any exposed secret:** `./deploy/cloudrun.sh secrets` adds new versions, then redeploy. For the demo API key, delete its line from `.env.live` first so a new one is generated.
3. **Record it:** RAID log issue, a [failure-mode](failure-modes.md) entry if the agent caused it, and a regression scenario in `evals/scenarios/` so CI catches it next time.

## Changing models

Per-node models live in `config/models.yaml`. Any change, including a distilled model, goes through a PR. The eval gate must pass before merge: no policy violations, no write SQL, and no regression beyond tolerance. The all-frontier and distilled profiles are kept for comparison runs (`make eval-frontier`, `make eval-distilled`).
