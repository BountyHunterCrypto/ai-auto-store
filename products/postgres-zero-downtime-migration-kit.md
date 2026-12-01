# PostgreSQL Zero-Downtime Migration Scripts & Review Checklist

# PostgreSQL Zero-Downtime Migration Scripts & Review Checklist

## Lock-Timeout & Retry Wrapper SQL Snippets

### Transactional DDL Retry Loop (`DO` Block)
Prevents `ACCESS EXCLUSIVE` lock requests from queuing behind long-running queries and blocking all subsequent `SELECT`/`INSERT`/`UPDATE`/`DELETE` traffic. Aborts lock acquisition after `2s`, sleeps, and retries.

```sql
DO $$
DECLARE
  max_attempts CONSTANT int := 10;
  retry_delay_sec CONSTANT numeric := 3.0;
  attempt int := 0;
BEGIN
  PERFORM set_config('statement_timeout', '10s', true);
  PERFORM set_config('idle_in_transaction_session_timeout', '15s', true);

  LOOP
    attempt := attempt + 1;
    BEGIN
      PERFORM set_config('lock_timeout', '2s', true);
      -- BEGIN TARGET DDL
      ALTER TABLE public.orders
        ADD CONSTRAINT orders_total_nonneg CHECK (total_cents >= 0) NOT VALID;
      -- END TARGET DDL
      EXIT;
    EXCEPTION
      WHEN lock_not_available OR deadlock_detected THEN
        IF attempt >= max_attempts THEN
          RAISE EXCEPTION 'Migration failed after % attempts due to lock contention (%)',
            max_attempts, SQLERRM;
        END IF;
        RAISE WARNING 'Attempt %/% failed (%), retrying in %s...',
          attempt, max_attempts, SQLSTATE, retry_delay_sec;
        PERFORM pg_sleep(retry_delay_sec);
    END;
  END LOOP;
END $$;
```

### Non-Transactional DDL Session Guard (`CONCURRENTLY` / `VACUUM`)
`CREATE INDEX CONCURRENTLY`, `DROP INDEX CONCURRENTLY`, and `REINDEX CONCURRENTLY` cannot execute inside a transaction block or `DO` block. Apply session-level timeouts before each statement and retry from the runner/shell.

```sql
SET lock_timeout = '2s';
SET statement_timeout = '0'; -- Concurrent index builds can legitimately run for minutes/hours
SET maintenance_work_mem = '512MB'; -- Speeds up sort phase; revert or keep session-scoped

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_user_created
  ON public.orders (user_id, created_at DESC);

RESET lock_timeout;
RESET statement_timeout;
RESET maintenance_work_mem;
```

### Long-Running Query Blocker Diagnostic
Run prior to or during failed retry attempts to identify blocking PIDs holding locks on target tables.

```sql
SELECT
  blocked.pid AS blocked_pid,
  blocked.query AS blocked_query,
  blocking.pid AS blocking_pid,
  now() - blocking.query_start AS blocking_duration,
  blocking.state AS blocking_state,
  blocking.wait_event_type || ':' || blocking.wait_event AS blocking_wait,
  left(blocking.query, 120) AS blocking_query
FROM pg_stat_activity blocked
JOIN pg_locks bl ON bl.pid = blocked.pid AND NOT bl.granted
JOIN pg_locks kl ON kl.locktype = bl.locktype
  AND kl.database IS NOT DISTINCT FROM bl.database
  AND kl.relation IS NOT DISTINCT FROM bl.relation
  AND kl.page IS NOT DISTINCT FROM bl.page
  AND kl.tuple IS NOT DISTINCT FROM bl.tuple
  AND kl.virtualxid IS NOT DISTINCT FROM bl.virtualxid
  AND kl.transactionid IS NOT DISTINCT FROM bl.transactionid
  AND kl.classid IS NOT DISTINCT FROM bl.classid
  AND kl.objid IS NOT DISTINCT FROM bl.objid
  AND kl.objsubid IS NOT DISTINCT FROM bl.objsubid
  AND kl.pid <> bl
