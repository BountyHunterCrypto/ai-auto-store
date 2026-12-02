# AI Legacy Codebase Mapping & Refactoring Prompt Kit (.md)


## Codebase Architecture & Entry-Point Mapping Prompts

### 1.1 Runtime Entry-Point & Topology Mapper
**Inputs:** Directory tree (`tree -L 4`), package/build manifests (`package.json`, `pyproject.toml`, `pom.xml`, `go.mod`, etc.), startup scripts/Dockerfiles/Procfiles.
```text
Act as a principal systems archaeologist analyzing an unfamiliar legacy repository.

INPUTS:
- Directory tree: {{TREE_OUTPUT}}
- Build/dependency manifests: {{MANIFEST_FILES}}
- Process/deployment configs: {{DEPLOY_CONFIGS}}

TASK:
Map every executable entry point and top-level subsystem without guessing unverified behavior.

OUTPUT FORMAT (Markdown tables + strict bullet lists):
1. **Runtime Entry Points**: Table of `[Entry Point | File:Line | Trigger (HTTP/CLI/Cron/Queue/Import) | Framework/Bootstrap Mechanism | Evidence]`.
2. **Subsystem Map**: Group directories into functional boundaries (API, Domain, Persistence, Background Jobs, Shared Utils, Dead/Unknown). Note which boundaries leak into each other.
3. **Configuration & Boot Sequence**: Exact order in which configs, env vars, DI containers, and plugins load.
4. **Unknowns / Blind Spots**: Files or dynamic loaders you cannot resolve statically, plus the exact grep/AST commands needed to inspect them.

CONSTRAINTS:
- Cite exact file paths and line numbers for every claim.
- Label any inference not directly backed by provided code as `[HYPOTHESIS]`.
```

### 1.2 End-to-End Call-Graph & Data-Flow Tracer
**Inputs:** Entry-point handler file + downstream modules referenced along a target flow.
```text
Trace the complete execution path for {{ENTRY_POINT_OR_ROUTE}} from ingress to egress.

CODE CONTEXT:
{{RELEVANT_FILES}}

TASK:
Produce a deterministic call-graph and data-transformation trace.

OUTPUT FORMAT:
1. **Execution Sequence**: Numbered call chain (`Caller (file:line) -> Callee (file:line)`), marking sync vs. async, loops, retries, and early returns.
2. **Payload Mutation Log**: Track how the primary input object/DTO changes shape, type, or validation state at each hop.
3. **Branching & Feature Gates**: Every conditional, env flag, config switch, or tenant check that alters control flow.
4. **Exit Points**: All DB queries, cache writes, HTTP calls, queue publishes, file writes, and response codes emitted.
5. **Unresolved Calls**: Dynamic dispatch, callbacks, reflection, events, or missing files where the trace breaks.

CONSTRAINTS:
- Do not summarize away intermediate helper calls if they mutate state or catch exceptions.
- Flag silent fallbacks and default values explicitly.
```

### 1.3 Coupling, God-Module & Dead-Code Triage
**Inputs:** Import graph / dependency dump or directory of core modules.
```text
Analyze the structural coupling and blast radius of {{TARGET_MODULES_OR_IMPORT_GRAPH}}.

TASK:
Identify refactoring bottlenecks, circular dependencies, and suspected dead code.

OUTPUT FORMAT:
1. **High-Centrality Hubs (God Modules/Classes)**: Rank top 5 modules by fan-in + fan-out. List distinct responsibilities jammed into each.
2. **Dependency Cycles**: Exact cycle paths (`A -> B -> C -> A`) and the specific symbols causing each cycle.
3. **Shotgun-Surgery Clusters**: Symbols or schemas whose modification forces edits across >=3 unrelated directories.
4. **Dead / Orphaned Code Candidates**: Exported functions, routes, or flags with zero static callers. For each, specify whether it could still be invoked via reflection, string lookup, DI, or external cron/webhook.

CONSTRAINTS:
- Never recommend deleting an apparent orphan without listing dynamic-invocation verification checks first.
```

### 1.4 Implicit Convention & Framework Magic Decoder
**Inputs:** Base classes, middleware, decorators/annotations, ORM models, DI config, metaprogramming files.
```text
Decode all non-obvious control flow and "magic" behavior in {{FILES}}.

CHECK SPECIFICALLY FOR:
- Reflection, `eval`, `getattr`/dynamic property access, proxy objects, monkey-patching.
- Decorators/annotations/attributes that alter transactions, auth, caching, or retries.
- Naming-convention auto-wiring (ORM table mapping, controller routing, test/plugin discovery).
- Import-time execution (module-level code, static initializers, `__init__.py` side effects).

OUTPUT FORMAT:
Table: `[Mechanism | File:Line | Trigger Condition | Hidden Behavior Executed | Risk When Refactoring]`.
```

---

## Hidden State, Side-Effect & Dependency Audit Prompts

### 2.1 Global State & Shared Mutable Memory Audit
**Inputs:** Target module + imported helpers/singletons.
```text
Audit {{TARGET_MODULE}} and its transitive helpers for all non-local state.

CODE CONTEXT:
{{FILES}}

IDENTIFY EVERY INSTANCE OF:
1. Module-level / static mutable variables, caches, registries, and singletons.
2. Thread-local, async-context, or request-scoped globals read/written implicitly (not passed as parameters).
3. In-place mutation of caller-owned arguments (arrays, dicts, objects, buffers).
4. Hidden state stored in external stores masquerading as local state (session, Redis, temp files).

OUTPUT FORMAT:
For each finding:
- **Location**: `file:line`
- **State Identifier**: symbol name & scope
- **Access Mode**: `READ | WRITE | READ-MODIFY-WRITE`
- **Concurrency/Re-entrancy Hazard**: What breaks under parallel requests or repeated test runs?
- **Refactoring Precondition**: How this state must be encapsulated or passed explicitly before moving code.
```

### 2.2 Side-Effect & I/O Boundary Inventory
**Inputs:** Target function/class/module slated for refactoring.
```text
Inventory every side effect and non-deterministic dependency inside {{SYMBOL_OR_FILE}}.

CODE CONTEXT:
{{FILES}}

CLASSIFY EVERY OCCURRENCE INTO:
- **Persistence**: SQL/NoSQL reads & writes, ORM lazy loads, transaction commits/rollbacks.
- **Network/IPC**: HTTP/gRPC calls, message queues, emails, webhooks, DNS.
- **Filesystem/OS**: disk R/W, temp files, subprocesses, signals, stdout/stderr logging.
- **Environment/Time/Randomness**: `env` vars, system clock (`now()`, `time()`), UUIDs, PRNG, locale/timezone assumptions.

OUTPUT FORMAT:
1. **Purity Split**: List which functions/blocks are pure computation vs. impure I/O.
2. **Interleaving Map**: Highlight exact lines where pure business logic is interleaved with I/O or lazy ORM queries.
3. **Idempotency & Retry Safety**: Note which side effects are non-idempotent if a caller retries on failure.
```

### 2.3 Temporal Coupling & Initialization-Order Trap Finder
**Inputs:** Startup/bootstrap files, class constructors, lifecycle hooks, multi-step workflows.
```text
Detect temporal coupling and hidden ordering dependencies in {{FILES}}.

ANALYZE FOR:
1. Methods on an object that fail silently or corrupt data if called out of sequence (e.g., `init()` -> `configure()` -> `run()`).
2. Import-order dependencies where importing Module B before Module A fails or changes global config.
3. Database/cache read-after-write assumptions relying on eventual consistency or in-process caching.
4. Lifecycle hook dependencies (shutdown hooks, finalizers, signal handlers, connection pool warmups).

OUTPUT FORMAT:
- **Coupled Pair/Chain**: `[Step 1 (file:line) -> Step 2 (file:line)]`
- **Failure Mode if Reordered**: Exact exception, race condition, or silent data corruption.
- **Enforcement Status**: Currently enforced by types/compiler vs. undocumented convention.
```

### 2.4 Exception Swallowing & Silent Failure Audit
**Inputs:** Target module + error-handling utilities.
```text
Audit error handling and failure propagation in {{FILES}}.

FLAG EVERY INSTANCE OF:
- Bare/broad `catch`/`except` blocks that log-and-continue, return `null`/`None`/`false`/default values, or mask distinct error types.
- Lost stack traces or re-thrown generic exceptions stripping original cause/context.
- Resource leaks on error paths (unclosed files, connections, locks, transactions left open).
- Error codes, sentinel return values (`-1`, `""`, `{}`), or partial mutations committed before an exception is thrown.

OUTPUT FORMAT:
Table: `[File:Line | Swallowed/Altered Failure | State Left Dirty? | Callers Relying on Current Failure Behavior | Safe Handling Rule]`.
```

---

## Characterization Test Generation Before Editing

### 3.1 Pinning Test Matrix Specification
**Inputs:** Target function/endpoint + its callers/audit findings.
```text
Design a characterization (pinning) test matrix to lock down the CURRENT behavior of {{TARGET_SYMBOL}} before any refactoring.

CODE CONTEXT:
{{TARGET_CODE}}
CALLERS / USAGE SAMPLES:
{{CALLER_CONTEXT}}

RULES:
- Document what the code ACTUALLY does today, including quirks, bugs, coercive type conversions, and weird edge cases. Do NOT write tests for "ideal" behavior.

OUTPUT FORMAT:
Table of test cases:
`[Case ID | Category (Happy / Boundary / Null-Empty / Error / Legacy-Quirk) | Exact Inputs + Preconditions | Observed Output + Side Effects | Code Path Covered (file:line)]`

INCLUDE SPECIFIC CASES FOR:
- Null/undefined/empty inputs, zero/negative numbers, max lengths, Unicode/timezone boundaries.
- Every conditional branch and fallback return path.
- Exceptions vs. error-value returns.
```

### 3.2 Golden-Master / Approval Harness Builder
**Inputs:** Complex legacy module with tangled inputs/outputs, existing test framework details.
```text
Generate a zero-production-edit Golden-Master (Approval) test harness for {{TARGET_SYMBOL}}.

ENVIRONMENT:
- Language/Test Runner: {{LANG_AND_FRAMEWORK}}
- Target Code: {{TARGET_CODE}}
- Known Side Effects: {{SIDE_EFFECT_LIST}}

REQUIREMENTS:
1. Do NOT modify production code to make this compile or run.
2. Capture a deterministic composite snapshot of: return value, thrown exception type/message, mutated arguments, captured logs, and recorded mock/spy calls to external I/O.
3. Normalize non-deterministic fields (timestamps, UUIDs, memory addresses, map iteration order) only inside the snapshot serializer—document every field normalized.
4. Provide a parameterized test runner that sweeps a compact combinatorial input matrix (pairwise/boundary values) and writes/compares `.approved` artifacts.

OUTPUT:
- Complete, runnable test file.
- Short list of any external dependencies that still require in-memory fakes/containers to execute.
```

### 3.3 Minimal Test-Double & Boundary Isolation Strategy
**Inputs:** Target module + dependency list.
```text
Define the minimum viable test-double strategy to characterize {{TARGET_SYMBOL}} safely.

CODE CONTEXT:
{{TARGET_CODE}}

PRINCIPLES:
- Test real collaborators in-memory wherever fast and deterministic.
- Mock/stub ONLY true external boundaries (network, third-party APIs, clock, filesystem, non-local DB if in-memory DB is unavailable).
- Never mock internal private methods or pure helpers—mocking internals invalidates refactoring safety.

OUTPUT FORMAT:
1. **Boundary Table**: `[Dependency | Real vs. Fake/Stub/Spy | Justification | Setup Mechanism (monkeypatch/DI/HTTP mock/Docker)]`.
2. **Assertion Targets**: Exact state or boundary interactions to assert so tests survive internal structural rewrites.
3. **Anti-Patterns to Avoid**: Specific mocks in this module that would couple tests to implementation details.
```

### 3.4 Non-Determinism Quarantine for Flaky Legacy Tests
**Inputs:** Legacy code using clocks, randomness, async timers, env vars, or unordered collections.
```text
Identify and isolate all sources of test flakiness when writing characterization tests for {{TARGET_SYMBOL}}.

CODE CONTEXT:
{{TARGET_CODE}}

OUTPUT:
1. **Flakiness Sources**: Exact lines invoking clock, PRNG, UUIDs, sleeps/timeouts, thread scheduling, env vars, or hash-order iteration.
2. **Test Harness Fixtures**: Ready-to-paste setup/teardown code in {{TEST_FRAMEWORK}} to freeze time, seed PRNG, isolate env/temp dirs, and restore global state after each test (even on failure).
3. **Unfixable Without a Seam**: Any non-determinism (e.g., hard-coded `new Date()` inside a private static method) that requires a minimal seam extraction first, specifying the exact 1-line seam.
```

---

## Seam Extraction & Incremental Refactoring Plans

### 4.1 Feathers-Style Seam Identification
**Inputs:** Tightly coupled legacy file + desired change or testability goal.
```text
Identify refactoring seams in {{TARGET_FILE}} to isolate {{TARGET_LOGIC}} without breaking existing callers.

CODE CONTEXT:
{{TARGET_CODE}}

EVALUATE SEAM TYPES:
- **Parameterization / Extract-and-Override**: Passing collaborators or factory functions as optional parameters with legacy defaults.
- **Object / Interface Seam**: Introducing a thin interface/protocol around a concrete dependency.
- **Link / Module Seam**: Swapping imports or module-level bindings only at the composition root or test boundary.
- **Preprocessing / Wrapper Seam**: Wrapping an existing function before/after invocation.

OUTPUT FORMAT:
Rank top 3 candidate seams by `(Safety / Minimal Diff / Testability Gain)`:
- **Seam Location**: `file:line`
- **Seam Type**: type & exact mechanical edit
- **Enabling Point**: Where production vs. test implementations are selected
- **Risk Assessment**: What could break at runtime or import time?
- **Recommended First Edit**: Smallest behavior-preserving diff (<20 lines).
```

### 4.2 Incremental Strangler Fig / Branch-by-Abstraction Plan
**Inputs:** Legacy subsystem to replace, callers list, deployment/release constraints.
```text
Create a multi-step, zero-downtime refactoring plan to replace/extract {{LEGACY_COMPONENT}} using Branch-by-Abstraction or Strangler Fig.

CONTEXT:
- Legacy code: {{LEGACY_CODE}}
- Callers: {{CALLER_FILES}}
- Deployment constraints: {{CONSTRAINTS}}

REQUIREMENTS:
- Every step must be a standalone, shippable commit that keeps all existing tests green.
- No "big-bang" cutovers; support instant rollback via config/feature flag where behavior changes.

OUTPUT FORMAT (Ordered Phases 1..N):
For each phase:
1. **Goal & Exact Files Touched**
2. **Mechanical Steps** (e.g., introduce abstraction -> adapt legacy behind abstraction -> shadow-run/dual-read comparator -> flip flag -> delete legacy)
3. **Verification Gate** (which characterization/parity tests or production metrics must pass before proceeding)
4. **Rollback Trigger & Procedure** (how to revert safely in <5 minutes).
```

### 4.3 Sprout / Wrap Extraction for Urgent Changes
**Inputs:** Monolithic legacy function where a new feature or bugfix must be added safely.
```text
I need to add {{NEW_REQUIREMENT}} to the brittle legacy function {{LEGACY_FUNCTION}} without refactoring the whole function right now.

CODE CONTEXT:
{{LEGACY_CODE}}

CONSTRAINTS:
- Choose between **Sprout Function/Class**, **Wrap Function**, or **Decorate**. Justify why based on where the new logic executes relative to existing state mutations.
- New logic must be 100% unit-testable in isolation without bootstrapping the legacy monolith.
- Minimize lines touched inside {{LEGACY_FUNCTION}}.

OUTPUT:
1. **Chosen Pattern & Justification**
2. **New Isolated Unit**: Complete code for the sprouted/wrapped unit with explicit inputs/outputs and zero hidden globals.
3. **Legacy Integration Diff**: Exact minimal diff wiring the new unit into {{LEGACY_FUNCTION}}.
4. **Unit Tests**: Tests covering the new unit directly + 1 integration test proving the wiring.
```

### 4.4 Safe Dependency Inversion & Signature Migration
**Inputs:** Legacy class/module instantiating concrete dependencies internally + all known call sites.
```text
Plan a backward-compatible dependency inversion for {{TARGET_CLASS_OR_FUNC}} so dependencies can be injected without breaking existing callers.

CODE CONTEXT:
{{TARGET_CODE}}
KNOWN CALL SITES:
{{CALL_SITES}}

RULES:
- Use defaulting constructors, optional keyword args, or thin forwarding shims so existing callers remain untouched in Commit 1.
- Defer updating callers to explicit injection until Commit 2+.
- Preserve exact initialization timing (lazy vs. eager instantiation) so side effects don't shift to import/construction time unintentionally.

OUTPUT:
- **Commit 1 Diff (Backward-Compatible Seam)**
- **Commit 2+ Diff (Caller Migration Plan)**
- **Lifecycle Check**: Verify whether deferring/moving instantiation changes exception timing, connection pooling, or singleton lifetimes.
```

---

## Behavior-Preserving Diff & Regression Check Prompts

### 5.1 Semantic Equivalence & Edge-Case Parity Review
**Inputs:** `git diff` of refactoring + original file context.
```text
Review the following refactoring diff strictly for unintended behavior changes. Assume ANY subtle semantic drift is a bug unless explicitly noted.

INTENDED REFACTOR: {{STATED_GOAL}}
GIT DIFF:
{{GIT_DIFF}}
SURROUNDING CONTEXT (IF NEEDED):
{{CONTEXT}}

AUDIT CHECKLIST:
1. **Control-Flow & Short-Circuiting**: Did condition order, boolean short-circuiting (`&&`/`||`), or `switch` fallthrough change?
2. **Null/Falsy/Type Coercion**: Edge cases around `0`, `""`, `null`, `undefined`, `NaN`, empty collections, signedness, float rounding.
3. **Order of Side Effects**: Did logging, DB writes, events, or exceptions move relative to each other?
4. **Return & Exception Parity**: Same return types, mutation of caller-passed objects, exception classes, and error messages?
5. **Loop & Iteration Semantics**: Off-by-one bounds, `break`/`continue` scopes, mutating while iterating, dict/set ordering.

OUTPUT FORMAT:
- **Verdict**: `EQUIVALENT | DRIFT_DETECTED | UNVERIFIABLE_WITHOUT_MORE_CONTEXT`
- **Findings**: `[Severity (HIGH/MED/LOW) | Diff Line | Exact Behavioral Difference | Trigger Input | Fix]`.
```

### 5.2 Concurrency, Transaction & Resource Lifecycle Check
**Inputs:** `git diff` involving async code, locks, DB transactions, streams, or caches.
```text
Audit this refactoring diff for concurrency, transactional, and resource-management regressions.

GIT DIFF:
{{GIT_DIFF}}

CHECK SPECIFICALLY FOR:
1. **Transaction Scope Changes**: Did DB queries move outside/inside a transaction boundary, changing isolation, lock duration, or rollback behavior?
2. **Async/Await & Concurrency**: Sequential `await` changed to parallel (`Promise.all`/goroutines/threads) introducing race conditions, or vice versa introducing deadlocks/timeouts?
3. **Locking & Ordering**: Lock acquisition order changed (AB-BA deadlock risk) or lock held across blocking I/O?
4. **Resource Cleanup**: Connections, cursors, file handles, or temp files leaked on early return/exception paths?
5. **Closure / Loop-Variable Capture**: Stale closures or shared mutable state across concurrent tasks?

OUTPUT FORMAT:
For each risk found: `[Category | Diff Location | Failure Scenario Under Load | Required Safeguard]`. If none, explicitly list each of the 5 areas checked and why it remains safe.
```

### 5.3 Performance, N+1 Query & Allocation Drift Audit
**Inputs:** `git diff` touching data access, loops, serialization, or hot paths.
```text
Inspect this refactoring diff for hidden performance, query, or memory regressions.

GIT DIFF:
{{GIT_DIFF}}

CHECK FOR:
- Accidental N+1 queries (e.g., moving a bulk fetch inside a loop or triggering ORM lazy loading).
- Eager loading/materialization replacing lazy streams/generators (memory spikes on large payloads).
- O(n) lookups inside loops replacing O(1) hash/set lookups, or repeated regex/parser/client compilation.
- Extra deep copies, JSON serialize/deserialize cycles, or unbounded retries/allocations.

OUTPUT FORMAT:
- **Complexity Delta**: Before vs. After time/space/query complexity for modified hot paths.
- **Regression Risks**: Exact lines + input scale where degradation triggers.
- **Verification Benchmark/Query Check**: Specific EXPLAIN plan, query count assertion, or microbenchmark to run.
```

### 5.4 Pre-Merge Blast-Radius & Rollback Readiness Gate
**Inputs:** Full PR diff, test coverage summary, deployment/config changes.
```text
Perform a final pre-merge safety gate on this refactoring PR.

PR DIFF SUMMARY / FILES CHANGED:
{{PR_DIFF}}
TESTS RUN & COVERAGE:
{{TEST_RESULTS}}

VERIFY:
1. **Behavior-vs-Refactor Mixing**: Does the PR mix pure structural refactoring with bugfixes/feature changes? Flag any mixed hunks that should be split.
2. **Untested Modified Lines**: List every modified/moved branch not covered by characterization or unit tests.
3. **External Contract Compatibility**: Any changes to public APIs, serialized schemas, DB columns, queue payloads, log formats (if parsed by monitoring), or metrics/alert names?
4. **Rollback Safety**: Can this PR be reverted with `git revert` without breaking persisted data, cache entries, or forward-migrated schemas?

OUTPUT FORMAT:
- **Merge Gate**: `APPROVE | SPLIT_PR | ADD_TESTS_FIRST | BLOCK`
- **Blocking Gaps**: Bullet list of concrete gaps to close before merge.
- **Post-Deploy Smoke Checks**: Top 3 logs, metrics, or canary assertions to watch for the first 30 minutes after deploy.
```
