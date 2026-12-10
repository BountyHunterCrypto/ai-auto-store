# Power-User Lazygit CLI Config (config.yml)

## UI, Layout & Nerd-Font Diff Ergonomics

Target paths: `~/.config/lazygit/config.yml` (Linux), `~/Library/Application Support/lazygit/config.yml` (macOS), `%LOCALAPPDATA%\lazygit\config.yml` (Windows).

```yaml
gui:
  nerdFontsVersion: "3"
  border: rounded
  sidePanelWidth: 0.30
  expandFocusedSidePanel: true
  expandedSidePanelWeight: 2
  mainPanelSplitMode: flexible
  splitDiff: auto
  diffContextSize: 5
  showFileTree: true
  showListFooter: false
  showRandomTip: false
  showCommandLog: false
  showBottomLine: true
  showBranchCommitHash: true
  showDivergenceFromBaseBranch: arrowAndNumber
  statusPanelView: allBranchesLog
  filterMode: fuzzy
  mouseEvents: true
  scrollHeight: 4
  scrollPastBottom: true
  timeFormat: "2006-01-02 15:04"
  shortTimeFormat: "15:04"
  theme:
    activeBorderColor: ["#7aa2f7", "bold"]
    inactiveBorderColor: ["#565f89"]
    searchingActiveBorderColor: ["#e0af68", "bold"]
    optionsTextColor: ["#7aa2f7"]
    selectedLineBgColor: ["#283457"]
    cherryPickedCommitBgColor: ["#3b4261"]
    cherryPickedCommitFgColor: ["#bb9af7"]
    unstagedChangesColor: ["#f7768e"]
    defaultFgColor: ["#c0caf5"]

keybinding:
  universal:
    prevItem-alt: "k"
    nextItem-alt: "j"
    scrollUpMain-alt1: "K"
    scrollDownMain-alt1: "J"
    increaseContextInDiffView: "}"
    decreaseContextInDiffView: "{"
    toggleWhitespaceInDiffView: "<c-w>"
    filteringMenu: "<c-s>"
  files:
    commitChanges: "c"
    commitChangesWithEditor: "C"
    ignoreFile: "i"
    refreshFiles: "r"
    stashAllChanges: "s"
    viewStashOptions: "S"
    toggleStagedAll: "a"
    viewResetOptions: "D"
```

| Ergonomic Control | Key | Behavior |
| :--- | :--- | :--- |
| Focus expand | `Tab` / `h` / `l` | Auto-expands active side panel to 2x weight (`expandFocusedSidePanel: true`) |
| Diff context | `{` / `}` | Shrinks or expands diff hunk context lines on the fly |
| Whitespace noise | `Ctrl+w` | Toggles whitespace-only changes in diff view |
| Hunk staging | `Enter` -> `Space` / `v` | Enters staging panel; `Space` stages line/hunk, `v` starts visual line range |
| Split diff | `Auto` | Switches unified diff to side-by-side automatically on wide terminals |

---

## Delta Pager & Syntax-Highlighted Diff Integration

```yaml
git:
  paging:
    colorArg: always
    useConfig: false
    pager: >
      delta
      --dark
      --paging=never
      --line-numbers
      --hyperlinks
      --hyperlinks-file-link-format="lazygit-edit://{path}:{line}"
    # Optional AST-aware structural diff alternative (requires difftastic):
    # externalDiffCommand: "difft --color=always"
```

Companion `~/.gitconfig` block for consistent word-level diffs and syntax themes across terminal and Lazygit:

```ini
[delta]
  navigate = true
  syntax-theme = TokyoNight
  plus-style = syntax "#1f332e"
  plus-emph-style = syntax "#2d5446"
  minus-style = syntax "#3b232a"
  minus-emph-style = syntax "#66313d"
  line-numbers-left-format = "{nm:>4}│"
  line-numbers-right-format = "{np:>4}│"
  hunk-header-decoration-style = "#565f89" box
  file-style = "#7aa2f7" bold
  file-decoration-style = none
```

- Set `pager` width behavior by passing `--side-by-side` only if `gui.splitDiff` is not used; keeping `splitDiff: auto` avoids double-column collisions inside Lazygit's staging view.
- Use `|` inside Lazygit's diff view to toggle between `git diff` + `delta` and `externalDiffCommand` when inspecting refactored code.

---

## Custom Commands for Fixup Commits, Interactive Rebase & Squash

Merge all `customCommands:` entries across sections into one top-level `customCommands:` list in `config.yml`.

```yaml
customCommands:
  # 1. Stage-to-commit fixup + immediate autosquash rebase (Commits panel)
  - key: "<c-f>"
    context: "commits"
    description: "Fixup staged changes into selected commit & autosquash"
    loadingText: "Fixing up and autosquashing..."
    command: >
      git commit --fixup={{.SelectedLocalCommit.Sha}} &&
      GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash {{.SelectedLocalCommit.Sha}}^
    output: log

  # 2. Autosquash all pending fixup!/squash! commits from selected commit parent
  - key: "<c-a>"
    context: "commits"
    description: "Autosquash fixup! commits onto selected commit"
    loadingText: "Running autosquash rebase..."
    command: "GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash {{.SelectedLocalCommit.Sha}}^"
    output: log

  # 3. Auto-distribute staged hunks into ancestor commits via git-absorb
  - key: "<c-x>"
    context: "files"
    description: "Absorb staged changes into matching commits (git-absorb)"
    loadingText: "Absorbing staged hunks..."
    command: "git absorb --and-rebase"
    output: log

  # 4. Collapse all commits above selected commit into it (fast squash-to-base)
  - key: "<c-s>"
    context: "commits"
    description: "Soft-reset to selected commit and amend (squash range)"
    prompts:
      - type: confirm
        title: "Squash into {{.SelectedLocalCommit.Sha}}"
        body: "Collapse all descendant commits into {{.SelectedLocalCommit.Name}}?"
    command: "git reset --soft {{.SelectedLocalCommit.Sha}} && git commit --amend --no-edit"
    output: log

  # 5. Interactive rebase onto chosen branch
  - key: "<c-r>"
    context: "commits"
    description: "Interactive rebase onto target branch"
    prompts:
      - type: input
        title: "Base branch or ref"
        key: "BaseRef"
        initialValue: "origin/main"
    command: "git rebase -i {{.Form.BaseRef}}"
    output: terminal
```

| Workflow | Context | Trigger | Built-in vs Custom |
| :--- | :--- | :--- | :--- |
| Standard fixup commit | `commits` | `f` | Built-in: creates `fixup!` commit |
| Fixup + instant autosquash | `commits` | `Ctrl+f` | Custom: commits staged changes and immediately squashes |
| Auto-route staged hunks | `files` | `Ctrl+x` | Custom: requires `git-absorb` binary |
| Squash single commit down | `commits` | `s` | Built-in: squashes selected into parent |
| Squash all descendants | `commits` | `Ctrl+s` | Custom: soft-resets HEAD and amends target |

---

## Git Worktree Creation, Switching & Cleanup Shortcuts

```yaml
customCommands:
  # 6. Create linked worktree with new branch in sibling directory
  - key: "W"
    context: "global"
    description: "Create new linked worktree in sibling directory"
    prompts:
      - type: input
        title: "Branch & folder name (slashes converted to hyphens for folder)"
        key: "Branch"
        initialValue: "feat/"
      - type: input
        title: "Start point (ref/branch)"
        key: "Base"
        initialValue: "HEAD"
    command: >
      DIR="../$(basename "$(git rev-parse --show-toplevel)")-$(printf '%s' '{{.Form.Branch}}' | tr '/' '-')" &&
      git worktree add -b "{{.Form.Branch}}" "$DIR" "{{.Form.Base}}"
    output: log

  # 7. Spin up worktree from an existing local branch
  - key: "W"
    context: "localBranches"
    description: "Checkout selected branch in a new sibling worktree"
    command: >
      DIR="../$(basename "$(git rev-parse --show-toplevel)")-$(printf '%s' '{{.SelectedLocalBranch.Name}}' | tr '/' '-')" &&
      git worktree add "$DIR" "{{.SelectedLocalBranch.Name}}"
    output: log

  # 8. Open selected worktree in a new tmux window (or fallback to $SHELL)
  - key: "<c-o>"
    context: "worktrees"
    description: "Open selected worktree in new tmux window"
    command: >
      if [ -n "$TMUX" ]; then
        tmux new-window -c "{{.SelectedWorktree.Path}}" -n "{{.SelectedWorktree.Name}}"
      else
        cd "{{.SelectedWorktree.Path}}" && "$SHELL"
      fi
    output: terminal

  # 9. Prune stale worktree administrative metadata
  - key: "<c-p>"
    context: "worktrees"
    description: "Prune stale worktrees"
    command: "git worktree prune -v"
    output: popup

  # 10. Force remove dirty or locked worktree
  - key: "<c-d>"
    context: "worktrees"
    description: "Force remove selected worktree"
    prompts:
      - type: confirm
        title: "Force Remove Worktree"
        body: "Delete worktree at {{.SelectedWorktree.Path}} even with uncommitted changes?"
    command: "git worktree remove --force {{.SelectedWorktree.Path}}"
    output: log
```

- Built-in worktree panel keys remain active: `w` on a branch to switch/create worktree, `Enter` on a worktree to switch Lazygit's active directory into that worktree without restarting.
- Sibling directory naming (`../<repo>-<branch>`) keeps nested builds, `node_modules`, and `.git` indexes isolated from the main checkout.

---

## Branch, Stash & Remote PR Checkout Workflows

```yaml
git:
  mainBranches:
    - main
    - master
    - develop
  autoFetch: true
  autoRefresh: true
  fetchAll: true
  parseEmoji: true
  branchLogCmd: "git log --graph --color=always --abbrev-commit --decorate --date=relative --pretty=medium {{branchName}} --"
  allBranchesLogCmds:
    - "git log --graph --all --color=always --abbrev-commit --decorate --date=relative --pretty=medium"

customCommands:
  # 11. Interactive GitHub PR checkout via gh CLI
  - key: "<c-g>"
    context: "localBranches,global"
    description: "Checkout GitHub PR (gh)"
    prompts:
      - type: menuFromCommand
        title: "Open Pull Requests"
        key: "PR"
        command: "gh pr list --limit 30 --json number,title,headRefName,author --template '{{range .}}#{{.number}} | {{.author.login}} | {{.title}} ({{.headRefName}})\n{{end}}'"
        filter: '^#(?P<number>\d+)\s+\|\s+(?P<author>[^|]+)\|\s+(?P<title>.*)'
        valueFormat: "{{.number}}"
        labelFormat: "#{{.number}} [{{.author}}] {{.title}}"
    loadingText: "Checking out PR #{{.Form.PR}}..."
    command: "gh pr checkout {{.Form.PR}}"
    output: log

  # 12. Open or create PR in browser for current branch
  - key: "P"
    context: "localBranches"
    description: "Open existing PR or create new PR on GitHub"
    command: "gh pr view --web || gh pr create --web"
    output: log

  # 13. Delete all local branches already merged into main/master
  - key: "<c-c>"
    context: "localBranches"
    description: "Prune locally merged branches"
    prompts:
      - type: confirm
        title: "Clean Merged Branches"
        body: "Delete all local branches already merged into HEAD (excluding main/master/develop)?"
    command: >
      git branch --merged | grep -Ev '(^\*|^\+|main$|master$|develop$)' | xargs -r git branch -d
    output: popup

  # 14. Checkout and track selected remote branch with matching local name
  - key: "<c-t>"
    context: "remoteBranches"
    description: "Checkout remote branch as tracking local branch"
    command: "git checkout -b {{.SelectedRemoteBranch.Name}} --track {{.SelectedRemoteBranch.RemoteName}}/{{.SelectedRemoteBranch.Name}}"
    output: log

  # 15. Stash only staged changes (leave unstaged edits in working tree)
  - key: "<c-s>"
    context: "files"
    description: "Stash staged changes only"
    prompts:
      - type: input
        title: "Stash message"
        key: "Message"
        initialValue: "wip-staged"
    command: 'git stash push --staged -m "{{.Form.Message}}"'
    output: log

  # 16. Promote stash entry directly into a new branch
  - key: "b"
    context: "stash"
    description: "Create branch from selected stash entry"
    prompts:
      - type: input
        title: "New branch name"
        key: "BranchName"
    command: "git stash branch {{.Form.BranchName}} {{.SelectedStash.Index}}"
    output: log
```

---

## Safe Confirmations, Refresh Intervals & Clipboard Integration

```yaml
confirmOnQuit: false
quitOnTopLevelReturn: true
disableStartupPopups: true
notARepository: prompt
promptToReturnFromSubprocess: false

refresher:
  refreshInterval: 5
  fetchInterval: 60

git:
  disableForcePushing: false
  overrideGpg: false
  commit:
    signOff: false
  merging:
    manualCommit: false
    args: "--no-ff"
  log:
    order: topo-order
    showGraph: always
    showWholeGraph: false

os:
  editPreset: "nvim"
  edit: 'nvim -- {{filename}}'
  editAtLine: 'nvim +{{line}} -- {{filename}}'
  editAtLineAndWait: 'nvim +{{line}} -- {{filename}}'
  openDirInEditor: 'nvim -- {{dir}}'
  open: 'open {{filename}}'          # Linux: 'xdg-open {{filename}}'
  openLink: 'open {{link}}'          # Linux: 'xdg-open {{link}}'
  # Select one clipboard command matching your OS/display server:
  copyToClipboardCmd: 'printf "%s" {{text}} | pbcopy'                       # macOS
  # copyToClipboardCmd: 'printf "%s" {{text}} | wl-copy'                    # Linux (Wayland)
  # copyToClipboardCmd: 'printf "%s" {{text}} | xclip -selection clipboard' # Linux (X11)
  # copyToClipboardCmd: 'printf "%s" {{text}} | clip.exe'                   # WSL2
```

| Safety / System Setting | Effect |
| :--- | :--- |
| `disableForcePushing: false` | Keeps Lazygit's default `--force-with-lease` push path with mandatory confirmation prompt on non-fast-forward updates |
| `quitOnTopLevelReturn: true` | Exits immediately on `Esc`/`q` from root panel; pairs with `confirmOnQuit: false` for fast CLI round-trips |
| `refreshInterval: 5` / `fetchInterval: 60` | Polls working tree every 5s and remotes every 60s without saturating SSH/credential helpers |
| `copyToClipboardCmd` | Binds `y` across commits (SHA), branches (name), files (path), and diff lines directly to system clipboard |
| `promptToReturnFromSubprocess: false` | Skips extra "Press enter to return" pauses after `$EDITOR` or terminal custom commands exit cleanly |
