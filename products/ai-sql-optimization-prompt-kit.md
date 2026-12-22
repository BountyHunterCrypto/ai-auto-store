# AI SQL Query Optimization & Indexing Prompt Kit (.md)


## Context Block & Redacted Schema Template

Paste this block at the start of every session before any query or plan prompt. Fill every field; write `UNKNOWN` rather than guessing.

```markdown
### Environment Context
- **Engine & exact version**: [e.g., PostgreSQL 16.4 | MySQL 8.0.36 (InnoDB) | SQL Server 2022 | SQLite 3.45]
- **Hosting & resources**: [e.g., AWS RDS db.r6g.large, 2 vCPU, 16 GB RAM, gp3 3000 IOPS]
- **Relevant tuning knobs**:
  - PG: `shared_buffers`, `work_mem`, `effective_cache_size`, `random_page_cost`, `max_parallel_workers_per_gather`
  - MySQL: `innodb_buffer_pool_size`, `sort_buffer_size`, `tmp_table_size`, `optimizer_switch`
  - MSSQL: `MAXDOP`, cost threshold for parallelism, compatibility level
- **Workload profile**: [read/write ratio, peak QPS/TPS, OLTP vs HTAP vs batch]
- **Current vs target SLA**: [e.g., p95 1,400ms -> < 50ms; p99 < 150ms]
- **Call frequency & lock sensitivity**: [e.g., 250 RPS, runs inside checkout transaction, table sees 800 inserts/s + 200 updates/s]
- **Replication / failover constraints**: [e.g., 2 read replicas, strict lag ceiling < 500ms, Aurora/BDR/logical replication]

### Table Cardinality & Distribution
- `[table_a]`: ~[N] rows, [X] GB data / [Y] GB indexes, growth [Z] rows/day, bloat/fragmentation [%]
  - Hot skew columns: e.g., `status` (`active`: 4%, `archived`: 94%, `pending`: 2%), `tenant_id` (top 3 tenants = 60% of rows)
  - Soft-delete ratio: e.g., `deleted_at IS NULL` = 98% of rows
- `[table_b]`: ~[N] rows, ...

### Redacted Schema (DDL + Existing Indexes + Constraints)
```sql
-- Strip comments/internal names only if required. Keep exact types, NULLability,
-- collations, defaults, PKs, FKs, CHECKs, partitioning keys, and ALL existing indexes.
CREATE TABLE orders (
    id          bigint PRIMARY KEY,
    tenant_id   bigint NOT NULL,
    customer_id bigint NOT NULL,
    status      varchar(24) NOT NULL,
    total_cents integer NOT NULL,
    created_at  timestamptz NOT NULL,
    deleted_at  timestamptz NULL
);
CREATE INDEX idx_orders_tenant ON orders (tenant_id);
CREATE INDEX idx_orders_status ON orders (status);
-- Add FK-target table DDLs referenced by the query
```

### Query Under Investigation
- **Parameterization**: Keep exact bind types (`$1::bigint`, `?`). Replace literal PII/IDs with synthetic literals matching real selectivity (do NOT swap a skewed high-cardinality value for a rare value).
- **Transaction context**: [standalone read | inside `BEGIN..COMMIT` | isolation level `READ COMMITTED` / `REPEATABLE READ` / `SERIALIZABLE`]

```sql
-- Paste exact query here (including ORM-generated aliases/casts)
```

### Execution Plan / Telemetry
- **Command used**:
  - PG: `EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)` (add `WAL` for writes)
  - MySQL 8+: `EXPLAIN ANALYZE` + `SHOW WARNINGS` after `EXPLAIN` (to see rewritten SQL)
  - MSSQL: Actual Execution Plan XML/text + `SET STATISTICS IO, TIME ON`
- **Stats freshness**: [last `ANALYZE`/`VACUUM` / `UPDATE STATISTICS` timestamp + `pg_stat_user_tables` `n_mod_since_analyze`]
```text
-- Paste verbatim execution plan here (no truncation)
```
```

---

## EXPLAIN ANALYZE Bottleneck Diagnosis Prompt

```markdown
Using the Environment Context, Redacted Schema, Query, and Execution Plan above, perform a strict, evidence-backed bottleneck diagnosis.

Rules:
- Base every claim on specific plan node names, actual timings, row counts, and buffer/IO stats from the pasted plan. Quote the exact node lines.
- Do not suggest indexes or rewrites yet except as one-line hypotheses linked to verified bottlenecks.
- If the plan is incomplete (missing `BUFFERS`, estimated-only `EXPLAIN`, truncated nodes, or missing schema stats), list the exact missing diagnostic command(s) first before analyzing.

Audit Checklist (evaluate every item against the plan):
1. **Time & IO attribution**: Isolate exclusive (self) time per node vs cumulative subtree time. Rank the top 3 nodes by exclusive time and by buffer/disk I/O (`shared read`, `temp read/written`, physical reads, `rows` x `loops`).
2. **Cardinality misestimates**: Flag every node where `actual rows` diverges from `estimated rows` by >= 5x (or flips join/scan choice). Specify likely cause: stale stats, cross-column correlation (suggest extended stats e.g., `CREATE STATISTICS`), non-sargable predicate, skewed tenant/status, parameter sniffing / generic prepared-statement plan, or `LIMIT` early-stop distortion.
3. **Access method & filter waste**: Report `Rows Removed by Filter` / `Index Filter` vs rows returned. Distinguish index scan condition vs post-heap recheck / filter. Flag unnecessary heap fetches (`Heap Fetches` on Index-Only Scan -> visibility map / autovacuum issue).
4. **Join strategy & multiplication**: Check `Nested Loop` outer rows x inner loops, `Hash Join` batches > 1 (memory spill to disk) or skewed hash buckets, `Merge Join` sort overhead, and row explosion (actual output > either input unexpectedly).
5. **Sort, Aggregate & Materialize spills**: Identify external disk sorts, `temp` files, `SubPlan` / `InitPlan` re-execution loops, `Materialize`, or `CTE Scan` boundaries. Note whether `LIMIT` forced a full sort before slicing (`Top-N heapsort` vs `external merge Disk`).
6. **Concurrency / Cache distortion**: Note cold vs warm cache ratio (`shared hit` vs `shared read`), parallel worker imbalance (`loops` skewed across workers), JIT compilation overhead (PG), or hidden trigger/FK cascade costs on DML.

Output Format:
1. **Executive Summary**: Single sentence naming the dominant bottleneck, share of total execution time (%), and primary metric proving it.
2. **Node Hotspot Table**: `| Node | Est vs Actual Rows | Loops | Exclusive ms | % Total | Buffers (Hit/Read/Temp) | Defect |`
3. **Root Causes (max 3)**: Ranked by latency impact, citing exact plan lines and engine mechanics.
4. **Verification Commands**: Exact read-only SQL diagnostics to confirm causes (e.g., `pg_stats` correlation/n_distinct/mcv, `pg_stat_user_tables`, `SHOW INDEX`, `EXPLAIN (ANALYZE, BUFFERS)` with alternate skewed parameter).
```

---

## Query Rewrite & Anti-Pattern Elimination Prompt

```markdown
Rewrite the query from the Context Block to eliminate optimizer-blocking anti-patterns while guaranteeing 100% semantic equivalence for the exact engine/version listed.

Check and address every applicable anti-pattern:
1. **Non-sargable predicates**: Functions/expressions/casts on indexed columns (`DATE(col) = ...`, `LOWER(col)`, `col + 0`, `COALESCE(col, '') = ...`, `LIKE '%term'`, JSON path extraction without functional/GIN index). Rewrite to range predicates (`>= ... AND < ...`) or matching expression targets.
2. **Implicit type & collation coercions**: Comparing `varchar` vs `int`, `timestamptz` vs `timestamp`/`date`, `uuid` vs `text`, mismatched charsets/collations (`utf8mb4_0900_ai_ci` vs `utf8mb4_unicode_ci`), or ORM parameter typing mismatches causing index bypass.
3. **Logical traps & unoptimized predicates**:
   - `OR` across different columns/tables blocking single index scans (evaluate `UNION ALL` with disjoint guard vs bitmap/index merge).
   - `NOT IN (subquery)` (flag NULL-semantics bug returning 0 rows if subquery emits NULL) -> `NOT EXISTS` or anti-`LEFT JOIN ... WHERE right.id IS NULL`.
   - `IN (large static list)` -> `= ANY($1::type[])` (PG) / temp table / values CTE join (verify planner limits).
   - Correlated scalar subqueries in `SELECT` or `WHERE` -> `JOIN`, `LATERAL` (PG/MySQL 8+), `CROSS/OUTER APPLY` (MSSQL), or window aggregate.
4. **Pagination & sorting waste**: Deep `OFFSET N` scans -> keyset (cursor/seek) pagination with deterministic unique tiebreaker column(s) (`(created_at, id) < ($1, $2)`). Include explicit tiebreaker ordering and note API contract change required.
5. **Over-fetching & join bloat**: `SELECT *` breaking covering scans, `DISTINCT` / `GROUP BY` masking missing join predicates or 1:N fan-out (rewrite with `EXISTS` semi-join where child columns are unneeded), redundant `LEFT JOIN` to unique/unused tables, filtering a `LEFT JOIN` table in `WHERE` (accidental inner join).
6. **Aggregation & window traps**: Filtering computed aggregates in outer query instead of `HAVING` / `FILTER (WHERE ...)`; running window functions before filtering non-window predicates; multiple passes over the same table that can collapse into conditional aggregation (`COUNT(*) FILTER (WHERE ...)` or `SUM(CASE WHEN ... END)`).
7. **CTE & temp-set behavior**: Unnecessary `CTE` materialization (PG <12, explicit `MATERIALIZED`, MySQL derived table materialization, MSSQL non-persisted CTEs evaluated multiple times). Inline or explicitly toggle `NOT MATERIALIZED` / `MATERIALIZED` only when justified by engine version.
8. **DML anti-patterns (if write query)**: Row-by-row updates, updating unchanged values (causes dead tuples/index churn -> add `IS DISTINCT FROM` guard), unbounded batch `DELETE`/`UPDATE` holding locks (suggest chunked keyset loop).

Output Format:
1. **Anti-Patterns Found**: Bullet list naming each exact line/clause, why it hurts the planner on this engine version, and expected plan change.
2. **Rewritten Query (Primary)**: Drop-in parameterized SQL formatted cleanly.
3. **Alternative Rewrite (only if API/schema change required, e.g., keyset pagination or two-phase deferred join)**.
4. **Semantic Equivalence Audit**: Explicitly prove equivalence across:
   - `NULL` values in join keys, `NOT IN`, `!=`, and `ORDER BY` (`NULLS FIRST/LAST`).
   - Duplicate rows (row multiplicity / `UNION` vs `UNION ALL`).
   - `LEFT` vs `INNER` join preservation.
   - Timezone / DST / leap-day / half-open interval boundary conditions (`[start, end)`).
   - Deterministic ordering on ties.
5. **Equivalence Diff Test SQL**: A ready-to-run read-only query (`EXCEPT` / `FULL OUTER JOIN` / row-hash check) to validate old vs new output on staging data before deploying.
```

---

## Composite, Partial & Covering Index Design Prompt

```markdown
Design the minimal, highest-ROI index set for the query (and any co-located workload queries provided) given the exact engine version, table cardinality, skew, existing indexes, and write rate in the Context Block.

Strict Design Rules:
1. **Column order (B-Tree)**: Apply Equality -> Sort -> Range vs Equality -> Range -> Sort tradeoff explicitly. Explain *when* putting Sort before Range eliminates an explicit `Sort` node (useful for `LIMIT K` queries) vs when Range before Sort narrows scan volume (useful for full aggregations). Order equality columns by selectivity/prefix reuse across other queries, NOT blindly by highest cardinality alone.
2. **Partial / Filtered indexes**: Recommend `WHERE` predicates only for stable, low-cardinality hot subsets (e.g., `WHERE deleted_at IS NULL`, `WHERE status IN ('pending','processing')`) and verify the query text literally implies the predicate so the planner can prove containment. Never use volatile expressions (`NOW()`).
3. **Covering indexes (engine-aware)**:
   - PG / MSSQL: Put non-filtered, non-ordered projected columns in `INCLUDE (...)` to enable Index-Only Scans without inflating B-Tree internal key comparisons. Warn that PG Index-Only Scans still hit heap if visibility map bits are unset.
   - MySQL InnoDB: Remember every secondary index already appends the clustered Primary Key. Do NOT add PK columns redundantly; avoid wide `VARCHAR`/`TEXT` covering columns that bloat buffer pool and double-write costs.
4. **Specialized index types**: Evaluate non-B-Tree only when operator requires it:
   - Expression/functional index (match exact expression + immutable collation/function).
   - GIN / GiST / RUM (PG) for `jsonb @>`, arrays, full-text (`tsvector`), trigram `LIKE '%x%'`, ranges/exclusion constraints.
   - BRIN (PG) for massive append-only physically correlated time-series tables (check correlation stat first!).
   - Descending / `NULLS FIRST|LAST` key modifiers when mixed sort directions (`ORDER BY a ASC, b DESC`) defeat backward scan.
5. **Write amplification & consolidation**:
   - Check EVERY existing index for overlap/redundancy (leftmost prefix rule). Recommend consolidating `(a)` into `(a, b)` where safe—UNLESS `(a)` backs a `UNIQUE`, `PRIMARY KEY`, or specific narrow hot-path constraint.
   - Flag HOT-update loss (PostgreSQL) if adding an index touches an frequently-updated column.
   - Flag page-split / fragmentation risk for random UUIDv4 PKs/keys (`fillfactor` / UUIDv7 note).
   - Estimate index size overhead and impact on `shared_buffers` / `innodb_buffer_pool_size` working set.
6. **Hard rejections**: Explicitly state why you rejected tempting bad indexes (e.g., standalone boolean/status index without partial predicate, indexing columns wrapped in functions, redundant reverse-order composites).

Output Format:
1. **Recommended DDL**: Exact engine-valid `CREATE INDEX` statements (production-safe syntax separated in Rollout section) + `DROP INDEX` candidates marked `[VERIFY USAGE FIRST]`.
2. **Design Rationale Matrix**: `| Index | Target Clause (Filter/Join/Sort/Cover) | Est. Size / RAM Impact | Write Penalty | Replaces/Overlaps |`
3. **Expected Plan Shift**: Specific node transitions (e.g., `Seq Scan + External Sort` -> `Index Scan Backward, no Sort`).
4. **Rejected Alternatives**: 2–4 obvious index candidates explicitly ruled out with 1-line proof.
5. **Pre-Drop Safety Query**: Exact query against `pg_stat_user_indexes` / `sys.schema_unused_indexes` / `sys.dm_db_index_usage_stats` (noting stats reset date & read replicas!) before dropping any existing index.
```

---

## N+1 & ORM-Generated Query Audit Prompt

```markdown
Audit the following application/ORM code and captured SQL query logs to eliminate N+1 queries, over-hydration, Cartesian join explosions, and ORM-induced transaction/index traps.

Inputs (paste below):
- **ORM / Query Builder & exact version**: [e.g., Prisma 5.x | SQLAlchemy 2.0 | ActiveRecord 7.1 | Hibernate 6 | TypeORM 0.3 | Drizzle | EF Core 8 | GORM v2]
- **Application code** (repository/resolver/serializer/loop):
```[lang]
// Paste code executing queries + serialization/template accessing relations
```
- **Captured SQL log** (with counts/timings for a single representative API request):
```sql
-- e.g., 1x SELECT orders ... (12ms)
--       42x SELECT order_items WHERE order_id = $1 (1.8ms each = 75ms)
--       42x SELECT products WHERE id = $1 ...
```

Audit Checklist:
1. **Loop & lazy-load detection**: Identify every query firing per parent row (including hidden triggers in serializers, GraphQL field resolvers, DTO mappers, `toJSON()`, and getter methods). Quantify query count as `O(1)`, `O(N)`, or `O(N*M)` for batch size `N`.
2. **Eager-loading trap check**: Do NOT blindly replace N+1 with giant multi-`LEFT JOIN` eager loads across multiple 1:N relations (causes Cartesian row explosion, duplicated parent rows, bloated network/memory, broken `LIMIT`/`OFFSET` on parent). Choose explicitly between:
   - Separate batched `IN`/`= ANY(...)` queries (e.g., `selectinload`, `preload`, Prisma default relation load, `DataLoader`)
   - Single `JOIN` (only for N:1 / 1:1 relations or single small 1:N without parent `LIMIT`)
   - JSON aggregation subquery (`json_agg` / `JSON_ARRAYAGG`)
   - Bulk fetch + in-memory map
3. **Chunking & parameter limits**: Bound `IN` list sizes (PostgreSQL 65,535 bind param limit, MSSQL 2,100 limit, Oracle 1,000, MySQL query cache/plan cache bloat). Suggest batching size (e.g., 500–1,000) or `= ANY($1::bigint[])` / `UNNEST`.
4. **Over-hydration & projection**: Flag full entity fetches where only 2–3 fields are serialized (prevents covering index usage, allocates ORM identity-map objects, pulls large `TEXT`/`JSONB`/blob columns). Specify DTO/projection/`.select()`/`.values()` changes.
5. **ORM query-generation defects**: Flag ORM-specific plan killers:
   - Case-insensitive helpers emitting `LOWER(col)` / `ILIKE` without index
   - Pagination adding unnecessary `COUNT(*)` or `DISTINCT` subquery wrapper
   - Parameterized string types (`nvarchar` vs `varchar` in EF Core/MSSQL; `text` vs `uuid`/`enum` in PG) blocking index seek
   - Implicit `AUTOCOMMIT=false` or long transactions keeping snapshots open while looping in app code
   - ORM bulk save/delete executing row-by-row instead of `INSERT ... VALUES (...), (...)` / `executemany` / `COPY` / `upsert`
6. **Supporting index check**: State the exact index needed for the *new* batched query pattern (e.g., `WHERE parent_id = ANY($1)`).

Output Format:
1. **Query Explosion Summary**: Current query count formula + total round-trips & latency vs Target query count formula.
2. **Root Causes by Location**: Exact file/function/line triggering each extra query or bad SQL shape.
3. **Refactored ORM Code**: Idiomatic, drop-in replacement using exact syntax for the declared ORM version (no invented methods).
4. **Expected Generated SQL**: Show the exact SQL statements the refactored code will emit.
5. **Edge Cases & Regression Guard**: Note identity/caching differences, ordering stability inside child arrays, empty-input short-circuits (`if ids.empty? return []`), and how to assert query count in tests (e.g., pytest/rspec query-count assertion or middleware hook).
```

---

## Safe Production Rollout & Benchmark Verification Prompt

```markdown
Generate a zero-downtime production rollout, rollback, and empirical benchmark verification plan for the approved SQL rewrite and/or DDL changes from the previous steps.

Environment Parameters:
- Engine/version & topology: [from Context Block]
- Table size & peak write RPS: [from Context Block]
- Maintenance window: [none / zero-downtime required | duration]
- Migration tool: [Flyway | Liquibase | Alembic | Rails ActiveRecord | Prisma Migrate | Atlas | gh-ost | pt-osc | raw SQL]
- Feature flag system: [available / none]

Required Plan Components:
1. **Pre-Flight Checks**:
   - Disk space headroom (>= 2x target table/index size for rebuilds/online tools).
   - Replication lag threshold check + autovacuum/long-running transaction blockers (`pg_stat_activity` older than X min holding `AccessShareLock` / snapshot).
   - Baseline capture from query stats (`pg_stat_statements` / MySQL `performance_schema.events_statements_summary_by_digest` / Query Store): calls, mean/p95/p99 ms, shared_blks_read/hit, rows, temp_blks_written.
2. **Exact Non-Blocking DDL Execution**:
   - **PostgreSQL**: `CREATE INDEX CONCURRENTLY` OUTSIDE any transaction block (`BEGIN..COMMIT` fails); set `SET lock_timeout = '3s'; SET statement_timeout = '30min';` (or retry loop). Include check for `INVALID` indexes (`pg_index.indisvalid = false`) after abort + cleanup `DROP INDEX CONCURRENTLY`. Note PG 12+ `pg_stat_progress_create_index`.
   - **MySQL 8+**: Specify `ALGORITHM=INPLACE, LOCK=NONE` explicitly so it fails fast instead of silently blocking writes; state when `gh-ost` / `pt-online-schema-change` is safer (huge table, FKs/triggers caveats, replica lag throttling).
   - **SQL Server**: `WITH (ONLINE = ON, MAXDOP = 2, WAIT_AT_LOW_PRIORITY (...))`.
   - **Migration runner traps**: Explicitly disable automatic transaction wrapping (e.g., Rails `disable_ddl_transaction!`, Flyway non-transactional SQL, Alembic `autocommit_block`).
   - Run `ANALYZE` / `UPDATE STATISTICS` immediately if creating expression/extended statistics or after bulk rewrite.
3. **Rigorous Benchmark Protocol (Before vs After)**:
   - Use **realistic, skewed bind parameters** (hot tenant, cold tenant, empty result, max-page result)—not a single cached literal.
   - Measure **both cold-cache (or representative hit ratio) and warm-cache** runs (5+ runs; report min/median/p95, buffers/reads, temp spills, CPU).
   - Test **prepared statements** if app uses them (PG: execute 6+ times with `plan_cache_mode = auto` to catch generic plan regressions vs custom plan!).
   - Verify **row-level output parity** on staging snapshot before switching traffic.
   - Shadow/canary read comparison if rewrite is complex (dual-read behind feature flag, sample 1–5%, log diffs + latencies).
4. **Post-Deploy Monitoring (First 24–72h)**:
   - Exact metrics & abort thresholds: endpoint p95/p99, DB CPU/IOPS, replica lag, lock wait queue, write latency on target table, index bloat/dead tuples (`n_dead_tup`), `pg_stat_user_indexes.idx_scan` incrementing as expected (proof index is actually used on prod params).
   - Rollback criteria & exact rollback SQL (instant feature flag flip for query rewrite; `DROP INDEX CONCURRENTLY` for bad index—note impact on any dependent queries).
5. **Cleanup Steps**: Deferred drop of superseded indexes ONLY after 1–4 weeks covering full business cycles (month-end batch jobs, billing runs, BI exports).

Output Format: Ordered checklist with copy-pasteable SQL/CLI commands grouped by phase: `Pre-Flight -> DDL -> Benchmark -> Canary -> Monitor -> Rollback -> Cleanup`.
```

---

## Hallucination & Bad-Index Guardrail Rules

Paste this block into your AI coding assistant's system prompt, `.cursorrules`, `CLAUDE.md`, or `COPILOT_INSTRUCTIONS.md` for all database optimization sessions.

```markdown
### Mandatory SQL Optimization & Indexing Guardrails

1. **Zero invented schema or dialect syntax**:
   - Reference ONLY tables, columns, types, constraints, and indexes explicitly pasted in the session. Ask before assuming any column exists.
   - Enforce strict dialect compatibility for the declared engine/version:
     - Do NOT output `INCLUDE (...)` for MySQL/SQLite.
     - Do NOT output `CREATE INDEX CONCURRENTLY` inside a transaction block or for MySQL/MSSQL.
     - Do NOT output `FILTER (WHERE ...)` for MySQL (use `CASE WHEN`).
     - Do NOT output `NOT MATERIALIZED` for PostgreSQL < 12.
     - Do NOT output `QUALIFY` for PostgreSQL/MySQL (only BigQuery/Snowflake/DuckDB/etc.).
     - Do NOT output `LATERAL` for MySQL < 8.0.14 or SQL Server (use `CROSS/OUTER APPLY` in MSSQL).
     - Do NOT output partial index `WHERE` clauses for MySQL (InnoDB does not support filtered indexes; use generated column or schema redesign).
2. **Evidence-only claims & no fabricated metrics**:
   - NEVER invent speedup percentages (e.g., "will be 10x faster" or "reduces latency to 5ms"). Express expectations strictly as plan-shape changes (e.g., "eliminates `Sort` node and `shared read` scan of N pages") pending benchmark verification.
   - Never fabricate `EXPLAIN` output as if measured; label any anticipated plan clearly as `[HYPOTHETICAL TARGET PLAN]`.
   - Do NOT assume statistics are up to date or that the planner will pick a new index for every parameter skew.
3. **Hard bans on bad indexes**:
   - NEVER recommend a standalone B-Tree index on a low-cardinality column (boolean, 2–5 value status/enum) without a selective partial `WHERE` filter or proven composite prefix role.
   - NEVER recommend an index duplicating the leftmost prefix of an existing index without explicitly noting redundancy and consolidation.
   - NEVER recommend dropping an index without checking whether it enforces a `UNIQUE` / `PRIMARY KEY` / FK constraint, is used by batch/monthly jobs, or serves read-replica queries.
   - NEVER propose covering indexes stuffed with wide `TEXT`/`JSONB`/`BYTEA` columns without warning about B-Tree/buffer-pool/WAL bloat and Postgres index-size limits (btree row max ~2704 bytes).
   - NEVER ignore write amplification: if table writes/sec are high or unknown, ask or explicitly flag `INSERT`/`UPDATE`/HOT-update/replication-lag costs before adding >= 2 indexes.
4. **Hard bans on unsafe SQL rewrites & ops**:
   - NEVER rewrite `LEFT JOIN ... ON a.id = b.id AND b.x = 1` by moving `b.x = 1` to `WHERE` (silently turns it into an `INNER JOIN`).
   - NEVER treat `NOT IN (subquery)` as equivalent to `NOT EXISTS` without calling out `NULL` semantics.
   - NEVER use string interpolation for user inputs; keep parameterized binds (`$1`, `?`, `@p1`) to prevent SQL injection and preserve plan caching.
   - NEVER omit a unique tiebreaker column in keyset/cursor pagination `ORDER BY` + comparison predicates.
   - NEVER claim `LIMIT N` makes unindexed sorts or high `OFFSET` free.
   - NEVER blindly suggest `VACUUM FULL`, `OPTIMIZE TABLE`, `ALTER TABLE ... ENGINE=InnoDB`, `SET enable_seqscan = off`, or planner hints as production fixes (only flag diagnostic/emergency use with explicit lock warnings).
   - NEVER suggest adding `SELECT DISTINCT` to fix duplicate rows caused by missing join predicates.
5. **Mandatory uncertainty protocol**:
   - If the engine version, `EXPLAIN ANALYZE` output, table size, skew distribution, or existing indexes are missing, state `[MISSING INPUT: ...]` and ask up to 3 targeted questions instead of guessing DDL.
   - When two valid optimization paths trade off read latency vs write cost / API changes / complexity, present both concisely with explicit tradeoffs—do not silently pick the risky one.
```
