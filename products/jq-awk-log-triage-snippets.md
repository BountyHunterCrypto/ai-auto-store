# jq & awk JSON & Log Triage Shell Snippets (.sh)


## Structured JSON Log Filtering & Field-Extraction Functions

```sh
# Tolerate mixed stdout/JSON streams; filter by minimum/exact level and optional jq expr
# Usage: cat app.log | jlog_filter error '.service == "auth"'
jlog_filter() {
  local level="${1:-}"
  local expr="${2:-true}"
  jq -Rr --arg lvl "$level" '
    fromjson?
    | select(type == "object")
    | select(
        $lvl == "" or
        ((.level // .lvl // .severity // "") | tostring | ascii_downcase) == ($lvl | ascii_downcase)
      )
    | select('"$expr"')
  '
}

# Extract all events matching a request/trace/correlation ID across common key names
# Usage: jlog_trace "9f8e7d6c" < prod.ndjson
jlog_trace() {
  local id="${1:?Usage: jlog_trace <trace_or_request_id>}"
  jq -Rr --arg id "$id" '
    fromjson?
    | select(
        ((.trace_id // .traceId // .traceID //
          .request_id // .requestId // .req_id //
          .correlation_id // .correlationId // "") | tostring) == $id
      )
  '
}

# Normalize heterogeneous structured logs into an aligned TSV table
# Usage: cat app.log | jlog_table
jlog_table() {
  jq -Rr '
    fromjson?
    | select(type == "object")
    | [
        (.timestamp // .ts // .time // .["@timestamp"] // "-"),
        ((.level // .lvl // .severity // "-") | tostring | ascii_upcase),
        (.service // .logger // .component // "-"),
        (.msg // .message // .event // "-"),
        (.error // .err // .exception // "-")
      ]
    | map(tostring | gsub("[\t\r\n]+"; " "))
    | @tsv
  ' | column -t -s $'\t'
}

# Filter logs inside an ISO-8601 UTC/lexicographic timestamp window
# Usage: jlog_window "2026-03-01T14:00:00Z" "2026-03-01T14:15:00Z" < api.ndjson
jlog_window() {
  local start="${1:?Usage: jlog_window <start_iso> [end_iso]}"
  local end="${2:-9999-12-31T23:59:59Z}"
  jq -Rr --arg s "$start" --arg e "$end" '
    fromjson?
    | (.timestamp // .ts // .time // .["@timestamp"] // "") as $t
    | select($t != "" and $t >= $s and $t <= $e)
  '
}

# Extract custom fields as TSV with automatic header suppression for pipeline chaining
# Usage: cat app.log | jlog_fields timestamp status latency_ms path
jlog_fields() {
  [ "$#" -eq 0 ] && { printf 'Usage: jlog_fields <field1> [field2 ...]\n' >&2; return 1; }
  local jq_arr=""
  local f
  for f in "$@"; do
    jq_arr="${jq_arr}${jq_arr:+, }(.[\"${f}\"] // \"-\")"
  done
  jq -Rr "[${jq_arr}] | map(if type == \"object\" or type == \"array\" then tojson else tostring end) | @tsv" \
    | column -t -s $'\t'
}

# Recursively redact sensitive keys before sharing logs/payloads (requires jq >= 1.6)
# Usage: cat payload.json | jlog_redact
jlog_redact() {
  jq '
    walk(
      if type == "object" then
        with_entries(
          if (.key | ascii_downcase | test("^(password|passwd|secret|token|api_?key|authorization|cookie|private_?key|access_?token|refresh_?token)$"))
          then .value = "[REDACTED]"
          else .
          end
        )
      else .
      end
    )
  '
}
```

## API Payload Flattening, Diffing & Schema Inspection Snippets

```sh
# Flatten nested JSON objects/arrays into dot-separated key=value lines for grep/diff
# Usage: curl -s https://api.example.com/v1/user | jq_flatten
jq_flatten() {
  jq -r '
    paths(scalars) as $p
    | [($p | map(tostring) | join(".")), (getpath($p) | tojson)]
    | "\(.[0])=\(.[1])"
  '
}

# Infer recursive JSON schema/types, collapsing heterogeneous array items with unique
# Usage: cat response.json | jq_schema
jq_schema() {
  jq '
    def schema:
      if type == "object" then with_entries(.value |= schema)
      elif type == "array" then (map(schema) | unique)
      else type
      end;
    schema
  '
}

# Canonicalize keys and run unified diff on two JSON files or process substitutions
# Usage: jq_diff staging.json prod.json
# Usage: jq_diff <(curl -s $URL_A) <(curl -s $URL_B)
jq_diff() {
  local a="${1:?Usage: jq_diff <file_a.json> <file_b.json>}"
  local b="${2:?Usage: jq_diff <file_a.json> <file_b.json>}"
  diff -u <(jq -S . "$a") <(jq -S . "$b")
}

# List all paths containing null, empty strings, empty arrays, or empty objects
# Usage: cat response.json | jq_empties
jq_empties() {
  jq -r '
    paths(
      . == null or . == "" or
      ((type == "array" or type == "object") and length == 0)
    ) as $p
    | [($p | map(tostring) | join(".")), (getpath($p) | tojson)]
    | "\(.[0]) -> \(.[1])"
  '
}

# Convert an array of heterogeneous JSON objects to CSV with full union of keys
# Usage: cat users.json | jq_csv > users.csv
jq_csv() {
  jq -r '
    if (type != "array" or length == 0) then empty
    else
      (map(keys_unsorted) | add | unique) as $cols
      | $cols,
        (.[] | [.[$cols[]] | if . == null then "" elif type == "object" or type == "array" then tojson else . end])
      | @csv
    end
  '
}

# Decode JWT header and payload from raw token or stdin without verifying signature
# Usage: jwt_decode "$TOKEN"
jwt_decode() {
  local tok="${1:-$(cat)}"
  printf '%s\n' "$tok" | awk -F. '{
    for (i = 1; i <= 2; i++) {
      s = $i
      gsub(/-/, "+", s); gsub(/_/, "/", s)
      while (length(s) % 4 != 0) s = s "="
      print s
    }
  }' | while IFS= read -r b64; do
    printf '%s' "$b64" | base64 -d 2>/dev/null || printf '%s' "$b64" | base64 -D 2>/dev/null
    printf '\n'
  done | jq -s '{header: .[0], payload: .[1]}'
}
```

## awk Error-Rate, Status-Code & Latency Percentile Aggregators

```sh
# Aggregate HTTP status codes, class totals, and 4xx/5xx error percentages
# Default column $9 (Nginx/ALB/CLF); pass col index if piped from jq/TSV
# Usage: awk_status 9 < access.log
# Usage: jq -r '.status' api.ndjson | awk_status 1
awk_status() {
  local col="${1:-9}"
  awk -v c="$col" '
    $c ~ /^[1-5][0-9][0-9]$/ {
      code = $c
      cls = substr(code, 1, 1) "xx"
      codes[code]++
      classes[cls]++
      total++
    }
    END {
      if (total == 0) { print "No valid HTTP status codes found." > "/dev/stderr"; exit 1 }
      printf "TOTAL=%d  2xx=%d (%.2f%%)  3xx=%d (%.2f%%)  4xx=%d (%.2f%%)  5xx=%d (%.2f%%)\n",
        total,
        classes["2xx"]+0, (classes["2xx"]/total)*100,
        classes["3xx"]+0, (classes["3xx"]/total)*100,
        classes["4xx"]+0, (classes["4xx"]/total)*100,
        classes["5xx"]+0, (classes["5xx"]/total)*100
      for (k in codes) printf "  %s\t%d\t%.2f%%\n", k, codes[k], (codes[k]/total)*100 | "sort -k1,1"
    }
  '
}

# Portable POSIX latency summary (min, avg, p50, p90, p95, p99, max) on numeric column
# Usage: jq -r '.duration_ms // empty' api.ndjson | awk_pct 1
# Usage: awk_pct 11 < nginx_with_rt.log
awk_pct() {
  local col="${1:-1}"
  awk -v c="$col" '$c ~ /^-?[0-9]+(\.[0-9]+)?$/ { print $c }' | sort -n | awk '
    function qidx(n, p,   i) {
      i = int(n * p)
      if (n * p > i) i++
      return (i < 1 ? 1 : (i > n ? n : i))
    }
    { a[NR] = $1; sum += $1 }
    END {
      if (NR == 0) { print "n=0" > "/dev/stderr"; exit 1 }
      printf "n=%d min=%.3f avg=%.3f p50=%.3f p90=%.3f p95=%.3f p99=%.3f max=%.3f\n",
        NR, a[1], sum / NR,
        a[qidx(NR, 0.50)],
        a[qidx(NR, 0.90)],
        a[qidx(NR, 0.95)],
        a[qidx(NR, 0.99)],
        a[NR]
    }
  '
}

# Rank top slow endpoints/keys by cumulative time, average, and max latency
# Usage: jq -r '[.path, .duration_ms] | @tsv' api.ndjson | awk_top_slow 1 2 15
awk_top_slow() {
  local key_col="${1:-1}"
  local lat_col="${2:-2}"
  local top_n="${3:-15}"
  awk -v kc="$key_col" -v lc="$lat_col" '
    $lc ~ /^-?[0-9]+(\.[0-9]+)?$/ {
      k = $kc; v = $lc + 0
      cnt[k]++
      sum[k] += v
      if (!(k in max) || v > max[k]) max[k] = v
      if (!(k in min) || v < min[k]) min[k] = v
    }
    END {
      for (k in cnt) {
        printf "%s\t%d\t%.3f\t%.3f\t%.3f\t%.3f\n",
          k, cnt[k], sum[k], sum[k]/cnt[k], min[k], max[k]
      }
    }
  ' | sort -t $'\t' -k3,3nr | head -n "$top_n" | awk -F '\t' '
    BEGIN { printf "%-40s\tCOUNT\tTOTAL\tAVG\tMIN\tMAX\n", "KEY" }
    { printf "%-40s\t%s\t%s\t%s\t%s\t%s\n", $1, $2, $3, $4, $5, $6 }
  ' | column -t -s $'\t'
}

# Time-bucketed request volume and 5xx error rate per minute (prefix length 16 for ISO-8601)
# Usage: jq -r '[.timestamp, .status] | @tsv' api.ndjson | awk_rate_window 1 2 16
awk_rate_window() {
  local ts_col="${1:-1}"
  local st_col="${2:-2}"
  local prefix_len="${3:-16}"
  awk -v tc="$ts_col" -v sc="$st_col" -v plen="$prefix_len" '
    {
      b = substr($tc, 1, plen)
      tot[b]++
      if ($sc ~ /^5[0-9][0-9]$/) e5[b]++
      if ($sc ~ /^4[0-9][0-9]$/) e4[b]++
    }
    END {
      for (b in tot) {
        printf "%s\t%d\t%d\t%d\t%.2f%%\n",
          b, tot[b], e4[b]+0, e5[b]+0, ((e5[b]+0)/tot[b])*100
      }
    }
  ' | sort -k1,1 | awk -F '\t' '
    BEGIN { printf "BUCKET\tREQ\t4XX\t5XX\t5XX_RATE\n" }
    { print }
  ' | column -t -s $'\t'
}
```

## NDJSON Stream & Multi-Line Stack Trace Slicers

```sh
# Repair mixed stdout/stderr streams: keep valid JSON compact; wrap raw lines as {"_raw":...}
# Usage: cat mixed_container.log | ndjson_wrap > clean.ndjson
ndjson_wrap() {
  jq -Rc 'fromjson? // {"_raw": .}'
}

# Drop non-JSON noise and pretty-print or compact-normalize valid JSON records in stream
# Usage: cat mixed.log | ndjson_clean
ndjson_clean() {
  jq -Rc 'fromjson? | select(type == "object" or type == "array")'
}

# Extract multi-line stack traces/log blocks matching a filter pattern
# Arg1: regex marking start of a new log record; Arg2: regex that must match inside block
# Usage: awk_stack_slice '^[0-9]{4}-[0-9]{2}-[0-9]{2}' 'NullPointerException|OutOfMemoryError' < app.log
# Usage: awk_stack_slice '^panic:|^goroutine ' 'timeout' < go.stderr
awk_stack_slice() {
  local start_re="${1:?Usage: awk_stack_slice <record_start_regex> [match_regex]}"
  local match_re="${2:-.}"
  awk -v sr="$start_re" -v mr="$match_re" '
    $0 ~ sr {
      if (buf != "" && buf ~ mr) print buf "\n---"
      buf = $0
      next
    }
    { buf = (buf == "" ? $0 : buf "\n" $0) }
    END { if (buf != "" && buf ~ mr) print buf }
  '
}

# Slice log lines between two regex markers (inclusive) for incident start/stop windows
# Usage: awk_between 'Starting migration v42' 'Migration failed|Migration complete' < deploy.log
awk_between() {
  local start_re="${1:?Usage: awk_between <start_regex> <end_regex>}"
  local end_re="${2:?Usage: awk_between <start_regex> <end_regex>}"
  awk -v s="$start_re" -v e="$end_re" '
    $0 ~ s { active = 1 }
    active { print }
    active && $0 ~ e && $0 !~ s { active = 0; print "---" }
  '
}

# Profile key presence frequency across large NDJSON streams without loading array into RAM
# Usage: cat events.ndjson | ndjson_key_profile
ndjson_key_profile() {
  jq -n '
    reduce (inputs | select(type == "object")) as $obj (
      {_docs: 0};
      ._docs += 1
      | reduce ($obj | keys_unsorted[]) as $k (.; .[$k] += 1)
    )
    | ._docs as $n
    | del(._docs)
    | to_entries
    | sort_by(-.value)
    | ["TOTAL_DOCS", $n], (.[] | [.key, .value, ((.value / $n * 10000 | round) / 100 | "\(.)%")])
    | @tsv
  ' | column -t -s $'\t'
}

# Unbuffered live tailer for Kubernetes/systemd JSON logs with colorized level summary
# Usage: kubectl logs -f deploy/api | jlog_tail error
jlog_tail() {
  local lvl="${1:-}"
  jq --unbuffered -Rr --arg lvl "$lvl" '
    fromjson?
    | select(type == "object")
    | select($lvl == "" or ((.level // .lvl // .severity // "") | tostring | ascii_downcase) == ($lvl | ascii_downcase))
    | "\(.timestamp // .ts // .time // "-") [\((.level // .lvl // "-") | tostring | ascii_upcase)] \(.service // "-") :: \(.msg // .message // "-") \(if (.error // .err) then "ERR=" + ((.error // .err) | tostring) else "" end)"
  '
}
```

## Drop-In ~/.bashrc & ~/.zshrc Sourcing Guide with Examples

Save all snippets from Sections 1–4 into `~/.config/shell/triage.sh`, verify dependencies (`jq >= 1.6`, `awk`, `column`, `sort`), and source idempotently in both shells:

```sh
mkdir -p ~/.config/shell
# Paste Sections 1-4 into ~/.config/shell/triage.sh, then validate syntax:
bash -n ~/.config/shell/triage.sh && zsh -n ~/.config/shell/triage.sh
```

Add to **`~/.bashrc`**:

```sh
# JSON & log triage snippets
[[ -r "${HOME}/.config/shell/triage.sh" ]] && source "${HOME}/.config/shell/triage.sh"
```

Add to **`~/.zshrc`**:

```zsh
# JSON & log triage snippets
[[ -r "${HOME}/.config/shell/triage.sh" ]] && source "${HOME}/.config/shell/triage.sh"
```

Reload active shell:

```sh
source ~/.bashrc   # or: source ~/.zshrc
```

### Triage Pipeline Examples

1. **Isolate 5xx errors in a noisy container log, render a readable table, and inspect latency percentiles:**

```sh
kubectl logs deploy/checkout --since=30m \
  | jlog_filter "" '.status >= 500' \
  | tee /tmp/5xx.ndjson \
  | jlog_table

jq -r '.duration_ms // empty' /tmp/5xx.ndjson | awk_pct 1
```

2. **Find slow endpoints and per-minute 5xx spikes from an NDJSON API log:**

```sh
jq -r '[.path, .duration_ms] | @tsv' /var/log/api/access.ndjson | awk_top_slow 1 2 10
jq -r '[.timestamp, .status] | @tsv' /var/log/api/access.ndjson | awk_rate_window 1 2 16
```

3. **Compare staging vs. production API responses after stripping secrets and flattening keys:**

```sh
jq_diff \
  <(curl -sS
