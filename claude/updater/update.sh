#!/bin/bash
# Build the newest Claude Desktop from Anthropic's apt repository using the
# AUR PKGBUILD, then install it with pkexec (polkit password prompt).
#
# Run as your normal user (the app's update button runs it). Exit codes:
#   0 installed   3 already up to date   4 authentication cancelled
#   5 cannot elevate from this process (no_new_privs); reopen the app first
#   anything else: failure (see output)
set -euo pipefail

REPO=https://downloads.claude.ai/claude-desktop/apt/stable
AUR=https://aur.archlinux.org/claude-desktop.git
case $(uname -m) in
  x86_64) debarch=amd64 carch=x86_64 ;;
  aarch64) debarch=arm64 carch=aarch64 ;;
  *) echo "unsupported architecture $(uname -m)"; exit 1 ;;
esac

if [[ $EUID -eq 0 ]]; then
  echo "run this as your normal user, not root (makepkg refuses root)"; exit 1
fi

echo "== checking $REPO"
packages=$(curl -fsSL --retry 2 "$REPO/dists/stable/main/binary-$debarch/Packages")

# Newest claude-desktop stanza: version, then sha256 of its .deb
read -r latest sha < <(awk -v RS= '
  /(^|\n)Package: claude-desktop(\n|$)/ {
    v = ""; s = ""
    n = split($0, l, "\n")
    for (i = 1; i <= n; i++) {
      if (l[i] ~ /^Version: /) v = substr(l[i], 10)
      if (l[i] ~ /^SHA256: /) s = substr(l[i], 9)
    }
    print v, s
  }' <<<"$packages" | sort -V | tail -n1)

[[ -n ${latest:-} && ${sha:-} =~ ^[0-9a-f]{64}$ ]] || { echo "could not parse the apt Packages index"; exit 1; }

installed=$(pacman -Q claude-desktop 2>/dev/null | awk '{print $2}' || true)
echo "installed: ${installed:-none}   newest published: $latest"
if [[ -n $installed && $(vercmp "${installed%-*}" "$latest") -ge 0 ]]; then
  echo "already up to date"; exit 3
fi

# pkexec cannot gain root under no_new_privs, which Electron's app.relaunch()
# sets on the restarted app. Stop before the download instead of after it.
if grep -q '^NoNewPrivs:[[:space:]]*1' /proc/self/status; then
  echo "no_new_privs is set: quit Claude completely, reopen it from the launcher, and retry"; exit 5
fi

work=$(mktemp -d "${XDG_CACHE_HOME:-$HOME/.cache}/claude-desktop-update.XXXXXX")
trap 'rm -rf "$work"' EXIT
cd "$work"

echo "== fetching PKGBUILD"
if ! git clone -q --depth 1 "$AUR" pkg 2>/dev/null; then
  # AUR unreachable: fall back to yay's clone
  cp -r "${XDG_CACHE_HOME:-$HOME/.cache}/yay/claude-desktop" pkg
  rm -f pkg/*.deb pkg/*.pkg.tar*
fi
cd pkg

# Point the PKGBUILD at the new version; the checksum comes from the apt
# index (fetched over HTTPS from Anthropic), not from the download itself.
sed -i -E \
  -e "s/^pkgver=.*/pkgver=$latest/" \
  -e "s/^pkgrel=.*/pkgrel=1/" \
  -e "s/^sha256sums_$carch=\\('[0-9a-f]*'\\)/sha256sums_$carch=('$sha')/" \
  PKGBUILD
grep -q "^sha256sums_$carch=('$sha')" PKGBUILD || { echo "could not set checksum in PKGBUILD"; exit 1; }

echo "== building $latest"
# -d: dependencies are checked by pacman at install time instead.
# Uncompressed package: the payload is already compressed and this saves minutes.
PKGEXT=.pkg.tar makepkg -f -d --noconfirm --noprogressbar

pkgfile=$(ls -1 claude-desktop-"$latest"-1-*.pkg.tar | head -n1)
[[ -f $pkgfile ]] || { echo "build produced no package"; exit 1; }

echo "== installing (polkit will ask for your password)"
set +e
pkexec /usr/bin/pacman -U --noconfirm --needed -- "$PWD/$pkgfile"
rc=$?
set -e
case $rc in
  0) echo "INSTALLED $latest" ;;
  126) echo "authentication cancelled"; exit 4 ;;
  127) echo "pkexec could not authorize or run pacman (see above)"; exit 127 ;;
  *) echo "pacman failed with exit $rc"; exit "$rc" ;;
esac
