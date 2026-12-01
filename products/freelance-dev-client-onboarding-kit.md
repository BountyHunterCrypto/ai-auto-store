# Freelance Dev Client Onboarding Kit

# Freelance Dev Client Onboarding Kit

## 1. System Setup

### 1.1 Directory & Repo Structure
Provision per client via shell script (`init-client.sh`):

```bash
#!/usr/bin/env bash
# Usage: ./init-client.sh acme-corp
set -euo pipefail
SLUG="$1"
BASE="$HOME/Clients/$SLUG"

mkdir -p "$BASE"/{01_legal,02_finance,03_specs,04_ops,05_repos}
touch "$BASE/03_specs/intake.md" \
      "$BASE/04_ops/access-matrix.md" \
      "$BASE/04_ops/runbook.md" \
      "$BASE/04_ops/kickoff-notes.md"
git init "$BASE/04_ops" -q
echo "Initialized workspace at $BASE"
```

### 1.2 Tooling Stack & Wiring
| Layer | Tooling | Configuration Rule |
| :--- | :--- | :--- |
| **Contracts & E-Sign** | PandaDoc / Dropbox Sign | Mandatory webhook on `document.completed` -> triggers invoice generation. |
| **Invoicing** | Stripe / Harvest | 50% deposit (fixed) or 1-week/1-month retainer upfront. **Hard gate:** No repo clone or kickoff until status = `paid`. |
| **Secrets** | 1Password Business / Bitwarden | 1 shared vault per client (`Client - {Slug}`). Never accept `.env` files via email/Slack; require secret link or vault entry. |
| **Issue Tracking** | Linear / GitHub Projects | Columns: `Triage` -> `Ready` -> `In Progress` -> `In Review (Client)` -> `Done`. |
| **Scheduling** | Cal.com / Calendly | Secret link sent *only* post-deposit. Buffer: 15m before/after. Hard 30m cap for kickoff. |
| **Comms** | Dedicated Slack Connect / Email | If Slack: `#proj-{slug}` + `#alerts-{slug}`. Mute notifications outside core hours. |

### 1.3 Pre-Flight Automations (Make / Zapier / n8n)
1. **Trigger:** Stripe `invoice.paid` (tag: `deposit`).
2. **Action 1:** Create shared 1Password vault `Client - {Company}`.
3. **Action 2:** Duplicate Linear Project Template (`Sprint 0: Onboarding`).
4. **Action 3:** Send **Template A (Welcome & Intake)** email containing unique Intake Form URL, 1Password invite, and Kickoff Cal.com link.

---

## 2. Standard Operating Procedure (Usage)

### 2.1 Execution Timeline & Gates
| Phase | Timing | Owner | Exit Criteria (Hard Gate) |
| :--- | :--- | :--- | :--- |
| **Gate 0: Commercial** | T-0 | Client | MSA/SOW signed AND deposit cleared in bank/Stripe. |
| **Gate 1: Dispatch** | T+1h | Dev | Workspace initialized; Template A sent; Linear board live. |
| **Gate 2: Intake & Access** | T+24h | Client | Intake form submitted; 80%+ critical accounts granted in Access Matrix. |
| **Gate 3: Pre-Flight Audit** | T+40h | Dev | Local dev environment boots; tests run; CI/CD permissions verified; blockers logged. |
| **Gate 4: Kickoff Call** | T+48h | Both | 30m call executed; Sprint 1 backlog prioritized; comms SLA ratified. |
| **Gate 5: Sprint 1 Active** | T+72h | Dev | First PR/commit pushed or architecture RFC delivered. |

### 2.2 Operational Rules & Red-Flag Protocols
- **The Deposit Gate:** If client asks to "jump on a quick call to get started" before invoice clears, reply with **Script 3.4.1**. Zero billable or unbilled technical work before cash settles.
- **Plaintext Credentials:** If client pastes API keys, passwords, or `.env` dumps into Slack/Email: immediately delete/redact if possible, rotate the secret or instruct client to rotate, and send **Script 3.4.2**.
- **Access Latency:** If access isn't provisioned 24h before Kickoff, reschedule Kickoff automatically using **Script 3.4.3**. Do not burn kickoff time watching someone reset their AWS root password.
- **Scope Creep in Onboarding:** Any feature mentioned in Intake or Kickoff absent from SOW goes into Linear `Icebox / Future Change Order`—never `Sprint 1`.

---

## 3. Core Templates

### 3.1 Email Templates

#### Template A: Welcome & Onboarding Packet (Send at T+1h)
```text
Subject: [Action Required] {Project Name} Onboarding — Next Steps & Kickoff

Hi {First Name},

Deposit received—we are officially booked to start. To hit our {Target Kickoff Date} sprint start without bottlenecks, complete these three items by {Deadline Date/Time}:

1. Technical Intake (10 mins): {Intake Form URL}
2. Access & Credentials: Accept the {1Password/Bitwarden} vault invite sent separately and populate the accounts listed in the attached Access Matrix. Do not send keys or passwords over email/Slack.
3. Book Kickoff (30 mins): {Cal.com Link}

Working Cadence & SLA:
- Async updates: {Every Tue/Thu or EOD Friday} via {Slack/Email}.
- Response time: <1 business day (Mon–Fri, {Hours + Timezone}).
- Blockers/Change Requests: Logged directly in {Linear/GitHub} for scope tracking.

Once Step 1 and Step 2 are complete, I will verify local build access ahead of our kickoff call.

Best,
{Your Name}
```

#### Template B: Access Escalation Nudge (Send at T+30h if incomplete)
```text
Subject: Re: [Action Required] {Project Name} Onboarding — Missing Access

Hi {First Name},

Quick check-in ahead of our kickoff on {Day}. I still need the following to run the pre-flight environment check:
- {Item 1, e.g., GitHub org invite to `acme/api`}
- {Item 2, e.g., AWS IAM user with `PowerUserAccess` on staging}

If these aren't provisioned by {Cutoff Time, e.g., tomorrow 10:00 AM EST}, we'll push the kickoff by 24h so we aren't spending call time troubleshooting permissions. Let me know who on your team owns these if you'd like me to coordinate directly.

Best,
{Your Name}
```

### 3.2 Technical Intake Questionnaire
Send as Tally/Typeform/Notion form; store output in `03_specs/intake.md`.

```markdown
# Technical Intake: {Client / Project}
1. **Primary Technical POC:** Name, Email, Slack/Phone, Timezone
2. **Primary Decision Maker (Billing/Scope Sign-off):** Name, Email
3. **Success Metric (30/60/90 days):** What single deliverable makes this engagement a win?
4. **Repositories & Stack:** Git provider, languages/frameworks, package managers, monorepo vs polyrepo.
5. **Environments:** URLs for Prod, Staging, Dev. Hosting provider (AWS, Vercel, GCP, etc.).
6. **CI/CD & Testing:** Deployment trigger (merge to main, manual tag?), test suite status (passing/flaky/none).
7. **Third-Party Integrations:** Payment, Auth, Email, Analytics, Webhooks (list vendor + environment mode).
8. **Compliance / Constraints:** SOC2, HIPAA, GDPR, VPN requirements, IP allowlisting, PII handling rules.
9. **Known Landmines:** Fragile modules, undocumented cron jobs, hardcoded secrets, upcoming vendor deprecations.
10. **Deployment Freeze Windows:** Dates/times releases are prohibited.
```

### 3.3 Credential & Access Matrix
Maintain in `04_ops/access-matrix.md`.

```markdown
| System | Required Role / Scope | Provisioning Method | Status | Verified Date |
| :--- | :--- | :--- | :--- | :--- |
| GitHub / GitLab | `Write` on target repos (no Admin unless CI setup required) | Org invite to `{dev-handle}` | `[ ]` | - |
| Cloud (AWS/GCP/Vercel) | Staging: `Admin/Developer`; Prod: `ReadOnly` (unless SOW specifies deploy) | SSO / IAM User + MFA | `[ ]` | - |
| Database (Staging) | Read/Write on staging DB; **Zero Prod PII access** | Bastion / Tailscale / IP allowlist | `[ ]` | - |
| Error Tracking (Sentry) | `Member` | Email invite | `[ ]` | - |
| Secrets Vault | Read/Write in `Client - {Slug}` vault | 1Password / Doppler invite | `[ ]` | - |
| Issue Tracker | `Member` / `Admin` on project board | Email invite | `[ ]` | - |
```

### 3.4 Boundary & Friction Scripts

**Script 3.4.1 — Pre-Deposit Work Request**
> "Happy to dive into the architecture and repo audit right away. Per my standard workflow, environment provisioning and kickoff scheduling unlock automatically as soon as the initial invoice clears. Here is the direct payment link again: {Link}. Once that settles, you'll receive the onboarding packet within the hour."

**Script 3.4.2 — Plaintext Secret Received**
> "Deleted that message from history for security—please rotate `{Key Name}` immediately as Slack/email logs are retained. I've added an entry placeholder in our shared `{1Password/Doppler}` vault. Drop the regenerated key there and ping me once updated."

**Script 3.4.3 — Rescheduling Due to Missing Access**
> "Since `{Repo/AWS}` access is still pending, our pre-flight build check isn't complete. To keep our kickoff productive and avoid burning your budget on setup troubleshooting, I've moved our call to `{New Slot}`. Ping me once `{POC}` grants the invite and I'll confirm."

### 3.5 Kickoff Call Agenda (30 Minutes Strict)
- **00–05m | Alignment:** Confirm #1 business outcome and launch/milestone deadline.
- **05–15m | Technical Walkthrough:** Review pre-flight findings, broken tests, missing env vars, architecture constraints.
- **15–22m | Sprint 1 Scope Lock:** Confirm exact tickets in `Ready` column. Move out-of-scope asks to `Icebox`.
- **22–27m | Comms & Demo Cadence:** Confirm PR review SLA (e.g., client reviews staging within 48h), async update day, and escalation path.
- **27–30m | Action Items:** Assign owners + due dates for remaining blockers. Adjourn hard at 30m.

---

## 4. Worked Examples

### Example 1: Early-Stage SaaS MVP (Greenfield, Non-Technical Founder)
**Context:** Solo founder building a B2B invoicing SaaS. Fixed-price Milestone 1 ($8,000; 50% upfront = $4,000). Founder owns domain and Stripe account; zero existing code.

#### 1. Executed Gate Checks
- **T-0:** MSA/SOW signed; $4,000 Stripe invoice paid.
- **T+1h:** Workspace `~/Clients/ledgerflow` initialized. Template A sent.
- **T+18h:** Founder submits Intake Form. Gaps identified: Founder created a GitHub account 10 minutes ago, has no AWS/Vercel account, and pasted live Stripe secret key (`sk_live_...`) into the Tally form text box.
- **T+19h (Red-Flag Execution):** Dev sends **Script 3.4.2** instructing founder to roll live Stripe key, clarifies Milestone 1 uses **Test Mode** only (`sk_test_...`), and creates a setup checklist for Vercel + Supabase under founder's billing email so founder retains 100% IP/infra ownership.

#### 2. Populated Access Matrix (`04_ops/access-matrix.md`)
```markdown
| System | Required Role / Scope | Provisioning Method | Status | Verified Date |
| :--- | :--- | :--- | :--- | :--- |
| GitHub | `Admin` on `ledgerflow-app` org (temporary for CI setup) | Org invite to `@devhandle` | `[x]` | 2025-05-02 |
| Vercel | `Developer` on Hobby/Pro team | Team invite | `[x]` | 2025-05-02 |
| Supabase | `Developer` on `ledgerflow-staging` | Org invite | `[x]` | 2025-05-02 |
| Stripe | `Developer` (Test Mode only) | Team invite | `[x]` | 2025-05-02 |
| Cloudflare | `Administrator` (DNS only) | Account member invite | `[ ]` | Pending (DNS cutover Week 4) |
```

#### 3. Pre-Flight & Kickoff Outcome
- **Pre-Flight (T+36h):** Scaffolded Next.js + Drizzle + Supabase repo, configured GitHub Actions CI, deployed "Hello World" to Vercel preview URL before kickoff call.
- **Kickoff Friction:** At 18m, founder asked to add "automated QuickBooks two-way sync" to Sprint 1.
- **Resolution:** Logged `QuickBooks OAuth Sync` into Linear `Icebox` with tag `Post-MVP Change Order`. Confirmed Sprint 1 consists strictly of: Auth (Magic Link), Org Schema, Invoice CRUD, and Stripe Checkout Test Mode.
- **Sprint 1 Start:** T+5
