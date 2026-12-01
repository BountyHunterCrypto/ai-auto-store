# FZF Git & Docker Shell Productivity Kit

## Interactive Git branch, stash, and commit diff selectors

Save these functions to `~/.fzf-kit.sh` (automated in Section 4). Requires `git` and `fzf`.

```bash
# --- Git Helpers ---

_fg_check() {
  git rev-parse --git-dir >/dev/null 2>&1 || { echo "Not a git repository." >&2; return 1; }
}

# Interactive branch checkout (Enter) or force-delete (Ctrl-D)
fgb() {
  _fg_check || return 1
  local out key branch target
  out=$(
    git for-each-ref --sort=-committerdate refs/heads/ refs/remotes/ \
      --format='%(if)%(HEAD)%(then)*%(else) %(end)|%(refname:short)|%(objectname:short)|%(committerdate:relative)|%(contents:subject)' |
    awk -F'|' '{printf "%-2s %-38s \033[33m%-8s\033[0m \033[32m%-16s\033[0m %s\n", $1, $2, $3, $4, $5}' |
    fzf --ansi --no-sort --reverse --height=80% --expect=ctrl-d \
      --header='[Enter: checkout | Ctrl-D: delete local branch]' \
      --preview='b=$(echo {} | sed "s/^[* ]*//" | awk "{print \$1}"); git log -n 25 --graph --color=always --format="%C(yellow)%h%C(reset) %C(green)(%cr)%C(reset) %s %C(dim)- %an%C(reset)" "$b"' \
      --preview-window='right:55%:wrap'
  ) || return 0

  key=$(printf '%s\n' "$out" | sed -n '1p')
  branch=$(printf '%s\n' "$out" | sed -n '2p' | sed 's/^[* ]*//' | awk '{print $1}')
  [ -z "$branch" ] && return 0

  if [ "$key" = "ctrl-d" ]; then
    git branch -D "$branch"
  else
    if git show-ref --verify --quiet "refs/heads/$branch"; then
      git checkout "$branch"
    else
      target="${branch#*/}"
      git checkout -b "$target" --track "$branch" 2>/dev/null || git checkout "$branch"
    fi
  fi
}

# Interactive stash browser: apply (Enter), pop (Ctrl-P), drop (Ctrl-X)
fgs() {
  _fg_check || return 1
  local out key stash
  [ -z "$(git stash list)" ] && { echo "No stashes found."; return 0; }

  out=$(
    git stash list --format='%gd|%cr|%gs' |
    awk -F'|' '{printf "\033[33m%-10s\033[0m \033[32m%-16s\033[0m %s\n", $1, $2, $3}' |
    fzf --ansi --no-sort --reverse --height=80% --expect=ctrl-p,ctrl-x \
      --header='[Enter: apply | Ctrl-P: pop | Ctrl-X: drop]' \
      --preview='s=$(echo {} | awk "{print \$1}"); git stash show -p --color=always "$s"' \
      --preview-window='right:60%:wrap'
  ) || return 0

  key=$(printf '%s\n' "$out" | sed -n '1p')
  stash=$(printf '%s\n' "$out" | sed -n '2p' | awk '{print $1}')
  [ -z "$stash" ] && return 0

  case "$key" in
    ctrl-p) git stash pop "$stash" ;;
    ctrl-x) git stash drop "$stash" ;;
    *)      git stash apply "$stash" ;;
  esac
}

# Interactive commit diff selector: view paged diff (Enter), copy SHA (Ctrl-Y), checkout (Ctrl-O)
fgc() {
  _fg_check || return 1
  local out key sha
  out=$(
    git log --color=always --format='%C(yellow)%h%C(reset) %C(green)%ad%C(reset) %C(bold)%s%C(reset) %C(dim)- %an%C(reset)%C(auto)%d%C(reset)' --date=short -n 500 |
    fzf --ansi --no-sort --reverse --height=85% --expect=ctrl-y,ctrl-o \
      --header='[Enter: open diff | Ctrl-Y: copy SHA | Ctrl-O: checkout]' \
      --preview='sha=$(echo {} | grep -oE "[a-f0-9]{7,}" | head -n1); git show --stat --patch --color=always "$sha"' \
      --preview-window='right:60%:wrap'
  ) || return 0

  key=$(printf '%s\n' "$out" | sed -n '1p')
  sha=$(printf '%s\n' "$out" | sed -n '2p' | grep -oE '[a-f0-9]{7,}' | head -n1)
  [ -z "$sha" ] && return 0

  case "$key" in
    ctrl-y)
      if command -v pbcopy >/dev/null 2>&1; then printf '%s' "$sha" | pbcopy
      elif command -v xclip >/dev/null 2>&1; then printf '%s' "$sha" | xclip -selection clipboard
      elif command -v wl-copy >/dev/null 2>&1; then printf '%s' "$sha" | wl-copy
      fi
      echo "Copied: $sha"
      ;;
    ctrl-o) git checkout "$sha" ;;
    *)      git show --color=always "$sha" | less -R ;;
  esac
}
```

## One-command Docker container attach, tail logs, and prune helpers

```
