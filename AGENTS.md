# Maintaining this desktop

Start in ~/config. Read MIGRATION.md before changing startup or host behavior. Inspect `git status --short`, `./dotfiles status` and `./dotfiles services status`. Preserve the owner's edits. Check `readlink -f` on a live path before editing. Back up regular files and compare contents before adopting them. Avoid forced deployments.

| Change | Authoritative location |
| --- | --- |
| Key, rule, input, session, output | niri/binds, rules, core, outputs. Register new fragments in niri/config.kdl and update niri/KEYMAP.md. Regenerate phone aliases with ~/.config/niri/binds/make-phone-aliases after changing Mod keys. Keep one binding per chord. |
| Hardware | niri/machine-profiles for keys, ignored niri/machine.kdl for selection, ~/.config/niri-local for local values. Provide sanitized examples under services. |
| Shell and appearance | DankMaterialShell settings, plugins and themes map to ~/.config/dms. Inspect DMS GUI changes in Git. Only referenced niri/dms fragments participate. Toast source, upstream hashes, patches and tests belong in toasts. |
| Helpers and app defaults | bin for executable scripts, applications for desktop entries, desktop for XDG preferences. Map new paths in .dotter/global.toml. Use $HOME in shell scripts and %h in user units. GUI processes may lack the interactive PATH. |
| Laptop-only files | laptop, mapped in .dotter/laptop.toml. That file can also set a shared mapping to "" to replace it. See laptop/README.md. |
| Background work | systemd-user for units, timers and drop-ins. services/registry.toml owns login groups. services/manage.py is invoked through ./dotfiles services. XDG entries are optional in services/autostart. |
| Claude | claude/ for portable settings and the Desktop update button. Merged by ./dotfiles claude, never linked. Keep permission modes, Remote Control and account data out. See claude/README.md. |
| Privileged changes | system/reference and services/reference/system.toml record selected evidence. Review system/README.md. Keep installation separate and host-specific. |

## Adding a service

1. Decide whether the process follows graphical-session.target, default.target, sockets.target or timers.target. Graphical daemons should stop with the session via PartOf. A scheduled job has one timer and a matching oneshot service. Enable only the timer.
2. Add a group with units and commands arrays. Optional files list required local paths. Use target only for an explicit add-wants relationship like DMS. Keep remote access, hardware writes and data syncing opt-in. Never add the same startup to Zsh, a compositor spawn and XDG autostart.
3. Preview deployment. Check the new unit with `systemd-analyze --user verify --man=no systemd-user/NAME.service`. Deploy links, run `systemctl --user daemon-reload`, then `./dotfiles services plan GROUP`. Enable only requested groups. Restart a changed running service deliberately. Inspect status and logs. Disable before removing or renaming.
4. Document external packages, local values, failure modes and rollback in MIGRATION.md. Keep keys, identities, secrets, machine IDs, runtime data, executables built locally and backups out of Git.

## Before committing

Run `./scripts/check-niri.sh`, `zsh -n zsh/.zshrc`, and the relevant app tests. Stage specific files and inspect `git diff --cached`. Run `./scripts/test-migration.sh` against the index. It creates a temporary home, checks both profiles and mocks service changes. The test expects installed desktop commands. Review whitespace in patch files as unified diff context. A live Niri reload uses `niri msg action load-config-file` after validation. Never test a suspend, remote unlock or reboot on an unattended machine.
