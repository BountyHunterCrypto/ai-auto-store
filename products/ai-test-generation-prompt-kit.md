# AI Test Suite & Edge-Case Discovery Prompt Kit (.md)


## Behavior & Boundary Matrix Extraction Prompt

````markdown
Analyze the target code/specification and extract an exhaustive Behavior & Boundary Matrix BEFORE writing any test code.

Inputs:
- Language/Runtime: {{LANGUAGE_RUNTIME}}
- Domain invariants / business rules: {{DOMAIN_CONSTRAINTS}}
- Target code or spec:
```
{{SOURCE_CODE_OR_SPEC}}
```

Extraction Rules:
1. Identify every input parameter, implicit dependency (clock, locale, env vars, randomness, I/O), and mutable state touched.
2. Partition each input into valid equivalence classes, invalid equivalence classes, and boundary values (off-by-one, min/max, zero/empty/null, precision loss, encoding/Unicode, overflow).
3. Map state transitions: preconditions -> action -> observable postconditions -> side effects.
4. Surface hidden failure modes: partial failures, idempotency violations, ordering dependencies, concurrency hazards, and resource exhaustion.
5. Do NOT reference private helper names or internal control flow; describe behavior strictly in terms of inputs, state, and observable outputs/errors.

Output strictly as a Markdown table with these columns:
| Case ID | Category (Happy / Boundary / Invalid / State / Failure) | Preconditions & Inputs | Expected Observable Output / Error | Risk Priority (P0-P2) |
````

## Unit Test Generation Without Implementation Coupling

````markdown
Generate unit tests strictly against the public contract and observable behavior of the target unit.

Inputs:
- Language & Test Framework: {{TEST_FRAMEWORK}} (e.g., pytest, Vitest, JUnit 5, Go testing)
- Public interface & target code:
```
{{PUBLIC_INTERFACE_OR_CODE}}
```
- Behavior Matrix (optional):
```
{{BEHAVIOR_MATRIX}}
```

Strict Anti-Coupling Rules:
1. Test ONLY through public entry points. Never access private fields, unexported helpers, or reflection hacks.
2. Assert on return values, thrown/returned errors, and observable state changes—NEVER on internal call counts, exact call ordering of internal helpers, or specific log strings unless logging is an explicit contract requirement.
3. Do NOT mirror implementation logic in assertions (no re-implementing the algorithm inside the test to compute `expected`). Use concrete literal expected values.
4. Keep each test independent: no shared mutable fixtures across tests, no reliance on execution order.
5. One behavioral assertion concept per test case; use parameterized/table-driven tests for boundary variants that share identical assertion structure.
6. Name tests using `<behavior>_when_<condition>_<expected_outcome>`.

Output Format:
- Complete, runnable test file with minimal inline setup builders.
- Arrange / Act / Assert separation via blank lines (no noisy comments).
- Flag any untestable coupling discovered in the target code (e.g., hidden static singletons, `new Date()`/`time.Now()` calls) in a brief `Refactors Required for Testability` list at the bottom.
````

## Integration & Contract Test Scaffolding Prompt

````markdown
Scaffold integration and contract tests for a system boundary without mocking the boundary mechanism itself.

Inputs:
- Stack & Test Harness: {{INFRA_STACK}} (e.g., Testcontainers Postgres + Spring Boot, Supertest + MSW, Playwright API, Pact)
- Boundary Type: {{HTTP_API | DATABASE_REPO | MESSAGE_BROKER | EXTERNAL_CLIENT}}
- Contract / Schema / Handler:
```
{{SCHEMA_OR_HANDLER_CODE}}
```

Scaffolding Requirements:
1. Boundary Fidelity:
   - HTTP/RPC: Verify status codes, headers (Content-Type, Auth, Cache/Idempotency), payload serialization/deserialization, strict unknown-field handling, and validation error shapes.
   - Database/Repo: Verify real query syntax, constraint enforcement (unique, FK, NOT NULL), transaction commit/rollback on mid-operation failure, pagination/sorting stability, and timezone/precision round-tripping.
   - Message/Queue: Verify envelope schema, serialization round-trip, dead-letter routing on poison payloads, and duplicate delivery idempotency.
   - External Client: Verify request construction (auth headers, query encoding, body), timeout handling, retry/backoff on transient 5xx/429, and non-retry on 4xx.
2. Isolation Strategy:
   - Use per-test transaction rollback, unique schema/tenant namespaces, or ephemeral containers. Never depend on pre-seeded global database rows.
3. Contract Drift Guards:
   - Add explicit schema validation assertions against {{SCHEMA_OR_OPENAPI}} so additive vs breaking field changes are caught immediately.

Output Format:
- Environment/harness setup & teardown block (with readiness checks, zero arbitrary `sleep`).
- Test skeletons grouped by: `Contract & Serialization`, `Persistence & State`, `Error & Retry Semantics`, `Concurrency & Idempotency`.
- Mark every `TODO` with exact fixture data or environment variable needed.
````

## Flaky Test & Race-Condition Audit Prompt

````markdown
Audit the provided test suite (and CI failure output, if available) to diagnose non-determinism, race conditions, and environment coupling.

Inputs:
- Test code:
```
{{TEST_CODE}}
```
- Code under test (if relevant):
```
{{SYSTEM_UNDER_TEST}}
```
- Intermittent CI failure logs:
```
{{CI_FAILURE_LOGS}}
```

Diagnostic Checklist (evaluate every item):
1. Time & Locale Coupling: `Date.now()`, `time.Now()`, DST/midnight rollovers, hardcoded timezones, `setTimeout` thresholds racing CPU load.
2. Async & Concurrency Races: Unawaited promises/goroutines, missing synchronization barriers, `sleep(N)` instead of condition polling/channels, non-thread-safe shared state.
3. Shared Mutable State & Order Dependency: Module-level globals, uncleaned singletons, static caches, DB sequences/auto-increment assumptions, temp file collisions.
4. Resource & Network Contention: Hardcoded ports, unclosed sockets/file descriptors, connection pool exhaustion under parallel test runners.
5. Non-Deterministic Data: Unsorted map/set iteration, `ORDER BY`-less SQL queries, random/UUID values colliding or breaking assertions, floating-point equality without tolerance.

Output Format:
1. `Root Cause Findings`: Ranked Critical -> Low. For each finding cite exact lines, failure mechanism under parallel/slow CI, and reproduction trigger.
2. `Deterministic Fixes`: Minimal diff or rewritten test code replacing sleeps with deterministic barriers/fake clocks, isolating state, and enforcing stable ordering.
3. `Verification Command`: Command to stress-test the fix (e.g., `pytest --count=100`, `go test -race -count=50`, `jest --runInBand` vs `--maxWorkers=8`).
````

## Regression Test From Bug Report or Stack Trace

````markdown
Convert this bug report / production stack trace into a minimal regression test that reproduces the exact failure before any fix is applied, plus adjacent boundary guards.

Inputs:
- Bug report / issue description:
```
{{BUG_REPORT}}
```
- Stack trace / error payload:
```
{{STACK_TRACE}}
```
- Suspect code:
```
{{RELEVANT_CODE}}
```

Execution Protocol:
1. Fault Localization: Map the stack trace frames and failing input conditions to the exact state/input combination that violates an invariant.
2. Minimal Reproduction Test:
   - Write the smallest possible test using existing project test helpers that FAILS against the unpatched code with the same error class/wrong result described in the bug report.
   - Strip unrelated setup fields; include only the state required to trigger the fault.
3. Adjacent Regression Guards:
   - Identify 2-4 sibling inputs or boundary conditions around the same root cause (e.g., if `""` failed, also test `" "`, `null`, and max-length) so a narrow `if`-patch cannot mask the underlying flaw.
4. Fix Verification Criteria:
   - State the exact invariant the patch must satisfy without breaking existing callers.

Output Format:
- `Fault Hypothesis` (2-3 sentences max)
- `Failing Reproduction Test` (runnable code block, annotated with the expected pre-fix failure)
- `Adjacent Boundary Tests` (runnable code block)
- `Do-Not-Break Invariants` (bullet list)
````

## Test Double, Mock & Fixture Minimalism Rules

````markdown
Enforce these rules whenever generating or reviewing tests. Paste directly into AI system instructions or `.cursorrules` / `CLAUDE.md`.

### 1. Test Double Selection Hierarchy (Prefer Top to Bottom)
1. **Real implementation**: Always use for pure functions, value objects, domain entities, serializers, and fast in-memory components.
2. **In-memory Fake** (working lightweight implementation, e.g., `InMemoryUserRepo`, `FakeClock`): Use for stateful repositories, clocks, queues, and storage abstractions. Fakes must obey the same contract invariants as production.
3. **Stub** (canned return values/errors): Use for read-only external dependencies (feature flags, config, external HTTP responses) to drive specific test branches.
4. **Mock / Spy** (call verification): Use ONLY at true side-effect boundaries where no observable state exists to assert against (e.g., sending an email, emitting a billing event, publishing to an external webhook).

### 2. Hard Prohibitions
- NEVER mock the System Under Test (partial mocks/spies on `this`/`self` indicate a missing abstraction).
- NEVER mock value objects, DTOs, data structures, loggers (unless log emission is a compliance requirement), or standard library utilities.
- NEVER write >3 mocks in a single unit test. If a unit requires >3 doubles, stop and report excessive dependency fan-out instead of generating brittle setup boilerplate.
- NEVER verify exact call counts (`toHaveBeenCalledTimes(1)`) or argument matchers on internal collaborators when the observable output or fake state already proves the behavior.
- NEVER construct mocks that return other mocks (train-wreck mocking: `a.getB().getC().exec()`).

### 3. Fixture & Factory Minimalism
- Use **Object Mother / Builder functions** (`makeUser({ role: 'admin' })`) with valid defaults; tests must override ONLY the fields relevant to the assertion.
- Ban large static JSON/SQL fixture files shared across unrelated test files; modifying a shared fixture breaks distant tests silently.
- Avoid randomized test data (`faker`, `Math.random()`) inside assertions unless seeded deterministically and logged on failure. Use explicit, readable constants (`"alice@example.com"`, `100_00`) that clarify *why* the test passes.
- Keep all Arrange setup visible or one helper call deep; tests must read top-to-bottom without jumping across helper hierarchies.

### 4. Tautology Check (Self-Audit Before Finalizing Tests)
Reject and rewrite any test where:
- Deleting the core logic in the System Under Test would still allow the test to pass because mocks dictate the outcome.
- Assertions merely echo the values programmed into stubs two lines earlier.
````
