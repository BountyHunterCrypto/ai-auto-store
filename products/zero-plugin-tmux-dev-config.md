# Zero-Plugin Tmux Dev Workspace Config (.tmux.conf)


```tmux
# ~/.tmux.conf — Zero-Plugin Workspace Configuration (tmux 3.0+)

# Ergonomic prefix (Ctrl-a); preserve Ctrl-a Ctrl-a for shell start-of-line & nested tmux
unbind C-b
set -g prefix C-a
bind C-a send-prefix
bind Tab last-window

# Instant configuration reload
bind r source-file ~/.tmux.conf \; display-message "Config reloaded: ~/.tmux.conf"

# 1-based indexing and automatic gapless window renumbering
set -g base-index 1
setw -g pane-base-index 1
set -g renumber-windows on

# Deep scrollback, mouse support, and non-blocking detach
set -g history-limit 50000
set -g mouse on
set -g detach-on-destroy off

# Nested SSH passthrough toggle (F12 suspends local prefix/bindings and dims status bar)
bind -T root F12 \
    set prefix None \;\
    set key-table off \;\
    set status-style "bg=#1c1c1c,fg=#626262" \;\
    setw window-status-current-style "bg=#303030,fg=#8a8a8a" \;\
    if -F '#{pane_in_mode}' 'send-keys -X cancel' \;\
    refresh-client -S

bind -T off F12 \
    set -u prefix \;\
    set -u key-table \;\
    set -u status-style \;\
    setw -u window-status-current-style \;\
    refresh-client -S
```

# Split-Pane Navigation & Working Directory Inheritance

```tmux
# Visual splits and new windows inherit active pane working directory
unbind '"'
unbind %
bind | split-window -h -c "#{pane_current_path}"
bind - split-window -v -c "#{pane_current_path}"
bind c new-window -c "#{pane_current_path}"

# Vi-style pane traversal (zero conflict with shell/Vim/SSH)
bind h select-pane -L
bind j select-pane -D
bind k select-pane -U
bind l select-pane -R

# Repeatable pane resizing (hold prefix or tap within repeat-time)
bind -r H resize-pane -L 5
bind -r J resize-pane -D 5
bind -r K resize-pane -U 5
bind -r L resize-pane -R 5

# Multi-host DevOps broadcast toggle (send keystrokes to all panes in window)
bind S setw synchronize-panes \; display-message "Pane sync: #{?pane_synchronized,ON,OFF}"

# Fast pane/window teardown and ordering
bind x kill-pane
bind X kill-window
bind < swap-window -t -1 \; select-window -t -1
bind > swap-window -t +1 \; select-window -t +1
```

# Vi Copy Mode & Cross-Platform Clipboard Sync

```tmux
# Vi keybindings in copy mode; Enter or [ enters copy mode
setw -g mode-keys vi
bind Enter copy-mode

bind -T copy-mode-vi v send-keys -X begin-selection
bind -T copy-mode-vi C-v send-keys -X rectangle-toggle
bind -T copy-mode-vi Escape send-keys -X cancel

# Enable OSC 52 clipboard passthrough for headless/SSH terminals
set -g set-clipboard on
set -as terminal-overrides ',*:Ms=\E]52;c;%p2%s\007'

# Default copy action (triggers OSC 52 over SSH without remote clipboard binaries)
bind -T copy-mode-vi y send-keys -X copy-selection-and-cancel
bind -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-selection-and-cancel

# Local OS clipboard overrides (macOS, WSL, Wayland, X11)
if-shell 'uname -s | grep -q Darwin' {
    bind -T copy-mode-vi y send-keys -X copy-pipe-and-cancel "pbcopy"
    bind -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-pipe-and-cancel "pbcopy"
}
if-shell 'grep -qi microsoft /proc/version 2>/dev/null' {
    bind -T copy-mode-vi y send-keys -X copy-pipe-and-cancel "clip.exe"
    bind -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-pipe-and-cancel "clip.exe"
}
if-shell '[ -n "$WAYLAND_DISPLAY" ] && command -v wl-copy >/dev/null 2>&1' {
    bind -T copy-mode-vi y send-keys -X copy-pipe-and-cancel "wl-copy"
    bind -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-pipe-and-cancel "wl-copy"
}
if-shell '[ -n "$DISPLAY" ] && command -v xclip >/dev/null 2>&1' {
    bind -T copy-mode-vi y send-keys -X copy-pipe-and-cancel "xclip -in -selection clipboard"
    bind -T copy-mode-vi MouseDragEnd1Pane send-keys -X copy-pipe-and-cancel "xclip -in -selection clipboard"
}
```

# Minimalist High-Contrast Status Bar & Latency Tuning

```tmux
# Zero-lag ESC handling for Neovim/Vim and responsive repeatable keys
set -sg escape-time 10
set -g repeat-time 350
set -g display-time 2000
set -g display-panes-time 2000

# Truecolor (24-bit RGB) and focus-event propagation
set -g default-terminal "tmux-256color"
set -ga terminal-overrides ",*256col*:Tc,xterm-256color:Tc,alacritty:Tc"
set -g focus-events on
setw -g aggressive-resize on

# High-contrast minimalist palette (local default: cyan accent)
set -g status on
set -g status-interval 5
set -g status-position bottom
set -g status-justify left
set -g status-style "bg=#121212,fg=#d0d0d0"
set -g status-left-length 45
set -g status-right-length 70

set -g pane-border-style "fg=#303030"
set -g pane-active-border-style "fg=#00d7ff"
set -g message-style "bg=#00d7ff,fg=#000000,bold"
setw -g mode-style "bg=#ffd75f,fg=#000000,bold"

set -g status-left "#[bg=#00d7ff,fg=#000000,bold] #S #[bg=#262626,fg=#d0d0d0] #h #[default]#{?pane_synchronized,#[bg=#ff5f5f,fg=#000000,bold] SYNC ,}"
setw -g window-status-format " #I:#W "
setw -g window-status-current-format "#[bg=#303030,fg=#00d7ff,bold] #I:#W#{?window_zoomed_flag, [Z],} "
set -g status-right "#{?client_prefix,#[bg=#ffd75f,fg=#000000,bold] PREFIX ,}#[fg=#8a8a8a] %Y-%m-%d #[fg=#ffffff,bold]%H:%M "

# Visual SSH differentiation: switch accent to high-visibility amber inside SSH sessions
if-shell '[ -n "$SSH_CONNECTION" ]' {
    set -g pane-active-border-style "fg=#ffaf00"
    set -g message-style "bg=#ffaf00,fg=#000000,bold"
    set -g status-left "#[bg=#ffaf00,fg=#000000,bold] SSH:#S #[bg=#262626,fg=#ffd787] #h #[default]#{?pane_synchronized,#[bg=#ff5f5f,fg=#000000,bold] SYNC ,}"
    setw -g window-status-current-format "#[bg=#303030,fg=#ffaf00,bold] #I:#W#{?window_zoomed_flag, [Z],} "
}
```

# Inline Keybinding & SSH Nested-Session Cheat Sheet

Append the four blocks above sequentially into `~/.tmux.conf` and initialize with `tmux source-file ~/.tmux.conf`.

| Context | Keybinding | Action |
| :--- | :--- | :--- |
| **Prefix / Core** | `Ctrl-a` | Workspace prefix (replaces `Ctrl-b`) |
| | `Ctrl-a` `Ctrl-a` | Send literal `Ctrl-a` to shell or nested tmux |
| | `Ctrl-a` `r` | Reload `~/.tmux.conf` in-place |
| | `Ctrl-a` `Tab` | Switch to previous active window |
| **Panes / Splits** | `Ctrl-a` `\|` / `-` | Split horizontal / vertical (inherits `$PWD`) |
| | `Ctrl-a` `c` | New window (inherits `$PWD`) |
| | `Ctrl-a` `h/j/k/l` | Move focus left / down / up / right |
| | `Ctrl-a` `H/J/K/L` | Resize pane by 5 cells (repeatable) |
| | `Ctrl-a` `z` | Toggle pane zoom (`[Z]` indicator in tab) |
| | `Ctrl-a` `S` | Toggle `synchronize-panes` (`SYNC` badge) |
| | `Ctrl-a` `x` / `X` | Kill active pane / kill active window |
| | `Ctrl-a` `<` / `>` | Reorder current window left / right |
| **Copy / Clipboard** | `Ctrl-a` `Enter` or `[` | Enter Vi copy mode |
| | `v` / `Ctrl-v` / `y` | Visual char / block select / yank to OS clipboard |
| | Mouse drag release | Auto-copy selection via OS pipe or OSC 52 |
| **SSH Nesting** | `F12` | Toggle local tmux lock (`off` mode for remote tmux) |

## SSH Nested-Session Workflow

1. **Color Cue:** Local sessions render a **Cyan** status/border accent; sessions started inside an SSH shell automatically switch to an **Amber (`SSH:#S`)** accent via `$SSH_CONNECTION`.
2. **Passthrough Mode (`F12`):** When attaching to a remote `tmux` inside a local `tmux` pane, press **`F12`**. The local status bar dims to `#1c1c1c` and disables local prefix interception so `Ctrl-a` and all shortcuts route directly to the remote `tmux` instance.
3. **Restore Local Control:** Press **`F12`** again to re-enable local prefix handling and restore the high-contrast status bar.
4. **Remote-to-Local Copy:** Inside an SSH session without `xclip`/`wl-copy`, pressing `y` in copy mode triggers `copy-selection-and-cancel` with `set-clipboard on`, emitting an **OSC 52** sequence that populates your local workstation clipboard directly through the outer terminal emulator (Alacritty, WezTerm, Kitty, iTerm2, Windows Terminal).
