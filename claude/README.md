# Claude Desktop and Claude Code

```bash
./dotfiles claude status     # compare this machine with the repository
./dotfiles claude apply      # write the repository values here
./dotfiles claude capture    # save this machine's values for the tracked keys
sudo ./claude/updater/install.sh   # wire the "Update available" button
```

`settings.json` goes to `~/.claude/settings.json` and `desktop-preferences.json`
to `~/.config/Claude/claude_desktop_config.json`. Both live files mix settings
with account IDs, folder grants and session state, so `manage.py` merges the
listed keys and leaves the rest. It saves a `.bak-*` copy first. Quit Claude
Desktop before `apply`: the running app rewrites its file. To track another
setting, add its key here.

Set these on each machine: permission mode, Remote Control, trusted folders,
sign-in and the Impeccable hooks in `settings.local.json`. `manage.py` refuses
permission, Remote Control and account keys. Some Code tab preferences live in
the Claude account or app storage, outside these files.

## Update button

On Arch the app shows "Update available" but cannot install anything.
`updater/` adds a shim to `app.asar` so the button builds the new version from
the AUR PKGBUILD, installs it through pkexec and offers a restart. A pacman hook
repeats the patch after each upgrade. Installed files are root-owned copies in
`/usr/local/lib/claude-desktop-updater`, so rerun `install.sh` after editing the
source. Undo with `sudo ./claude/updater/install.sh --uninstall`. Logs are in
`~/.cache/claude-desktop-updater`.
