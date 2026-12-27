# Redis & Valkey Live Triage Shell Snippets (.sh)


## Safe Wrapper Setup & Connection Guards (TLS, Auth Env Vars, Command Timeouts)

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Concatenate all 8 sections into redis-triage.sh (chmod +x) or source directly.
CLI_BIN="${R_CLI:-}"
if [[ -z "$CLI_BIN" ]]; then
  if command -v valkey-cli >/dev/null 2>&1; then CLI_BIN="valkey-cli"
  elif command -v redis-cli >/dev/null 2>&1; then CLI_BIN="redis-cli"
  else echo "ERROR: neither valkey-cli nor redis-cli found in PATH" >&2; exit 127
  fi
fi

TIMEOUT_BIN=""
if command -v timeout >/dev/null 2>&1; then TIMEOUT_BIN="timeout"
elif command -v gtimeout >/dev/null 2>&1; then TIMEOUT_BIN="gtimeout"
fi

# Connection & safety defaults (override via env)
R_HOST="${R_HOST:-127.0.0.1}"
R_PORT="${R_PORT:-6379}"
R_SOCKET="${R_SOCKET:-}"
R_USER="${R_USER:-}"
R_DB="${R_DB:-0}"
R_TLS="${R_TLS:-0}"
R_CACERT="${R_CACERT:-}"
R_CERT="${R_CERT:-}"
R_KEY="${R_KEY:-}"
R_SNI="${R_SNI:-}"
R_INSECURE="${R_INSECURE:-0}"
R_TIMEOUT="${R_TIMEOUT:-5}"
R_SAMPLE_SEC="${R_SAMPLE_SEC:-2}"
R_OUT_DIR="${R_OUT_DIR:-/tmp}"

# Auth strictly via env vars (never pass passwords via -a on argv)
if [[ -n "${VALKEYCLI_AUTH:-}" && -z "${REDISCLI_AUTH:-}" ]]; then
  export REDISCLI_AUTH="$VALKEYCLI_AUTH"
elif [[ -n "${REDISCLI_AUTH:-}" && -z "${VALKEYCLI_AUTH:-}" ]]; then
  export VALKEYCLI_AUTH="$REDISCLI_AUTH"
fi

CLI_ARGS=()
if [[ -n "$R_SOCKET" ]]; then
  CLI_ARGS+=(-s "$R_SOCKET")
else
  CLI_ARGS+=(-h "$R_HOST" -p "$R_PORT")
fi
[[ "$R_DB" != "0" ]] && CLI_ARGS+=(-n "$R_DB")
[[ -n "$R_USER" ]] && CLI_ARGS+=(--user "$R_USER")
if [[ "$R_TLS" == "1" ]]; then
  CLI_ARGS+=(--tls)
  [[ -n "$R_CACERT" ]] && CLI_ARGS+=(--cacert "$R_CACERT")
  [[ -n "$R_CERT" ]]   && CLI_ARGS+=(--cert "$R_CERT")
  [[ -n "$R_KEY" ]]    && CLI_ARGS+=(--key "$R_KEY")
  [[ -n "$R_SNI" ]]    && CLI_ARGS+=(--sni "$R_SNI")
  [[ "$R_INSECURE" == "1" ]] && CLI_ARGS+=(--insecure)
fi

TMP_FILES=()
cleanup_tmp() {
  local f
  for f in "${TMP_FILES[@]:-}"; do
    [[ -n "$f" && -e "$f" ]] && rm -f "$f"
  done
}
trap cleanup_tmp EXIT

r_mktemp() {
  local f
  f="$(mktemp "${TMPDIR:-/tmp}/rtriage.XXXXXX")"
  TMP_FILES+=("$f")
  printf '%s\n' "$f"
}

r_target_label() {
  if [[ -n "$R_SOCKET" ]]; then printf 'unix://%s' "$R_SOCKET"
  else printf '%s:%s' "$R_HOST" "$R_PORT"
  fi
}

# Read-only command guard: blocks accidental mutating/blocking commands
r_guard_cmd() {
  local c
  c="$(printf '%s' "${1:-}" | tr '[:lower:]' '[:upper:]')"
  case "$c" in
    KEYS|FLUSHALL|FLUSHDB|MONITOR|DEBUG|SHUTDOWN|SAVE|BGSAVE|BGREWRITEAOF|REPLICAOF|SLAVEOF|MIGRATE|FAILOVER|RESET)
      echo "BLOCKED: unsafe command '$c' refused by triage wrapper" >&2
      return 2
      ;;
  esac
}

r_run_timeout() {
  if [[ -n "$TIMEOUT_BIN" ]]; then
    "$TIMEOUT_BIN" --preserve-status "${1}" "${@:2}"
  else
    "${@:2}"
  fi
}

rcli_raw() {
  [[ $# -gt 0 ]] && r_guard_cmd "$1"
  r_run_timeout "$R_TIMEOUT" "$CLI_BIN" "${CLI_ARGS[@]}" --raw "$@" | tr -d '\r'
}

rcli_noraw() {
  [[ $# -gt 0 ]] && r_guard_cmd "$1"
  r_run_timeout "$R_TIMEOUT" "$CLI_BIN" "${CLI_ARGS[@]}" --no-raw "$@" | tr -d '\r'
}

# Read a single field from an INFO blob on stdin
info_val() {
  local key="$1"
  awk -F: -v k="$key" '$1 == k { sub(/^[^:]*:/, ""); print; exit }'
}

# Extract one named section (# Section) from INFO ALL blob
info_section() {
  local sec="$1"
  awk -v s="# $sec" '
    $0 == s { in_s = 1; next }
    /^# /   { in_s = 0 }
    in_s && $0 != "" { print }
  '
}

r_preflight() {
  local pong
  if ! pong="$(rcli_raw PING 2>&1)"; then
    echo "ERROR: PING failed against $(r_target_label): $pong" >&2
    return 1
  fi
  if [[ "$pong" != "PONG" ]]; then
    echo "WARN: unexpected PING reply: $pong" >&2
  fi
  local srv ver role
  srv="$(rcli_raw INFO server 2>/dev/null || true)"
  ver="$(printf '%s\n' "$srv" | info_val valkey_version)"
  [[ -n "$ver" ]] && ENGINE="valkey" || { ENGINE="redis"; ver="$(printf '%s\n' "$srv" | info_val redis_version)"; }
  role="$(rcli_raw INFO replication 2>/dev/null | info_val role || true)"
  ENGINE_VERSION="${ver:-unknown}"
  INSTANCE_ROLE="${role:-unknown}"
  printf 'TARGET=%s CLI=%s ENGINE=%s/%s ROLE=%s TIMEOUT=%ss TLS=%s\n' \
    "$(r_target_label)" "$CLI_BIN" "$ENGINE" "$ENGINE_VERSION" "$INSTANCE_ROLE" "$R_TIMEOUT" "$R_TLS"
}

fmt_bytes() {
  awk -v b="${1:-0}" 'BEGIN {
    split("B KiB MiB GiB TiB", u, " "); i = 1; v = b + 0
    while (v >= 1024 && i < 5) { v /= 1024; i++ }
    if (i == 1) printf "%.0f%s", v, u[i]; else printf "%.2f%s", v, u[i]
  }'
}
```

## Instance Health & Memory Breakdown (INFO Summary, Fragmentation, Eviction Rate)

```bash
cmd_health() {
  local sample="${1:-$R_SAMPLE_SEC}"
  r_preflight

  local i1 i2
  i1="$(rcli_raw INFO ALL)"
  sleep "$sample"
  i2="$(rcli_raw INFO ALL)"

  awk -v dt="$sample" '
    function get(arr, k, d) { return (k in arr && arr[k] != "") ? arr[k] : d }
    function human(b,   v, u, i) {
      split("B KiB MiB GiB TiB", u, " "); v = b + 0; i = 1
      if (v < 0) v = 0
      while (v >= 1024 && i < 5) { v /= 1024; i++ }
      return (i == 1) ? sprintf("%.0f%s", v, u[i]) : sprintf("%.2f%s", v, u[i])
    }
    $0 == "__SPLIT__" { pass = 2; next }
    /^#/ || $0 == "" { next }
    {
      idx = index($0, ":"); if (idx == 0) next
      k = substr($0, 1, idx - 1); v = substr($0, idx + 1)
      if (pass != 2) a[k] = v; else b[k] = v
    }
    END {
      if (dt <= 0) dt = 1
      ops_s   = (get(b,"total_commands_processed",0) - get(a,"total_commands_processed",0)) / dt
      evict_s = (get(b,"evicted_keys",0)             - get(a,"evicted_keys",0)) / dt
      exp_s   = (get(b,"expired_keys",0)             - get(a,"expired_keys",0)) / dt
      rej_s   = (get(b,"rejected_connections",0)     - get(a,"rejected_connections",0)) / dt
      hits_d  = get(b,"keyspace_hits",0)   - get(a,"keyspace_hits",0)
      miss_d  = get(b,"keyspace_misses",0) - get(a,"keyspace_misses",0)
      net_in  = (get(b,"total_net_input_bytes",0)  - get(a,"total_net_input_bytes",0)) / dt
      net_out = (get(b,"total_net_output_bytes",0) - get(a,"total_net_output_bytes",0)) / dt
      cpu_sys = (get(b,"used_cpu_sys",0)  - get(a,"used_cpu_sys",0)) / dt * 100
      cpu_usr = (get(b,"used_cpu_user",0) - get(a,"used_cpu_user",0)) / dt * 100
      hit_pct = (hits_d + miss_d > 0) ? (hits_d * 100 / (hits_d + miss_d)) : -1
      all_hits = get(b,"keyspace_hits",0) + 0
      all_miss = get(b,"keyspace_misses",0) + 0
      cum_hit  = (all_hits + all_miss > 0) ? (all_hits * 100 / (all_hits + all_miss)) : -1

      used   = get(b,"used_memory",0) + 0
      rss    = get(b,"used_memory_rss",0) + 0
      peak   = get(b,"used_memory_peak",0) + 0
      maxm   = get(b,"maxmemory",0) + 0
      ds     = get(b,"used_memory_dataset",0) + 0
      ovh    = get(b,"used_memory_overhead",0) + 0
      lua    = get(b,"used_memory_scripts", get(b,"used_memory_lua",0)) + 0
      frag   = get(b,"mem_fragmentation_ratio",0) + 0
      fbytes = get(b,"mem_fragmentation_bytes",0) + 0
      afrag  = get(b,"allocator_frag_ratio","n/a")
      arss   = get(b,"allocator_rss_ratio","n/a")
      maxc   = get(b,"maxclients",0) + 0
      conc   = get(b,"connected_clients",0) + 0
      blk    = get(b,"blocked_clients",0) + 0
      utime  = get(b,"uptime_in_seconds",0) + 0

      printf "\n--- INSTANCE SNAPSHOT (delta window: %ss) ---\n", dt
      printf "uptime: %.2fd | hz: %s/%s | io_threads: %s\n", utime/86400, get(b,"hz","?"), get(b,"configured_hz","?"), get(b,"io_threads_active", get(b,"io_threads","1"))
      printf "clients: %d/%d (%.1f%%) | blocked: %d | tracking: %s | rejected/s: %.2f\n", conc, maxc, (maxc>0?conc*100/maxc:0), blk, get(b,"tracking_clients",0), rej_s
      printf "ops/s: %.1f (instant=%s) | net_in: %s/s | net_out: %s/s\n", ops_s, get(b,"instantaneous_ops_per_sec","?"), human(net_in), human(net_out)
      printf "cpu: user=%.1f%% sys=%.1f%% total=%.1f%% of 1 core\n", cpu_usr, cpu_sys, cpu_usr + cpu_sys
      printf "evicted/s: %.2f (total=%s) | expired/s: %.2f (stale=%s%% cap_hits=%s)\n", evict_s, get(b,"evicted_keys",0), exp_s, get(b,"expired_stale_perc","n/a"), get(b,"expired_time_cap_reached_count","n/a")
      printf "hit_rate: live=%s | cumulative=%s\n", (hit_pct>=0?sprintf("%.2f%%",hit_pct):"n/a"), (cum_hit>=0?sprintf("%.2f%%",cum_hit):"n/a")

      printf "\n--- MEMORY BREAKDOWN ---\n"
      printf "used: %s | rss: %s | peak: %s | maxmemory: %s (%s)\n", human(used), human(rss), human(peak), (maxm>0?human(maxm):"unlimited"), get(b,"maxmemory_policy","n/a")
      if (maxm > 0) printf "maxmemory_util: %.2f%%\n", used * 100 / maxm
      printf "dataset: %s (%.1f%%) | overhead: %s (%.1f%%) | scripts/lua: %s\n", human(ds), (used>0?ds*100/used:0), human(ovh), (used>0?ovh*100/used:0), human(lua)
      printf "frag_ratio: %.2f (frag_bytes=%s) | alloc_frag: %s | alloc_rss: %s | activedefrag: %s\n", frag, human(fbytes), afrag, arss, get(b,"active_defrag_running","n/a")
      printf "bufs: clients_norm=%s replicas=%s aof=%s repl_backlog=%s not_evictable=%s\n", \
        human(get(b,"mem_clients_normal",0)), human(get(b,"mem_clients_slaves",0)), \
        human(get(b,"mem_aof_buffer",0)), human(get(b,"mem_replication_backlog",0)), \
        human(get(b,"mem_not_counted_for_evict",0))
      printf "lazyfree: pending=%s | total_calls=%s\n", get(b,"lazyfree_pending_objects","n/a"), get(b,"lazyfreed_calls","n/a")

      printf "\n--- KEYSPACE ---\n"
      for (k in b) {
        if (k ~ /^db[0-9]+$/) printf "%s: %s\n", k, b[k]
      }

      printf "\n--- ALERTS ---\n"
      alerts = 0
      if (maxm > 0 && used/maxm >= 0.95) { print "[CRIT] memory >= 95% of maxmemory"; alerts++ }
      else if (maxm > 0 && used/maxm >= 0.85) { print "[WARN] memory >= 85% of maxmemory"; alerts++ }
      if (evict_s > 0) { printf "[CRIT] active eviction storm: %.1f keys/s\n", evict_s; alerts++ }
      if (rej_s > 0) { printf "[CRIT] rejecting client connections: %.2f/s\n", rej_s; alerts++ }
      if (frag > 1.5 && rss > 52428800) { printf "[WARN] high memory fragmentation ratio=%.2f (rss=%s)\n", frag, human(rss); alerts++ }
      if (frag > 0 && frag < 1.0) { printf "[CRIT] frag_ratio=%.2f < 1.0 (OS swapping likely)\n", frag; alerts++ }
      if (maxc > 0 && conc/maxc >= 0.80) { printf "[WARN] client usage %.1f%% of maxclients\n", conc*100/maxc; alerts++ }
      if (cpu_usr + cpu_sys >= 85) { printf "[WARN] main-thread CPU saturation %.1f%%\n", cpu_usr+cpu_sys; alerts++ }
      if (hit_pct >= 0 && hit_pct < 80) { printf "[WARN] low live hit rate %.2f%%\n", hit_pct; alerts++ }
      if (get(b,"expired_stale_perc",0) + 0 > 10) { printf "[WARN] expired_stale_perc=%s%% (active expire lagging)\n", get(b,"expired_stale_perc",0); alerts++ }
      if (get(b,"lazyfree_pending_objects",0) + 0 > 10000) { printf "[WARN] lazyfree_pending_objects=%s\n", get(b,"lazyfree_pending_objects",0); alerts++ }
      if (alerts == 0) print "[OK] no threshold breaches in sample window"
    }
  ' <(printf '%s\n__SPLIT__\n%s\n' "$i1" "$i2")

  printf '\n--- MEMORY STATS (selected) ---\n'
  rcli_raw MEMORY STATS 2>/dev/null | awk '
    NR % 2 == 1 { k = $0 }
    NR % 2 == 0 {
      if (k ~ /^(peak\.allocated|total\.allocated|startup\.allocated|replication\.backlog|clients\.slaves|clients\.normal|aof\.buffer|lua\.caches|overhead\.total|keys\.count|keys\.bytes-per-key|dataset\.bytes|dataset\.percentage|peak\.percentage|allocator\.allocated|allocator\.active|allocator\.resident|fragmentation|fragmentation\.bytes)$/)
        printf "%-24s %s\n", k, $0
    }
  ' || echo "(MEMORY STATS unavailable)"

  printf '\n--- MEMORY DOCTOR ---\n'
  rcli_raw MEMORY DOCTOR 2>/dev/null || echo "(MEMORY DOCTOR unavailable)"
}
```

## Slowlog, Latency & Commandstats Triage (SLOWLOG, Latency History, Top Offenders)

```bash
cmd_slowlog() {
  local count="${1:-25}"
  printf '=== SLOWLOG (len=%s, threshold_us=%s) ===\n' \
    "$(rcli_raw SLOWLOG LEN 2>/dev/null || echo '?')" \
    "$(rcli_raw CONFIG GET slowlog-log-slower-than 2>/dev/null | awk 'NR==2{print}' || echo '?')"

  rcli_noraw SLOWLOG GET "$count" 2>/dev/null | awk '
    function emit() {
      if (id == "") return
      printf "%-8s | %-10s | %9.2f ms | %-22s | %-16s | %s\n", id, ts, dur/1000.0, addr, cname, cmd
      id = ""; ts = ""; dur = 0; addr = "-"; cname = "-"; cmd = ""; in_cmd = 0; nargs = 0
    }
    BEGIN {
      printf "%-8s | %-10s | %12s | %-22s | %-16s | %s\n", "ID", "EPOCH", "DURATION", "CLIENT_ADDR", "CLIENT_NAME", "COMMAND_PREVIEW"
      print  "---------+------------+--------------+------------------------+------------------+----------------"
    }
    /^[0-9]+\) 1\) \(integer\) / {
      emit(); id = $NF; next
    }
    /^[[:space:]]*2\) \(integer\) / { ts = $NF; next }
    /^[[:space:]]*3\) \(integer\) / { dur = $NF; next }
    /^[[:space:]]*4\) / {
      in_cmd = 1; nargs = 1
      line = $0; sub(/^[[:space:]]*4\) [0-9]+\) /, "", line)
      cmd = line; next
    }
    /^[[:space:]]*5\) / {
      in_cmd = 0
      line = $0; sub(/^[[:space:]]*5\) /, "", line); gsub(/^"|"$/, "", line)
      addr = line; next
    }
    /^[[:space:]]*6\) / {
      line = $0; sub(/^[[:space:]]*6\) /, "", line); gsub(/^"|"$/, "", line)
      cname = (line == "" ? "-" : line); next
    }
    in_cmd && /^[[:space:]]*[0-9]+\) / {
      nargs++
      if (nargs <= 6 && length(cmd) < 120) {
        line = $0; sub(/^[[:space:]]*[0-9]+\) /, "", line)
        cmd = cmd " " line
      } else if (nargs == 7) {
        cmd = cmd " ..."
      }
      next
    }
    END { emit() }
  ' || echo "(SLOWLOG
