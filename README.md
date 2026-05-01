# Windows Island

A polished Windows 11 desktop app that recreates the iPhone Dynamic Island
experience: a compact pill at the top of the screen that morphs, expands,
and switches between **two simultaneous live activities** — music, timers,
transfers, recordings, calls, navigation, battery alerts, and any custom
activity a producer wants to push.

It is a **general-purpose live-activity overlay**, not a notification
center pasted to the top of the screen. Everything is driven by a
provider system with a strict activity model, an explicit two-slot
display, and proper morph animations between every state.

## Install

Pick the path that matches you. None of them require more than one
command.

### 1. Easiest — installer (no Python needed)

Grab the latest [GitHub release](../../releases/latest) and download
**`WindowsIsland-…-Setup.exe`**. Double-click. Optional auto-start and
Start Menu shortcut on the final installer page. Uninstall through
**Settings → Apps**, or the Start Menu **Uninstall** shortcut.

There's also a portable single-file build (`…-portable.exe`) and a zip
of the folder distribution if you'd rather not run an installer.

> Releases are published automatically by the
> [`Release` GitHub Actions workflow](.github/workflows/release.yml) when a
> `v*` tag is pushed (or you can run the workflow manually from the
> Actions tab). If the releases page is empty, no tag has been pushed yet —
> see *Packaging* below to build locally.

### 2. One command (Python on PATH)

From a clean Windows 11 prompt, after `git clone`:

```powershell
.\bootstrap.ps1
```

That one command creates a private virtual environment in `.venv\`,
installs dependencies (only the first time), and launches the app. Run
it again later and it just launches — no reinstall unless dependencies
have changed.

There's also a double-clickable `bootstrap.cmd`, plus
`bootstrap.sh` for macOS / Linux dev users.

Useful flags:

```powershell
.\bootstrap.ps1 -Reset    # rebuild the venv from scratch
.\bootstrap.ps1 -Dev      # also install dev tools (pytest, pyinstaller)
.\bootstrap.ps1 -NoRun    # set up only; don't launch
```

### 3. Make targets (Linux / macOS / Git Bash)

```bash
make run        # set up venv + launch
make test       # run the unit tests
make exe        # build dist/WindowsIsland/ via PyInstaller (host OS)
make installer  # build the Windows installer (requires NSIS)
```

### 4. As a regular Python package

```bash
pip install .
windowsisland
```

## Features

- **Compact ↔ expanded morph**: a real rounded pill that animates its
  shape as activities arrive and depart.
- **Dual activities**: a primary capsule plus a small detached orb for a
  secondary live activity, with a click or `Ctrl+Alt+Tab` to swap focus.
- **Per-kind renderers**: media, timer, transfer, recording, call,
  navigation, battery, confirmation, error, and a generic fallback —
  each with its own compact and expanded layouts.
- **Transient alerts** (battery, charging, success-confirmation, errors)
  pop over live activities and return automatically.
- **Always-on-top, frameless, translucent** window with soft drop shadow,
  acrylic blur on Windows, multi-monitor + DPI handling, optional
  click-through when idle.
- **Provider library**: `DemoProvider` (default — demos every state),
  `BatteryProvider` (real, via Win32 `GetSystemPowerStatus`),
  `TimerProvider` (internal countdowns from the tray menu),
  `FileWatcherProvider` (tail a JSONL file from any external app),
  `StdinProvider` (pipe JSONL events from a parent process).
- **System tray** with show/hide, settings, quick-timer launchers,
  pause-activities toggle.
- **Keyboard**: `Ctrl+Alt+I` expand/collapse, `Ctrl+Alt+Tab` switch focus,
  `Esc` collapse / dismiss.
- **Reduced-motion mode**, configurable animation speed, accent colour.

## Stack: Python 3.11 + PyQt6

Picked over WPF / WinUI 3 because:

- `Qt.FramelessWindowHint` + `WA_TranslucentBackground` produces a
  pixel-perfect alpha window with no native chrome — needed to render
  *two pills with a transparent gap* in one window.
- `QPropertyAnimation` + `QEasingCurve.OutBack/OutCubic` give springy
  shape morphs out of the box; `QParallelAnimationGroup` composes
  geometry and opacity transitions cleanly.
- Qt's signal/slot system is the right shape for a provider/manager
  pipeline.
- Windows-specific niceties (acrylic blur, click-through, no-taskbar
  tool window) reach Win32 through `ctypes` with no extra deps.

WPF was the runner-up; the whole architecture (Activity, ActivityManager,
provider abstraction, derived state) is portable to it.

## Demo flow

The default demo provider runs immediately on first launch and walks the island through:
a song playing → a Nearby-Share-style transfer joining as a second
activity → transfer completes with a confirmation pop → an incoming call
with Answer / Decline → a voice recording with live waveform → a
navigation card joining as the secondary slot → a battery-low alert →
a charging-connected alert → a 15-second countdown timer.

Other providers:

```powershell
python run.py --provider file              # tail ~/.windowsisland/activities.jsonl
python run.py --provider stdin             # JSONL on stdin
python run.py --reset-config               # ignore on-disk settings
python run.py -v                           # debug logging
```

## Architecture

```
src/windowsisland/
├─ app.py                      # Controller: wires manager ↔ providers ↔ view
├─ activity.py                 # Activity dataclass, ActivityKind, builders
├─ activity_manager.py         # ActivityManager + IslandStatus (derived)
├─ animations.py               # QPropertyAnimation helpers
├─ config.py                   # Settings dataclass with JSON persistence
├─ tray.py                     # QSystemTrayIcon + menu (timers, pause, quit)
├─ settings_panel.py           # QDialog for live settings editing
├─ window/
│   ├─ island_window.py        # frameless transparent always-on-top host
│   └─ win_utils.py            # ctypes: acrylic, click-through, tool-window
├─ ui/
│   ├─ theme.py                # all visual tokens (colours, sizes, accents)
│   ├─ island_view.py          # paints pill(s), routes activities to renderers
│   └─ activities/             # per-kind compact + expanded renderers
│       ├─ base.py
│       ├─ media.py            # play/pause, progress bar, animated bars
│       ├─ timer.py            # countdown ring + remaining time
│       ├─ transfer.py         # progress bar + bytes-of-bytes
│       ├─ recording.py        # animated waveform + elapsed time
│       ├─ call.py             # avatar + answer/decline / mute/end
│       ├─ navigation.py       # turn arrow + ETA
│       ├─ battery.py          # battery glyph + percent + ⚡
│       ├─ confirmation.py     # animated draw-on checkmark
│       ├─ error.py            # ❗ badge
│       └─ generic.py          # catch-all
└─ providers/
    ├─ base.py                 # EventProvider ABC
    ├─ demo.py                 # scripted demo orchestrator
    ├─ battery.py              # GetSystemPowerStatus / psutil fallback
    ├─ timer.py                # internal countdown source
    ├─ file_watcher.py         # tail JSONL file with rotation detection
    └─ stdin.py                # JSONL on stdin
```

### State model

`IslandStatus` is **derived** from the activity manager — there is no
hand-managed state machine to keep in sync.

| primary | secondary | transient_alert | expanded | focus      | discrete |
|---------|-----------|-----------------|----------|------------|---------------------------|
| —       | —         | —               | —        | —          | `idle`                    |
| —       | —         | yes             | —        | —          | `alert_transient`         |
| ✓       | —         | —               | false    | —          | `single_compact`          |
| ✓       | —         | —               | true     | —          | `single_expanded`         |
| ✓       | ✓         | —               | false    | —          | `dual_compact`            |
| ✓       | ✓         | —               | true     | primary    | `dual_focused_primary`    |
| ✓       | ✓         | —               | true     | secondary  | `dual_focused_secondary`  |

Slot selection: pinned activities first; then highest priority; then
most recently updated.

### Activity schema

```json
{
  "kind": "media",
  "title": "Strawberry Swing",
  "subtitle": "Coldplay",
  "source": "Music",
  "activity_id": "abc123",
  "priority": 20,
  "started_at": 1714600000.0,
  "updated_at": 1714600015.5,
  "expires_at": null,
  "pinned": false,
  "data": { "artist": "Coldplay", "duration_s": 255, "elapsed_s": 27, "playing": true }
}
```

Valid kinds: `media`, `timer`, `transfer`, `recording`, `call`,
`navigation`, `battery`, `confirmation`, `error`, `alert`, `generic`.

`confirmation`, `error`, and `alert` are **transient** — they overlay
live activities briefly and clear themselves on `expires_at`.

### Providers

A provider implements `EventProvider`:

```python
class EventProvider:
    name: str
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def submit_user_action(self, activity_id: str, action: str, **kw): ...
    # emits via self._emit_upsert(activity) and self._emit_remove(id)
```

The Controller automatically registers `BatteryProvider` and
`TimerProvider` alongside the user-selected primary provider.

### File / stdin protocol

Each line of the watched file (or stdin) is one of:

```json
{"op": "upsert", "activity": {"kind": "media", "title": "..."}}
{"op": "remove", "activity_id": "abc123"}
```

A line without `"op"` is treated as `upsert` with the line itself as the
activity body. User actions (answer, decline, pause, end, ...) are
written to a sibling `actions.jsonl` so producers can react.

## Settings

Live in `%APPDATA%\WindowsIsland\settings.json` on Windows
(`~/.config/windowsisland/settings.json` elsewhere). Edit through the
tray's **Settings…** entry or by hand. Notable keys:

| key | default | meaning |
| --- | --- | --- |
| `monitor_index` | `0` | which screen to live on |
| `top_offset` | `8` | px below the top edge |
| `width_scale` | `1.0` | multiplier on idle pill width |
| `click_through_when_idle` | `false` | mouse passes through when idle |
| `pin_expanded_on_alert` | `true` | hold expanded view on important alerts |
| `notification_timeout_ms` | `4000` | how long info cards stay |
| `animation_speed` | `1.0` | <1 slower, >1 faster |
| `reduced_motion` | `false` | shorten all animations |
| `accent` | `"teal"` | one of `teal`, `violet`, `blue` |
| `provider` | `"demo"` | `demo` / `file` / `stdin` |
| `shortcut_toggle_expanded` | `Ctrl+Alt+I` | expand / collapse |
| `shortcut_switch_focus` | `Ctrl+Alt+Tab` | swap primary ↔ secondary |
| `launch_on_startup` | `false` | run on login |

## Keyboard

- **Click compact pill** — expand the focused activity
- **Click secondary orb** — swap focus + expand
- **`Ctrl+Alt+I`** — toggle expanded
- **`Ctrl+Alt+Tab`** — switch focus between primary and secondary
- **`Esc`** — collapse expanded view; if collapsed, dismiss any pinned activity
- **Right-click tray icon** — full menu (timers, settings, pause, quit)

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

28 unit tests covering the activity model, the ActivityManager (slot
selection, priority, dedup, focus fallback, expiration), config
persistence, and the file-watcher (parsing, rotation detection, action
round-trip).

## Packaging

```powershell
.\bootstrap.ps1 -Dev -NoRun     # ensure dev deps are installed
.\packaging\build.ps1           # → dist\WindowsIsland\WindowsIsland.exe
.\packaging\build.ps1 -OneFile  # → dist\WindowsIsland.exe (single file)
.\packaging\build.ps1 -Installer # → WindowsIsland-Setup.exe (NSIS required)
.\packaging\build.ps1 -Clean    # wipe build\ and dist\ before building
```

The installer (`WindowsIsland-Setup.exe`):

- per-user install (no UAC prompt) under `%LOCALAPPDATA%\Programs\WindowsIsland\`,
- Start Menu shortcut + uninstaller,
- final-page checkbox to start at login,
- registers in **Settings → Apps** for one-click removal.

Building it requires [NSIS 3+](https://nsis.sourceforge.io/) on PATH.

To replace the procedural tray icon with a real one, run
`python packaging/make_icon.py` once. The spec auto-picks it up.

**Note:** PyInstaller produces a binary for the host OS. The `.exe`
must be built on Windows (or via Wine + a Windows Python). On Linux /
macOS the same spec produces an equivalent native binary, useful for
validating the dependency closure but not for distribution.

## Limitations

- Acrylic blur / click-through / tool-window are Win32-only; on Linux
  the app degrades gracefully to a plain translucent pill so dev
  iteration works.
- Real Windows media-session integration (`Windows.Media.Control`) is
  not yet wired up — the media activities you see are driven by the
  demo provider. The `MediaProvider` slot is reserved.
- Real Bluetooth / accessory connect events are not yet wired up.
- The tray icon is generated procedurally; replace with a real icon
  for a shipped build.

## Roadmap

- **Real Windows MediaSession provider** via WinRT
  `GlobalSystemMediaTransportControlsSessionManager`.
- **Bluetooth / audio device** events via `Windows.Devices.Bluetooth`.
- **Screen recording / mic-in-use** indicators using
  `MMDevice` / process-audio APIs.
- **Plugin API** that lets third-party apps register a provider DLL or
  speak the JSONL protocol over a named pipe.
- **History panel** of recent activities (chronological, click-to-replay).
- **Drag-to-reposition** with snap-back to top centre.
- **WinUI 3 port** for native mica.

## Self-review

- Window is real frameless / translucent / always-on-top with no taskbar
  entry; click-through configurable when idle.
- Dual-activity layout uses one transparent host window with two
  separately painted pills and a transparent gap — clicks are routed to
  the right slot via hit-testing.
- Animations: spring on grow, ease on collapse, fade on content swap.
  All durations route through `Settings.scaled_ms` so reduced-motion and
  speed preferences are honoured globally.
- Activities are typed dataclasses; the manager and slot-selection rules
  are pure logic and unit-tested.
- Per-kind renderers are isolated — adding a new kind means adding one
  file plus one entry in `ui/activities/__init__.py`.
- File-watcher detects rotation by hashing the first 256 bytes;
  same-length rewrites are handled correctly.
- The demo provider exercises every state and runs in a loop so the
  whole UX is visible after `pip install`.
