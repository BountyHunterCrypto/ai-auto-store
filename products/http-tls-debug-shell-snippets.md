# HTTP, TLS & Webhook Debugging Shell Snippets (.sh)


## DNS, TCP, TLS & TTFB Timing Breakdown Wrapper (curl-trace)

```bash
# Compatible with Bash 4+ and Zsh. Save to ~/.config/shell/http-debug.sh and source.

curl-trace() {
  local show_body=0
  local curl_args=()
  local arg

  for arg in "$@"; do
    case "$arg" in
      --body) show_body=1 ;;
      -h|--help)
        printf 'Usage: curl-trace [--body] [curl_args...] <url>\n' >&2
        return 0
        ;;
      *) curl_args+=("$arg") ;;
    esac
  done

  if (( ${#curl_args[@]} == 0 )); then
    printf 'Usage: curl-trace [--body] [curl_args...] <url>\n' >&2
    return 1
  fi

  local body_dest="/dev/null"
  (( show_body )) && body_dest="/dev/stdout"

  local fmt
  fmt='%{http_code}\t%{http_version}\t%{scheme}\t%{remote_ip}\t%{remote_port}\t'
  fmt+='%{ssl_verify_result}\t%{size_download}\t%{speed_download}\t'
  fmt+='%{time_namelookup}\t%{time_connect}\t%{time_appconnect}\t'
  fmt+='%{time_pretransfer}\t%{time_redirect}\t%{time_starttransfer}\t%{time_total}\n'

  local metrics
  metrics=$(LC_ALL=C curl -sS -o "$body_dest" -w "$fmt" "${curl_args[@]}") || return $?

  LC_ALL=C awk -F'\t' '
  {
    code=$1; ver=$2; scheme=$3; ip=$4; port=$5; ssl=$6; size=$7; speed=$8;
    dns=$9*1000; conn=$10*1000; app=$11*1000; pre=$12*1000; redir=$13*1000; ttfb=$14*1000; tot=$15*1000;

    tcp = (conn > dns) ? conn - dns : 0;
    tls = (app > conn) ? app - conn : 0;
    base_ttfb = (app > 0) ? app : ((conn > 0) ? conn : dns);
    srv = (ttfb > base_ttfb) ? ttfb - base_ttfb : 0;
    xfer = (tot > ttfb) ? tot - ttfb : 0;

    printf "\n--- curl-trace ----------------------------------------\n" > "/dev/stderr"
    printf "Target      : %s:%s (HTTP/%s, %s, status=%s, ssl_verify=%s)\n", ip, port, ver, scheme, code, ssl > "/dev/stderr"
    printf "Payload     : %.0f bytes (%.2f KB/s)\n", size, speed/1024 > "/dev/stderr"
    printf "DNS Lookup  : %8.2f ms  (total: %.2f ms)\n", dns, dns > "/dev/stderr"
    printf "TCP Connect : %8.2f ms  (total: %.2f ms)\n", tcp, conn > "/dev/stderr"
    printf "TLS Handshk : %8.2f ms  (total: %.2f ms)\n", tls, app > "/dev/stderr"
    if (redir > 0) {
      printf "Redirects   : %8.2f ms\n", redir > "/dev/stderr"
    }
    printf "Server Wait : %8.2f ms  (TTFB : %.2f ms)\n", srv, ttfb > "/dev/stderr"
    printf "Transfer    : %8.2f ms  (Total: %.2f ms)\n", xfer, tot > "/dev/stderr"
    printf "-------------------------------------------------------\n" > "/dev/stderr"
  }' <<< "$metrics"
}
```

**Usage & Flags:**
- `curl-trace https://api.example.com/v1/health` — prints timing breakdown to `stderr`, discards body.
- `curl-trace --body -H "Accept: application/json" https://api.example.com/v1/users` — prints response body to `stdout` and timing table to `stderr`.
- `curl-trace --resolve api.example.com:443:10.0.1.25 https://api.example.com/` — bypasses DNS to isolate TCP/TLS/origin latency.
- `ssl_verify=0` indicates valid chain verification; non-zero maps to OpenSSL `X509_V_ERR_*` codes.

---

## SSL/TLS Certificate Chain, Expiry & SAN Inspector (cert-check)

```bash
cert-check() {
  local target=""
  local sni=""
  local starttls=""
  local warn_days=30

  while (( $# > 0 )); do
    case "$1" in
      --sni) sni="$2"; shift 2 ;;
      --starttls) starttls="$2"; shift 2 ;; # smtp, postgres, imap, ftp
      --warn-days) warn_days="$2"; shift 2 ;;
      -h|--help)
        printf 'Usage: cert-check [--sni <host>] [--starttls <proto>] [--warn-days <n>] <host[:port]>\n' >&2
        return 0
        ;;
      *) target="$1"; shift ;;
    esac
  done

  if [[ -z "$target" ]]; then
    printf 'Usage: cert-check [--sni <host>] [--starttls <proto>] <host[:port]>\n' >&2
    return 1
  fi

  local host="${target%%:*}"
  local port="${target##*:}"
  [[ "$host" == "$port" ]] && port="443"
  [[ -z "$sni" ]] && sni="$host"

  local st_args=()
  [[ -n "$starttls" ]] && st_args=(-starttls "$starttls")

  local raw
  raw=$(openssl s_client -showcerts -servername "$sni" -connect "${host}:${port}" "${st_args[@]}" </dev/null 2>&1)

  if ! grep -q "BEGIN CERTIFICATE" <<< "$raw"; then
    printf 'TLS handshake failed for %s:%s (SNI: %s)\n' "$host" "$port" "$sni" >&2
    printf '%s\n' "$raw" | grep -E "error|errno|connect|Verify" >&2
    return 1
  fi

  printf '=== TLS Session (%s:%s | SNI: %s) ===\n' "$host" "$port" "$sni"
  awk '
    /Protocol  :/ || /Cipher    :/ || /Verify return code:/ {
      gsub(/^[ \t]+/, ""); print
    }
  ' <<< "$raw"

  printf '\n=== Certificate Chain ===\n'
  local idx=0
  local pem=""
  local in_cert=0
  local line
  while IFS= read -r line; do
    if [[ "$line" == *"-----BEGIN CERTIFICATE-----"* ]]; then
      in_cert=1
      pem="$line"$'\n'
    elif [[ "$line" == *"-----END CERTIFICATE-----"* ]]; then
      pem+="$line"$'\n'
      in_cert=0
      local info not_after exp_epoch now_epoch days_left status_tag
      info=$(openssl x509 -noout -subject -issuer -dates -fingerprint -sha256 <<< "$pem")
      not_after=$(awk -F= '/^notAfter=/{print $2}' <<< "$info")

      # Portable date-to-epoch (GNU date, BSD/macOS date, or python3 fallback)
      if date -d "$not_after" +%s >/dev/null 2>&1; then
        exp_epoch=$(date -d "$not_after" +%s)
      elif date -j -f "%b %d %T %Y %Z" "$not_after" +%s >/dev/null 2>&1; then
        exp_epoch=$(date -j -f "%b %d %T %Y %Z" "$not_after" +%s)
      else
        exp_epoch=$(python3 -c 'import sys,email.utils; print(int(email.utils.parsedate_to_datetime(sys.argv[1]).timestamp()))' "$not_after" 2>/dev/null || echo 0)
      fi

      now_epoch=$(date +%s)
      days_left=$(( (exp_epoch - now_epoch) / 86400 ))
      status_tag="OK"
      (( days_left < warn_days )) && status_tag="EXPIRING_SOON"
      (( days_left < 0 )) && status_tag="EXPIRED"

      printf '[%d] (%s, %dd remaining)\n' "$idx" "$status_tag" "$days_left"
      sed 's/^/  /' <<< "$info"

      if (( idx == 0 )); then
        local sans
        sans=$(openssl x509 -noout -text <<< "$pem" | awk '/X509v3 Subject Alternative Name:/{getline; gsub(/^[ \t]+/, ""); print}')
        [[ -n "$sans" ]] && printf '  SANs=%s\n' "$sans"
      fi
      (( idx++ ))
    elif (( in_cert )); then
      pem+="$line"$'\n'
    fi
  done <<< "$raw"
}
```

**Usage & Notes:**
- `cert-check api.github.com` — inspects leaf cert, intermediates, SANs, SHA-256 fingerprint, TLS version/cipher, and days to expiry.
- `cert-check --sni internal.svc.local 10.20.30.40:8443` — verifies cert behind an L4 load balancer or IP using explicit SNI.
- `cert-check --starttls postgres db.example.com:5432` — inspects PostgreSQL/SMTP/IMAP STARTTLS certificates.

---

## CORS Preflight & Response Header Diffing Function (cors-check)

```bash
cors-check() {
  local url="$1"
  local origin="${2:-https://app.example.com}"
  local method="${3:-POST}"
  local req_headers="${4:-Authorization,Content-Type}"

  if [[ -z "$url" ]]; then
    printf 'Usage: cors-check <url> [origin] [method] [req_headers]\n' >&2
    return 1
  fi

  local preflight actual
  preflight=$(curl -sS -D - -o /dev/null -X OPTIONS "$url" \
    -H "Origin: $origin" \
    -H "Access-Control-Request-Method: $method" \
    -H "Access-Control-Request-Headers: $req_headers" | tr -d '\r')

  actual=$(curl -sS -D - -o /dev/null -X "$method" "$url" \
    -H "Origin: $origin" | tr -d '\r')

  printf '=== 1. Preflight (OPTIONS -> %s) ===\n' "$url"
  printf 'Origin: %s | Req-Method: %s | Req-Headers: %s\n' "$origin" "$method" "$req_headers"
  grep -iE '^(HTTP/|access-control-|vary:|cache-control:)' <<< "$preflight" | sed 's/^/  /'

  printf '\n=== 2. Actual Request (%s -> %s) ===\n' "$method" "$url"
  grep -iE '^(HTTP/|access-control-|vary:|set-cookie:)' <<< "$actual" | sed 's/^/  /'

  printf '\n=== 3. Diagnostics ===\n'
  local pre_status acao acac acam acah vary
  pre_status=$(awk 'NR==1{print $2}' <<< "$preflight")
  acao=$(awk -F': *' 'tolower($1)=="access-control-allow-origin"{print $2}' <<< "$preflight" | tail -n1)
  acac=$(awk -F': *' 'tolower($1)=="access-control-allow-credentials"{print $2}' <<< "$preflight" | tail -n1)
  acam=$(awk -F': *' 'tolower($1)=="access-control-allow-methods"{print $2}' <<< "$preflight" | tail -n1)
  acah=$(awk -F': *' 'tolower($1)=="access-control-allow-headers"{print $2}' <<< "$preflight" | tail -n1)
  vary=$(awk -F': *' 'tolower($1)=="vary"{print $2}' <<< "$preflight" | tr '\n' ',')

  [[ "$pre_status" =~ ^20[04]$ ]] || printf '  [WARN] Preflight status is %s (expected 200 or 204)\n' "$pre_status"
  [[ -z "$acao" ]] && printf '  [FAIL] Missing Access-Control-Allow-Origin on preflight\n'
  if [[ "$acao" == "*" && "${acac,,}" == "true" ]]; then
    printf '  [FAIL] Spec violation: ACAO="*" cannot be combined with Allow-Credentials: true\n'
  fi
  if [[ "$acao" == "$origin" && "${vary,,}" != *"origin"* ]]; then
    printf '  [WARN] Dynamic ACAO reflected without "Vary: Origin" (CDN cache poisoning risk)\n'
  fi
  if [[ -n "$acam" && "$acam" != "*" && "${acam,,}" != *"${method,,}"* ]]; then
    printf '  [FAIL] Requested method "%s" not in Allow-Methods: %s\n' "$method" "$acam"
  fi
  if [[ -n "$acah" && "$acah" != "*" ]]; then
    local h
    IFS=',' read -r -a _hdrs <<< "$req_headers"
    for h in "${_hdrs[@]}"; do
      h="${h//[[:space:]]/}"
      if [[ "${acah,,}" != *"${h,,}"* ]]; then
        printf '  [FAIL] Requested header "%s" missing from Allow-Headers: %s\n' "$h" "$acah"
      fi
    done
  fi
  printf '  Done.\n'
}

header-diff() {
  if (( $# < 2 )); then
    printf 'Usage: header-diff <url_a> <url_b> [curl_args...]\n' >&2
    return 1
  fi
  local url_a="$1" url_b="$2"
  shift 2

  _norm_hdrs() {
    curl -sS -D - -o /dev/null "$@" "$1" | tr -d '\r' | awk '
      NR==1 { print "00-status: " $0; next }
      /^[[:space:]]*$/ { next }
      {
        idx = index($0, ":")
        if (idx > 0) {
          k = tolower(substr($0, 1, idx-1))
          v = substr($0, idx+1)
          gsub(/^[ \t]+/, "", v)
          if (k ~ /^(date|etag|x-request-id|cf-ray|x-amz-request-id|age)$/) next
          print k ": " v
        }
      }' | LC_ALL=C sort
  }

  local tmp_a tmp_b
  tmp_a=$(mktemp) tmp_b=$(mktemp)
  _norm_hdrs "$url_a" "$@" > "$tmp_a"
  _norm_hdrs "$url_b" "$@" > "$tmp_b"

  diff -u --label "$url_a" --label "$url_b" "$tmp_a" "$tmp_b"
  local rc=$?
  rm -f "$tmp_a" "$tmp_b"
  (( rc == 0 )) && printf 'Headers match (excluding volatile request/date headers).\n'
  return $rc
}
```

**Usage:**
- `cors-check https://api.example.com/v1/orders https://app.example.com PUT "Authorization,X-Trace-Id"`
- `header-diff https://staging.api.example.com/health https://api.example.com/health -H "Accept: application/json"`

---

## Retry, Rate-Limit & Status-Code Burst Tester (http-probe)

```bash
http-probe() {
  local count=20
  local concurrency=5
  local method="GET"
  local data=""
  local headers=()
  local url=""

  while (( $# > 0 )); do
    case "$1" in
      -n) count="$2"; shift 2 ;;
      -c) concurrency="$2"; shift 2 ;;
      -X) method="$2"; shift 2 ;;
      -d) data="$2"; shift 2 ;;
      -H) headers+=("$2"); shift 2 ;;
      -h|--help)
        printf 'Usage: http-probe [-n count] [-c concurrency] [-X method] [-H hdr]... [-d data] <url>\n' >&2
        return 0
        ;;
      *) url="$1"; shift ;;
    esac
  done

  if [[ -z "$url" ]]; then
    printf 'Usage: http-probe [-n count] [-c concurrency] [-X method] [-H hdr]... [-d data] <url>\n' >&2
    return 1
  fi

  local tmp_cfg tmp_hdr tmp_res
  tmp_cfg=$(mktemp)
  tmp_hdr=$(mktemp)
  tmp_res=$(mktemp)

  {
    printf 'url = "%s"\n' "$url"
    printf 'request = "%s"\n' "$method"
    printf 'silent\nshow-error\n'
    local h
    for h in "${headers[@]}"; do
      printf 'header = "%s"\n' "${h//\"/\\\"}"
    done
    [[ -n "$data" ]] && printf 'data = "%s"\n' "${data//\"/\\\"}"
  } > "$tmp_cfg"

  # Probe headers once to detect rate-limit policy
  curl -sS -K "$tmp_cfg" -D "$tmp_hdr" -o /dev/null
  local rl_hdrs
  rl_hdrs=$(tr -d '\r' < "$tmp_hdr" | grep -iE '^(retry-after|(x-)?ratelimit-)' || true)

  # Burst execution
  seq 1 "$count" | xargs -n 1 -P "$concurrency" -I {} \
    sh -c 'LC_ALL=C curl -K "$1" -o /dev/null -w "%{http_code}\t%{time_total}\n"' _ "$tmp_cfg" > "$tmp_res"

  printf '=== http-probe (%d requests, concurrency=%d, %s %s) ===\n' "$count" "$concurrency" "$method" "$url"
  printf 'Status Distribution:\n'
  awk '{ c[$1]++ } END { for (k in c) printf "  HTTP %-4s : %d\n", k, c[k] }' "$tmp_res" | sort

  printf 'Latency (ms):\n'
  LC_ALL=C sort -n -k2 "$tmp_res" | awk '
  {
    t[NR] = $2 * 1000
    sum += t[NR]
  }
  END {
    if (NR == 0) exit
    p50 = t[int((NR-1)*0.50)+1]
    p95 = t[int((NR-1)*0.95)+1]
    p99 = t[int((NR-1)*0.99)+1]
    printf "  min=%.2f  p50=%.2f  p95=%.2f  p99=%.2f  max=%.2f  avg=%.2f\n", t[1], p50, p95, p99, t[NR], sum/NR
  }'

  if [[ -n "$rl_hdrs" ]]; then
    printf 'Rate-Limit Headers (sample):\n'
    sed 's/^/  /' <<< "$rl_hdrs"
  fi

  rm -f "$tmp_cfg" "$tmp_hdr" "$tmp_res"
}

http-retry() {
  local max_retries="${HTTP_MAX_RETRIES:-5}"
  local base_delay="${HTTP_BASE_DELAY:-1}"
  local attempt=0
  local tmp_hdr tmp_body
  tmp_hdr=$(mktemp) tmp_body=$(mktemp)

  while true; do
    (( attempt++ ))
    local code
    code=$(curl -sS -D "$tmp_hdr" -o "$tmp_body" -w "%{http_code}" "$@" || echo "000")
    if [[ "$code" =~ ^2[0-9]{2}$ || ( "$code" =~ ^4[0-9]{2}$ && "$code" != "429" && "$code" != "408" ) ]]; then
      cat "$tmp_body"
      rm -f "$tmp_hdr" "$tmp_body"
      [[ "$code" =~ ^2[0-9]{2}$ ]] && return 0 || return 1
    fi

    if (( attempt > max_retries )); then
      printf '[http-retry] Exhausted %d retries (last status: %s)\n' "$max_retries" "$code" >&2
      cat "$tmp_body" >&2
      rm -f "$tmp_hdr" "$tmp_body"
      return 1
    fi

    local retry_after sleep_s jitter
    retry_after=$(tr -d '\r' < "$tmp_hdr" | awk -F': *' 'tolower($1)=="retry-after" && $2 ~ /^[0-9]+$/ {print $2; exit}')
    if [[ -n "$retry_after" ]]; then
      sleep_s="$retry_after"
    else
      jitter=$(( RANDOM % 1000 ))
      sleep_s=$(LC_ALL=C awk -v b="$base_delay" -v a="$attempt" -v j="$jitter" 'BEGIN { printf "%.3f", (b * (2^(a-1))) * (0.5 + j/2000) }')
    fi
    printf '[http-retry] attempt=%d status=%s retrying in %ss...\n' "$attempt" "$code" "$sleep_s" >&2
    sleep "$sleep_s"
  done
}
```

**Usage:**
- `http-probe -n 100 -c 10 -H "Authorization: Bearer $TOKEN" https://api.example.com/v1/items`
- `HTTP_MAX_RETRIES=4 http-retry -X POST -d '{"event":"sync"}' https://api.example.com/v1/jobs` — honors `Retry-After` on 429/503, falls back to exponential backoff + jitter.

---

## Zero-Dependency Local Webhook & Request Echo Listener (webhook-echo)

```bash
webhook-echo() {
  local port="${1:-8080}"
  local status_code="${2:-200}"
  local delay_ms="${3:-0}"
  local log_file="${WEBHOOK_LOG_FILE:-}"

  python3 - "$port" "$status_code" "$delay_ms" "$log_file" <<'PYEOF'
import sys, json, time, signal
from datetime import
