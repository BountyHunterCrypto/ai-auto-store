# AWS CLI, IAM & CloudWatch Triage Shell Snippets (.sh)

## Safe Bootstrap

```bash
#!/usr/bin/env bash
# aws-triage.sh — Source for interactive triage:  source ./aws-triage.sh
# Or invoke a single function:                    ./aws-triage.sh aws_whoami

_AWS_TRIAGE_SOURCED=0
if [[ "${BASH_SOURCE[0]}" != "${0}" ]]; then
  _AWS_TRIAGE_SOURCED=1
else
  set -euo pipefail
fi

# Prevent broken interactive shells when sourced; enforce safe defaults per-call
export AWS_PAGER=""
export AWS_CLI_AUTO_PROMPT="${AWS_CLI_AUTO_PROMPT:-off}"
export AWS_DEFAULT_OUTPUT="${AWS_DEFAULT_OUTPUT:-json}"
export AWS_TRIAGE_DRYRUN="${AWS_TRIAGE_DRYRUN:-0}"

_aws_triage_die() {
  printf '[aws-triage] ERROR: %s\n' "$*" >&2
  return 1
}

_aws_triage_require() {
  local bin missing=0
  for bin in "$@"; do
    command -v "$bin" >/dev/null 2>&1 || {
      printf '[aws-triage] missing dependency: %s\n' "$bin" >&2
      missing=1
    }
  done
  (( missing == 0 ))
}

_aws_triage_check_deps() {
  _aws_triage_require aws jq || return 1
  local ver
  ver="$(aws --version 2>&1 | awk '{print $1}' | cut -d/ -f2)"
  if [[ "${ver%%.*}" -lt 2 ]]; then
    printf '[aws-triage] WARN: AWS CLI v2 recommended (found %s)\n' "$ver" >&2
  fi
}

# Portable epoch helpers (GNU date & BSD/macOS date)
_epoch_now_s() { date -u +%s; }

_epoch_ago_s() {
  local mins="${1:-60}"
  printf '%d\n' $(( $(date -u +%s) - mins * 60 ))
}

_epoch_ago_ms() {
  local mins="${1:-60}"
  printf '%d\n' $(( ( $(date -u +%s) - mins * 60 ) * 1000 ))
}

_ms_to_iso() {
  local ms="$1" s=$(( ms / 1000 ))
  if date -u -d "@${s}" +%Y-%m-%dT%H:%M:%SZ >/dev/null 2>&1; then
    date -u -d "@${s}" +%Y-%m-%dT%H:%M:%SZ
  else
    date -u -r "${s}" +%Y-%m-%dT%H:%M:%SZ
  fi
}

_iso_ago() {
  local mins="${1:-60}" s=$(( $(date -u +%s) - mins * 60 ))
  if date -u -d "@${s}" +%Y-%m-%dT%H:%M:%SZ >/dev/null 2>&1; then
    date -u -d "@${s}" +%Y-%m-%dT%H:%M:%SZ
  else
    date -u -r "${s}" +%Y-%m-%dT%H:%M:%SZ
  fi
}

_aws_triage_check_deps || {
  (( _AWS_TRIAGE_SOURCED == 1 )) && return 1 || exit 1
}
```

## Profile & Region Context Helpers

```bash
# Show active env overrides, resolved profile/region, and SSO/session status
aws_ctx() {
  printf 'AWS_PROFILE       = %s\n' "${AWS_PROFILE:-<unset (default)>}"
  printf 'AWS_REGION        = %s\n' "${AWS_REGION:-${AWS_DEFAULT_REGION:-<unset>}}"
  printf 'AWS_ROLE_ARN      = %s\n' "${AWS_ROLE_ARN:-<unset>}"
  printf 'AWS_SESSION_TOKEN = %s\n' "${AWS_SESSION_TOKEN:+<set>}"
  printf 'AWS_ENDPOINT_URL  = %s\n' "${AWS_ENDPOINT_URL:-<unset>}"
  printf 'AWS_TRIAGE_DRYRUN = %s\n' "${AWS_TRIAGE_DRYRUN:-0}"
  printf 'config region     = %s\n' "$(aws configure get region 2>/dev/null || printf '<unset>')"
  printf 'config account    = %s\n' "$(aws sts get-caller-identity --query Account --output text 2>/dev/null || printf '<no valid creds>')"
}

# List configured profiles with region and sso_start_url / role_arn
aws_profiles() {
  local p region role sso
  while IFS= read -r p; do
    [[ -z "$p" ]] && continue
    region="$(aws configure get region --profile "$p" 2>/dev/null || printf '-')"
    role="$(aws configure get role_arn --profile "$p" 2>/dev/null || printf '-')"
    sso="$(aws configure get sso_start_url --profile "$p" 2>/dev/null || printf '-')"
    printf '%-28s region=%-16s role=%s sso=%s\n' "$p" "$region" "$role" "$sso"
  done < <(aws configure list-profiles | sort)
}

# Switch profile (and optional region) cleanly, clearing stale temp creds
aws_use() {
  local profile="${1:-}" region="${2:-}"
  [[ -n "$profile" ]] || { _aws_triage_die "usage: aws_use <profile> [region]"; return 1; }
  if ! aws configure list-profiles | grep -Fxq "$profile"; then
    _aws_triage_die "profile not found: $profile"
    return 1
  fi
  unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_SECURITY_TOKEN AWS_ROLE_ARN
  export AWS_PROFILE="$profile"
  if [[ -n "$region" ]]; then
    export AWS_REGION="$region"
    export AWS_DEFAULT_REGION="$region"
  else
    local cfg_region
    cfg_region="$(aws configure get region --profile "$profile" 2>/dev/null || true)"
    if [[ -n "$cfg_region" ]]; then
      export AWS_REGION="$cfg_region"
      export AWS_DEFAULT_REGION="$cfg_region"
    fi
  fi
  aws sts get-caller-identity --output table 2>/dev/null || {
    printf '[aws-triage] creds expired/invalid; run: aws sso login --profile %s\n' "$profile" >&2
    return 1
  }
}

# Switch region only
aws_region() {
  local region="${1:-}"
  [[ -n "$region" ]] || { printf '%s\n' "${AWS_REGION:-${AWS_DEFAULT_REGION:-$(aws configure get region)}}"; return 0; }
  export AWS_REGION="$region"
  export AWS_DEFAULT_REGION="$region"
  aws_ctx
}

# Run a single command against another region without mutating current shell
aws_in() {
  local region="${1:-}"; shift || true
  [[ -n "$region" && $# -gt 0 ]] || { _aws_triage_die "usage: aws_in <region> <aws-args...>"; return 1; }
  AWS_REGION="$region" AWS_DEFAULT_REGION="$region" aws --region "$region" "$@"
}

# SSO login and immediately verify identity
aws_sso() {
  local profile="${1:-${AWS_PROFILE:-}}"
  [[ -n "$profile" ]] || { _aws_triage_die "usage: aws_sso <profile>"; return 1; }
  aws sso login --profile "$profile" && aws_use "$profile"
}

# Clear assumed-role env vars and return to base profile
aws_unassume() {
  unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_SECURITY_TOKEN AWS_CREDENTIAL_EXPIRATION
  aws_ctx
}
```

## STS Identity, Assume-Role & IAM Permission Triage

```bash
# Compact caller identity + IAM session source hint
aws_whoami() {
  aws sts get-caller-identity --output json | jq '{
    Account,
    UserId,
    Arn,
    Region: (env.AWS_REGION // env.AWS_DEFAULT_REGION // "default"),
    Profile: (env.AWS_PROFILE // "default"),
    TempCreds: ((env.AWS_SESSION_TOKEN // "") | length > 0)
  }'
}

# Assume role into current shell (exports AWS_* temp creds)
# Optional 3rd arg: external-id; 4th arg: duration seconds (default 3600)
aws_assume() {
  local role_arn="${1:-}" session="${2:-triage-$(id -un)-$$}" ext_id="${3:-}" duration="${4:-3600}"
  [[ -n "$role_arn" ]] || { _aws_triage_die "usage: aws_assume <role-arn> [session-name] [external-id] [duration-sec]"; return 1; }
  local -a cmd=(aws sts assume-role --role-arn "$role_arn" --role-session-name "$session" --duration-seconds "$duration")
  [[ -n "$ext_id" ]] && cmd+=(--external-id "$ext_id")
  local creds
  creds="$("${cmd[@]}" --query 'Credentials' --output json)" || return 1
  export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_CREDENTIAL_EXPIRATION
  AWS_ACCESS_KEY_ID="$(jq -r '.AccessKeyId' <<<"$creds")"
  AWS_SECRET_ACCESS_KEY="$(jq -r '.SecretAccessKey' <<<"$creds")"
  AWS_SESSION_TOKEN="$(jq -r '.SessionToken' <<<"$creds")"
  AWS_CREDENTIAL_EXPIRATION="$(jq -r '.Expiration' <<<"$creds")"
  printf 'Assumed %s (expires %s)\n' "$role_arn" "$AWS_CREDENTIAL_EXPIRATION"
  aws_whoami
}

# Print shell export commands for an assumed role (safe for eval or copy/paste)
aws_assume_exports() {
  local role_arn="${1:-}" session="${2:-triage-export-$$}"
  [[ -n "$role_arn" ]] || { _aws_triage_die "usage: aws_assume_exports <role-arn> [session-name]"; return 1; }
  aws sts assume-role --role-arn "$role_arn" --role-session-name "$session" --query 'Credentials' --output json |
    jq -r '"export AWS_ACCESS_KEY_ID=\(.AccessKeyId|@sh)\nexport AWS_SECRET_ACCESS_KEY=\(.SecretAccessKey|@sh)\nexport AWS_SESSION_TOKEN=\(.SessionToken|@sh)\nexport AWS_CREDENTIAL_EXPIRATION=\(.Expiration|@sh)"'
}

# Decode STS "encoded authorization failure message"
aws_decode_err() {
  local msg="${1:-}"
  if [[ -z "$msg" && ! -t 0 ]]; then
    msg="$(cat)"
  fi
  [[ -n "$msg" ]] || { _aws_triage_die "usage: aws_decode_err '<encoded-message>'"; return 1; }
  aws sts decode-authorization-message --encoded-message "$msg" --query 'DecodedMessage' --output text | jq .
}

# Simulate IAM action(s) on a principal (role/user ARN) against resource(s)
# Example: aws_iam_sim arn:aws:iam::123456789012:role/app "s3:GetObject,s3:PutObject" "arn:aws:s3:::my-bucket/*"
aws_iam_sim() {
  local principal_arn="${1:-}" actions_csv="${2:-}" resources_csv="${3:-*}"
  [[ -n "$principal_arn" && -n "$actions_csv" ]] || {
    _aws_triage_die "usage: aws_iam_sim <principal-arn> <action1,action2> [resource1,resource2]"
    return 1
  }
  local -a actions resources
  IFS=',' read -r -a actions <<<"$actions_csv"
  IFS=',' read -r -a resources <<<"$resources_csv"
  aws iam simulate-principal-policy \
    --policy-source-arn "$principal_arn" \
    --action-names "${actions[@]}" \
    --resource-arns "${resources[@]}" \
    --output json | jq -r '.EvaluationResults[] | [
      .EvalDecision,
      .EvalActionName,
      .EvalResourceName,
      ((.MatchedStatements // []) | map(.SourcePolicyId) | join(",")),
      ((.MissingContextValues // []) | join(","))
    ] | @tsv' | column -t -s $'\t'
}

# Dump trust policy + all attached managed & inline policy documents for an IAM role
aws_iam_role_dump() {
  local role_name="${1:-}"
  [[ -n "$role_name" ]] || { _aws_triage_die "usage: aws_iam_role_dump <role-name>"; return 1; }
  echo "=== ROLE & TRUST POLICY ==="
  aws iam get-role --role-name "$role_name" --output json | jq '{
    Arn: .Role.Arn,
    MaxSessionDuration: .Role.MaxSessionDuration,
    PermissionsBoundary: .Role.PermissionsBoundary,
    AssumeRolePolicyDocument: .Role.AssumeRolePolicyDocument
  }'
  echo "=== ATTACHED MANAGED POLICIES ==="
  local policy_arn version_id
  while IFS= read -r policy_arn; do
    [[ -z "$policy_arn" ]] && continue
    version_id="$(aws iam get-policy --policy-arn "$policy_arn" --query 'Policy.DefaultVersionId' --output text)"
    printf -- '--- %s (%s) ---\n' "$policy_arn" "$version_id"
    aws iam get-policy-version --policy-arn "$policy_arn" --version-id "$version_id" --query 'PolicyVersion.Document' --output json | jq .
  done < <(aws iam list-attached-role-policies --role-name "$role_name" --query 'AttachedPolicies[].PolicyArn' --output text | tr '\t' '\n')
  echo "=== INLINE POLICIES ==="
  local pname
  while IFS= read -r pname; do
    [[ -z "$pname" ]] && continue
    printf -- '--- inline: %s ---\n' "$pname"
    aws iam get-role-policy --role-name "$role_name" --policy-name "$pname" --query 'PolicyDocument' --output json | jq .
  done < <(aws iam list-role-policies --role-name "$role_name" --query 'PolicyNames[]' --output text | tr '\t' '\n')
}

# Find recent IAM AccessDenied / Unauthorized events in CloudTrail (last N mins, default 60)
aws_ct_denied() {
  local mins="${1:-60}" max="${2:-50}" start
  start="$(_iso_ago "$mins")"
  aws cloudtrail lookup-events \
    --start-time "$start" \
    --max-results "$max" \
    --output json | jq -r '
      .Events[]
      | (.CloudTrailEvent | fromjson) as $e
      | select(($e.errorCode // "") | test("AccessDenied|Unauthorized|Forbidden|SignatureDoesNotMatch|ExpiredToken"; "i"))
      | [
          $e.eventTime,
          $e.errorCode,
          $e.eventSource,
          $e.eventName,
          ($e.userIdentity.arn // $e.userIdentity.type // "-"),
          ($e.sourceIPAddress // "-"),
          ($e.errorMessage // "-")
        ]
      | @tsv' | column -t -s $'\t'
}

# Trace recent CloudTrail events by EventName or Username
aws_ct_lookup() {
  local key="${1:-}" val="${2:-}" mins="${3:-60}"
  [[ -n "$key" && -n "$val" ]] || {
    _aws_triage_die "usage: aws_ct_lookup <EventName|Username|ResourceName|AccessKeyId> <value> [mins=60]"
    return 1
  }
  aws cloudtrail lookup-events \
    --start-time "$(_iso_ago "$mins")" \
    --lookup-attributes "AttributeKey=${key},AttributeValue=${val}" \
    --max-results 50 \
    --output json | jq -r '
      .Events[]
      | (.CloudTrailEvent | fromjson) as $e
      | [$e.eventTime, $e.eventSource, $e.eventName, ($e.errorCode // "OK"), ($e.userIdentity.arn // "-"), ($e.sourceIPAddress // "-")]
      | @tsv' | column -t -s $'\t'
}
```

## CloudWatch Logs Live Tail, Error Filtering & Insights Queries

```bash
# List log groups by prefix with retention & stored size (MB)
cw_groups() {
  local prefix="${1:-}"
  local -a cmd=(aws logs describe-log-groups)
  [[ -n "$prefix" ]] && cmd+=(--log-group-name-prefix "$prefix")
  "${cmd[@]}" --output json | jq -r '
    .logGroups[]
    | [.logGroupName, ((.retentionInDays // "never") | tostring), (((.storedBytes // 0) / 1048576 * 100 | round) / 100 | tostring + "MB")]
    | @tsv' | sort | column -t -s $'\t'
}

# Live tail a log group (default: since 10m, optional filter pattern)
cw_tail() {
  local group="${1:-}" since="${2:-10m}" pattern="${3:-}"
  [[ -n "$group" ]] || { _aws_triage_die "usage: cw_tail <log-group> [since=10m] [filter-pattern]"; return 1; }
  local -a cmd=(aws logs tail "$group" --since "$since" --follow --format short)
  [[ -n "$pattern" ]] && cmd+=(--filter-pattern "$pattern")
  "${cmd[@]}"
}

# Filter historical log events (epoch ms conversion handled automatically)
# Example: cw_errors /aws/lambda/api 60
cw_errors() {
  local group="${1:-}" mins="${2:-60}" pattern="${3:-?ERROR ?Error ?Exception ?FATAL ?Traceback ?\"level\":\"error\" ?\"status\":5}"
  [[ -n "$group" ]] || { _aws_triage_die "usage: cw_errors <log-group> [mins=60] [filter-pattern]"; return 1; }
  aws logs filter-log-events \
    --log-group-name "$group" \
    --start-time "$(_epoch_ago_ms "$mins")" \
    --filter-pattern "$pattern" \
    --limit 200 \
    --output json | jq -r '.events[] | "\(.timestamp/1000 | todateiso8601) [\(.logStreamName)] \(.message | gsub("\n"; "\\n"))"'
}

# Inspect exact log context around a requestId / traceId
cw_trace() {
  local group="${1:-}" term="${2:-}" mins="${3:-120}"
  [[ -n "$group" && -n "$term" ]] || { _aws_triage_die "usage: cw_trace <log-group> <request-id-or-term> [mins=120]"; return 1; }
  aws logs filter-log-events \
    --log-group-name "$group" \
    --start-time "$(_epoch_ago_ms "$mins")" \
    --filter-pattern "\"${term}\"" \
    --output json | jq -r '.events[] | "\(.timestamp/1000 | todateiso8601) \(.message)"'
}

# Run a CloudWatch Logs Insights query and poll until Complete/Failed
# Multiple groups: pass comma-separated string "g1,g2"
cw_insights() {
  local groups_csv="${1:-}" query="${2:-}" mins="${3:-60}"
  [[ -n "$groups_csv" && -n "$query" ]] || {
    _aws_triage_die "usage: cw_insights <group1[,group2]> <insights-query> [mins=60]"
    return 1
  }
  local -a groups
  IFS=',' read -r -a groups <<<"$groups_csv"
  local qid status res start_s end_s
  start_s="$(_epoch_ago_s "$mins")"
  end_s="$(_epoch_now_s)"
  qid="$(aws logs start-query \
    --log-group-names "${groups[@]}" \
    --start-time "$start_s" \
    --end-time "$end_s" \
    --query-string "$query" \
    --query 'queryId' --output text)" || return 1
  printf '[cw_insights] queryId=%s window=%sm\n' "$qid" "$mins" >&2
  while true; do
    res="$(aws logs get-query-results --query-id "$qid" --output json)" || return 1
    status="$(jq -r '.status' <<<"$res")"
    case "$status" in
      Complete)
        jq -r '.statistics | "[cw_insights] scanned=\(.recordsScanned) matched=\(.recordsMatched) bytes=\(.bytesScanned)"' <<<"$res" >&2
        jq -r '
          (.results // [])
          | if length == 0 then "(no results)"
            else
              (.[0] | map(select(.field != "@ptr") | .field)) as $cols
              | ($cols | @tsv),
                (.[] | map(select(.field != "@ptr") | {(.field): (.value // "")}) | add as $row | [$cols[] | $row[.] // ""] | @tsv)
            end' <<<"$res" | column -t -s $'\t'
        return 0
        ;;
      Failed|Cancelled|Timeout)
        printf '[cw_insights] status=%s\n' "$status" >&2
        jq '.statistics' <<<"$res" >&2
        return 1
        ;;
      *)
        sleep 1
        ;;
    esac
  done
}

# Canned Insights: top error messages & counts
cw_top_errors() {
  local groups_csv="${1:-}" mins="${2:-60}"
  [[ -n "$groups_csv" ]] || { _aws_triage_die "usage: cw_top_errors <group1[,group2]> [mins=60]"; return 1; }
  cw_insights "$groups_csv" \
    'fields @timestamp, @message | filter @message like /(?i)(error|exception|fatal|timeout|traceback|oom|panic)/ | stats count(*) as hits by @log, @message | sort hits desc | limit 25' \
    "$mins"
}

# Canned Insights: Lambda duration p50/p95/p99 + cold-start ratio
cw_lambda_stats() {
  local fn="${1:-}" mins="${2:-60}"
  [[ -n "$fn" ]] || { _aws_triage_die "usage: cw_lambda_stats <function-name> [mins=60]"; return 1; }
  cw_insights "/aws/lambda/${fn}" \
    'filter @type = "REPORT" | stats count(*) as invocations, count(@initDuration) as cold_starts, pct(@duration, 50) as p50_ms, pct(@duration, 95) as p95_ms, pct(@duration, 99) as p99_ms, max(@maxMemoryUsed)/1000000 as max_mem_mb, max(@memorySize)/1000000 as cfg_mem_mb, max(@initDuration) as max_init_ms' \
    "$mins"
}
```

## ECS Task, Service & Deployment Crash-Loop Diagnostics

```bash
# List ECS clusters
ecs_clusters() {
  aws ecs list-clusters --query 'clusterArns[]' --output text | tr '\t' '\n' | sort
}

# Service health, deployment rollout state, and recent failure events
ecs_svc_status() {
  local cluster="${1:-}" service="${2:-}"
  [[ -n "$cluster" && -n "$service" ]] || { _aws_triage_die "usage: ecs_svc_status <cluster> <service>"; return 1; }
  local data
  data="$(aws ecs describe-services --cluster "$cluster" --services "$service" --output json)" || return 1
  jq -r '.services[] | {
    serviceName,
    status,
    desiredCount,
    runningCount,
    pendingCount,
    taskDefinition,
    deployments: [.deployments[] | {status, rolloutState, rolloutStateReason, desiredCount, runningCount, pendingCount, failedTasks, taskDefinition}]
  }' <<<"$data"
  echo "=== RECENT EVENTS (top 15) ==="
  jq -r '.services[0].events[:15][] | "\(.createdAt)  \(.message)"' <<<"$data"
}

# Find services in a cluster where running != desired or rollout != COMPLETED
ecs_unhealthy() {
  local cluster="${1:-}"
  [[ -n "$cluster" ]] || { _aws_triage_die "usage: ecs_unhealthy <cluster>"; return 1; }
  local -a arns batch
  mapfile -t arns < <(aws ecs list-services --cluster "$cluster" --query 'serviceArns[]' --output text | tr '\t' '\n')
  (( ${#arns[@]} == 0 )) && { echo "(no services)"; return 0; }
  local i
  for (( i=0; i<${#arns[@]}; i+=10 )); do
    batch=("${arns[@]:i:10}")
    aws ecs describe-services --cluster "$cluster" --services "${batch[@]}" --output json | jq -r '
      .services[]
      | (.deployments[0].rolloutState // "-") as $rs
      | select(.runningCount != .desiredCount or .pendingCount > 0 or $rs != "COMPLETED")
      | [.serviceName, "\(.runningCount)/\(.desiredCount)", "pending=\(.pendingCount)", "rollout=\($rs)", (.deployments[0].failedTasks // 0 | "failed=" + tostring)]
      | @tsv'
  done | column -t -s $'\t'
}

# Diagnose stopped/crash-looping tasks: stopCode, stoppedReason, container exitCodes
ecs_stopped() {
  local cluster="${1:-}" service="${2:-}" count="${3:-10}"
  [[ -n "$cluster" ]] || { _aws_triage_die "usage: ecs_stopped <cluster> [service] [count=10]"; return 1; }
  local -a cmd=(aws ecs list-tasks --cluster "$cluster" --desired-status STOPPED --max-items "$count")
  [[ -n "$service" ]] && cmd+=(--service-name "$service")
  local -a tasks
  mapfile -t tasks < <("${cmd[@]}" --query 'taskArns[]' --output text | tr '\t' '\n' | sed '/^$/d')
  (( ${#tasks[@]} == 0 )) && { echo "(no stopped tasks)"; return 0; }
  aws ecs describe-tasks --cluster "$cluster" --tasks "${tasks[@]}" --output json | jq -r '
    .tasks | sort_by(.stoppedAt) | reverse[]
    | [
        (.stoppedAt // "-"),
        (.taskArn | split("/") | last),
        (.taskDefinitionArn | split("/") | last),
        (.stopCode // "-"),
        (.stoppedReason // "-"),
        (.containers | map("\(.name):exit=\(.exitCode // "none"):reason=\(.reason // "-")") | join(" | "))
      ]
    | @tsv' | column -t -s $'\t'
}

# Inspect task definition log group, execution/task roles, CPU/mem, and image tags (redacts secret values)
ecs_taskdef_info() {
  local td="${1:-}"
  [[ -n "$td" ]] || { _aws_triage_die "usage: ecs_taskdef_info <task-def-family[:rev]|arn>"; return 1; }
  aws ecs describe-task-definition --task-definition "$td" --output json | jq '.taskDefinition | {
    family,
    revision,
    cpu,
    memory,
    networkMode,
    executionRoleArn,
    taskRoleArn,
    containers: [.containerDefinitions[] | {
      name,
      image,
      essential,
      portMappings: [.portMappings[]? | "\(.containerPort)/\(.protocol)"],
      envKeys: [.environment[]?.name],
      secretKeys: [.secrets[]? | {name, valueFrom}],
      logDriver: .logConfiguration.logDriver,
      logGroup: .logConfiguration.options["awslogs-group"],
      logPrefix: .logConfiguration.options["awslogs-stream-prefix"],
      healthCheck: .healthCheck
    }]
  }'
}

# Jump straight to the CloudWatch logs of a task definition's container
ecs_logs() {
  local td="${1:-}" since="${2:-15m}" pattern="${3:-}"
  [[ -n "$td" ]] || { _aws_triage_die "usage: ecs_logs <task-def-family[:rev]|arn> [since=15m] [filter-pattern]"; return 1; }
  local group
  group="$(aws ecs describe-task-definition --task-definition "$td" \
    --query 'taskDefinition.containerDefinitions[0].logConfiguration.options."awslogs-group"' --output text)"
  [[ -n "$group" && "$group" != "None" ]] || { _aws_triage_die "no awslogs-group found on $td"; return 1; }
  cw_tail "$group" "$since" "$pattern"
}

# Exec into a running ECS container (requires SSM + enableExecuteCommand=true)
ecs_exec() {
  local cluster="${1:-}" task="${2:-}" container="${3:-}" shell="${4:-/bin/sh}"
  [[ -n "$cluster" && -n "$task" && -n "$container" ]] || {
    _aws_triage_die "usage: ecs_exec <cluster> <task-id|arn> <container> [shell=/bin/sh]"
    return 1
  }
  aws ecs execute-command --cluster "$cluster" --task "$task" --container "$container" --interactive --command "$shell"
}
```

## Lambda Cold-Start, Error & Throttling Inspection

```bash
# Quick overview of a Lambda's config, VPC, concurrency, and recent update error
fn_info() {
  local fn="${1:-}"
  [[ -n "$fn" ]] || { _aws_triage_die "usage: fn_info <function-name>"; return 1; }
  aws lambda get-function-configuration --function-name "$fn" --output json | jq '{
    FunctionName, Runtime, Architectures, Handler, MemorySize, Timeout,
    EphemeralStorage: .EphemeralStorage.Size,
    LastModified, State, StateReason, LastUpdateStatus, LastUpdateStatusReason,
    Role, VpcConfig, LogGroup: (.LoggingConfig.LogGroup // ("/aws/lambda/" + .FunctionName)),
    EnvKeys: ((.Environment.Variables // {}) | keys),
    Layers: [.Layers[]?.Arn],
    DeadLetterConfig
  }'
  aws lambda get-function-concurrency --function-name "$fn" --output json 2>/dev/null | jq '{ReservedConcurrentExecutions}'
}

# Check event source mappings (SQS, DynamoDB, Kinesis, MSK) and state reasons
fn_esm() {
  local fn="${1:-}"
  [[ -n "$fn" ]] || { _aws_triage_die "usage: fn_esm <function-name>"; return 1; }
  aws lambda list-event-source-mappings --function-name "$fn" --output json | jq -r '
    .EventSourceMappings[]
    | [.UUID, .State, (.StateTransitionReason // "-"), .EventSourceArn, (.LastProcessingResult // "-
