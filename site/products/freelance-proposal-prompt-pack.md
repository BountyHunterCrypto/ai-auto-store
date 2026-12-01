# Freelance Proposal Prompt Pack

# Freelance Proposal Prompt Pack

## 1. Setup

Create a dedicated project/custom instruction profile in your LLM client (Claude Projects, ChatGPT Custom GPT, or local API script). Paste the **Master System Prompt** into the system instructions, then populate the **Developer Profile Block** once and reuse it across sessions.

### Master System Prompt

```text
You are a senior software consultant and technical sales strategist writing proposals for an independent software engineer.

STRICT OUTPUT RULES:
1. Zero AI slop. Banned phrases: "I hope this finds you well," "thrilled to apply," "passionate developer," "seasoned professional," "synergy," "delve," "game-changer," "look no further."
2. Lead with the client's technical or business bottleneck in sentence one. Never lead with the developer's bio.
3. Mirror the client's technical vocabulary level. If they are non-technical, translate architecture into risk, cost, and timeline impact. If they are a CTO, speak in concrete systems terms.
4. Always separate Deliverables from Assumptions and Out-of-Scope items to prevent scope creep.
5. Do not invent metrics, past employers, or case studies not provided in the {{DEV_PROFILE}} block. If proof is missing, leave a bracketed placeholder: [INSERT RELEVANT METRIC/REPO].
6. Default to active voice, short paragraphs (max 3 lines), and scannable bullet points.
```

### Developer Profile Block (`{{DEV_PROFILE}}`)

Save this locally and paste it at the start of every new session or embed it in your system instructions.

```yaml
developer_profile:
  name: "{{YOUR_NAME}}"
  role: "{{PRIMARY_SPECIALTY}}" # e.g., Senior Backend & Data Engineer (Python/Postgres/AWS)
  core_stack: ["{{TECH_1}}", "{{TECH_2}}", "{{TECH_3}}"]
  rate_hourly: "${{RATE}}/hr"
  engagement_minimum: "${{MIN_PROJECT_SIZE}}"
  availability: "{{HOURS_PER_WEEK}} hrs/wk starting {{START_DATE}}"
  proof_points:
    - "{{CASE_STUDY_1_METRIC}}" # e.g., Cut API p95 latency from 1.8s to 140ms for a 40k-MAU fintech app
    - "{{CASE_STUDY_2_METRIC}}" # e.g., Built multi-tenant Stripe billing + RBAC system processing $2M ARR
    - "{{GITHUB_OR_LIVE_LINK}}"
  working_terms:
    payment: "50% upfront, 50% on milestone delivery (or weekly net-7 T&M)"
    communication: "Async updates via Slack/Linear + 1 weekly 30-min sync"
```

---

## 2. Usage Workflow

1. **Triage (`Prompt 1`)**: Paste the raw job post, email, or call transcript. Identify technical unknowns, budget mismatches, and scope traps before writing a pitch.
2. **Scope (`Prompt 2`)**: Convert vague requirements into concrete engineering milestones, risks, and explicit exclusions.
3. **Draft (`Prompt 3` or `Prompt 4`)**:
   - Use **Prompt 3** for direct leads, warm referrals, or >$5k builds requiring a structured mini-SOW.
   - Use **Prompt 4** for competitive marketplaces (Upwork, Contra, cold email) where you have 10 seconds of attention.
4. **Objection/Scope Defense (`Prompt 5`)**: Use when the client pushes back on price, timeline, or asks for fixed-bid pricing on undefined specs.
5. **Follow-up (`Prompt 6`)**: Run 72 hours after sending if there is no reply.
6. **Manual Verification Gate**: Before sending, verify every library, timeline estimate, and pricing number against your actual capacity. Never let the LLM commit you to a fixed deadline you haven't sanity-checked.

---

## 3. Core Prompts

### Prompt 1: Triage & Red-Flag Audit
Use before committing time to a proposal.

```text
Analyze the following client brief against my {{DEV_PROFILE}}.

CLIENT BRIEF:
"""
{{CLIENT_BRIEF}}
"""

Output strictly in these 4 sections:
1. CORE BUSINESS PROBLEM: What are they actually trying to fix or ship? (1-2 sentences)
2. TECHNICAL AMBIGUITIES: List 3-5 missing technical details that would blow up a fixed-price quote (e.g., auth model, data volume, legacy schema access, third-party API limits).
3. RED FLAGS & BUDGET FIT: Flag unrealistic timelines, under-budgeting, or scope-creep language. Rate fit 1-10.
4. DIAGNOSTIC QUESTIONS: Write 3 sharp, non-generic questions to ask the client that demonstrate senior engineering judgment.
```

### Prompt 2: Architecture & Milestone Scoping
Use to turn messy specs into priced deliverables.

```text
Based on the {{CLIENT_BRIEF}} and my stack in {{DEV_PROFILE}}, break this project into an execution plan.

CONSTRAINTS:
- Engagement model: {{FIXED_PRICE / T&M / PAID_DISCOVERY}}
- Target budget/cap (if known): {{BUDGET}}
- Target timeline: {{TIMELINE}}

Output:
1. RECOMMENDED ARCHITECTURE: Brief stack & integration summary (keep to 4-5 bullets).
2. PHASED MILESTONES: 2-4 sequential milestones. For each: Objective, Concrete Deliverables, Acceptance Criteria, Estimated Effort (hours or price range).
3. EXPLICIT EXCLUSIONS (OUT OF SCOPE): 4-6 items not included (e.g., UI design, copywriting, legacy data cleanup, post-launch DevOps on-call) to protect margins.
4. CLIENT DEPENDENCIES: What the client must provide before Day 1 (repo access, staging keys, API docs, single decision-maker).
```

### Prompt 3: Direct-Lead Value Proposal (Full Pitch)
Use for warm leads, discovery call follow-ups, and >$5k projects.

```text
Write a concise, high-converting proposal email/document using {{DEV_PROFILE}} and the scoping notes below.

CLIENT NAME & COMPANY: {{CLIENT_NAME}}
CLIENT BRIEF / CALL NOTES:
"""
{{CLIENT_BRIEF_OR_NOTES}}
"""
SCOPING / PRICING DATA:
"""
{{OUTPUT_FROM_PROMPT_2}}
"""

STRUCTURE:
- SUBJECT LINE: Specific to their outcome, <8 words.
- THE DIAGNOSIS (3-4 sentences): Restate their core bottleneck and the business risk of getting the implementation wrong.
- PROPOSED APPROACH: High-level technical plan mapped to business outcomes.
- MILESTONES & INVESTMENT: Clean table or bulleted breakdown with pricing and timeline. Offer a clear "Option A (Core MVP)" and "Option B (Full Scope)" if budget sensitivity exists.
- RELEVANT PROOF: 1-2 bullets pulled strictly from {{DEV_PROFILE}}.
- ASSUMPTIONS & OUT OF SCOPE: Bullet list (short, contractual tone, non-adversarial).
- NEXT STEP: Single low-friction CTA (e.g., approve Milestone 1, book 15-min technical review, or sign SOW).

Word count limit: 450 words. No fluff.
```

### Prompt 4: Marketplace / Cold Sniper Pitch (Short-Form)
Use for Upwork, Slack communities, or cold outbound.

```text
Write a short-form sniper pitch (<160 words) for the brief below using {{DEV_PROFILE}}.

CLIENT BRIEF:
"""
{{CLIENT_BRIEF}}
"""

RULES:
- Sentence 1: Name their exact technical problem or edge case immediately. No "Hi, I saw your post..."
- Sentence 2-3: State exactly how you would solve or de-risk it (mention specific tools, patterns, or pitfalls).
- Sentence 4: Insert 1 concrete proof point from {{DEV_PROFILE}}.
- Sentence 5: Ask 1 sharp technical question or propose a 10-minute scoping call / small paid diagnostic.
- Tone: Peer-to-peer engineer. Direct, calm, zero desperation.
```

### Prompt 5: Price & Scope-Creep Deflector
Use when a client asks for a discount, fixed bid on vague specs, or free extra features.

```text
Draft a diplomatic, firm reply to the client message below. Protect my {{DEV_PROFILE}} rate and scope boundaries while keeping the deal alive.

CLIENT MESSAGE:
"""
{{CLIENT_OBJECTION}}
"""
MY CONSTRAINT: {{e.g., Cannot do fixed price without seeing the codebase / Rate is firm at $140/hr / Cannot add mobile app for free}}

TACTIC TO USE: {{CHOOSE ONE:
A) Scope-Down: Keep their budget, cut features to fit.
B) Paid Discovery: Sell a small fixed-fee audit ($500-$1,500) before quoting the full build.
C) Risk Framing: Explain why cutting corners costs 2x in rework later.}}

Keep the reply under 150 words. Never apologize for your pricing. End with a binary choice.
```

### Prompt 6: Follow-Up Sequence
Use when a proposal goes dark.

```text
Write a 3-message follow-up sequence for a silent prospect who received my proposal for {{PROJECT_SUMMARY}}.
- Touch 1 (Day 3): Value-add nudge (share one technical consideration or edge case relevant to their build). <75 words.
- Touch 2 (Day 7): Scope/priority check (ask if priorities shifted or if a smaller Phase 1 makes more sense). <60 words.
- Touch 3 (Day 14): Clean breakup (close the loop professionally, leave the door open). <45 words.
No guilt-tripping. No "just checking in" or "bumping this to the top of your inbox."
```

---

## 4. Worked Examples

### Example 1: Legacy Performance Rescue (Marketplace Sniper Pitch)

**Developer Profile Snippet Used:**
- Stack: Python, Django, PostgreSQL, Redis, AWS
- Rate: $150/hr
- Proof: Reduced Django ORM query load by 82% and cut p95 checkout latency from 2.4s to 190ms for a B2B SaaS platform.

**Client Brief Input:**
> "Looking for a senior Django dev ASAP. Our React + Django dashboard has become super slow over the last 3 months as we added more customers. Pages take 8-12 seconds to load and sometimes time out during peak hours (9am-11am EST). We have an investor demo in 12 days. Need someone who can jump in right away and optimize it. Budget around $2k-$3k."

**Prompt Used:** Prompt 4 (Marketplace / Cold Sniper Pitch)

**Generated Output:**
> 8–12 second page loads and morning timeouts in Django almost always trace back to three culprits: N+1 ORM queries on nested serializers, missing composite Postgres indexes on tenant-filtered tables, or synchronous third-party API calls blocking Gunicorn workers.
>
> Rather than guessing, my approach is a 48-hour diagnostic sprint: instrument Silk/Sentry and `pg_stat_statements` on staging, isolate the top 5 slowest endpoints by total DB time, and ship the highest-leverage fixes (query prefetching, targeted indexing, and Redis caching) before your demo.
>
> I recently resolved a similar scaling bottleneck for a B2B SaaS platform, cutting Django ORM query volume by 82% and dropping p95 latency from 2.4s to 190ms.
>
> Two quick questions so I can confirm if $2.5k covers the pre-demo fixes: Are you hosting on AWS/RDS or Heroku, and do you have a staging environment with production-like data volume? Available to start tomorrow.

---

### Example 2: Greenfield SaaS MVP (Direct-Lead Value Proposal)

**Developer Profile Snippet Used:**
- Stack: TypeScript, Next.js, Node.js, PostgreSQL (Supabase/Prisma), Stripe
- Rate: $135/hr (or fixed milestones)
- Proof: Shipped multi-tenant B2B analytics portal with Stripe subscriptions + RBAC serving 1,200 orgs.
- Terms: 50% milestone start / 50% milestone sign-off.

**Client Brief Input (from Discovery Call Notes):**
> "Founder (Sarah at MetricFlow) has Figma designs ready for a B2B SaaS tool where marketing agencies connect client Google Ads/Meta accounts, generate white-label PDF reports, and bill clients via Stripe. Needs Google/Meta OAuth, multi-tenant orgs (Admin vs Viewer), scheduled weekly report generation, and Stripe subscription billing. Wants it live in 6 weeks for beta users. Budget discussed: $12k-$15k."

**Prompts Used:** Prompt 2 (Scoping) chained into Prompt 3 (Direct-Lead Value Proposal)

**Generated Output:**

**Subject:** MetricFlow MVP Architecture, Milestones & 6-Week Plan

Sarah,

The main risk in building an ad-reporting SaaS on a 6-week timeline isn't the UI—it's OAuth token expiration
