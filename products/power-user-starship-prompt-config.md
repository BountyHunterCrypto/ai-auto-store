# Power-User Starship Prompt Config (~/.config/starship.toml)

## Core Layout

```toml
# ~/.config/starship.toml — Primary two-line power-user layout (top-level keys first)
"$schema" = 'https://starship.rs/config-schema.json'
add_newline = true
continuation_prompt = '[∙](bright-black) '

# Line 1 left: identity, repo-aware path, git state
# Line 1 right ($fill): runtimes, infra, production safety indicators
# Line 2 left: sudo/jobs/input glyph
format = """
$username\
$hostname\
$shlvl\
$directory\
$git_branch\
$git_state\
$git_status\
$fill\
$nodejs\
$python\
$golang\
$rust\
$terraform\
$docker_context\
$aws\
$gcloud\
$azure\
$kubernetes\
$line_break\
$sudo\
$jobs\
$character"""

# Line 2 right: exit/pipestatus, duration, wall-clock timestamp (Zsh/Fish/PowerShell)
right_format = '$status$cmd_duration$time'

[fill]
symbol = ' '

[line_break]
disabled = false

[character]
success_symbol = '[❯](bold green)'
error_symbol = '[❯](bold red)'
vimcmd_symbol = '[❮](bold green)'
vimcmd_replace_one_symbol = '[❮](bold purple)'
vimcmd_replace_symbol = '[❮](bold purple)'
vimcmd_visual_symbol = '[❮](bold yellow)'

[username]
show_always = false
style_user = 'bold yellow'
style_root = 'bold red'
format = '[$user]($style)'

[hostname]
ssh_only = true
ssh_symbol = '@'
style = 'bold cyan'
format = '[$ssh_symbol$hostname]($style) '

[shlvl]
disabled = false
threshold = 2
symbol = '↕'
style = 'bold yellow'
format = '[$symbol$shlvl]($style) '

[jobs]
threshold = 1
symbol = '✦'
style = 'bold blue'
format = '[$symbol$number]($style) '
```

- Two-line layout prevents long paths, cloud contexts, and runtime tags from crushing the editable command line.
- `$fill` pushes runtimes and cloud badges flush-right on line 1; collapses cleanly to a single space on narrow panes.
- `username` stays hidden outside root/SSH; `hostname` appears only over SSH; `shlvl` fires only when nested ≥2 shells deep (e.g., `nix-shell`, `tmux` subshells, container execs).

## Performance Budgets & Scan Timeouts

```toml
# Place these three top-level keys directly below continuation_prompt (before any [table])
scan_timeout = 20       # ms per directory scan (default: 30)
command_timeout = 300   # ms per external command (default: 500; bump to 750-1000 on WSL2 /mnt/c)
follow_symlinks = false # prevents runaway traversal across symlinked NFS/monorepo mounts

# Disable high-noise or high-latency modules globally
[package]
disabled = true

[git_metrics]
disabled = true

[git_commit]
disabled = true

[conda]
disabled = true

[spack]
disabled = true

[battery]
disabled = true

[memory_usage]
disabled = true

[os]
disabled = true

[container]
disabled = true
```

| Budget Target | Setting | Rationale |
|---|---|---|
| Prompt p50 < 20 ms | `scan_timeout = 20` | Caps filesystem stat bursts in dense repo roots |
| Prompt p99 < 300 ms | `command_timeout = 300` | Kills stalled `git`, `terraform`, or cloud CLI calls cleanly |
| Large monorepos | `[git_metrics] disabled = true` | Skips full working-tree diff line counting per prompt |
| Package noise | `[package] disabled = true` | Removes redundant `pkg vX.Y.Z` on every JS/Rust/Python dir |
| Networked/FUSE dirs | `follow_symlinks = false` | Stops cross-mount recursion stalls |
| WSL2 / Windows NTFS | `command_timeout = 1000` | Override only if NTFS `git status` times out with warnings |

Verify actual per-module latency after editing: `starship timings`.

## High-Signal Directory, Git Branch & Dirty Status Modules

```toml
[directory]
truncation_length = 4
truncate_to_repo = true
truncation_symbol = '…/'
fish_style_pwd_dir_length = 0
repo_root_style = 'bold cyan'
style = 'cyan'
repo_root_format = '[$before_root_path]($before_repo_root_style)[$repo_root]($repo_root_style)[$path]($style)[$read_only]($read_only_style) '
before_repo_root_style = 'dimmed cyan'
read_only = ' [ro]'
read_only_style = 'bold red'
home_symbol = '~'

[directory.substitutions]
'Documents' = 'docs'
'Downloads' = 'dl'
'workspaces' = 'ws'
'projects' = 'proj'

[git_branch]
symbol = '⎇ '
style = 'bold purple'
truncation_length = 28
truncation_symbol = '…'
only_attached = false
always_show_remote = false
format = 'on [$symbol$branch(:$remote_branch)]($style) '

[git_state]
style = 'bold yellow'
rebase = 'REBASE'
merge = 'MERGE'
revert = 'REVERT'
cherry_pick = 'CHERRY'
bisect = 'BISECT'
am = 'AM'
am_or_rebase = 'AM/REBASE'
format = '[\($state( $progress_current/$progress_total)\)]($style) '

[git_status]
style = 'bold red'
conflicted = '≠${count}'
ahead = '↑${count}'
behind = '↓${count}'
diverged = '↕↑${ahead_count}↓${behind_count}'
up_to_date = ''
untracked = '?${count}'
stashed = '*${count}'
modified = '!${count}'
staged = '+${count}'
renamed = '»${count}'
deleted = '×${count}'
typechanged = 't${count}'
ignore_submodules = true
format = '([$all_status$ahead_behind]($style) )'
```

- `truncate_to_repo = true` anchors the path at the repo root so deep monorepo packages stay scannable.
- `[git_status]` emits counts (`!3 +1 ?2 ↑1`) with zero text noise and omits everything on a clean tree.
- `ignore_submodules = true` prevents multi-second submodule status crawls in large polyglot/infra repos.
- `[git_state]` surfaces active `REBASE`, `MERGE`, `BISECT`, or `CHERRY` operations with step progress (`3/7`).
- Add `ignore_dirty = true` under `[git_status]` on multi-million-file monorepos while keeping branch and ahead/behind intact.
- `truncation_length = 28` prevents ticket-prefixed feature branches (`feature/PLAT-4821-fix-retry-jitter-backoff`) from wrecking line 1.

## Production Safety Indicators for AWS, GCP, Azure & Kubernetes Contexts

```toml
[aws]
disabled = false
symbol = 'aws:'
style = 'bold yellow'
displayed_items = 'all'
force_display = false
expiration_symbol = ' [EXPIRED]'
format = '[$symbol($profile)(@$region)(\[$duration\])]($style) '

[aws.region_aliases]
us-east-1 = 'use1'
us-east-2 = 'use2'
us-west-2 = 'usw2'
eu-west-1 = 'euw1'
eu-central-1 = 'euc1'
ap-southeast-1 = 'apse1'
ap-northeast-1 = 'apne1'

[aws.profile_aliases]
production = 'PROD!'
prod = 'PROD!'
prod-admin = 'PROD-ADMIN!'
staging = 'stg'
development = 'dev'

[gcloud]
disabled = false
symbol = 'gcp:'
style = 'bold blue'
format = '[$symbol($project)(@$region)]($style) '
detect_env_vars = ['GOOGLE_CLOUD_PROJECT', 'CLOUDSDK_CORE_PROJECT', 'GCLOUD_PROJECT']

[gcloud.region_aliases]
us-central1 = 'usc1'
us-east1 = 'use1'
us-west1 = 'usw1'
europe-west1 = 'euw1'
europe-west4 = 'euw4'
asia-east1 = 'ase1'

[gcloud.project_aliases]
acme-prod = 'PROD!'
acme-production = 'PROD!'
acme-staging = 'stg'
acme-dev = 'dev'

[azure]
disabled = false
symbol = 'az:'
style = 'bold blue'
format = '[$symbol$subscription]($style) '

[azure.subscription_aliases]
'Acme Production' = 'PROD!'
'Acme Staging' = 'stg'
'Acme Dev' = 'dev'

[kubernetes]
disabled = false
symbol = '⎈ '
style = 'bold cyan'
format = '[$symbol$context( \($namespace\))]($style) '
detect_env_vars = ['KUBECONFIG']
detect_files = ['kustomization.yaml', 'kustomization.yml', 'Chart.yaml', 'helmfile.yaml', 'skaffold.yaml']
detect_folders = ['k8s', 'kubernetes', 'manifests', 'charts', 'helm']

# First matching rule wins — list prod/admin rules above catch-all rules
[[kubernetes.contexts]]
context_pattern = '(?i).*(prod|prd|production|live).*'
context_alias = 'PROD'
style = 'bold white on red'
symbol = '⎈ [!] '

[[kubernetes.contexts]]
context_pattern = '(?i).*(stag|stg|stage|uat|preprod).*'
context_alias = 'STG'
style = 'bold black on yellow'

[[kubernetes.contexts]]
context_pattern = '(?i).*(dev|sandbox|local|kind-|minikube|k3d-|docker-desktop).*'
style = 'cyan'
```

- **Hard-fail prod contrast**: `kubernetes` uses regex `[[kubernetes.contexts]]` with `bold white on red` background + `[!]` badge for any `prod`/`prd`/`live` context; matches evaluate top-to-bottom so place prod patterns first.
- **K8s noise gating**: Triggers only when `KUBECONFIG` is set or inside k8s/Helm/Kustomize directories; remove `detect_*` keys only if you want active kube context visible globally.
- **AWS/GCP/Azure**: Starship `*_aliases` maps literal profile/project/subscription names to unmistakable `PROD!` markers and compacts verbose region strings (`us-east-1` → `use1`). Duplicate aliases for every exact account/role naming convention used by your SSO (`aws sso`, `granted`, `aws-vault`).
- **SSO expiry**: `[aws]` renders `$duration` countdown and `[EXPIRED]` when temporary credentials lapse.
- **Zero-fork design**: All four modules inspect env vars and local config files directly in Rust—no `aws`/`gcloud`/`az`/`kubectl` subprocesses.

## Language & Runtime Version Detection (Node, Python, Go, Rust, Terraform, Docker)

```toml
[nodejs]
symbol = 'node:'
style = 'bold green'
version_format = '${major}.${minor}'
format = '[$symbol$version]($style) '
detect_extensions = ['js', 'mjs', 'cjs', 'ts', 'mts', 'cts']
detect_files = ['package.json', '.node-version', '.nvmrc', 'pnpm-lock.yaml', 'bun.lockb']
detect_folders = ['node_modules']

[python]
symbol = 'py:'
style = 'bold yellow'
version_format = '${major}.${minor}'
pyenv_version_name = false
python_binary = ['python3', 'python']
format = '[${symbol}${version}( \($virtualenv\))]($style) '
detect_env_vars = ['VIRTUAL_ENV', 'CONDA_DEFAULT_ENV', 'UV_PROJECT_ENVIRONMENT']
detect_extensions = ['py', 'pyi']
detect_files = ['pyproject.toml', 'uv.lock', 'requirements.txt', 'Pipfile', '.python-version']
detect_folders = ['.venv', 'venv']

[golang]
symbol = 'go:'
style = 'bold cyan'
version_format = '${major}.${minor}'
format = '[$symbol$version]($style) '
detect_extensions = ['go']
detect_files = ['go.mod', 'go.sum', 'go.work']
detect_folders = []

[rust]
symbol = 'rs:'
style = 'bold red'
version_format = '${major}.${minor}'
format = '[$symbol$version]($style) '
detect_extensions = ['rs']
detect_files = ['Cargo.toml', 'rust-toolchain.toml', 'rust-toolchain']
detect_folders = []

[terraform]
symbol = 'tf:'
style = 'bold purple'
version_format = '${major}.${minor}'
format = '[$symbol$workspace( $version)]($style) '
detect_extensions = ['tf', 'tfplan', 'tfstate', 'tofu']
detect_files = ['.terraform.lock.hcl', 'terraform.tfstate']
detect_folders = ['.terraform']

[docker_context]
symbol = 'dkr:'
style = 'bold blue'
only_with_files = true
format = '[$symbol$context]($style) '
detect_files = ['docker-compose.yml', 'docker-compose.yaml', 'compose.yml', 'compose.yaml', 'Dockerfile']
detect_folders = []
```

- `version_format = '${major}.${minor}'` cuts patch-digit churn (`20.11` vs `v20.11.1`) across every runtime.
- `pyenv_version_name = false` avoids spawning slow `pyenv` shell shims on every prompt.
- `[python]` shows active virtualenv (`py:3.12 (.venv)`) and fires when `VIRTUAL_ENV`, `CONDA_DEFAULT_ENV`, or `UV_PROJECT_ENVIRONMENT` is active even outside `.py` directories.
- `[terraform]` displays workspace alongside version (`tf:prod 1.9`); if `terraform version` stalls in your environment, drop `$version` from `format` (`'[$symbol$workspace]($style) '`) so only `.terraform/environment` is read in-process.
- `[docker_context]` only activates when a non-default Docker context is active **and** `Dockerfile`/`compose.yml` exists (`only_with_files = true`).

## Command Duration, Exit Code, Pipestatus & Right-Prompt Diagnostics

```toml
[sudo]
disabled = false
symbol = 'sudo '
style = 'bold red'
format = '[$symbol]($style)'

[cmd_duration]
min_time = 2000
show_milliseconds = false
show_notifications = false
style = 'bold yellow'
format = '[took $duration]($style) '

[status]
disabled = false
style = 'bold red'
symbol = '×'
success_symbol = ''
not_executable_symbol = 'noexec '
not_found_symbol = 'notfound '
sigint_symbol = 'SIGINT '
signal_symbol = 'SIG '
map_symbol = true
recognize_signal_code = true
pipestatus = true
pipestatus_separator = '|'
pipestatus_segment_format = '[$status]($style)'
pipestatus_format = '[$symbol$pipestatus( $common_meaning$signal_name)]($style) '
format = '[$symbol$status( $common_meaning$signal_name)]($style) '

[time]
disabled = false
use_12hr = false
time_format = '%H:%M:%S'
style = 'dimmed white'
format = '[$time]($style)'
```

- **Exit & pipestatus**: Hidden on exit `0`. Non-zero single commands show `×1`, `×127 notfound`, or `×130 SIGINT`; failing pipelines show per-stage status (`×0|1|0`).
- **Duration threshold**: `min_time = 2000` suppresses sub-2s noise and highlights slow builds, test runs, and `terraform apply` calls.
- **Sudo badge**: Appears only when `sudo` credentials are cached in the current session, preventing accidental privileged commands.
- **Right-prompt shell matrix**:

| Shell | `right_format` | `pipestatus` | Note |
|---|---|---|---|
| Zsh | Native (`RPROMPT`) | Full | Zero extra setup |
| Fish | Native (`fish_right_prompt`) | Full | Zero extra setup |
| PowerShell | Native | Unsupported | Single exit code (`$status`) only |
| Bash | **Not natively supported** | Full (≥4.4) | Move `$status$cmd_duration$time` into line 1 `format` before `$fill` (or use `ble.sh`) |

## Plain-ASCII Safe Fallback Profile & Drop-In Setup Notes

Pure 7-bit ASCII override file (`~/.config/starship-ascii.toml`) for raw Linux TTYs, unconfigured SSH hosts, CI containers, and Windows `conhost.exe`:

```toml
# ~/.config/starship-ascii.toml — Copy full config above, then override these keys
continuation_prompt = '[>](bright-black) '

[character]
success_symbol = '[>](bold green)'
error_symbol = '[>](bold red)'
vimcmd_symbol = '[<](bold green)'
vimcmd_replace_one_symbol = '[<](bold purple)'
vimcmd_replace_symbol = '[<](bold purple)'
vimcmd_visual_symbol = '[<](bold yellow)'

[shlvl]
symbol = 'sh:'

[jobs]
symbol = 'jobs:'

[directory]
truncation_symbol = '../'
read_only = ' [ro]'

[git_branch]
symbol = 'git:'
truncation_symbol = '..'

[git_status]
conflicted = '!=${count}'
ahead = '^${count}'
behind = 'v${count}'
diverged = '<>^${ahead_count}v${behind_count}'
untracked = '?${count}'
stashed = '*${count}'
modified = '~${count}'
staged = '+${count}'
renamed = '>${count}'
deleted = 'x${count}'
typechanged = 't${count}'

[kubernetes]
symbol = 'k8s:'

[[kubernetes.contexts]]
context_pattern = '(?i).*(prod|prd|production|live).*'
context_alias = 'PROD'
style = 'bold white on red'
symbol = 'k8s:[!] '

[status]
symbol = 'x'
```

### Shell Init Snippets

**Zsh (`~/.zshrc`)**
```zsh
eval "$(starship init zsh)"
```

**Bash (`~/.bashrc`)**
```bash
eval "$(starship init bash)"
```
*(In Bash without `ble.sh`, replace `$fill` tail in `format` with `$status$cmd_duration$time` and set `right_format = ''`.)*

**Fish (`~/.config/fish/config.fish`)**
```fish
starship init fish | source
```

**PowerShell (`$PROFILE`)**
```powershell
Invoke-Expression (& starship init powershell)
```

### Auto-Select ASCII Fallback on Dumb/Non-UTF-8 Terminals

```sh
# POSIX (Zsh / Bash) — place BEFORE `eval "$(starship init ...)"`
if [ "$TERM" = "linux" ] || [ "$TERM" = "dumb" ] || ! printf '%s' "${LC_ALL:-${LC_CTYPE:-$LANG}}" | grep -qi 'utf-\?8'; then
  export STARSHIP_CONFIG="$HOME/.config/starship-ascii.toml"
fi
```

### Operational Commands

```sh
starship print-config          # Dump effective merged config
starship timings               # Measure per-module ms latency in current directory
starship explain               # Inspect why each active module triggered
STARSHIP_CONFIG=~/.config/starship-ascii.toml starship prompt  # Smoke-test ASCII profile
```
