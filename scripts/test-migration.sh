#!/usr/bin/env bash
# Use the Git index to catch files present only in the working directory.
set -euo pipefail
cd "$(dirname "$0")/.."
sandbox=$(mktemp -d)
trap 'rm -rf -- "$sandbox"' EXIT
git checkout-index --all --prefix="$sandbox/config/"
export HOME="$sandbox" PATH="$sandbox/.local/bin:$PATH"
unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME XDG_CACHE_HOME
cd "$HOME/config"
cp .dotter/local.toml.example .dotter/local.toml
mkdir -p "$HOME/.config/rstudio"
echo local-only > "$HOME/.config/rstudio/Preferences"
touch rstudio/Preferences
for profile in desktop laptop; do
  printf 'include "machine-profiles/%s.kdl"\n' "$profile" > niri/machine.kdl
  printf 'source = $HOME/.config/hypr/profiles/%s.conf\n' "$profile" > hypr/machine.conf
  if [[ $profile == laptop ]]; then
    sed -i 's#^includes = .*#includes = [".dotter/laptop.toml"]#' .dotter/local.toml
  fi
  ./dotfiles apply
  for flags in claude-desktop-flags.conf cursor-flags.conf obsidian/user-flags.conf; do
    if [[ $profile == laptop ]]; then
      grep -q WaylandFractionalScaleV1 "$HOME/.config/$flags"
    elif [[ -e "$HOME/.config/$flags" ]]; then
      ! grep -q WaylandFractionalScaleV1 "$HOME/.config/$flags" || exit 1
    fi
  done
  test ! -L "$HOME/.config/rstudio/Preferences"
  grep -qx local-only "$HOME/.config/rstudio/Preferences"
  test -L "$HOME/.config/rstudio/rstudio-prefs.json"
  ./scripts/check-niri.sh
  niri validate -c "$HOME/.config/niri/config.kdl"
  test -L "$HOME/.config/dms-toasts"
  grep -F "Super+L " niri/binds/applications.kdl | grep -q wm-suspend-deep
  grep -F "Super+Shift+L " niri/binds/applications.kdl | grep -q wm-lock-niri
  test -f "$HOME/.config/dms/plugins/CpuTurbo/plugin.json"
  test -f "$HOME/.config/systemd/user/dms.service.d/toast-layout.conf"
  test ! -e "$HOME/.config/autostart/dropbox.desktop"
done
python3 claude/test_claude.py
mkdir "$sandbox/mock"
cat > "$sandbox/mock/systemctl" <<'MOCK'
#!/bin/sh
echo "$*" >> "$HOME/calls"
case "$2" in
  show) printf 'LoadState=loaded\nActiveState=inactive\n' ;;
  is-enabled) exit 1 ;;
esac
MOCK
chmod +x "$sandbox/mock/systemctl"
export PATH="$sandbox/mock:$PATH"
./dotfiles services plan shell
if grep -Eq " (enable|start|add-wants|daemon-reload)( |$)" "$HOME/calls"; then exit 1; fi
if ./dotfiles services enable 2>/dev/null; then exit 1; fi
if ./dotfiles services enable audio 2>/dev/null; then exit 1; fi
./dotfiles services enable shell
grep -Fx -- '--user add-wants niri.service dms.service' "$HOME/calls"
./dotfiles services enable tunnel --now
grep -Fx -- '--user start semester-vnc-tunnel.service' "$HOME/calls"
./dotfiles services disable tunnel
grep -Fx -- '--user disable semester-vnc-tunnel.service' "$HOME/calls"
echo "Migration checks passed."
