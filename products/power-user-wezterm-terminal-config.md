# Power-User WezTerm Terminal Config (.wezterm.lua)

## Core Display, Font Fallbacks & Cross-Platform Defaults

Save all five Lua blocks sequentially into `~/.wezterm.lua` (`%USERPROFILE%\.wezterm.lua` on Windows).

```lua
local wezterm = require("wezterm")
local act = wezterm.action
local config = wezterm.config_builder()

local is_windows = wezterm.target_triple:find("windows") ~= nil
local is_macos = wezterm.target_triple:find("darwin") ~= nil
local is_linux = wezterm.target_triple:find("linux") ~= nil

-- Rendering & color
config.front_end = "WebGpu"
config.max_fps = 120
config.animation_fps = 60
config.color_scheme = "Catppuccin Mocha"
config.bold_brightens_ansi_colors = "BrightAndBold"

-- Typography & fallbacks (install JetBrains Mono or Nerd Font; built-in Symbols fallback handles icons)
config.font = wezterm.font_with_fallback({
  { family = "JetBrainsMono Nerd Font", weight = "Medium", harfbuzz_features = { "calt=1", "clig=1", "liga=1" } },
  { family = "JetBrains Mono", weight = "Medium" },
  { family = "Cascadia Code" },
  { family = "SF Mono" },
  { family = "Symbols Nerd Font Mono" },
})
config.font_size = is_macos and 13.5 or 11.0
config.line_height = 1.08
config.cell_width = 1.0
config.warn_about_missing_glyphs = false

-- Window chrome & ergonomics
config.window_decorations = is_macos and "RESIZE|MACOS_FORCE_ENABLE_SHADOW" or "RESIZE"
config.window_background_opacity = 0.96
config.macos_window_background_blur = 24
config.win32_system_backdrop = "Acrylic"
config.window_padding = { left = 8, right = 8, top = 6, bottom = 4 }
config.adjust_window_size_when_changing_font_size = false
config.initial_cols = 140
config.initial_rows = 40
config.window_close_confirmation = "NeverPrompt"
config.inactive_pane_hsb = { saturation = 0.85, brightness = 0.72 }

-- Cross-platform shell & environment
if is_windows then
  config.default_prog = { "pwsh.exe", "-NoLogo" }
  config.launch_menu = {
    { label = "PowerShell 7", args = { "pwsh.exe", "-NoLogo" } },
    { label = "Git Bash", args = { "C:\\Program Files\\Git\\bin\\bash.exe", "-i", "-l" } },
    { label = "WSL Default", args = { "wsl.exe", "--cd", "~" } },
  }
elseif is_macos then
  config.default_prog = { "/bin/zsh", "-l" }
  config.send_composed_key_when_left_alt_is_pressed = false
  config.send_composed_key_when_right_alt_is_pressed = true
elseif is_linux then
  config.enable_wayland = os.getenv("WAYLAND_DISPLAY") ~= nil
end

config.keys = {}
config.key_tables = {}
```

| Setting | Purpose | Platform Scope |
|---|---|---|
| `front_end = "WebGpu"` | GPU-accelerated glyph atlas & 120 FPS panning | All (falls back automatically if unsupported) |
| `inactive_pane_hsb` | Dims unfocused panes (`brightness = 0.72`) for split clarity | All |
| `send_composed_key_when_left_alt_is_pressed` | Frees Left `Option` as `META` for terminal/Vim chords | macOS |
| `default_prog` / `launch_menu` | Boots `pwsh.exe` directly; quick-launches WSL or Git Bash | Windows |

---

## Leader Key, Vim-Style Pane Splits & Resize Key Tables

Uses `CTRL+a` as a tmux-compatible `Leader` with a 1.5s timeout and a modal `resize_pane` key table (`Leader + r`) so consecutive `h/j/k/l` presses resize without repeating the leader.

```lua
config.leader = { key = "a", mods = "CTRL", timeout_milliseconds = 1500 }

local function map(key, mods, action)
  table.insert(config.keys, { key = key, mods = mods, action = action })
end

-- Forward literal Ctrl+a to shell/Vim via double-tap (Leader -> Ctrl+a)
map("a", "LEADER|CTRL", act.SendKey({ key = "a", mods = "CTRL" }))

-- Splits (preserve working directory)
map("|", "LEADER|SHIFT", act.SplitHorizontal({ domain = "CurrentPaneDomain" }))
map("\\", "LEADER", act.SplitHorizontal({ domain = "CurrentPaneDomain" }))
map("-", "LEADER", act.SplitVertical({ domain = "CurrentPaneDomain" }))

-- Vim-style pane navigation (Leader + h/j/k/l) & direct Alt+h/j/k/l
for dir, key in pairs({ Left = "h", Down = "j", Up = "k", Right = "l" }) do
  map(key, "LEADER", act.ActivatePaneDirection(dir))
  map(key, "ALT", act.ActivatePaneDirection(dir))
end

-- Pane lifecycle: zoom, swap-select, rotate, close
map("z", "LEADER", act.TogglePaneZoomState)
map("s", "LEADER", act.PaneSelect({ mode = "SwapWithActiveKeepFocus" }))
map("o", "LEADER", act.RotatePanes("Clockwise"))
map("x", "LEADER", act.CloseCurrentPane({ confirm = true }))

-- Enter modal resize mode (Leader + r)
map("r", "LEADER", act.ActivateKeyTable({
  name = "resize_pane",
  one_shot = false,
  until_unknown = false,
}))

config.key_tables.resize_pane = {
  { key = "h", action = act.AdjustPaneSize({ "Left", 4 }) },
  { key = "j", action = act.AdjustPaneSize({ "Down", 3 }) },
  { key = "k", action = act.AdjustPaneSize({ "Up", 3 }) },
  { key = "l", action = act.AdjustPaneSize({ "Right", 4 }) },
  { key = "H", mods = "SHIFT", action = act.AdjustPaneSize({ "Left", 12 }) },
  { key = "J", mods = "SHIFT", action = act.AdjustPaneSize({ "Down", 8 }) },
  { key = "K", mods = "SHIFT", action = act.AdjustPaneSize({ "Up", 8 }) },
  { key = "L", mods = "SHIFT", action = act.AdjustPaneSize({ "Right", 12 }) },
  { key = "Escape", action = act.PopKeyTable },
  { key = "Enter", action = act.PopKeyTable },
  { key = "q", action = act.PopKeyTable },
}
```

| Chord | Action | Notes |
|---|---|---|
| `Ctrl+a` then `Ctrl+a` | Send literal `Ctrl+a` | Jump to start-of-line in bash/zsh |
| `Leader` + `\` or `\|` / `-` | Vertical / Horizontal split | Inherits `CurrentPaneDomain` CWD |
| `Leader` + `h/j/k/l` or `Alt+h/j/k/l` | Move focus across panes | Zero-chord switching via `Alt` |
| `Leader` + `r` | Enter `resize_pane` table | `h/j/k/l` (4/3 cells), `Shift+H/J/K/L` (12/8 cells), `Esc`/`Enter`/`q` exits |
| `Leader` + `s` / `z` / `x` | Swap pane / Zoom / Close | Prompts before closing active pane |

---

## Workspace Switcher, Tab Management & Custom Status Bar

Integrates fuzzy workspace switching, interactive workspace/tab creation and renaming, and a zero-dependency status bar displaying the active workspace, active key-table indicator (`RESIZE`, `COPY`, `SEARCH`), leader state, current working directory basename, and clock.

```lua
-- Tab bar geometry
config.use_fancy_tab_bar = false
config.tab_bar_at_bottom = true
config.hide_tab_bar_if_only_one_tab = false
config.tab_max_width = 32
config.show_new_tab_button_in_tab_bar = false

-- Tab management
map("c", "LEADER", act.SpawnTab("CurrentPaneDomain"))
map("n", "LEADER", act.ActivateTabRelative(1))
map("p", "LEADER", act.ActivateTabRelative(-1))
map("<", "LEADER|SHIFT", act.MoveTabRelative(-1))
map(">", "LEADER|SHIFT", act.MoveTabRelative(1))
for i = 1, 9 do
  map(tostring(i), "LEADER", act.ActivateTab(i - 1))
end

-- Interactive tab rename (Leader + ,)
map(",", "LEADER", act.PromptInputLine({
  description = "Rename tab:",
  action = wezterm.action_callback(function(window, _, line)
    if line and #line > 0 then
      window:active_tab():set_title(line)
    end
  end),
}))

-- Workspace switcher & creator
map("w", "LEADER", act.ShowLauncherArgs({ flags = "FUZZY|WORKSPACES" }))
map("]", "LEADER", act.SwitchWorkspaceRelative(1))
map("[", "LEADER", act.SwitchWorkspaceRelative(-1))
map("W", "LEADER|SHIFT", act.PromptInputLine({
  description = "Create or switch workspace:",
  action = wezterm.action_callback(function(window, pane, line)
    if line and #line > 0 then
      window:perform_action(act.SwitchToWorkspace({ name = line }), pane)
    end
  end),
}))

-- Custom compact tab titles with index and zoom indicator
wezterm.on("format-tab-title", function(tab, _, _, _, _, max_width)
  local title = tab.tab_title
  if not title or #title == 0 then
    title = tab.active_pane.title
  end
  local zoom = tab.active_pane.is_zoomed and " [Z]" or ""
  local label = string.format(" %d:%s%s ", tab.tab_index + 1, wezterm.truncate_right(title, max_width - 8), zoom)
  local bg = tab.is_active and "#89b4fa" or "#313244"
  local fg = tab.is_active and "#1e1e2e" or "#cdd6f4"
  return {
    { Background = { Color = bg } },
    { Foreground = { Color = fg } },
    { Attribute = { Intensity = tab.is_active and "Bold" or "Normal" } },
    { Text = label },
  }
end)

-- Right status: key-table / leader badge + workspace + cwd + time
wezterm.on("update-right-status", function(window, pane)
  local cells = {}
  local key_table = window:active_key_table()
  if window:leader_is_active() then
    table.insert(cells, { Background = { Color = "#f38ba8" } })
    table.insert(cells, { Foreground = { Color = "#1e1e2e" } })
    table.insert(cells, { Text = " LEADER " })
  elseif key_table then
    table.insert(cells, { Background = { Color = "#fab387" } })
    table.insert(cells, { Foreground = { Color = "#1e1e2e" } })
    table.insert(cells, { Text = " " .. key_table:upper() .. " " })
  end

  local cwd_uri = pane:get_current_working_dir()
  local cwd = cwd_uri and cwd_uri.file_path:match("([^/\\]+)[/\\]?$") or ""

  table.insert(cells, { Background = { Color = "#45475a" } })
  table.insert(cells, { Foreground = { Color = "#cdd6f4" } })
  table.insert(cells, { Text = " ws:" .. window:active_workspace() .. " " })

  if #cwd > 0 then
    table.insert(cells, { Background = { Color = "#313244" } })
    table.insert(cells, { Foreground = { Color = "#a6e3a1" } })
    table.insert(cells, { Text = " " .. cwd .. " " })
  end

  table.insert(cells, { Background = { Color = "#1e1e2e" } })
  table.insert(cells, { Foreground = { Color = "#bac2de" } })
  table.insert(cells, { Text = " " .. wezterm.strftime("%H:%M") .. " " })

  window:set_right_status(wezterm.format(cells))
end)
```

| Chord | Action | Target |
|---|---|---|
| `Leader` + `w` | Fuzzy workspace picker | `FUZZY\|WORKSPACES` launcher |
| `Leader` + `Shift+W` | Prompt to create/switch workspace | Jumps immediately on submit |
| `Leader` + `[` / `]` | Previous / Next workspace | Cycles active workspaces |
| `Leader` + `c` / `n` / `p` / `1-9` | New / Next / Prev / Jump tab | Uses `CurrentPaneDomain` |
| `Leader` + `,` | Rename active tab | Persists custom tab label |

---

## Quick-Select Regex Patterns & Vim Copy Mode

Extends WezTerm's built-in QuickSelect (`Leader + Space` or `Ctrl+Shift+Space`) with high-signal developer patterns (UUIDs, container/K8s pod IDs, AWS ARNs, `file:line:col` stack traces, JWTs, semantic versions, IPv4:port) and configures Vim-style Copy Mode (`Leader + [`) guarded by `if wezterm.gui` so headless mux servers never fail to load.

```lua
-- Quick-Select regex patterns (Rust regex syntax)
config.quick_select_patterns = {
  -- UUID v4 / GUID
  "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
  -- Git SHAs / Docker container IDs / trace IDs (7 to 64 hex chars, bounded)
  "\\b[0-9a-f]{7,64}\\b",
  -- Stack-trace file paths with line[:col] (e.g. src/app.ts:42:10)
  "(?:[.~]?/[\\w./-]+|[\\w-]+/[\\w./-]+):\\d+(?::\\d+)?",
  -- IPv4 with optional port
  "\\b(?:\\d{1,3}\\.){3}\\d{1,3}(?::\\d{1,5})?\\b",
  -- Semantic versions (e.g. v1.14.2-rc.1)
  "\\bv?\\d+\\.\\d+\\.\\d+(?:-[\\w.]+)?(?:\\+[\\w.]+)?\\b",
  -- AWS ARNs
  "arn:aws:[\\w-]+:[\\w-]*:\\d{12}:[\\w:/.-]+",
  -- Kubernetes pod / deployment suffixes (e.g. api-gateway-7d9f6b8c4d-x9k2p)
  "\\b[a-z0-9](?:[a-z0-9-]*[a-z0-9])?-[a-z0-9]{8,10}-[a-z0-9]{5}\\b",
  -- JWT tokens
  "eyJ[A-Za-z0-9_-]+\\.eyJ[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+",
}

-- Trigger Quick-Select & Copy Mode
map("Space", "LEADER", act.QuickSelect)
map("v", "LEADER", act.ActivateCopyMode)

-- Quick-Select URLs and open directly in browser (Leader + u)
map("u", "LEADER", act.QuickSelectArgs({
  label = "open url",
  patterns = { "https?://\\S+" },
  action = wezterm.action_callback(function(window, pane)
    local url = window:get_selection_text_for_pane(pane)
    wezterm.open_with(url)
  end),
}))

-- Augment default Vim Copy Mode bindings safely (skipped in headless mux-server)
if wezterm.gui then
  local copy_mode = wezterm.gui.default_key_tables().copy_mode
  local extra_copy_keys = {
    { key = "y", mods = "NONE", action = act.Multiple({
      { CopyTo = "ClipboardAndPrimarySelection" },
      { CopyMode = "Close" },
    }) },
    { key = "Y", mods = "SHIFT", action = act.Multiple({
      { CopyMode = "MoveToEndOfLineContent" },
      { CopyTo = "ClipboardAndPrimarySelection" },
      { CopyMode = "Close" },
    }) },
    { key = "H", mods = "SHIFT", action = act.CopyMode("MoveToStartOfLineContent") },
    { key = "L", mods = "SHIFT", action = act.CopyMode("MoveToEndOfLineContent") },
    { key = "q", mods = "NONE", action = act.CopyMode("Close") },
    { key = "u", mods = "CTRL", action = act.CopyMode("PageUp") },
    { key = "d", mods = "CTRL", action = act.CopyMode("PageDown") },
    { key = "/", mods = "NONE", action = act.Search("CurrentSelectionOrEmptyString") },
  }
  for _, binding in ipairs(extra_copy_keys) do
    table.insert(copy_mode, binding)
  end
  config.key_tables.copy_mode = copy_mode
end
```

| Pattern / Binding | Matches / Behavior | Trigger |
|---|---|---|
| UUID / Hex ID / K8s Pod | Captures trace IDs, 7–64 char SHAs, pod names | `Leader` + `Space` |
| `file:line:col` / AWS ARN / JWT | Captures compiler errors, ARNs, bearer tokens | `Leader` + `Space` |
| Open URL QuickSelect | Highlights `https?://...` and opens in default browser | `Leader` + `u` |
| Vim Copy Mode | `v` select, `H`/`L` line ends, `y` yank & exit, `/` search | `Leader` + `v` |

---

## Scrollback, Search Ergonomics & Safe Keybinding Overrides

Configures deep 50k-line scrollback, silent visual bell, mouse-wheel ergonomics, prompt-safe search bindings (`Ctrl+f` / `Cmd+f` + `Leader + /`), and non-destructive keybinding overrides (`disable_default_key_bindings = false`) so OS clipboard (`Ctrl+Shift+C/V`, `Cmd+C/V`) and font scaling stay intact.

```lua
-- Scrollback & bell behavior
config.scrollback_lines = 50000
config.enable_scroll_bar = false
config.audible_bell = "Disabled"
config.visual_bell = {
  fade_in_function = "EaseIn",
  fade_in_duration_ms = 60,
  fade_out_function = "EaseOut",
  fade_out_duration_ms = 120,
}
config.colors = { visual_bell = "#313244" }

-- Keep default OS copy/paste & font zoom; override only conflicting chords safely
config.disable_default_key_bindings = false

-- Search ergonomics (pre-fills current selection)
map("/", "LEADER", act.Search("CurrentSelectionOrEmptyString"))
map("f", is_macos and "SUPER" or "CTRL|SHIFT", act.Search("CurrentSelectionOrEmptyString"))

-- Clear scrollback + viewport cleanly (Leader + k)
map("K", "LEADER|SHIFT", act.ClearScrollback("ScrollbackAndViewport"))

-- Reload config explicitly (Leader + R)
map("R", "LEADER|SHIFT", act.ReloadConfiguration)

-- Search mode: Esc clears & exits, Ctrl+r toggles regex/case sensitivity
if wezterm.gui then
  local search_mode = wezterm.gui.default_key_tables().search_mode
  table.insert(search_mode, { key = "Escape", mods = "NONE", action = act.CopyMode("Close") })
  table.insert(search_mode, { key = "r", mods = "CTRL", action = act.CopyMode("CycleMatchType") })
  config.key_tables.search_mode = search_mode
end

-- Mouse bindings: Ctrl+Click opens hyperlinks; right-click pastes from clipboard
config.mouse_bindings = {
  {
    event = { Up = { streak = 1, button = "Left" } },
    mods = "CTRL",
    action = act.OpenLinkAtMouseCursor,
  },
  {
    event = { Down = { streak = 1, button = "Left" } },
    mods = "CTRL",
    action = act.Nop,
  },
  {
    event = { Down = { streak = 1, button = "Right" } },
    mods = "NONE",
    action = act.PasteFrom("Clipboard"),
  },
}

return config
```

| Configuration | Effect | Safety / Ergonomic Rationale |
|---|---|---|
| `scrollback_lines = 50000` | Retains ~50k log lines per pane | Captures verbose builds without excessive RAM |
| `disable_default_key_bindings = false` | Preserves `Ctrl+Shift+C/V` (`Cmd+C/V`), `Ctrl+=/Ctrl+-` | Avoids breaking standard muscle memory |
| `Search("CurrentSelectionOrEmptyString")` | Opens incremental search pre-seeded with highlight | `Ctrl+r` cycles Regex / CaseSensitive / CaseInsensitive |
| `Ctrl+LeftClick` / `RightClick` | Open URI under cursor / Paste clipboard | `Down` bound to `Nop` prevents accidental text selection on link click |
| `Leader` + `Shift+K` / `Shift+R` | Wipe scrollback / Hot-reload `.wezterm.lua` | Immediate recovery from noisy logs or config edits |
