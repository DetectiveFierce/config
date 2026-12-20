# Laptop profile

Files used only on the laptop. `.dotter/laptop.toml` maps them. Select it in the untracked `.dotter/local.toml`:

```toml
includes = [".dotter/laptop.toml"]
```

## Transparent gap inside the focus ring

The laptop uses a GNOME text scale of 1.5. Electron 43 and later draws an invisible resize frame around its windows and scales it by the text scale, but reports the unscaled size to the compositor. Niri then draws the focus ring 5 px outside the visible window. It does not happen at text scale 1.

`--disable-features=WaylandFractionalScaleV1` stops Electron applying the text scale, which closes the gap. Page zoom then restores the 1.5x size. Text stays sharp because the panel scale is 2.

| App | Flag | Zoom |
| --- | --- | --- |
| Claude | claude-desktop-flags.conf | electron-text-zoom |
| Obsidian | obsidian-flags.conf | electron-text-zoom |
| T3 Code | applications/t3code.desktop | electron-text-zoom |
| Antigravity | applications/antigravity-app.desktop | electron-text-zoom |
| Cursor | cursor-flags.conf | `window.zoomLevel` in Cursor/settings.json |
| RStudio | applications/rstudio.desktop and rstudio-flags.conf | `zoomLevel` in overrides.json |

Antigravity replaces `--disable-features` with its own value, so its launcher hides the text scale with `GSETTINGS_BACKEND=memory` instead. FontBase has the gap too, but fixes its zoom at 1, so the flag would shrink it. It is left alone.

Cursor/settings.json is a full copy of the shared file. Apart from the zoom, copy wanted changes between the two by hand.

### Set the zoom

Once per machine, with the apps closed:

```bash
./laptop/electron-text-zoom Claude obsidian t3code-v2=1415911703253505187 Antigravity=9780045385797076882
```

The number is Chromium's hash of the profile path, here for /home/aidan. Profiles that already contain a key do not need it. For Claude use 811677848941173761 and for Obsidian 3798610892078830546 on a fresh profile. Zooming inside the app works too. "Actual Size" (Ctrl+0) goes back to the small size.

### Undo

Remove the include, run `./dotfiles apply`, and reset the zoom in each app with Ctrl+0.

## Single-key overrides

overrides.json holds laptop values for keys in files that are otherwise shared:

- RStudio zoom, window size and panel layout
- The Dux Shell preference for Wi-Fi

`./dotfiles apply` registers a Git filter in this clone. The live files then contain the laptop values, while `git diff` and commits only see the shared ones. Every other setting in those files syncs as usual. The desktop does not register the filter.

After changing one of these keys in the app, run `./laptop/overrides.py capture` and commit overrides.json. Git will not show the change by itself, and a later pull of that file puts the saved value back.
