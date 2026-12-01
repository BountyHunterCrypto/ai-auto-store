# Power-User PostgreSQL CLI Config (~/.psqlrc)


## Environment-Aware Prompts & Transaction Status Indicators

```sql
\set QUIET 1

SELECT
  CASE
    WHEN :'HOST' ~* '(prod|prd|rds\.amazonaws\.com)' OR :'DBNAME' ~* '(prod|prd)'
      THEN '%[%033[1;41;97m%] PROD %[%033[0m%] '
    WHEN :'HOST' ~* '(stag|stg|uat)' OR :'DBNAME' ~* '(stag|stg)'
      THEN '%[%033[1;43;30m%] STG %[%033[0m%] '
    ELSE '%[%033[1;42;30m%] LOCAL %[%033[0m%] '
  END
  || CASE WHEN pg_is_in_recovery() THEN '%[%033[1;35m%][RO]%[%033[0m%] ' ELSE '' END
  || '%[%033[36m%]%n@%m:%>%[%033[0m%]/%[%033[1;34m%]%/%[%033[0m%]%[%033[1;33m%]%x%[%033[0m%]%R%# '
  AS "PROMPT1"
\gset

\set PROMPT2 '%[%033[33m%]%R%x>%[%033[0m%] '
\set PROMPT3 '[COPY]>> '
```

* **Environment badges:** Evaluates connection `:HOST`, `:DBNAME`, and `pg_is_in_recovery()` at connect time to render color-coded `PROD` (red), `STG` (yellow), or `LOCAL` (green) badges plus `[RO]` on read replicas.
* **ANSI wrapping:** `%[` and `%]` prevent readline from miscounting invisible escape codes during line-wrapping and history navigation.
* **Transaction indicator (`%x`) & prompt state (`%R`):**

| Indicator | Meaning |
| :--- | :--- |
| `(none)` | Outside transaction (autocommit mode) |
| `*` | Inside active transaction block (`BEGIN`) |
| `!` | Inside aborted/failed transaction (`ROLLBACK` required) |
| `?` | Indeterminate connection state |
| `=` / `#` | Ready for input (`#` = superuser, `>` = non-superuser) |

## Readable Output Formatting

```sql
\x auto
\pset linestyle unicode
\pset border 2
\pset unicode_border_linestyle single
\pset unicode_column_linestyle single
\pset unicode_header_linestyle double
\pset pager on
\setenv LESS '-iMSx4 -FXR'
```

* **`\x auto`:** Switches to vertical expanded output automatically when result width exceeds terminal columns; keeps narrow tables horizontal.
* **Unicode grid (`border 2` + `double` header):** Clean box-drawing borders with a double-line header separator for visual scanning.
* **Pager (`less`):** `-F` skips paging for short outputs, `-X` preserves output on screen after exit, `-S` disables line wrapping (use left/right arrows on wide rows), `-R` preserves ANSI colors, `-i` enables case-insensitive search.

## Null Markers & Query Timing

```sql
\pset null '[NULL]'
\timing on
\set VERBOSITY verbose
\set SHOW_CONTEXT errors
```

* **Explicit nulls:** Distinguishes `NULL` from empty strings `''` and whitespace-only values.
* **Timing:** Prints execution duration (`Time: X.XXX ms`) after every statement.
* **Verbose errors:** Outputs PostgreSQL `SQLSTATE` codes (e.g., `23505`, `40P01`), failing constraint/schema names, and internal context on errors without cluttering notices.

## Per-Database History & Tab-Completion Tuning

```sql
\set HISTFILE ~/.psql_history- :DBNAME
\set HISTSIZE 10000
\set HISTCONTROL ignoreboth
\set COMP_KEYWORD_CASE upper
\set ON_ERROR_ROLLBACK interactive
```

* **Isolated history (`HISTFILE`):** Splits command history per database (`~/.psql_history-mydb`) so local destructive queries do not leak into production history recall.
* **`HISTCONTROL ignoreboth`:** Omits consecutive duplicate commands and any line prefixed with a leading space (useful for hiding ad-hoc credentials/tokens).
* **`COMP_KEYWORD_CASE upper`:** Tab-completes SQL keywords in `UPPERCASE` while preserving lowercase for identifiers.
* **`ON_ERROR_ROLLBACK interactive`:** Wraps interactive statements in implicit savepoints so a typo mid-transaction rolls back only the failed statement instead of aborting the entire transaction.

## Built-In Diagnostic Macros (`:locks`, `:queries`, `:bloat`, `:indexes`)

```sql
\set locks 'SELECT a.pid, a.usename, a.state, date_trunc(''second'', clock_timestamp() - a.xact_start) AS xact_age, pg_blocking_pids(a.pid) AS blocked_by, l.locktype, l.mode, l.granted, COALESCE(l.relation::regclass::text, l.locktype) AS target, left(replace(a.query, chr(10), '' ''), 80) AS query FROM pg_stat_activity a JOIN pg_locks l ON l.pid = a.pid WHERE a.pid <> pg_backend_pid() AND (NOT l.granted OR a.pid IN (SELECT unnest(pg_blocking_pids(p.pid)) FROM pg_stat_activity p)) ORDER BY l.granted ASC, a.xact_start ASC;'

\set queries 'SELECT pid, usename, application_name AS app, client_addr, state, COALESCE(wait_event_type || '':'' || wait_event, ''-'') AS wait, date_trunc(''second'', clock_timestamp() - query_start) AS duration, left(replace(query, chr(10), '' ''), 90) AS query FROM pg_stat_activity WHERE state <> ''idle'' AND pid <> pg_backend_pid() ORDER BY query_start ASC;'

\set bloat 'SELECT schemaname || ''.'' || relname AS table_name, pg_size_pretty(pg_total_relation_size(relid)) AS total_size, n_live_tup AS live_tuples, n_dead_tup AS dead_tuples, round(100.0 * n_dead_tup / NULLIF(n_live_tup + n_dead_tup, 0), 2) AS dead_pct, date_trunc(''minute'', last_autovacuum) AS last_autovacuum, date_trunc(''minute'', last_autoanalyze) AS last_autoanalyze FROM pg_stat_user_tables WHERE n_dead_tup > 0 ORDER BY n_dead_tup DESC LIMIT 25;'

\set indexes 'SELECT s.schemaname || ''.'' || s.relname AS table_name, s.indexrelname AS index_name, s.idx_scan AS scans, pg_size_pretty(pg_relation_size(s.indexrelid)) AS index_size, i.indisvalid AS valid, i.indisunique AS uniq, pg_size_pretty(pg_relation_size(s.relid)) AS table_size FROM pg_stat_user_indexes s JOIN pg_index i ON i.indexrelid = s.indexrelid WHERE NOT i.indisprimary ORDER BY i.indisvalid ASC, s.idx_scan ASC, pg_relation_size(s.indexrelid) DESC LIMIT 30;'

\unset QUIET
```

Invoke macros directly at the prompt without a trailing semicolon (e.g., `:queries` + Enter):

| Macro | Purpose | Key Signal |
| :--- | :--- | :--- |
| `:locks` | Active lock contention graph | Shows both waiting (`granted = f`) and blocking PIDs, lock mode, target relation |
| `:queries` | Non-idle running queries | Sorted oldest-first with wait events (`Lock:relation`, `IO:DataFileRead`) |
| `:bloat` | Table bloat & autovacuum lag | Top 25 tables by dead tuples, dead %, and last autovacuum/analyze timestamps |
| `:indexes` | Invalid & unused indexes | Surfaces failed `CONCURRENTLY` builds (`valid = f`) and zero-scan large indexes |

## Quick Install & Safe Local/Staging/Prod Usage Notes

1. **Install:** Concatenate the five SQL blocks above in order into `~/.psqlrc` and verify permissions (`chmod 600 ~/.psqlrc`).
2. **Validate:** Run `psql -d postgres -c '\echo :PROMPT1'`—confirm no startup errors and proper badge rendering.
3. **Bypass in scripts, CI, and PgBouncer admin consoles:** Always invoke `psql -X` (ignores `~/.psqlrc`). The startup `SELECT ... \gset` prompt query fails against PgBouncer's virtual `pgbouncer` admin database and pollutes scripted output if `-X` is omitted.
4. **Production safety guardrails:**
   * **Read-only session mode:** Run `SET default_transaction_read_only = on;` immediately after connecting to prod when inspecting data; toggle off per-transaction only when required.
   * **Prevent runaway queries & lock queues:** Set session timeouts before ad-hoc prod queries or migrations:
     ```sql
     SET statement_timeout = '5s';
     SET lock_timeout = '2s';
     ```
   * **Safe writes:** Wrap any `UPDATE`/`DELETE` in `BEGIN; ...` and verify affected row counts before running `COMMIT;`. Note that `ON_ERROR_ROLLBACK interactive` applies savepoints per statement, meaning DDL/DML inside `BEGIN` still holds locks until `COMMIT` or `ROLLBACK`.
   * **Custom hostname regexes:** Adjust the `WHEN :'HOST' ~* ...` patterns in Section 1 to match internal VPN/Bastion/DNS naming conventions (e.g., `10\.20\.` or `db-live`) so production hosts never fall through to `LOCAL`.
