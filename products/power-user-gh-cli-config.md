# Power-User GitHub CLI Config (~/.config/gh/config.yml)

## Install Header & Core Defaults

```yaml
# Target: ~/.config/gh/config.yml  (override via $GH_CONFIG_DIR)
# Verify after install: gh config list && gh alias list
# Strip markdown headings/fences when concatenating sections 1-6 into one file.
version: "1"

# Transport for git clone / pr checkout / repo operations: ssh | https
git_protocol: ssh

# Fallback to $GH_EDITOR -> $VISUAL -> $EDITOR when empty; pin explicit binary to lock behavior
editor: ""

# Fallback to $GH_PAGER -> $PAGER when empty; "less -FRX" preserves ANSI color and skips paging short output
pager: "less -FRX"

# Interactive prompting: enabled | disabled  (use disabled for CI/agent shells via GH_PROMPT_DISABLED=1)
prompt: enabled

# Fallback to $GH_BROWSER -> $BROWSER -> OS default when empty
browser: ""

# Optional Unix socket for proxied/tunneled API traffic (leave empty for direct TLS)
http_unix_socket: ""
```

## Pull Request Workflow Aliases

```yaml
aliases:
  # Drafts & promotion
  pr-draft: pr create --draft --fill
  pr-draft-web: pr create --draft --web
  pr-ready: pr ready

  # Checkout & status
  co: pr checkout
  prs: pr status
  pr-mine: 'pr list --author "@me" --state open --json number,title,isDraft,headRefName,updatedAt --jq ''.[] | "#\(.number)\t\(.updatedAt[:10])\t\(if .isDraft then "DRAFT" else "OPEN " end)\t\(.headRefName)\t\(.title)"'''
  pr-url: pr view --json url --jq .url
  pr-web: pr view --web

  # Review queues & staleness
  pr-review: 'pr list --search "is:open is:pr review-requested:@me -is:draft" --json number,title,author,headRefName,updatedAt --jq ''.[] | "#\(.number)\t\(.updatedAt[:10])\t\(.author.login)\t\(.headRefName)\t\(.title)"'''
  pr-requested: 'pr list --search "is:open is:pr author:@me review:required" --json number,title,reviewRequests,updatedAt --jq ''.[] | "#\(.number)\t\(.updatedAt[:10])\t\(.title)\t[\(.reviewRequests | map(.login // .name) | join(","))]"'''
  pr-stale: 'pr list --search "is:open is:pr sort:updated-asc" --limit 15 --json number,title,author,updatedAt --jq ''.[] | "#\(.number)\t\(.updatedAt[:10])\t\(.author.login)\t\(.title)"'''
  pr-comments: '!gh pr view ${1:+"$1"} --json reviews,comments --jq ''(.reviews[] | select(.body != "") | "[REVIEW:\(.state)] \(.author.login): \(.body)"), (.comments[] | "[COMMENT] \(.author.login): \(.body)")'''

  # Diff stat (pure API + jq; git patch fallback when you want rename/binary summary)
  pr-stat: '!gh pr view ${1:+"$1"} --json number,title,additions,deletions,changedFiles,files --jq ''"#\(.number) \(.title) (+\(.additions) -\(.deletions), \(.changedFiles) files)\n" + (.files | map("  +\(.additions)\t-\(.deletions)\t\(.path)") | join("\n"))'''
  pr-diffstat: '!gh pr diff "$@" | git apply --stat'
  pr-files: pr diff --name-only

  # Checks & merge readiness
  pr-checks: pr checks
  pr-watch: pr checks --watch --fail-fast
  pr-merge-ok: '!gh pr view ${1:+"$1"} --json number,state,isDraft,mergeable,mergeStateStatus,reviewDecision --jq ''"PR #\(.number): \(.state) | draft=\(.isDraft) | mergeable=\(.mergeable) | gate=\(.mergeStateStatus) | review=\(if (.reviewDecision // "") == "" then "NONE" else .reviewDecision end)"'''
  pr-merge-q: pr merge --auto --squash --delete-branch
```

## GitHub Actions & Failing CI Triage Aliases

```yaml
  # Recent runs (repo-wide, current/named branch, failures only)
  ci-list: 'run list --limit 15 --json databaseId,workflowName,displayTitle,headBranch,status,conclusion,createdAt --jq ''.[] | "\(.databaseId)\t\(.conclusion // .status)\t\(.headBranch)\t\(.workflowName)\t\(.displayTitle)"'''
  ci-branch: '!b=$(git branch --show-current); gh run list --branch "${1:-$b}" --limit 10 --json databaseId,workflowName,status,conclusion,event,createdAt --jq ''.[] | "\(.databaseId)\t\(.conclusion // .status)\t\(.event)\t\(.workflowName)\t\(.createdAt[:16])"'''
  ci-fails: 'run list --status failure --limit 10 --json databaseId,workflowName,headBranch,displayTitle,updatedAt --jq ''.[] | "\(.databaseId)\t\(.updatedAt[:16])\t\(.headBranch)\t\(.workflowName)\t\(.displayTitle)"'''

  # Failed logs & step-level triage
  ci-log: run view --log-failed
  ci-last-fail: '!id=$(gh run list --branch "${1:-$(git branch --show-current)}" --status failure --limit 1 --json databaseId --jq ".[0].databaseId // empty"); [ -n "$id" ] && gh run view "$id" --log-failed || echo "no failed runs"'
  ci-jobs: '!gh run view "$1" --json jobs --jq ''.jobs[] | select(.conclusion != "success" and .conclusion != "skipped") | "JOB: \(.name) [\(.conclusion // .status)]" + (if ((.steps // []) | map(select(.conclusion == "failure")) | length) > 0 then "\n" + (.steps | map(select(.conclusion == "failure") | "  FAIL STEP \(.number): \(.name)") | join("\n")) else "" end)'''

  # Watch, rerun & cancel
  ci-watch: run watch --exit-status
  ci-rerun: run rerun --failed
  ci-rerun-last: '!id=$(gh run list --branch "${1:-$(git branch --show-current)}" --status failure --limit 1 --json databaseId --jq ".[0].databaseId // empty"); [ -n "$id" ] && gh run rerun "$id" --failed || echo "no failed runs"'
  ci-cancel: run cancel

  # Workflows & dispatch (note: `gh workflow run --json` reads inputs from stdin; query run ID via `gh run list --jq`)
  ci-workflows: 'workflow list --all --json id,name,path,state --jq ''.[] | "\(.id)\t\(.state)\t\(.name)\t\(.path)"'''
  # Inspect dispatch inputs: gh api "repos/{owner}/{repo}/contents/<path>" --jq '.content | @base64d'
  ci-dispatch-ls: 'api "repos/{owner}/{repo}/actions/workflows" --jq ''.workflows[] | select(.state == "active") | "\(.id)\t\(.name)\t\(.path)"'''
  # Usage: gh ci-dispatch <workflow.yml|name> [ref] [-f key=val ...]
  ci-dispatch: '!wf="$1"; [ -n "$wf" ] || { echo "usage: gh ci-dispatch <workflow> [ref] [-f k=v ...]"; exit 1; }; ref="${2:-$(git branch --show-current)}"; shift 2 2>/dev/null || shift $#; gh workflow run "$wf" --ref "$ref" "$@" && sleep 2 && gh run list --workflow "$wf" --branch "$ref" --event workflow_dispatch --limit 1 --json databaseId,status,url --jq ''.[0] | "\(.databaseId)\t\(.status)\t\(.url)"'''
```

## Issue, Triage & Notification Aliases

```yaml
  # Assigned queue
  i-mine: 'issue list --assignee "@me" --state open --json number,title,labels,updatedAt --jq ''.[] | "#\(.number)\t\(.updatedAt[:10])\t[\(.labels | map(.name) | join(","))]\t\(.title)"'''

  # Quick bug / task creation
  i-bug: issue create --label bug --assignee "@me"
  i-task: issue create --label enhancement --editor
  # Usage: gh i-quick "Title" "Body" [label]
  i-quick: '!gh issue create --title "$1" --body "${2:-TBD}" ${3:+--label "$3"}'

  # Label filters & triage queues
  i-label: '!gh issue list --label "$1" --state open --json number,title,assignees,updatedAt --jq ''.[] | "#\(.number)\t\(.updatedAt[:10])\t\(.assignees | map(.login) | join(","))\t\(.title)"'''
  i-unassigned: 'issue list --search "is:open is:issue no:assignee" --limit 20 --json number,title,labels,createdAt --jq ''.[] | "#\(.number)\t\(.createdAt[:10])\t[\(.labels | map(.name) | join(","))]\t\(.title)"'''
  i-triage: 'issue list --search "is:open is:issue no:label" --limit 20 --json number,title,author,createdAt --jq ''.[] | "#\(.number)\t\(.createdAt[:10])\t\(.author.login)\t\(.title)"'''
  i-search: '!gh issue list --search "$*" --json number,state,title,labels --jq ''.[] | "#\(.number) [\(.state)]\t\(.title)\t[\(.labels | map(.name) | join(","))]"'''

  # Notifications inbox & summaries (paginated safely via --slurp)
  inbox: 'api notifications --paginate --slurp --jq ''(add // []) | .[] | select(.unread) | "\(.id)\t\(.reason)\t\(.repository.full_name)\t\(.subject.type)\t\(.subject.title)"'''
  inbox-sum: 'api notifications --paginate --slurp --jq ''(add // []) | group_by(.reason) | map({r: .[0].reason, c: length}) | sort_by(-.c)[] | "\(.c)\t\(.r)"'''
  inbox-prs: 'api "/notifications?participating=true" --jq ''.[] | select(.subject.type == "PullRequest") | "\(.id)\t\(.reason)\t\(.repository.full_name)\t\(.subject.title)"'''
  inbox-thread: '!gh api --method PATCH "/notifications/threads/$1"'
  # Destructive: marks ALL unread notifications read
  inbox-read-all: api --method PUT /notifications
```

## Repository, Release & Gist Inspection Aliases

```yaml
  # Clone shortcuts
  cl: repo clone
  cl-org: '!gh repo clone "$1/$2"'
  cl-shallow: '!gh repo clone "$1" -- --depth=1'

  # Repo overview & listing
  repo-ov: 'repo view --json nameWithOwner,description,defaultBranchRef,visibility,stargazerCount,forkCount,latestRelease,pushedAt,url --jq ''"\(.nameWithOwner) [\(.visibility)] | default=\(.defaultBranchRef.name) | ★\(.stargazerCount) | forks=\(.forkCount) | pushed=\(.pushedAt[:10])\n  \(.description // "no description")\n  latest: \(.latestRelease.tagName // "none") (\(.latestRelease.publishedAt[:10] // "-"))\n  \(.url)"'''
  repos-mine: 'repo list --limit 30 --json nameWithOwner,visibility,defaultBranchRef,pushedAt --jq ''.[] | "\(.pushedAt[:10])\t\(.visibility)\t\(.defaultBranchRef.name)\t\(.nameWithOwner)"'''
  open-repo: repo view --web

  # Releases, tags & contributors
  rel-ls: release list --limit 10
  rel-latest: 'release view --json tagName,name,publishedAt,isPrerelease,url,assets --jq ''"\(.tagName) (\(.publishedAt[:10])) pre=\(.isPrerelease)\n\(.url)\nAssets:\n" + (if (.assets | length) > 0 then (.assets | map("  \(.name) (\(.size)B)") | join("\n")) else "  none" end)'''
  rel-notes: 'release view --json tagName,body --jq ''"# \(.tagName)\n\n\(.body)"'''
  tags: 'api "repos/{owner}/{repo}/tags?per_page=15" --jq ''.[] | "\(.name)\t\(.commit.sha[:7])"'''
  contrib: 'api "repos/{owner}/{repo}/contributors?per_page=15" --jq ''.[] | "\(.contributions)\t\(.login)"'''

  # Gists (secret by default; pass --public explicitly to publish)
  g-ls: gist list --limit 20
  g-view: gist view
  g-raw: '!gh gist view "$1" --raw'
  g-new: gist create
  g-pub: gist create --public
```

## Optional Shell-Assisted Aliases & Safe Customization Notes

```yaml
  # --- Optional fzf recipes (requires: fzf) — uncomment to enable ---
  # fzf-co: '!n=$(gh pr list --limit 50 --json number,title,author,headRefName --jq ''.[] | "\(.number)\t\(.author.login)\t\(.headRefName)\t\(.title)"'' | fzf --height=40% --reverse --header="Checkout PR" --preview="gh pr view {1}" | cut -f1); [ -n "$n" ] && gh pr checkout "$n"'
  # fzf-ci: '!id=$(gh run list --limit 30 --json databaseId,workflowName,headBranch,status,conclusion,displayTitle --jq ''.[] | "\(.databaseId)\t\(.conclusion // .status)\t\(.headBranch)\t\(.workflowName)\t\(.displayTitle)"'' | fzf --height=40% --reverse --header="View failed CI log" --preview="gh run view {1}" | cut -f1); [ -n "$id" ] && gh run view "$id" --log-failed'
  # fzf-issue: '!n=$(gh issue list --limit 50 --json number,title,labels --jq ''.[] | "\(.number)\t[\(.labels | map(.name) | join(","))]\t\(.title)"'' | fzf --height=40% --reverse --header="Open issue" --preview="gh issue view {1}" | cut -f1); [ -n "$n" ] && gh issue view "$n" --web'
  # fzf-clone: '!r=$(gh repo list "${1:-}" --limit 100 --json nameWithOwner,description --jq ''.[] | "\(.nameWithOwner)\t\(.description // "")"'' | fzf --height=40% --reverse --header="Clone repo" | cut -f1); [ -n "$r" ] && gh repo clone "$r"'

  # --- Enterprise host tips ---
  # Auth per host:       gh auth login --hostname ghe.internal.example
  # Per-shell targeting: GH_HOST=ghe.internal.example gh pr-review
  # Per-host config:     hosts: block lives in ~/.config/gh/hosts.yml (do not put tokens in config.yml)
  # Per-host protocol:   gh config set -h ghe.internal.example git_protocol ssh
  # API aliases:         relative paths ("repos/{owner}/{repo}/...") inherit GH_HOST automatically
  # SOCKS/Unix proxy:    set http_unix_socket above or export HTTPS_PROXY; verify with `gh api user`
  # Enterprise SSO:      `gh auth refresh -h ghe.internal.example -s read:org,workflow,notifications`

  # --- Alias testing & safe customization ---
  # Built-in protection: `gh` rejects alias names that collide with top-level commands (pr, issue, api, etc.)
  # Validate YAML syntax: python3 -c 'import yaml,sys; yaml.safe_load(open(sys.argv[1]))' ~/.config/gh/config.yml
  # Inspect active map:  gh alias list
  # Dry-run API calls:   GH_DEBUG=api gh inbox-sum 2>&1 | head -n 40
  # Test shell alias:    gh alias set --shell tmp-test 'echo "1=$1 2=$2 all=$@"' && gh tmp-test a b && gh alias delete tmp-test
  # Avoid destructive defaults: keep --force, --delete-branch (when unmerged), and PUT /notifications behind explicit names
  # Shell portability:   aliases starting with `!` run under `sh -c`; stick to POSIX sh (${1:-default}, no bash arrays)
  # Per-repo overrides:  wrap repo-specific commands in `.github/` scripts or `justfile`/`Makefile` rather than global aliases
```
