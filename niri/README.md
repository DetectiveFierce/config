# Niri Configuration

Niri is the primary compositor. Git owns all niri input, appearance, layout,
rules, outputs, and bindings. DMS-generated Niri fragments are also tracked,
so changes made in the DMS GUI update this repository immediately.

## Layout

`config.kdl` is an ordered include index:

- `core/` contains input, layout, appearance, workspaces, and session settings.
- `rules/` contains application and layer rules.
- `binds/` contains the canonical window, application, and system keymaps.
- `outputs/` contains tracked laptop and desktop monitor definitions.
- `machine-profiles/` contains only device-specific hardware bindings.
- `dms/` is the generated override layer owned by the DMS GUI.
- `machine.kdl` is an ignored local selector.

Generated `basicsettings.kdl` and `keybinds.kdl` files from niri-settings remain
local and excluded. Only the DMS fragments listed in `config.kdl` are authoritative.
DMS may also emit unused `input.kdl` and `binds-next.kdl` files. Do not edit DMS fragments by hand; use the DMS GUI and
review the resulting `git diff` here.

## Setup

Follow [the migration guide](../MIGRATION.md) for both local selectors, dependencies and startup groups.

## Editing and synchronization

```bash
cd ~/config
git pull --ff-only
dotter deploy
./scripts/check-niri.sh
niri msg action load-config-file
```

Existing linked files update immediately. Re-run `dotter deploy` when a pull adds or
moves files. See `KEYMAP.md` for the shortcut model and run `niri msg outputs`
before changing monitor identities, modes, scales, or positions.

The DMS compositor, display, keybinding, cursor, theme, and window-rule menus
write through `~/.config/niri/dms/*.kdl` symlinks into `niri/dms/`. Run
`./scripts/check-niri.sh` after GUI changes; it validates the complete include
graph and detects conflicts between handwritten and DMS-generated bindings.

Hyprland remains a secondary compatibility configuration. Shared commands live
in `~/.local/bin`; compositor-neutral behavior must not be added under
`hypr/scripts`.

## Lock screen monitors

`Super+L` requests lock and deep suspend via `wm-suspend-deep`. Without the privileged helper it falls back to a normal lock.

`Super+Shift+L` runs `wm-lock-niri` without suspending. It starts hyprlock, dims all but the left-most
enabled display through DDC/CI, and powers off the monitors. Keyboard or mouse
input makes the left-most display visible while the others stay dimmed. Swayidle
powers the displays off again after 10 seconds without input. Unlocking restores
each display's previous brightness. The helper never disables an output, so it
does not force niri to reassign windows or workspaces.

Install `swayidle` (alongside `hyprlock` and `jq`) on each machine. Multiple
displays also require `ddcutil` and monitors that support DDC/CI brightness.
Niri 26.04 has no per-output DPMS command: the dark displays remain connected
and may emit a faint backlight when niri wakes them. A display that disconnects
itself from the computer during DPMS sleep can still change the layout.
