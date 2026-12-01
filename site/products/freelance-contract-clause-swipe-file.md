# Freelance Contract Clause Swipe File

# Freelance Contract Clause Swipe File

## 1. Setup

### Document Architecture
Split agreements into two layers to eliminate renegotiating legal boilerplate on every engagement:
1. **Master Services Agreement (MSA):** Static legal terms (IP, liability, payment mechanics, termination). Signed once per client.
2. **Statement of Work (SOW):** Per-project deliverables, milestones, acceptance criteria, and fees. References the MSA.

### Placeholder Tokens
Find-and-replace these tokens before sending:
- `{{DEV_ENTITY}}`: Your legal name or LLC/Corp (e.g., *Acme Code LLC*)
- `{{CLIENT_ENTITY}}`: Client's legal business name
- `{{SOW_REF}}`: Statement of Work identifier or date
- `{{PAYMENT_TERMS}}`: Net days (default: `15`)
- `{{LATE_FEE_RATE}}`: Monthly interest (default: `1.5%`)
- `{{ACCEPTANCE_WINDOW}}`: Business days for client review (default: `5`)
- `{{WARRANTY_DAYS}}`: Post-delivery bug-fix window (default: `30`)
- `{{HOURLY_RATE}}`: Out-of-scope / change-order rate
- `{{KILL_FEE_PCT}}`: Percentage of remaining SOW owed on early termination (default: `25%`)
- `{{LIABILITY_CAP_MONTHS}}`: Lookback period for liability cap (default: `3`)
- `{{GOVERNING_STATE}}`: State/jurisdiction of your business entity

### Pre-Send Hygiene Checklist
- **Condition IP transfer on cleared funds.** Never assign IP "upon creation."
- **Specify exact environments** in the SOW (e.g., "staging deployment on AWS us-east-1," not "working app").
- **Add a legal disclaimer header** when using custom templates without counsel review: *These clauses are commercial templates for software contracting, not legal advice. Have local counsel review before relying on them for high-value engagements.*

---

## 2. Usage & Negotiation Matrix

| Client Objection / Risk | Deploy Clause | Negotiation Fallback (If Pushed Back) |
| :--- | :--- | :--- |
| "We own everything you write from day one." | **3.1 IP Transfer & Background IP** | Keep Background IP license irrevocable/royalty-free; concede immediate assignment *only* for paid milestones. |
| Client stalls final sign-off to delay final invoice. | **3.2 Acceptance & Deemed Approval** | Extend review window from `5` to `10` business days; require written defect list tied to SOW specs. |
| "Just add this one small screen/endpoint." | **3.3 Scope Freeze & Change Orders** | Offer a `4-hour` complimentary buffer per milestone; bill everything beyond at `{{HOURLY_RATE}}`. |
| "Our AP runs Net-60." | **3.4 Payment, Late Fees & Suspension** | Accept Net-30 *only* with `50%` upfront deposit or weekly auto-charge milestones. Never accept Net-60 without a `10%` rate uplift. |
| Client cancels mid-sprint after you blocked off 6 weeks. | **3.5 Kill Fee** | Reduce kill fee to `15%` of remaining balance, or require `15` business days' paid notice. |
| Client vanishes for 3 weeks, then expects instant resumption. | **3.6 Idle / Re-mobilization** | Waive idle fee on first 5-day delay; retain right to shift delivery dates and reallocate calendar. |
| Client breaks production code 4 months later and demands free fixes. | **3.7 Software Warranty & Exclusions** | Extend warranty to `45` days; keep exclusions for third-party APIs and client-modified code non-negotiable. |
| Enterprise MSA demands uncapped liability. | **3.8 Limitation of Liability** | Increase cap from `3` months of fees to `12` months or total SOW value (`1x` contract cap). Never go uncapped. |

---

## 3. Core Clause Swipe File

### 3.1 Intellectual Property Assignment & Background IP Carve-Out
> **X.1 Deliverable IP.** Subject to Client's full and final payment of all undisputed fees due under the applicable SOW, `{{DEV_ENTITY}}` hereby assigns to `{{CLIENT_ENTITY}}` all right, title, and interest in and to the custom source code, documentation, and work product expressly identified as "Deliverables" in `{{SOW_REF}}` ("Deliverable IP"). Until full payment clears, `{{DEV_ENTITY}}` retains all ownership rights in the Deliverable IP and grants `{{CLIENT_ENTITY}}` no production license.
>
> **X.2 Background IP & Developer Tools.** Notwithstanding Section X.1, `{{DEV_ENTITY}}` retains sole ownership of all pre-existing code, libraries, frameworks, utilities, CLI tools, architecture patterns, and generic know-how developed prior to or independently of this Agreement ("Background IP"). To the extent Background IP is incorporated into any Deliverable, `{{DEV_ENTITY}}` grants `{{CLIENT_ENTITY}}` a non-exclusive, worldwide, perpetual, royalty-free license to use, modify, and distribute such Background IP solely as embedded within the Deliverable. Nothing herein restricts `{{DEV_ENTITY}}` from reusing general programming concepts, techniques, or non-proprietary utilities in future engagements.

### 3.2 Acceptance Testing & Deemed Approval
> **X.3 Acceptance Procedure.** Upon delivery of a Deliverable to the agreed staging environment or repository, `{{CLIENT_ENTITY}}` shall have `{{ACCEPTANCE_WINDOW}}` business days ("Acceptance Period") to test the Deliverable against the written specifications in `{{SOW_REF}}`. If `{{CLIENT_ENTITY}}` identifies material non-conformities ("Defects"), `{{CLIENT_ENTITY}}` must submit a single consolidated written list specifying reproduction steps prior to expiration of the Acceptance Period. `{{DEV_ENTITY}}` shall cure verified Defects within a commercially reasonable timeframe, triggering a new Acceptance Period limited solely to the cured items.
>
> **X.4 Deemed Acceptance.** A Deliverable shall be deemed irrevocably accepted upon the earliest of: (a) `{{CLIENT_ENTITY}}`'s written approval; (b) `{{CLIENT_ENTITY}}`'s deployment of the Deliverable to a production environment or commercial use; or (c) expiration of the Acceptance Period without receipt of a written Defect notice. Aesthetic preferences, new feature requests, or modifications to third-party services do not constitute Defects.

### 3.3 Scope Freeze & Change Orders
> **X.5 Scope Changes.** `{{DEV_ENTITY}}`'s obligations are strictly limited to the specifications stated in `{{SOW_REF}}`. Any request by `{{CLIENT_ENTITY}}` for additional features, altered requirements, unscheduled integrations, or revisions exceeding `{{REVISION_ROUNDS}}` round(s) requires a written Change Order signed by both parties specifying the adjusted fee (billed at `{{HOURLY_RATE}}`/hour unless a fixed price is agreed) and revised timeline. `{{DEV_ENTITY}}` has no obligation to begin out-of-scope work until the Change Order is executed.

### 3.4 Payment Terms, Late Fees & Work Suspension
> **X.6 Invoicing & Late Payment.** `{{CLIENT_ENTITY}}` shall pay all invoices within `{{PAYMENT_TERMS}}` calendar days of the invoice date ("Due Date") via ACH, wire, or approved payment processor. Undisputed amounts unpaid after the Due Date accrue interest at `{{LATE_FEE_RATE}}` per month (or the maximum rate permitted by law, whichever is lower), plus reasonable collection costs.
>
> **X.7 Right to Suspend.** If any undisputed invoice remains unpaid `5` business days past the Due Date, `{{DEV_ENTITY}}` may, upon written notice, immediately suspend all Services, withhold further repository pushes, and revoke staging access without breach or liability until the account is brought current. Delivery timelines shall extend day-for-day during any suspension.

### 3.5 Kill Fee (Termination for Convenience)
> **X.8 Termination for Convenience & Kill Fee.** `{{CLIENT_ENTITY}}` may terminate an active SOW without cause upon `10` business days' written notice. Upon such termination, `{{CLIENT_ENTITY}}` shall pay within `{{PAYMENT_TERMS}}` days: (a) all fees for milestones completed and hourly work performed up to the termination date; (b) all pre-approved, non-cancellable third-party expenses; and (c) a cancellation fee equal to `{{KILL_FEE_PCT}}` of the remaining unpaid fixed-fee balance under the terminated SOW as liquidated damages for reserved engineering capacity, not as a penalty.

### 3.6 Client Delay, Idle Fee & Re-Mobilization
> **X.9 Client Dependencies & Project Pause.** `{{CLIENT_ENTITY}}` agrees to provide timely access to repositories, API credentials, staging servers, subject-matter experts, and feedback required for performance. If `{{CLIENT_ENTITY}}` fails to provide required inputs or feedback for more than `10` consecutive business days ("Idle Period"), `{{DEV_ENTITY}}` may place the project on hold, invoice all work completed to date, and reallocate engineering capacity to other clients. Resumption after an Idle Period is subject to `{{DEV_ENTITY}}`'s availability and a re-mobilization fee of `$1,000` (or `4` hours at `{{HOURLY_RATE}}`, whichever is greater) to restore environment context.

### 3.7 Limited Software Warranty & Exclusions
> **X.10 Bug-Fix Warranty.** For `{{WARRANTY_DAYS}}` calendar days following Acceptance of a Deliverable ("Warranty Period"), `{{DEV_ENTITY}}` shall, at no additional cost, use commercially reasonable efforts to fix reproducible coding errors caused solely by `{{DEV_ENTITY}}` that prevent the Deliverable from conforming to `{{SOW_REF}}`.
>
> **X.11 Warranty Exclusions & Disclaimer.** The warranty in Section X.10 is void if the defect results from: (a) modifications to the code or infrastructure made by anyone other than `{{DEV_ENTITY}}`; (b) changes, deprecations, or outages in third-party APIs, SDKs, hosting providers, or browser engines; (c) Client-supplied data, legacy codebases, or hardware; or (d) usage outside documented specifications. EXCEPT AS EXPRESSLY STATED HEREIN, ALL DELIVERABLES ARE PROVIDED "AS IS," AND `{{DEV_ENTITY}}` DISCLAIMS ALL IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, AND NON-INFRINGEMENT. `{{DEV_ENTITY}}` DOES NOT WARRANT THAT SOFTWARE WILL BE UNINTERRUPTED OR ERROR-FREE.

### 3.8 Limitation of Liability
> **X.12 Liability Cap.** TO THE MAXIMUM EXTENT PERMITTED BY LAW, IN NO EVENT SHALL EITHER PARTY BE LIABLE FOR ANY INDIRECT, INCIDENTAL, CONSEQUENTIAL, SPECIAL, OR PUNITIVE DAMAGES, INCLUDING LOST PROFITS, LOST REVENUE, OR DATA LOSS, ARISING OUT OF THIS AGREEMENT, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGES. `{{DEV_ENTITY}}`'S TOTAL AGGREGATE LIABILITY ARISING OUT OF OR RELATED TO THIS AGREEMENT, WHETHER IN CONTRACT, TORT, OR OTHERWISE, SHALL NOT EXCEED THE TOTAL FEES ACTUALLY PAID BY `{{CLIENT_ENTITY}}` TO `{{DEV_ENTITY}}` UNDER THE APPLICABLE SOW DURING THE `{{LIABILITY_CAP_MONTHS}}` MONTHS IMMEDIATELY PRECEDING THE EVENT GIVING RISE TO LIABILITY.

### 3.9 Open Source & Third-Party Dependencies
> **X.13 Open Source Software & Third-Party Services.** Deliverables may incorporate standard open-source libraries ("OSS") and integrate with third-party APIs or SaaS tools requested or approved by `{{CLIENT_ENTITY}}`. `{{DEV_ENTITY}}` shall disclose any copyleft OSS licenses (e.g., GPL, AGPL) prior to inclusion; standard permissive licenses (e.g., MIT, Apache 2.0, BSD) are pre-approved. `{{CLIENT_ENTITY}}` is solely responsible for maintaining its own accounts, API keys, usage fees, and license compliance for all third-party services and OSS in production.

### 3.10 Portfolio & Attribution Rights
> **X.14 Portfolio Rights.** Subject to `{{CLIENT_ENTITY}}`'s confidentiality obligations, `{{DEV_ENTITY}}` may display non-confidential screenshots, architectural summaries, and `{{CLIENT_ENTITY}}`'s name and logo in `{{DEV_ENTITY}}`'s portfolio, website, and client proposals after public launch of the Deliverable.

---

## 4. Worked Examples

### Example 1: Fixed-Bid MVP for an Indecisive Startup Founder

**Scenario:** You quoted `$18,000` fixed-bid for a 6-week React/Node MVP (`3` milestones of `$6,000`). Past clients at this stage often change UI specs mid-sprint, stall sign-off while showing investors, or cancel after raising less funding than expected.

**Clauses Selected:** `3.1` (IP on final payment), `3.2` (Deemed Acceptance), `3.3` (Scope Freeze), `3.5` (Kill Fee), `3.6` (Idle Fee).

**Configured Output (Excerpt for SOW + MSA):**
```markdown
- Acceptance Period: 5 business days (Milestone 1 & 2); 7 business days (Final Launch).
- Out-of-Scope Rate: $165/hour.
- Revision Rounds Included
