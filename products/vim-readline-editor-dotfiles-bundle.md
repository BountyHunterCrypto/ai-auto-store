# Zero-Plugin Vim, Readline & Search Dotfiles Bundle (Single-File .sh)

## Idempotent CLI Installer (--dry-run, --backup, --uninstall)

Save as `zp-dotfiles.sh`, `chmod +x zp-dotfiles.sh`, and run directly (`./zp-dotfiles.sh`) or via `curl`/`ssh` stdin (`sh -s -- --backup`). Pure POSIX `sh` (`set -eu`); no `bash`, `python`, or `rsync` dependencies.

```sh
#!/usr/bin/env sh
# zp-dotfiles.sh - Zero-Plugin Vim, Readline & Search Dotfiles Bundle
set -eu

MARKER="zp-dotfiles:managed"
DRY_RUN=0
BACKUP=0
UNINSTALL=0
TARGET_HOME="${HOME:-}"
CONFLICT=0
CHANGED=0

usage() {
  cat <<'USAGE'
Usage: zp-dotfiles.sh [--dry-run] [--backup] [--uninstall] [--home DIR] [-h|--help]
  --dry-run    Print planned filesystem operations without modifying files
  --backup     Snapshot existing target dotfiles to ~/.zp-dotfiles-backups/<UTC_TS>/ before replacing
  --uninstall  Remove managed dotfiles and restore the most recent backup (if present)
  --home DIR   Override target home directory (default: $HOME)
USAGE
}

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
log() { printf '%s\n' "$*"; }

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --backup) BACKUP=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --home)
      shift
      [ "$#" -gt 0 ] || die "--home requires a directory argument"
      TARGET_HOME="$1"
      ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown argument: $1" ;;
  esac
  shift
done

[ -n "$TARGET_HOME" ] || die "HOME is unset; pass --home DIR"
[ -d "$TARGET_HOME" ] || die "Target home directory does not exist: $TARGET_HOME"

BACKUP_BASE="${TARGET_HOME}/.zp-dotfiles-backups"
TS="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${BACKUP_BASE}/${TS}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT HUP INT TERM

emit_vimrc() {
  cat <<'EOF'
" zp-dotfiles:managed
if &compatible
  set nocompatible
endif

" --- Leader & Core Hygiene ---
let mapleader = " "
set encoding=utf-8
set fileencodings=utf-8,latin1
set backspace=indent,eol,start
set autoread
set confirm
set history=1000
set updatetime=300
set timeoutlen=500
set ttimeoutlen=10

" --- Syntax, Filetype & UI ---
if has('syntax')
  syntax enable
endif
filetype plugin indent on
set number
if exists('+relativenumber')
  set relativenumber
endif
set cursorline
set scrolloff=5
set sidescrolloff=5
set showcmd
set showmode
set ruler
set laststatus=2
set statusline=%f\ %m%r%h%w%=%y\ [%{&fileencoding?&fileencoding:&encoding}/%{&fileformat}]\ %l:%c\ %P
set list
set listchars=tab:»·,trail:·,nbsp:␣
if exists('+signcolumn')
  set signcolumn=yes
endif
if exists('+breakindent')
  set breakindent
endif

" --- Smart Search ---
set ignorecase
set smartcase
set incsearch
set hlsearch
nnoremap <silent> <leader><space> :nohlsearch<CR>
nnoremap <silent> <C-l> :nohlsearch<CR><C-l>

" --- Buffers, Wildmenu & Netrw ---
set hidden
set wildmenu
set wildmode=longest:full,full
set wildignore+=*/.git/*,*/node_modules/*,*/vendor/*,*/target/*,*/dist/*,*.pyc,*.o,*.swp
set path+=**
nnoremap <leader>b :ls<CR>:b<Space>
nnoremap <silent> [b :bprevious<CR>
nnoremap <silent> ]b :bnext<CR>
nnoremap <silent> <leader>bd :bdelete<CR>
let g:netrw_banner = 0
let g:netrw_liststyle = 3
let g:netrw_winsize = 25

" --- Splits & Navigation ---
set splitbelow
set splitright
nnoremap <C-h> <C-w>h
nnoremap <C-j> <C-w>j
nnoremap <C-k> <C-w>k
nnoremap <C-l> <C-w>l

" --- Indentation Defaults (overridden by .editorconfig/ftplugin) ---
set expandtab
set shiftwidth=4
set tabstop=4
set softtabstop=4
set smartindent

" --- Persistent Undo & Centralized Swap ---
silent! call mkdir(expand('~/.vim/swap'), 'p', 0700)
set directory^=~/.vim/swap//
set nobackup
set nowritebackup

if has('persistent_undo')
  silent! call mkdir(expand('~/.vim/undodir'), 'p', 0700)
  set undodir=~/.vim/undodir
  set undofile
  set undolevels=1000
  set undoreload=10000
endif

" --- Built-in Extras & Cursor Restore ---
silent! runtime macros/matchit.vim
if has('autocmd')
  augroup zp_dotfiles
    autocmd!
    autocmd BufReadPost * if line("'\"") > 1 && line("'\"") <= line("$") | execute "normal! g`\"" | endif
  augroup END
endif
EOF
}

emit_inputrc() {
  cat <<'EOF'
# zp-dotfiles:managed
$include /etc/inputrc

# --- Prefix History Search ---
"\e[A": history-search-backward
"\e[B": history-search-forward
"\eOA": history-search-backward
"\eOB": history-search-forward
"\C-p": history-search-backward
"\C-n": history-search-forward

# --- Completion Behavior ---
set completion-ignore-case on
set completion-map-case on
set show-all-if-ambiguous on
set show-all-if-unmodified on
set menu-complete-display-prefix on
set completion-query-items 200
set page-completions off
set skip-completed-text on
set mark-symlinked-directories on
set visible-stats on
set colored-stats on
set colored-completion-prefix on

# --- Keybindings & Terminal Safety ---
set blink-matching-paren on
set enable-bracketed-paste on
set echo-control-characters off
"\e[Z": menu-complete-backward
"\C-w": unix-filename-rubout
"\e[1;5C": forward-word
"\e[1;5D": backward-word
"\C-x\C-r": re-read-init-file
EOF
}

emit_editorconfig() {
  cat <<'EOF'
# zp-dotfiles:managed
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true
indent_style = space
indent_size = 4

[*.{yml,yaml,json,toml,tf,tfvars,hcl,js,jsx,ts,tsx,css,scss,html}]
indent_style = space
indent_size = 2

[*.{sh,bash,zsh}]
indent_style = space
indent_size = 2

[*.py]
indent_style = space
indent_size = 4
max_line_length = 88

[*.go]
indent_style = tab
indent_size = 4

[{Makefile,*.mk}]
indent_style = tab

[*.md]
trim_trailing_whitespace = false

[*.{bat,cmd,ps1}]
end_of_line = crlf
EOF
}

emit_ripgreprc() {
  cat <<'EOF'
# zp-dotfiles:managed
--smart-case
--hidden
--max-columns=250
--max-columns-preview
--glob=!.git/*
--glob=!node_modules/*
--glob=!vendor/*
--glob=!target/*
--glob=!dist/*
--glob=!build/*
--glob=!*.min.js
--glob=!*.map
--glob=!*.lock
EOF
}

is_managed() {
  [ -f "$1" ] && grep -q "$MARKER" "$1" 2>/dev/null
}

ensure_dir() {
  dir="$1"
  mode="$2"
  if [ -d "$dir" ]; then
    return 0
  fi
  if [ "$DRY_RUN" -eq 1 ]; then
    log "[DRY-RUN] mkdir -p -m $mode $dir"
  else
    mkdir -p "$dir"
    chmod "$mode" "$dir"
    log "[DIR] created: $dir"
  fi
}

backup_file() {
  src="$1"
  name="$2"
  if [ "$DRY_RUN" -eq 1 ]; then
    log "[DRY-RUN] backup: $src -> ${BACKUP_DIR}/${name}"
  else
    mkdir -p "$BACKUP_DIR"
    cp -P "$src" "${BACKUP_DIR}/${name}"
    log "[BACKUP] $src -> ${BACKUP_DIR}/${name}"
  fi
}

install_dotfile() {
  name="$1"
  emitter="$2"
  dest="${TARGET_HOME}/${name}"
  tmp="${TMP_DIR}/${name}"

  "$emitter" > "$tmp"

  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if cmp -s "$tmp" "$dest" 2>/dev/null; then
