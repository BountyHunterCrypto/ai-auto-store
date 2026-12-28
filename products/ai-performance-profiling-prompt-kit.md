# AI Performance Profiling & Bottleneck Triage Prompt Kit (.md)


## Evidence-Packing Template (Traces, Metrics, Profiles & Baselines)

Prepend this block to any triage prompt so the assistant grounds hypotheses in observed telemetry instead of generic advice.

```markdown
### Incident Context
- Symptom: <latency regression | CPU spike | OOM/RSS growth | GC pause | blocked event loop | jank/LCP | bundle bloat>
- Endpoint / Route / Worker: <METHOD /path or component or job name>
- Environment: <runtime + exact version, framework + version, container CPU/RAM limits, replica count, DB engine + version>
- Trigger: <deploy SHA, traffic spike, feature flag, cron, dependency bump, unknown>
- SLO / Target vs Current: <e.g., p95 < 150ms vs 820ms; RSS < 512MB vs 1.9GB; LCP < 2.5s vs 5.1s>
- Reproducibility: <always | under concurrency >= N | cold start only | after uptime Xh | payload size >= Y>

### Baseline vs Degraded Metrics (same window length, annotate units & sample count)
| Metric | Baseline (<date/SHA>) | Degraded (<date/SHA>) | Delta |
|---|---|---|---|
| RPS / Throughput | | | |
| p50 / p95 / p99 / max | | | |
| Error rate / timeouts | | | |
| CPU % (user / sys / iowait / throttled) | | | |
| RSS / Heap used / Heap limit | | | |
| GC count / pause p95 / total pause % | | | |
| DB pool active / waiting / query p95 | | | |
| Event-loop lag p99 / Thread queue depth | | | |

### Trace / Span Waterfall (paste critical path spans only)
<trace_id | total_ms | span_name | parent | start_offset_ms | duration_ms | self_ms | tags (sql/status/rows/cache_hit)>

### Profile Excerpt (top 20-30 self + cumulative frames)
<tool: pprof | async-profiler | perf | py-spy | 0x | DevTools | source: folded stacks / JSON summary / text top>

### Relevant Code & Config
<paste exact hot path functions, DB schema/indexes, pool/GC/runtime flags, bundler config; omit unrelated boilerplate>

### Constraints & Missing Data
- Cannot change: <wire format, DB schema, SLA, runtime version, etc.>
- Ruled out already: <what you checked + evidence>
- Not yet captured: <missing traces/logs/profiles>
```

### Prompt: Evidence Audit & Missing-Signal Check

```text
Review the packed evidence above before proposing any code optimizations.
1. List every claim or assumption that cannot be proven from the supplied data.
2. Flag unit mismatches, survivorship bias, cold-start pollution, or misaligned baseline/degraded windows.
3. Identify the top 3 highest-signal missing artifacts (exact tool + CLI command/flag + duration/sample rate) needed to falsify competing root-cause hypotheses.
4. State whether current evidence is sufficient to isolate the bottleneck tier (client / network / app CPU / runtime scheduling / lock / DB / external I/O) and assign a confidence score (0-100%).
Do not suggest code edits yet.
```

---

## p95/p99 Latency Regression & Slow-Endpoint Triage Prompts

### Prompt: Tail-Latency Decomposition (p50 vs p95 vs p99)

```text
Using the attached Evidence-Packing block, diagnose why tail latency (p95/p99) regressed relative to p50.
Output:
1. Latency shape classification: uniform shift (all percentiles up), tail-only fan-out (p50 flat, p99 spiked), bimodal (cache miss/GC/retry/cold path), or queuing collapse (knee in RPS-vs-latency). Cite the exact numbers proving it.
2. Span budget table: rank the top 5 spans/operations by (a) total contribution to p99 wall time and (b) variance between p50 and p99. Separate self-time from child wait time and flag sequential waterfalls that can run concurrently.
3. Top 3 ranked root-cause hypotheses (e.g., N+1 queries, unindexed filter, lock/pool queueing, retry storm, synchronous I/O, payload serialization bloat, GC safepoint overlap). For each: supporting evidence, disconfirming evidence, and one minimal experiment to falsify it.
4. First 2 read-only diagnostics to run right now (exact commands, SQL EXPLAIN ANALYZE queries, or log filters).
```

### Prompt: SQL / ORM Query Path & N+1 Triage

```text
Analyze these slow-endpoint traces, ORM queries, and PostgreSQL/MySQL EXPLAIN (ANALYZE, BUFFERS) plans.
<paste trace spans + generated SQL + EXPLAIN ANALYZE + table row counts + existing indexes>

Perform:
1. Query amplification count: total queries per request, repeated query shapes (N+1), and redundant round trips (including implicit lazy loads or auth/session lookups).
2. Plan bottleneck audit: flag Seq Scans on large tables, Nested Loop joins with bad row estimates (planned vs actual mismatch > 5x), external disk sorts/temp spills, high shared-read vs shared-hit ratio, lock waits, and non-SARGable predicates blocking index usage.
3. Rank fixes by expected p95 ms saved vs blast radius: query rewrite / eager load / batching / covering or partial index / keyset pagination / read-through cache.
4. Include exact SQL/index DDL (with CONCURRENTLY / online lock-safety notes) and ORM patch. Quantify write-amplification and index memory cost.
```

### Prompt: Diff-Scoped Latency Regression Bisect

```text
A latency regression appeared between baseline <SHA_A> and degraded <SHA_B>.
Endpoint metrics: <paste delta>
Git diff (or suspect commits): <paste `git diff SHA_A..SHA_B --stat` and relevant hunks>

Task:
1. Inspect every changed hunk for hidden latency multipliers: O(n^2) loops, per-item await/RPC/query inside loops, regex backtracking, deep cloning, JSON serialize/deserialize of larger payloads, disabled memoization/caching, stricter validation, added sync logging, or pool/timeout config drift.
2. Score each suspect hunk: Likelihood (High/Med/Low), Latency Impact (p50 vs p99), Exact mechanism, and Minimum reproduction input.
3. Give a 1-step confirmation test per top 2 suspects (e.g., flag toggle, A/B replay, targeted log timing) before reverting or rewriting.
```

---

## CPU Profile, Flamegraph & Hot-Path Analysis Prompts

### Prompt: Folded-Stack / `pprof` / `async-profiler` Hot-Path Audit

```text
Analyze this CPU profile excerpt (wall vs CPU time specified below).
Tool & mode: <pprof cpu | async-profiler cpu/wall/alloc | py-spy | perf script | 0x | DevTools CPU>
Sampling rate / duration: <e.g., 100Hz / 30s under 400 RPS>
<paste top flat/cum rows or folded stack lines>

Rules:
- Distinguish self (flat) time from cumulative time. Do not blame entrypoints or frameworks solely for high cumulative %.
- Explicitly account for native/C-ext, syscall/futex, GC/runtime, and idle/epoll frames before blaming application code.

Output:
1. Top 5 true hot leaf functions (self %) and the exact caller chain responsible for >60% of each.
2. Classify each hotspot: algorithmic complexity | unnecessary allocation/GC churn | serialization/parsing (JSON, protobuf, regex, UTF-8) | crypto/hashing/compression | reflection/dynamic dispatch | lock spinning | syscall overhead.
3. Estimate the theoretical ceiling gain for optimizing each hotspot (Amdahl's Law: if X% self is cut in half, overall CPU drops by X/2%).
4. Provide minimal code changes for the top 2 hotspots only, preserving exact semantics and edge cases.
```

### Prompt: Differential Flamegraph (Baseline vs Regressed)

```text
Compare these two CPU profiles captured at equivalent load (<RPS_A> vs <RPS_B>, same instance size).
Baseline top frames / folded stacks: <paste>
Degraded top frames / folded stacks: <paste>

Task:
1. Compute the normalized delta (samples per 1,000 requests or % shift) for frames that grew the most. Ignore frames that moved < 1% unless they correlate with a tail spike.
2. Separate "same work done slower" (cache locality, contention, GC overhead, thermal/CPU throttling) from "more work done per request" (extra calls, larger inputs, disabled fast path).
3. Identify any newly appearing frames and map them to likely dependencies, middleware, or runtime flags.
4. Recommend one targeted follow-up profile (e.g., `-alloc_space`, hardware cache-miss perf counters, `--wall`, or mutex profile) to validate the top hypothesis.
```

### Prompt: Inner-Loop Algorithmic & Allocation Optimization

```text
Here is a verified hot function consuming <X>% of total CPU time (confirmed by profile above).
Call frequency: <N calls/req * RPS>
Typical / p99 input sizes: <e.g., median 40 items, p99 8,000 items>
Code:
<paste exact function + types/structs>

Optimize without changing observable behavior:
1. State current time & space complexity, hidden allocations, boxing/interface conversions, bounds checks, and redundant copies/hashing/sorting.
2. List 3 concrete optimization tiers: (a) low-risk micro-cleanup (pre-allocation, hoisting, fast-path guard), (b) data-structure/algorithm swap, (c) structural redesign (streaming, batching, caching, zero-copy).
3. Supply the patched code for tier (a) and (b) separately. Call out every subtle behavioral risk (key ordering, Unicode handling, float precision, integer overflow, mutability).
```

---

## Memory Leak, Heap Snapshot & GC Pause Investigation Prompts

### Prompt: Heap Snapshot Retainer Diff (JS/V8, JVM, Go, .NET, Python)

```text
Investigate suspected memory leak using this 3-snapshot heap delta (T0 post-warmup, T1 +X min, T2 +2X min, each taken after forced GC).
Runtime & flags: <e.g., Node 20 --max-old-space-size=1024 | JVM 21 G1GC -Xmx4g | Go 1.22 GOMEMLIMIT=2GiB | Python 3.12>
Container RSS vs Heap live size: <paste T0/T1/T2 values>
Snapshot diff / Dominator tree / Retainer paths: <paste top constructors/types by delta bytes + shallow vs retained size + top GC root retainer chains>

Output:
1. Classify growth pattern: steady monotonic leak | bounded high-water mark/cache | fragmentation / off-heap native leak (RSS growing while managed heap stays flat) | transient spike retention.
2. For the top 3 growing types, trace the exact GC root retainer path to the application object holding the reference (e.g., closure capture, static Map/LRU without eviction, event listener, timer/interval, global registry, unclosed stream/cursor, ThreadLocal, goroutine stack).
3. Flag any mismatch between RSS growth and managed heap growth (Buffers, mmap, glibc arena fragmentation, CGO/JNI, PyTorch/NumPy tensors, direct byte buffers).
4. Provide exact fix + deterministic reproduction test (loop N requests -> force GC -> assert retained count/bytes stays bounded within tolerance).
```

### Prompt: GC Pause & Allocation-Rate Pressure Analysis

```text
Analyze these GC logs / allocation profiles causing latency spikes or high CPU overhead.
Runtime + GC config: <paste exact flags>
GC log summary / pause distribution: <paste pauses, promotion rate, tenured occupancy before/after GC, allocation rate MB/s, safepoint/time-to-safepoint>
Top allocators (`alloc_space`/`alloc_objects`, JFR TLAB, V8 Allocation Timeline): <paste>

Diagnose:
1. Primary GC bottleneck: excessive young-gen allocation rate | premature tenuring / survivor overflow | full GC / stop-the-world fallback / concurrent mark failure | metaspace/code-cache pressure | large/humongous object fragmentation | noisy-neighbor CPU throttling stretching safepoints.
2. Show the link between specific GC pause timestamps and p99 endpoint spikes (if timestamps provided).
3. Recommend fixes in strict priority order: (1) reduce allocation churn in top 3 allocator frames (code change), (2) fix sizing/container memory limits, (3) GC flag tuning (last resort). State exact trade-off (throughput vs pause p99 vs RSS headroom) for every flag suggested.
```

### Prompt: Leak Isolation in Source Code (Static Audit of Hot Path)

```text
Audit the attached module for unbounded retention or leaked native/runtime resources.
Module lifetime: <singleton service | per-request handler | worker job | React component>
Code: <paste>

Check systematically for:
- Unbounded caches/maps/lists (missing TTL, LRU cap, WeakMap/WeakRef, or key cardinality bound).
- Registered listeners, observers, AbortControllers, intervals, or pub/sub hooks lacking symmetrical teardown on error/abort/unmount.
- Promises/futures/tasks/goroutines/channels blocked forever or accumulating references via closures capturing large request/response objects.
- Unclosed DB connections, cursors, file descriptors, HTTP response bodies, streams, or WASM/native handles on early-return/exception paths.
Return only concrete findings with exact line references, retention mechanism, leak rate estimate per N calls, and minimal patch.
```

---

## Event-Loop Blocking, Thread Pool & Lock Contention Prompts

### Prompt: Node.js / asyncio / Single-Threaded Event-Loop Lag Triage

```text
Diagnose event-loop blocking using these lag metrics, active handles, and traces/profiles.
Event-loop lag (p50/p95/p99/max): <paste>
CPU % vs Lag correlation: <e.g., 1 core pinned at 100% while others idle; or low CPU with high lag>
Blocking stack / Clinic.js / py-spy / UV threadpool config: <paste>
Code around lag spikes: <paste>

Task:
1. Classify the stall cause: synchronous CPU work on main thread (JSON.parse/stringify large payload, regex catastrophic backtracking, crypto/zlib sync, sorting/transforming large arrays, SSR rendering) | synchronous FS/child_process/C-addon I/O | microtask queue starvation (`Promise.resolve` loop / `nextTick` recursion) | libuv threadpool exhaustion (`UV_THREADPOOL_SIZE` saturated by dns/crypto/fs) | GC pause.
2. Calculate the exact queueing blast radius: if one request blocks the loop for X ms at R RPS, how many concurrent requests miss their SLO?
3. Provide the smallest safe mitigation (chunked yielding, worker thread/process pool, streaming parser, async/native non-blocking API, raising threadpool size only if I/O-bound, backpressure/timeouts) with concrete trade-offs.
```

### Prompt: Thread Pool Saturation, Executor Starvation & Async Deadlock

```text
Analyze these thread dumps / coroutine dumps / runtime metrics (goroutine dump, JVM jstack, .NET ThreadPool, Python asyncio tasks, Tokio metrics).
Pool config: <min/max threads, queue type & capacity, reject policy, DB/HTTP pool sizes>
Dump / stack histogram (grouped by state + top frame): <paste>

Perform:
1. Group threads/tasks by state (RUNNABLE, WAITING, TIMED_WAITING, BLOCKED, parked) and report the top wait sites and counts.
2. Apply Little's Law (`concurrency = RPS * mean_latency`) against pool size to identify which pool saturates first (app workers, DB pool, downstream HTTP client pool, blocking-IO pool).
3. Detect cascading failure patterns: thread-pool starvation where caller and callee share the same pool, missing connect/read timeouts, unbounded queues causing memory buildup + stale-request timeouts, or lock-holder sleeping on network I/O.
4. Recommend concrete pool bounds, bulkhead separation, timeout hierarchy (client > gateway > handler > downstream > DB), and shed-load policy.
```

### Prompt: Mutex, Lock & Database Row-Contention Analysis

```text
Diagnose contention using this mutex/block profile, lock wait graph, or DB `pg_locks`/InnoDB deadlock output.
Profile / lock wait telemetry: <paste holder stacks, waiter stacks, lock wait time vs hold time, contention counts>
Relevant critical-section code / SQL transactions: <paste>

Output:
1. Name the hottest lock/resource (mutex, RWLock, GIL, synchronized block, DB row/gap/advisory lock, Redis hot key). Report hold time, wait time, and fan-in concurrency.
2. Identify anti-patterns: I/O or allocation inside lock, coarse global lock protecting unrelated keys, lock-ordering inversion (deadlock risk), read-heavy workload using exclusive lock, long transactions holding row locks across external calls.
3. Propose 2 ranked remedies: (a) narrow critical section / reorder work / reduce transaction duration, (b) structural redesign (sharding/striping, lock-free atomic/CAS, immutable snapshot swap, optimistic concurrency, `SKIP LOCKED`, singleflight deduplication). Include race-condition / consistency caveats.
```

---

## Frontend Rendering, Re-Render Storm & Bundle Bloat Prompts

### Prompt: Core Web Vitals & Chrome DevTools Main-Thread Trace

```text
Analyze this Chrome DevTools Performance trace summary / Lighthouse JSON / Web Vitals breakdown.
Target route & device profile: <mobile 4x CPU throttle / desktop, network profile, SSR/CSR/RSC>
Metrics: <LCP, INP, CLS, TTFB, FCP, TBT, Long Tasks count & max ms>
Main-thread breakdown / bottom-up timings / LCP element + discovery chain: <paste>

Task:
1. Identify the exact bottleneck phase for each failing vital:
   - LCP: TTFB vs resource load delay vs resource load time vs element render delay.
   - INP: input delay (main-thread blocked) vs processing duration (JS handlers) vs presentation delay (style/layout/paint/composite).
   - CLS: exact shifting elements and missing reservations.
2. Flag forced synchronous layouts/reflows (layout thrashing), oversized images/unpreloaded hero resources, third-party scripts blocking main thread, and expensive CSS selectors/blur/shadow animations triggering repaint instead of composite.
3. Return the top 3 highest-ROI fixes with estimated ms saved, exact file/markup/JS patch, and verification metric.
```

### Prompt: React / Vue / SPA Re-Render Storm Triage

```text
Diagnose unnecessary re-renders and UI jank from this profiler flamegraph (React DevTools / Vue DevTools / Why-Did-You-Render) and component tree.
Interaction triggering jank: <e.g., typing in filter input, scrolling 1,000-row table, websocket tick every 200ms>
Profiler commit summary (render counts, ms, "why did this render"): <paste>
Relevant component / state / context code: <paste>

Output:
1. Trace the render cascade: exact state/context/store update -> intermediate wrappers -> expensive leaf subtrees re-rendering unnecessarily.
2. Flag root causes: unstable object/array/callback identities defeating memoization, overly broad Context/global store subscriptions, derived state computed eagerly on every render, missing list virtualization/key stability, or high-frequency updates not throttled/deferred (`startTransition`, `useDeferredValue`, debouncing).
3. Recommend fixes in order of architectural cleanliness (state colocation / splitting Context / selector subscription / virtualization FIRST; `memo`/`useMemo`/`useCallback` ONLY where profiling proves identity stability fixes a measurable bottleneck). Provide exact patched code.
```

### Prompt: Bundle Bloat, Tree-Shaking & Code-Splitting Audit

```text
Audit this bundle analyzer report (webpack-bundle-analyzer / rollup-plugin-visualizer / @next/bundle-analyzer / source-map-explorer / esbuild metafile).
Entry route JS budget vs actual: <gzip & brotli KB, parsed JS KB>
Top chunks & biggest modules: <paste>
Build config & package.json dependencies: <paste>

Perform:
1. Rank top 5 bloat contributors by (parsed KB, transferred gzip/brotli KB, parse/compile impact on mobile CPU).
2. Classify each: duplicate dependency versions | broken tree-shaking (barrel imports, CJS package, `sideEffects: false` missing, namespace `import *`) | oversized utility library replaceable with native/leaner alternative (e.g., moment, lodash full, full icon packs, polyfills for modern targets) | eager-loaded below-the-fold/modal/admin code | leaked server-only SDK in client bundle.
3. Provide exact remediation plan (import rewrite, dynamic `import()`, chunk split config, browserslist adjustment, dependency swap) with estimated KB removed per step and any SSR/hydration/preload caveats.
```

---

## Load-Test Output (k6, wrk, ab) Bottleneck Synthesis Prompts

### Prompt: k6 / wrk / ab Saturation-Curve & Knee Analysis

```text
Synthesize these multi-stage load-test results (concurrency/VUs stepped across runs).
Test setup: <tool (k6/wrk/ab/vegeta/locust), generator host CPU/network, target topology & limits, payload size, think time, cache warm-up state>
Raw stage summaries: <paste exact stdout/JSON metrics per VU/RPS stage alongside server CPU/RAM/DB/error metrics>

Output:
1. Test-validity audit FIRST: check for coordinated omission (`ab`/closed-loop vs open-loop), load-generator saturation, ephemeral port exhaustion, DNS caching artifacts, keep-alive misconfig, missing warm-up, or synthetic cache-hit bias (repeating 1 ID). Flag invalid conclusions explicitly.
2. Capacity curve: identify (a) linear scaling zone, (b) throughput saturation knee (exact RPS/VU where latency bends sharply while RPS flattens), and (c) collapse/error cliff. Compare actual peak RPS to theoretical limit implied by saturated resource.
3. Identify the first limiting resource at the knee (CPU, DB pool, downstream limit, NIC bandwidth, memory/GC, lock, event loop). Cite exact cross-metric correlation.
4. State safe operating ceiling (e.g., 60-70% of knee RPS with headroom for N+1 node failure) and next test scenario to run.
```

### Prompt: Compare Two Load-Test Runs (A/B Capacity Regression)

```text
Compare Load Test A (baseline) vs Load Test B (candidate) for statistically and operationally meaningful differences.
Environment parity differences (note any): <instance type, replica count, DB seed size, region, noise>
Run A summary: <paste k6/wrk/ab output>
Run B summary: <paste k6/wrk/ab output>

Task:
1. Build a delta table across RPS, p50, p90, p95, p99, p99.9, max, timeout/5xx rate, bytes/sec, and resource efficiency (CPU-ms per request, RAM per active VU).
2. Classify each delta: meaningful improvement/regression | noise within run-to-run variance | trade-off (e.g., higher throughput at worse p99). Note if sample count or duration is too short for p99 stability.
3. Verdict: PASS / FAIL / INCONCLUSIVE against target SLO `<paste SLO>`. List exact follow-up run if inconclusive.
```

### Prompt: Realistic k6 Script Generator from Production Traffic Shape

```text
Generate a production-realistic k6 load-test script (JS) based on this traffic distribution.
Endpoint mix & weights: <e.g., 70% GET /feed, 20% GET /item/:id (Zipf hot keys), 8% POST /like, 2% POST /search>
Target baseline RPS, ramp/peak RPS, hold duration, auth flow, realistic payload variance: <paste>
SLO thresholds: <e.g., p95 < 200ms, p99 < 500ms, errors < 0.1%>

Requirements:
- Use open-loop executor (`ramping-arrival-rate`) to avoid coordinated omission; set sensible `preAllocatedVUs` and `maxVUs`.
- Include per-endpoint custom tags + `thresholds` so CI fails per route, not only globally.
- Vary IDs/query terms with realistic hot-key skew (not a single cached key).
- Include strict request timeouts, graceful abort guard if error rate exceeds X%, and brief CLI command to run with JSON/summary export.
```

---

## Microbenchmark Design & Before/After Verification Prompts

### Prompt: Sound Microbenchmark & Anti-Pitfall Review

```text
Review or write a microbenchmark for the target function below.
Language & harness: <Go testing.B | Rust criterion | JVM JMH | JS Benchmark.js/mitata/tinybench | Python pytest-benchmark/timeit>
Code under test: <paste baseline + candidate>
Expected production input distribution (sizes, hit rates, cold/warm cache): <paste>

Ensure the benchmark eliminates distortion:
1. Dead-code elimination / constant folding (sink return value / blackhole).
2. Insufficient warmup (JIT/branch predictor/tiering/CPU frequency scaling/lazy init).
3. Allocation/GC pollution (report allocs/op and bytes/op alongside ns/op).
4. Unrealistic input shape (add small, median, p99, worst-case/adversarial inputs).
5. Setup cost leaking into timed loop, timer granularity noise, and thermal throttling.
Output runnable benchmark code + exact CLI invocation + interpretation thresholds (minimum % delta to count as real given variance).
```

### Prompt: Before/After Verification & Proof-of-Fix Verdict

```text
Evaluate whether this optimization actually solved the bottleneck without causing regressions.
Original symptom & SLO target: <paste>
Exact change made: <paste diff>
Before evidence (benchmark + profile + load test/prod canary): <paste>
After evidence (same methodology/window): <paste>

Task:
1. Verify apples-to-apples methodology (identical input distribution, hardware, concurrency, warm-up, cache state, and sample size). Flag every apples-to-oranges discrepancy.
2. Check side-effect metrics: did optimizing endpoint X regress endpoint Y, CPU %, GC rate, RSS, DB IOPS, write latency, or error rate?
3. Check whether the hotspot actually disappeared/shrank in the new profile (or just shifted to the next bottleneck, Amdahl check).
4. Deliver a crisp verdict: VERIFIED_FIX | PARTIAL_FIX (state remaining ceiling) | FALSE_WIN (benchmark only, not end-to-end) | REGRESSION | NEEDS_EVIDENCE.
```

---

## Optimization Trade-Off, Risk & Rollout Review Prompts

### Prompt: Optimization Trade-Off Matrix (Pre-Implementation Gate)

```text
Compare these candidate optimizations for our confirmed bottleneck before we write code.
Bottleneck & current impact: <paste metric + SLO gap>
Candidate options: <list 2-4 options: e.g., in-memory cache, Redis cache, DB covering index, async queue, rewrite in worker, payload slimming>
System constraints: <consistency requirement, team familiarity, infra budget, deploy velocity>

Generate a concise decision matrix scoring each option on:
- Expected gain (p95/p99, CPU, RSS, cost) & confidence
- Implementation & maintenance complexity
- Correctness / staleness / data-loss / cache-stampede risks
- Blast radius & new failure modes (e.g., thundering herd, cold-cache outage, write amplification, memory cap)
- Reversibility (feature flag / instant rollback / irreversible migration)
End with ONE recommended option, explicit "what NOT to do yet", and exact metric that would trigger moving to the next option.
```

### Prompt: Caching, Batching & Async Offload Safety Review

```text
Audit this proposed performance optimization diff for subtle production failure modes.
Diff: <paste>
Pattern used: <caching | request coalescing/singleflight | batching | async queue | connection/object pooling | timeout/retry change | parallelism>
Traffic profile at peak & cold start: <paste>

Check specifically for:
- Cache bugs: key collision across tenants/auth scopes/locales, negative-caching errors, stale-while-revalidate leaks, stampede/thundering herd on TTL expiry, unbounded cardinality OOM, inconsistent invalidation order.
- Batching/parallelism bugs: head-of-line blocking, partial failure handling, unbounded concurrency amplifying downstream outages, lost ordering guarantees.
- Pooling/reuse bugs: leaked dirty state across requests (tenant data bleed), stale closed connections, thread-safety/data races.
- Async offload bugs: silent message drop on crash, missing idempotency key, backpressure OOM, altered API contract.
List only real risks in the supplied diff with severity (Sev1-Sev3), trigger scenario, and minimal guard patch.
```

### Prompt: Staged Rollout, Guardrail Alerts & Rollback Plan

```text
Draft a low-risk rollout plan for this performance change.
Change summary & risk areas: <paste>
Current SLOs & observability stack: <Prometheus/Datadog/OTel/Sentry/Grafana>

Output strictly as a checklist covering:
1. Pre-merge gates: required unit/equivalence tests (shadow compare old vs new output if applicable), benchmark threshold, migration/lock-safety check.
2. Progressive rollout stages: shadow/dark-launch -> canary 1-5% -> 25% -> 100%, with minimum soak duration and exact traffic condition (must include peak or cold-start window).
3. Abort / auto-rollback thresholds (metric, comparison vs baseline, duration window) covering latency p95/p99, error rate, CPU/RSS, GC pause, downstream saturation, and correctness/mismatch counters.
4. Rollback execution: exact toggle/revert command, cache-flush or schema considerations, and post-rollback verification query.
```
