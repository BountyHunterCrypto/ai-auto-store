# AI Debugging & Root-Cause Analysis Prompt Kit (.md)


## Context Packaging & Minimal Repro Template

### 1. Standardized Incident Context Packet
Paste this filled template at the top of a fresh AI session before asking for diagnoses. Eliminates hallucinated fixes caused by missing runtime constraints.

```text
ROLE: Staff debugging engineer. Do not propose fixes yet. First confirm you understand the failure mode and list any critical missing variables.

SYSTEM SNAPSHOT:
- Language / Runtime / Framework: [e.g., Go 1.22 / Node 20.11 / Python 3.11 + FastAPI]
- Infrastructure / OS: [e.g., Linux amd64, EKS 1.28, Postgres 15.4, Redis 7.2]
- Recent Changes (last 72h): [commits, config/env var flips, dependency bumps, schema migrations]
- Traffic / Load Profile at Failure: [e.g., 4k RPS, batch cron spike, cold start, normal baseline]

FAILURE SIGNATURE:
- Expected Behavior: [exact observable output/state]
- Actual Behavior: [exact error, HTTP status, wrong DB state, hang/OOM]
- Frequency / Blast Radius: [e.g., 100% on endpoint X, ~2% of checkout requests, 1 of 50 CI runs]
- Reproducibility: [Local / Staging / Prod-only]

ARTIFACTS:
[Paste sanitized stack trace, relevant logs, and exact failing code paths]
```

### 2. Minimal Repro Reducer
Strip a bloated production module or sprawling test file into a deterministic, standalone reproduction.

```text
Analyze the failing code and error below. Strip all unrelated business logic, framework boilerplate, and external I/O into a single-file minimal reproduction that triggers the exact same error signature.

Constraints:
- Replace external DB/API calls with minimal in-memory stubs or raw data literals that preserve the failing shape/timing.
- Explicitly note every assumption made while simplifying (e.g., payload size, nullability, concurrency).
- Output: (1) Minimal standalone repro code, (2) Command to run it, (3) List of variables stripped that could still be masking the true cause.

Code:
[PASTE CODE]

Error:
[PASTE ERROR]
```

### 3. Unfamiliar Codebase Execution Tracer
Map control flow, state mutations, and hidden side effects around an unfamiliar failure site.

```text
I am debugging an unfamiliar codebase. Given the entry point `[FUNCTION/ENDPOINT]` and the failure site `[FILE:LINE]`, trace the execution path between them.

Output strictly in this structure:
1. Call Chain: Step-by-step path from entry point to failure site (include async boundaries, middleware, decorators, event listeners).
2. State & Side Effects: Every shared object, DB table, cache key, or global/env variable read or mutated along this path.
3. Implicit Contracts: Assumed invariants (e.g., non-null inputs, ordering guarantees, retry idempotency, lock acquisition) that are NOT enforced by types or runtime checks.
4. Unknowns: Missing files/implementations I need to paste next to complete the trace.

Codebase Excerpts:
[PASTE RELEVANT FILES]
```

---

## Hypothesis-Driven Stack Trace & Log Triage Prompts

### 1. Ranked Hypothesis & Falsification Matrix
Force structured differential diagnosis instead of jumping to the first plausible guess.

```text
Analyze the stack trace, logs, and code below. Do NOT give a single answer or jump to writing a patch.

Generate 4 competing root-cause hypotheses ranked by probability. For each hypothesis, provide:
- Mechanism: Exact step-by-step sequence linking the root cause to the observed symptom.
- Supporting Evidence: Specific lines from the trace/logs/code that align with it.
- Contradicting / Missing Evidence: Anything in the artifacts that does not fit or remains unverified.
- Fastest Falsification Test: One concrete check (log query, debugger breakpoint, curl, or 3-line probe) that will definitively prove or disprove this hypothesis in <5 minutes.

Artifacts:
[PASTE STACK TRACE / LOGS / CODE]
```

### 2. Multi-Source Log Timeline Reconstructor
Untangle interleaved concurrent logs, clock skew, or distributed request hops.

```text
Reconstruct a unified chronological timeline from the raw logs below (which may contain interleaved threads, multiple services, or timezone/clock skew).

Tasks:
1. Normalize timestamps to UTC and group events by `[CORRELATION_ID / REQUEST_ID / THREAD_ID]`.
2. Flag causal anomalies: out-of-order steps, unexpected time gaps (> `[THRESHOLD_MS]`), duplicate executions, or dropped spans where a request enters a boundary without exiting.
3. Identify the exact inflection point where normal execution diverged into failure.
4. Highlight which missing log points would resolve remaining ambiguity.

Raw Logs:
[PASTE LOGS]
```

### 3. Silent Failure & Swallowed Exception Hunter
Locate failures where the symptom manifests downstream from an unlogged error, silent coercion, or swallowed exception.

```text
The system is failing downstream with `[SYMPTOM, e.g., corrupt null state / silent timeout / wrong calculation]` without a clear originating exception. Audit the code below for silent failure modes:

Check specifically for:
- Empty or overly broad `catch`/`except` blocks, unawaited promises/futures, or unchecked error returns.
- Implicit type coercion, default fallback values masking missing data, or truncated payloads.
- Timeout mismatches (e.g., client timeout < server timeout < DB query timeout) causing partial writes or orphaned work.
- Connection pool / queue exhaustion that fails silently or drops items.

List each finding with `[FILE:LINE]`, failure mechanism, and the exact log/assertion to add to surface it immediately.

Code:
[PASTE CODE]
```

---

## Concurrency, State & Flaky Test Isolation Prompts

### 1. Race Condition & Shared State Auditor
Diagnose non-deterministic production bugs across threads, async tasks, or database transactions.

```text
Audit the following code for concurrency, ordering, and state-synchronization bugs under high load or parallel execution.

Analyze across these vectors:
1. Shared Mutable State: Variables, singletons, caches, or closures mutated across threads/coroutines/requests without synchronization.
2. Async / Event-Loop Interleaving: Check-then-act (TOCTOU) gaps across `await`/yield points, stale closures, or microtask ordering assumptions.
3. Database / Distributed State: Missing transactions, weak isolation levels (Read Committed vs Serializable), lost updates, deadlocks from inconsistent lock acquisition order, or non-idempotent retries.
4. Resource Lifecycle: Connection/file handle leaks, premature cleanup, or signal handling during shutdown.

For each vulnerability, show the exact interleaving schedule (Thread/Task A vs Thread/Task B) that triggers the bug.

Code:
[PASTE CODE]
```

### 2. Flaky Test Root-Cause Classifier
Pinpoint why a test passes locally and fails intermittently in CI.

```text
This test fails ~`[X]%` of the time in `[CI / LOCAL]` with the error below. Classify the flakiness source and verify against the test + implementation code.

Evaluate against these 6 root causes:
1. Timing / Sleep Sensitivity: Hardcoded sleeps, polling intervals, event-loop starvation under CPU contention.
2. State Pollution: Shared DB rows, global singletons, env vars, filesystem artifacts, or unreset mocks leaking between tests.
3. Non-Deterministic Ordering: Unordered maps/sets, SQL queries without `ORDER BY`, parallel test runner collisions.
4. Clock / Timezone / DST: `now()` comparisons crossing midnight/second boundaries, timezone mismatch between local and CI.
5. Port / Network / Resource Contention: Hardcoded ports, ephemeral port exhaustion, DNS/external service flakiness.
6. GC / Memory / Teardown Races: Async callbacks firing after test teardown completes.

Output the top 2 causes with proof from the code, plus a deterministic fix (no `sleep()` increases).

Test Code:
[PASTE TEST]

System Under Test:
[PASTE SUT]

CI Failure Log:
[PASTE LOG]
```

### 3. Deterministic Stress-Harness Generator
Force a 1-in-1000 timing or concurrency failure to reproduce reliably on a local machine.

```text
I suspect a race condition / flaky failure in `[TARGET_FUNCTION_OR_TEST]` triggered by `[SUSPECTED_CONDITION, e.g., concurrent writes / GC pause / CPU starvation]`.

Write a standalone stress-reproduction harness in `[LANGUAGE/TEST_FRAMEWORK]` that:
- Runs `[N]` parallel workers/iterations using synchronization barriers (e.g., `CountDownLatch`, `sync.WaitGroup`, `Promise.all`, `asyncio.Barrier`) to maximize contention at the suspected critical section.
- Injects controlled jitter or artificial delays (`yield`/micro-sleeps) around `[SUSPECTED_LINES]` if needed to widen the race window.
- Captures full state/inputs on the first failure and exits immediately with a non-zero code.
- Leaves zero dirty state between iterations.

Target Code:
[PASTE CODE]
```

---

## Git Bisect & Regression Pinpointing Prompts

### 1. Diff-to-Symptom Suspect Ranker
Narrow down a large commit range before or during `git bisect`.

```text
A regression with symptom `[EXACT SYMPTOM]` appeared between `[GOOD_SHA]` and `[BAD_SHA]`.
Below is the list of commits (or `git diff --stat` / commit diffs) in that range.

Rank the top 5 most suspicious commits by likelihood of causing this exact symptom. For each:
- Commit SHA & Author/Title
- Specific changed file/symbol that intersects with the failing subsystem or dependency chain
- Plausible mechanism (including indirect causes: config changes, dependency lockfile bumps, build flags, shared utility modifications)
- Quick verification check to test that commit in isolation

Commit Log / Diffs:
[PASTE `git log --stat GOOD..BAD` OR DIFFS]
```

### 2. Automated `git bisect run` Script Generator
Generate a safe, idempotent verification script to automate regression hunting without manual intervention.

```text
Write a bash script for `git bisect run` to automatically identify the first commit introducing `[REGRESSION_SYMPTOM]`.

Requirements:
- Build/setup command: `[BUILD_CMD, e.g., npm ci && npm run build / go test -c]`
- Verification command: `[TEST_OR_REPRO_CMD]`
- Exit codes strictly following git bisect semantics:
  - `0` if commit is GOOD (regression absent)
  - `1` (or 1-127 excluding 125) if commit is BAD (regression reproduced)
  - `125` if the commit fails to build, lacks test dependencies, or hits an unrelated setup error (so git skips it)
- Ensure clean workspace state before/after each run (clean untracked build artifacts, reset DB/temp files, kill background processes via `trap`).
- Add a timeout (`timeout [SECONDS]`) around the repro command in case bad commits hang.

Environment Constraints:
[PASTE OS / TOOLING DETAILS]
```

### 3. Culprit Commit Blast-Radius & Reversal Analyzer
Evaluate whether reverting a culprit commit is safe or requires a forward fix.

```text
`git bisect` identified `[CULPRIT_SHA]` as the first bad commit. Analyze the full commit diff below alongside the incident details.

Answer these 4 operational questions:
1. Exact Bug Mechanism: Explain precisely how this diff causes `[SYMPTOM]` (including any edge cases the original author missed).
2. Revert Safety Check: Would `git revert [CULPRIT_SHA]` cleanly resolve production impact, or will it break downstream commits, persisted data formats, cache schemas, or DB migrations introduced after it?
3. Minimal Forward Fix: Provide the smallest safe patch on top of HEAD that preserves the intended feature/fix of `[CULPRIT_SHA]` while eliminating the regression.
4. Hidden Siblings: Search the diff pattern for identical mistakes introduced elsewhere in the same commit.

Culprit Diff:
[PASTE `git show CULPRIT_SHA`]

Subsequent Commits Touching Same Files (if any):
[PASTE `git log CULPRIT_SHA..HEAD --oneline -- <files>`]
```

---

## Post-Fix Verification & Regression Test Prompts

### 1. Adversarial Fix Critique & Side-Effect Audit
Stress-test a proposed patch before opening a PR or deploying a hotfix.

```text
Act as an adversarial reviewer auditing my proposed fix for `[BUG_DESCRIPTION]`. Assume this patch will cause a secondary production incident if shipped unchallenged.

Inspect the diff for:
1. Incomplete Fix: Does it only treat a symptom (e.g., catching an error or adding a null check) while leaving the corrupt upstream state intact?
2. Performance & Load Regressions: Does it introduce N+1 queries, lock contention, unbounded memory growth, or retry storms under failure?
3. Backward Compatibility & Rollout Safety: Does it break rolling deploys (old code vs new code reading shared DB/cache/queue)?
4. Edge Cases: Boundary values (`0`, `-1`, `null`, empty collection, max int, Unicode, leap second, network partition).

Proposed Patch (git diff):
[PASTE PATCH]

Surrounding Context:
[PASTE CALLERS / SCHEMA / CONFIG]
```

### 2. Minimal Regression Test Generator
Lock in the fix with a test guaranteed to fail without the patch and pass with it.

```text
Write regression test(s) in `[TESTING_FRAMEWORK]` for the bug fixed in the diff below.

Requirements:
- Must deterministically FAIL against the pre-fix code and PASS against the post-fix code.
- Test the exact failing boundary condition AND at least two adjacent edge cases (e.g., empty input, concurrent call, partial failure).
- Keep mocks minimal—mock only external network/clock boundaries, never the unit's internal logic.
- Name tests using `test_<unit>_<scenario>_<expected_behavior>` and add a 1-line comment referencing `[TICKET/INCIDENT_ID]` and the root cause.

Pre-Fix vs Post-Fix Diff:
[PASTE DIFF]

Existing Test File Conventions:
[PASTE 1 EXISTING TEST FROM REPO]
```

### 3. Observability & Guardrail Hardening Prompt
Ensure that if this class of failure recurs, detection takes seconds instead of hours.

```text
Now that `[ROOT_CAUSE]` is fixed, harden the surrounding code path against future regressions and blind spots.

Propose minimal, high-signal additions across:
1. Fail-Fast Assertions / Runtime Guards: Validate implicit invariants at module boundaries with actionable error messages (include offending IDs/states, never PII/secrets).
2. Structured Telemetry: Exact log fields (severity, correlation keys, state transitions) or metric counters/histograms to emit so an alert can fire before user impact escalates.
3. Automated Static / CI Guard: A linter rule, type constraint, schema validation, or CI check that prevents developers from reintroducing this anti-pattern.

Target Code:
[PASTE PATCHED CODE]
```
