# Vicinae factorial fix

This directory contains a locally patched `vicinae-server` built from Vicinae v0.24.0 (commit `01cd7cb`).

The patch preserves postfix `!` during input cleanup and recognizes `!` as an arithmetic operator during mixed/root search. This makes typing `5!` directly in the launcher display `120`.

The user service selects this binary through:

`~/.config/systemd/user/vicinae.service.d/factorial-fix.conf`

To revert to the packaged server, remove that override and run:

```sh
systemctl --user daemon-reload
systemctl --user restart vicinae.service
```
