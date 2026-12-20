# Moving the Niri desktop

Use this commit or a later one on the new machine. A local commit stays on the old computer until transferred. From the old checkout, `git bundle create ~/config.bundle main` makes a private copy of the branch and its history. Transfer it privately and clone it with `git clone -b main ~/config.bundle ~/config`. Keep the checkout at `~/config` for Storage Advisor. The bundle includes existing tracked fonts and wallpapers. No application binaries, private SSH material or runtime directories need to be copied from the old home.

## 1. Install what you want

This is an Arch setup. The following list describes the observed installation and the programs called by its bindings. Install programs yourself. The service manager never runs a package manager.

| Feature | Programs or resources |
| --- | --- |
| Login | Niri (tested on 26.04), niri-session, user systemd, D-Bus, Xwayland Satellite, PipeWire, WirePlumber, xdg-desktop-portal and GTK backend, GNOME Keyring. Ly on tty2 is optional. Select Niri in the greeter. |
| Deployment | Git, Dotter (dotter-rs 0.13.5 here), Python 3.11+, Bash, Zsh, ripgrep, coreutils |
| Desktop | Dux Shell (dux-shell 2.1.2 provides dms here), Quickshell (qs), Vicinae, awww, cliphist, wl-clipboard, libnotify, playerctl, jq |
| Lock and brightness | hyprlock, swayidle, jq, util-linux, procps-ng, brightnessctl for laptops, ddcutil and i2c-dev for external screens. Install swayidle manually even though the old machine had a private executable in ~/.local/bin. |
| Launchers | Ghostty, Kitty, Foot, Thunar, Zen, Obsidian, Zed (zeditor), Cursor, RStudio, fzf, sqlite3. Optional Steam, Gamescope, Proton, mpv, Sioyek and pi-gui. |
| Appearance | Hate-of-Nature GTK and DMS themes are mapped. Install pixelitos-dark, TT Norms Pro and its Serif face separately. Run `bash fonts/install-fonts.sh` if you want the bundled Nerd Fonts. |
| Optional integrations | OpenSSH, Syncthing, Tailscale, WayVNC, ALSA utilities, pactl, gdbus. LocalSend setup uses uv, patch, iproute2, xdg-user-dirs and Python 3.12. |

## 2. Deploy from a fresh home

Run this once, replacing desktop with laptop for internal backlight controls. Check for existing app settings before applying. Dotter links files into the checkout. Apps that save by replacing a file can break the link.

```bash
cd ~/config
profile=desktop
cp .dotter/local.toml.example .dotter/local.toml
printf 'include "machine-profiles/%s.kdl"\n' "$profile" > niri/machine.kdl
printf 'source = $HOME/.config/hypr/profiles/%s.conf\n' "$profile" > hypr/machine.conf
./dotfiles status
# Inspect the preview and back up any collisions first.
./dotfiles apply
./scripts/check-niri.sh
./dotfiles services plan
```

On the laptop, also set `includes = [".dotter/laptop.toml"]` in .dotter/local.toml. It replaces a few shared files with the copies in laptop/. See laptop/README.md.

If a unit appears missing immediately after linking, run `systemctl --user daemon-reload`. The manager reloads before changes. DMS now uses ~/.config/dms. On the old system ~/.config/DankMaterialShell already points there. Keep one physical settings tree. The optional Dotter package `autostart` adds Dropbox, JetBrains Toolbox, FDM, Albert and Morgen. Add it beside "default" in the local packages array only if wanted. These apps can also manage their own XDG entries.

For GNOME application appearance, inspect `services/reference/interface.dconf`. Save the existing interface with `dconf dump /org/gnome/desktop/interface/ > ~/interface.before`, then optionally run `dconf load /org/gnome/desktop/interface/ < services/reference/interface.dconf`. GTK 3 and 4 settings, fontconfig, Thunar actions, file associations, application launchers and graphical PATH are already mapped. Check that the default applications in desktop/mimeapps.list are installed. The package's niri-portals.conf selects GTK and GNOME providers. Test a file chooser and screen sharing separately.

## 3. Select startup groups

```bash
./dotfiles services plan desktop shell agent
./dotfiles services enable desktop shell agent
./dotfiles services status
```

Enable persists for the next login. Add `--now` to start immediately in a running session. Disable works the same way, with `--now` stopping selected entry points. Inspect partial failures and retry. Stopping an activation socket or timer need not stop an already running worker. A service removed from the registry should be disabled first. Use `journalctl --user -u UNIT -b` for diagnosis.

| Group | Behavior and prerequisites |
| --- | --- |
| desktop | Text and image clipboard history, persistent wallpaper renderer, ten-minute rotation timer and packaged Vicinae. vicinae-niri-refresh rescans its app list on each niri config load, so edited launchers take effect. Clipboard history records copied data. The previous factorial override required a missing libcmark-gfm library. Its notes are archived. |
| thunar | Run `./dotfiles services enable thunar --now` for a parked Thunar window at login. Requires xfconf-query, Thunar tab restoration, and `~/Landing Zone`. Super+E also works on demand. Disable the group to skip preloading. |
| shell | DMS follows niri.service via add-wants. The toast wrapper falls back to stock DMS without a generated release. |
| agent | Arch ssh-agent.socket. New Zsh shells preserve forwarded sockets and use the local socket otherwise. An existing ~/.ssh/laptop-key is attempted silently only on the local agent. For other or encrypted keys use ssh-add interactively. |
| localsend | Run `python3 toasts/manage.py install --no-restart` when ready. This downloads pinned dependencies, builds and tests the UI and enables the receiver. Files go to ~/LocalSend after consent. Preserve neither the old certificate nor the venv. |
| tunnel | Supply a private SSH alias using services/reference/ssh-config.example. Verify host identity and batch authentication first. The tunnel forwards loopback port 6080 to the same remote port. A Zsh-only agent environment is unavailable to a login service, so configure SSH authentication independently. |
| remote | Shares the live desktop over WayVNC on the Tailscale IPv4 address, port 5900. Review tailnet access and authentication before enabling. Keep the unrelated legacy wayvnc.service disabled. |
| sync | Packaged Syncthing service. Pair the new device and choose folders independently. |
| audio | Copy services/audio.env.example to ~/.config/niri-local/audio.env after creating the directory. Match card and jack via amixer and endpoints via pactl list short sinks and sources. Review the Capture and Mic Boost values in bin/audio-auto-route. This helper unmutes the microphone. |
| wake | Check Wake-on-LAN support and set the NIC using services/reference/wake.env.example as ~/.config/niri-local/wake.env. The original default is enp44s0. |
| storage | Read storage-advisor/README.md. Create ~/.local/state/storage-advisor. The optional deploy.sh builds native code, installs a privileged collector via pkexec, starts user collectors and restarts DMS. Model downloads and execution permissions stay local. |

The older `./dotfiles bootstrap` is optional. It fetches pinned shell dependencies, builds the styled picker, installs toast dependencies and enables LocalSend, desktop and shell. For just the picker use scripts/build-hyprpicker-styled.sh with Git, CMake, Ninja, pkg-config and the required development libraries.

## Claude

Quit Claude Desktop, then run `./dotfiles claude apply` to merge the portable settings. With the AUR claude-desktop package installed, `sudo ./claude/updater/install.sh` makes its update button work. It needs git, base-devel and a polkit agent. See claude/README.md for what stays on each machine.

## 4. Hardware and privileged features

An executable `~/.config/niri-local/steam` replaces the shared Steam launch flags, for example to set HiDPI scaling. Map a file to "" under [files] in .dotter/local.toml to keep this machine's own copy.

Use `niri msg outputs` to check connector names, modes, scaling and positions. Both output fragments load. An unfamiliar eDP-1 panel may need a scale other than 2. Check Caps Lock as Hyper, Super+D, Super+V, audio, brightness and the Super+Alt phone aliases. Test Super+Shift+L locally before Super+L. The latter locks and requests deep sleep, falling back to lock when the privileged command is unavailable. Save work before actually suspending.

The paths under system/reference mirror reviewed files under / and are outside Dotter. Compare individually. Never install this directory wholesale or link privileged execution to user-writable sources.

- Deep sleep needs hardware supporting deep in /sys/power/mem_sleep, the root-owned suspend-deep helper, post-resume hook and a reviewed no-argument privilege rule. The hook returns to s2idle. Check wake behavior on site.
- Remote reboot assumes GRUB, unattended disk unlock, early networking, sshd, Tailscale and Ly. The GRUB snippet, helper, successful one-shot remote-boot-clear and temporary ly-remote login unit are references only. Review PAM, boot recovery and sudo policy separately. Keep credentials, authorized keys, network profiles and TPM enrollment private. Do not replay old network setup scripts.
- k3-fan.py writes hardware controls for a NucBox K3 Pro. Keep it off other machines. CpuTurbo reads Intel pstate. The NuPhy rule is device-specific. Review i2c-dev access for DDC. The broad 99-flare keyboard input rule was deliberately excluded.
- Ly on this machine launches niri-session and uses PAM to start GNOME Keyring. Remote autologin is separate. The SSH reboot guard in Zsh assumes this host's boot arrangement. Review before relying on it elsewhere.

## Audit boundaries, December 2026

The user registry covers all observed enabled user login links. System status is observational. Root-only sudoers and polkit rules were unreadable. No secrets, browser sessions, keyrings, package caches, app databases, downloads, model files or GPU binaries were imported. Personal project workers stay with their owning projects.

- External units include photos-restore and photos-compute (last run timed out), an old fixed-address WayVNC unit, and a disabled latex-watch unit. **Do not start latex-watch.** Its script recursively deletes non-TeX and non-PDF files under the service directory.
- logid failed to load libconfig++.so.11. A transient udev-rtirq task for sound card 0 also failed. Review package compatibility on the new hardware. remote-boot-clear exits successfully and normally shows inactive.
- Dotter manages the mpv, Steam, Overwatch and Pi GUI launchers, MIME defaults and optional JetBrains autostart entry. Install the Pi GUI AppImage at `~/.local/opt/pi-gui/pi-gui.AppImage`. RStudio generates `~/.config/rstudio/Preferences` locally. Keep it out of Git and Dotter.
- Session validation does not simulate a physical lock, wake, reboot, remote login, device pairing or new hardware. Verify those individually. To roll back linked files, save new work, remove only the affected link and restore its backup. Disable newly enabled groups first. Reload the user manager and validate Niri again.
