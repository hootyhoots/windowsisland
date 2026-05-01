# Windows Island

A Dynamic-Island-style overlay for Windows 11, designed as a companion UI for
[Claude Code](https://claude.com/claude-code). It floats a small pill-shaped
capsule centred at the top of your primary monitor and morphs into richer
cards for things like task progress, approval requests, and errors.

It is intentionally unobtrusive when idle and richly animated when something
is happening — you should be able to keep it on screen all day.

## What it does

- Sits at the top of the screen as a small translucent capsule.
- Expands smoothly into different cards for each Claude Code state:
  - listening / connected
  - running task
  - approval needed (Approve / Deny inline)
  - task complete
  - error / warning
  - lightweight notifications
- Pulls events from a pluggable provider — ships with a **mock provider**
  that demos every state immediately, plus a **file-watcher** and **stdin**
  provider for hooking real Claude Code sessions.
- Sends user actions (approve / deny / dismiss) back to the provider so
  Claude Code can react.
- Lives in the system tray; survives monitor changes; respects DPI scaling.

## Why PyQt6?

The two natural stacks for a polished Windows overlay are **C# + WPF/WinUI 3**
and **Python + PyQt6**. Both can deliver the look. PyQt6 was chosen because:

- `Qt.FramelessWindowHint` + `WA_TranslucentBackground` produces a real,
  pixel-perfect alpha window with no native chrome.
- `QPropertyAnimation` + `QEasingCurve.OutBack/OutCubic` covers the springy
  morph-and-collapse animations naturally; `QParallelAnimationGroup`
  composes geometry and opacity transitions together.
- Qt's signal/slot system is a near-perfect fit for hook-driven event
  sources — providers emit, the state machine consumes, the UI reacts.
- Windows-specific niceties (acrylic blur, click-through, no taskbar entry)
  are reachable through `ctypes` without extra dependencies.
- Faster iteration and a much smaller diff surface than WinUI 3 for an
  animation-heavy overlay.

C# WPF was the runner-up; the architecture here is portable to it (the state
machine, event schema, queue, and provider abstraction would carry over
unchanged).

## Quick start

```powershell
# from a clean Windows 11 prompt:
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

You should see a small capsule appear at the top centre of your primary
monitor and start cycling through the demo states.

To skip the on-disk config and start with defaults:

```powershell
python run.py --reset-config
```

To force a specific provider:

```powershell
python run.py --provider mock
python run.py --provider file
python run.py --provider stdin
```

## Architecture

```
src/windowsisland/
├─ app.py                # bootstrap + Controller (state ↔ UI ↔ provider glue)
├─ events.py             # IslandEvent dataclass, EventKind, Priority
├─ state.py              # IslandState enum + StateMachine
├─ config.py             # Settings dataclass with JSON persistence
├─ animations.py         # QPropertyAnimation helpers (geometry, opacity)
├─ tray.py               # QSystemTrayIcon + menu
├─ settings_panel.py     # QDialog for live settings editing
├─ window/
│   ├─ island_window.py  # frameless transparent always-on-top host
│   └─ win_utils.py      # ctypes helpers: acrylic, click-through, no taskbar
├─ ui/
│   ├─ theme.py          # all visual tokens (colours, sizes, accents)
│   ├─ indicator.py      # animated status dot
│   ├─ cards.py          # IdleCard, StatusCard, ApprovalCard, CardStack
│   └─ island_view.py    # paints the pill, hosts the card stack
├─ providers/
│   ├─ base.py           # EventProvider ABC
│   ├─ mock.py           # demos every state in a loop
│   ├─ file_watcher.py   # tails ~/.claude/island_events.jsonl
│   └─ stdin.py          # reads JSONL events from stdin
└─ notifications/
    └─ queue.py          # priority queue with dedup + sticky retention
```

### State machine

```
HIDDEN → IDLE ↔ ACTIVE
                  ↑↓
                  RUNNING ──→ SUCCESS ─┐
                       │      ERROR ───┤
                       │               │
                  NEEDS_APPROVAL ──────┤
                       │               │
                  NOTIFICATION ────────┘
```

`expanded`, `pinned`, `settings_open` are **orthogonal** flags carried
alongside the primary state — toggling them never changes the card type.

Approval and error events forcibly preempt other states. Sticky events
(approval, error) remain visible until resolved by the user or by an
incoming `APPROVAL_RESOLVED` event.

### Event schema

Each event is an `IslandEvent` dataclass:

```json
{
  "kind": "approval_request",
  "title": "Run shell command?",
  "summary": "pytest -q",
  "tool": "Bash",
  "session": "claude-code · myproject",
  "priority": "HIGH",
  "requires_action": true,
  "event_id": "abc123",
  "timestamp": 1714600000.0
}
```

Valid kinds: `session_start`, `session_end`, `listening`, `task_start`,
`task_progress`, `task_complete`, `task_error`, `approval_request`,
`approval_resolved`, `notification`, `warning`, `info`, `heartbeat`.

## Wiring up real Claude Code

Two paths are supported today:

### 1. File-watcher provider

Set `provider = "file"` in `settings.json` (or pass `--provider file`). The
app tails `~/.claude/island_events.jsonl`. Have a Claude Code hook script
append one JSON object per line to that file. User actions (approve / deny)
are written to `~/.claude/island_actions.jsonl` for the hook to pick up.

Minimal hook (PowerShell):

```powershell
$evt = @{
  kind = "approval_request"
  title = "Run shell command?"
  summary = "pytest -q"
  tool = "Bash"
  priority = "HIGH"
  requires_action = $true
  event_id = [guid]::NewGuid().ToString()
} | ConvertTo-Json -Compress
Add-Content -Path "$env:USERPROFILE\.claude\island_events.jsonl" -Value $evt
```

### 2. Stdin provider

Run `windowsisland --provider stdin` and pipe newline-delimited JSON events
into it. Useful when launching from a parent supervisor process.

A future `ClaudeCodeHookProvider` will plug directly into Claude Code's
hook system once that interface stabilises — the abstraction is already
in place; only `providers/hooks.py` needs to be added.

## Configuration

Settings live in `%APPDATA%\WindowsIsland\settings.json` on Windows
(`~/.config/windowsisland/settings.json` elsewhere). Edit them through the
tray's **Settings…** menu or by hand. Notable keys:

| key | default | meaning |
| --- | --- | --- |
| `monitor_index` | `0` | which screen to live on |
| `top_offset` | `8` | px below the top edge |
| `width_scale` | `1.0` | multiplier on idle pill width |
| `click_through_when_idle` | `false` | mouse passes through when idle |
| `pin_on_approval` | `true` | hold approval cards open |
| `notification_timeout_ms` | `4000` | how long info cards stay |
| `success_timeout_ms` | `2500` | how long success cards stay |
| `animation_speed` | `1.0` | <1 slower, >1 faster |
| `reduced_motion` | `false` | shorten all animations |
| `accent` | `"teal"` | one of `teal`, `violet`, `blue` |
| `provider` | `"mock"` | `mock` / `file` / `stdin` |
| `shortcut_toggle_expanded` | `Ctrl+Alt+I` | expand/collapse hotkey |
| `shortcut_approve` / `shortcut_deny` | `Ctrl+Alt+Y` / `Ctrl+Alt+N` | |

## Keyboard

- **Click** the island — toggle expanded view
- **Esc** — collapse and dismiss any sticky card
- **Enter** while approval is showing — Approve
- **Ctrl+Alt+I** — toggle expanded
- **Ctrl+Alt+Y / N** — Approve / Deny the current request
- **Right-click tray icon** — full menu

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests cover state transitions, event serialisation, the priority queue
(dedup, sticky retention, capacity eviction), config persistence, and the
file-watcher's parsing logic. UI is exercised manually — Qt's automation
tools are heavyweight for this much animation.

## Packaging into a Windows .exe

```powershell
pip install -r requirements-dev.txt
pyinstaller --noconsole --name WindowsIsland --windowed ^
            --collect-all PyQt6 ^
            run.py
```

The output ends up in `dist\WindowsIsland\WindowsIsland.exe`. To package
into a single file add `--onefile`. (`--noconsole`/`--windowed` is what
keeps the console window from flashing on launch.)

## Roadmap

- [ ] First-class **ClaudeCodeHookProvider** that talks to Claude Code's
      official hook channel directly (no file shuttle).
- [ ] Multi-session pills (one capsule per concurrent Claude Code session).
- [ ] Event history panel (chronological list, click to re-open a card).
- [ ] Drag-to-reposition with snap-back to top centre.
- [ ] Sound design (very subtle — only on approval and error, opt-in).
- [ ] WinUI 3 port for native acrylic.

## Self-review notes

- Window: frameless, translucent, no taskbar entry, click-through when
  idle (configurable).
- Pill: real rounded shape (not a clipped rectangle), inner highlight,
  drop shadow, accent ring on approval — visible without being garish.
- Animations: spring on grow, ease on collapse, fade on card swap.
  All durations route through `Settings.scaled_ms` so reduced-motion and
  speed preferences are honoured globally.
- Approval flow: card grows, urgency colour, pin-on-approval keeps it
  open, Enter approves, Esc dismisses, action result is round-tripped to
  the provider.
- Architecture: state machine and event schema are pure logic, fully
  unit-tested; UI never touches providers directly.
- Mock mode runs immediately after install; replacing the provider takes
  one settings flip, no UI changes required.
