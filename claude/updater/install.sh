#!/bin/bash
# Install the Claude Desktop update-button wiring. Run with: sudo ./install.sh
# Undo with:  sudo ./install.sh --uninstall
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "run with sudo"; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
lib=/usr/local/lib/claude-desktop-updater
hook=/etc/pacman.d/hooks/claude-desktop-update-button.hook

if [[ ${1:-} == --uninstall ]]; then
  rm -f "$hook"
  rm -rf "$lib"
  echo "Removed. Reinstalling the package restores the stock app.asar:"
  echo "  sudo pacman -S claude-desktop   (or: yay -S claude-desktop)"
  exit 0
fi

install -d -m755 "$lib" /etc/pacman.d/hooks
install -m755 "$here/update.sh" "$lib/update.sh"
install -m644 "$here/shim.js" "$lib/shim.js"
install -m755 "$here/patch-asar.py" "$lib/patch-asar.py"
install -m644 "$here/claude-desktop-update-button.hook" "$hook"

if [[ ! -f /usr/lib/claude-desktop/resources/app.asar ]]; then
  echo "Claude Desktop is not installed yet. The pacman hook will patch it on install."
  exit 0
fi

# Patch the currently installed copy now; the hook keeps it patched after upgrades.
python3 -I "$lib/patch-asar.py" /usr/lib/claude-desktop/resources/app.asar "$lib/shim.js"
echo "Done. Restart Claude Desktop once to load the shim."
