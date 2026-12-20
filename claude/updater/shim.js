"use strict";
// Arch Linux update-button shim for Claude Desktop (injected by patch-asar.py).
//
// On Linux the app turns its in-app updater off, but it still polls
// Anthropic's apt repository and shows "Update available". Clicking it opens
// claude.ai/download in the browser (and the restartToUpdate IPC method
// returns false unless a new build is already on disk). This intercepts both:
// the update script builds the new version from the AUR PKGBUILD and installs
// it with pkexec (you authenticate in the polkit prompt), then offers a restart.
//
// The app's own handler runs first and unchanged. Everything here is
// best-effort: a failure in the shim must never stop the app from starting.
try {
  const { app, ipcMain, Notification, dialog, shell } = require("electron");
  const { spawn } = require("node:child_process");
  const fs = require("node:fs");
  const path = require("node:path");

  const SCRIPT = "/usr/local/lib/claude-desktop-updater/update.sh";
  const CHANNEL_SUFFIX = "AutoUpdater_$_restartToUpdate";
  let running = false;
  const origOpenExternal = shell.openExternal.bind(shell);

  const notify = (body) => {
    try {
      if (Notification.isSupported()) new Notification({ title: "Claude update", body }).show();
    } catch {}
  };

  // Not app.relaunch(): Chromium's launcher sets no_new_privs on the new
  // process, and pkexec then fails on the next update. A plain child waits
  // (up to 60 s) for this process to exit, then starts the normal launcher.
  const restart = () => {
    const wait = 'i=0; while kill -0 "$1" 2>/dev/null; do i=$((i+1)); [ $i -gt 300 ] && exit 1; sleep 0.2; done; exec /usr/bin/claude-desktop';
    spawn("/bin/sh", ["-c", wait, "sh", String(process.pid)], { detached: true, stdio: "ignore", cwd: app.getPath("home") }).unref();
    app.quit();
  };

  const runUpdate = (fallbackUrl) => {
    if (running) {
      notify("An update is already being installed.");
      return;
    }
    if (!fs.existsSync(SCRIPT)) return;
    running = true;
    const logDir = path.join(app.getPath("cache") || app.getPath("temp"), "claude-desktop-updater");
    fs.mkdirSync(logDir, { recursive: true });
    const logPath = path.join(logDir, "last-update.log");
    const log = fs.openSync(logPath, "w");
    notify("Downloading and building the new version. You'll be asked for your password to install it.");

    const child = spawn(SCRIPT, [], { stdio: ["ignore", log, log], detached: false });
    const done = async (code) => {
      running = false;
      try { fs.closeSync(log); } catch {}
      let version = "";
      try {
        const m = /^INSTALLED (\S+)$/m.exec(fs.readFileSync(logPath, "utf8"));
        version = m ? m[1] : "";
      } catch {}
      if (code === 0) {
        const { response } = await dialog.showMessageBox({
          type: "info",
          title: "Claude updated",
          message: `Claude ${version} is installed.`,
          detail: "Restart Claude to start using it.",
          buttons: ["Restart now", "Later"],
          defaultId: 0,
          cancelId: 1,
        });
        if (response === 0) {
          restart();
        }
      } else if (code === 3) {
        if (fallbackUrl) origOpenExternal(fallbackUrl).catch(() => {});
        else notify("Claude is already up to date with the newest published package.");
      } else if (code === 4) {
        notify("Installation was cancelled.");
      } else if (code === 5) {
        await dialog.showMessageBox({
          type: "info",
          title: "Reopen Claude to update",
          message: "Claude can't ask for your password right now.",
          detail: "Quit Claude completely, open it again from your app launcher, then click Update available.",
          buttons: ["OK"],
        });
      } else {
        const { response } = await dialog.showMessageBox({
          type: "error",
          title: "Claude update failed",
          message: "The update could not be installed.",
          detail: `Exit code ${code}. Details are in ${logPath}`,
          buttons: ["Open log", "Close"],
          defaultId: 1,
          cancelId: 1,
        });
        if (response === 0) shell.openPath(logPath);
      }
    };
    child.on("error", () => done(127));
    child.on("exit", (code) => done(code ?? 1));
  };

  // Electron defines IpcMain#handle as an own (arrow-function) property, so
  // each instance is wrapped: the global ipcMain and every webContents.ipc,
  // which is where the app registers its handlers. web-contents-created
  // listeners run in registration order, so this one runs before the app's.
  const wrapped = new WeakSet();
  const wrapIpc = (ipc) => {
    if (!ipc || wrapped.has(ipc) || typeof ipc.handle !== "function") return;
    wrapped.add(ipc);
    const origHandle = ipc.handle;
    ipc.handle = function (channel, listener) {
      if (typeof channel === "string" && channel.endsWith(CHANNEL_SUFFIX) && typeof listener === "function") {
        const inner = listener;
        listener = async function (event, ...args) {
          const result = await inner.call(this, event, ...args);
          if (result === false) {
            try { runUpdate(); } catch (e) { console.error("[arch-update-shim]", e); }
          }
          return result;
        };
      }
      return origHandle.call(this, channel, listener);
    };
  };
  wrapIpc(ipcMain);
  app.on("web-contents-created", (_e, wc) => {
    try { wrapIpc(wc.ipc); } catch {}
  });

  // The sidebar's "Update available" button does not use restartToUpdate on
  // Linux: it window.open()s the Linux docs page's update section,
  // https://code.claude.com/docs/<locale>/desktop-linux#update, and the menu's
  // "Check for updates" opens claude.ai/download. Both end in
  // shell.openExternal, so those links run the updater instead of the browser.
  const isUpdateLink = (raw) => {
    try {
      const u = new URL(String(raw));
      if (!/^https?:$/.test(u.protocol) || !/(^|\.)claude\.(ai|com)$/.test(u.hostname)) return false;
      if (/\/desktop-linux\/?$/.test(u.pathname) && (u.hash === "#update" || u.hash === "")) return true;
      return /^\/download(\/|$)/.test(u.pathname);
    } catch {
      return false;
    }
  };
  // Records which claude.* links reach openExternal (path only, no query), so
  // a changed button URL can be spotted in the log.
  const traceLink = (raw, matched) => {
    try {
      const u = new URL(String(raw));
      if (!/(^|\.)claude\.(ai|com)$/.test(u.hostname)) return;
      const dir = path.join(app.getPath("cache"), "claude-desktop-updater");
      fs.mkdirSync(dir, { recursive: true });
      fs.appendFileSync(path.join(dir, "links.log"),
        `${new Date().toISOString()} ${matched ? "UPDATE" : "browser"} ${u.host}${u.pathname}${u.hash}\n`);
    } catch {}
  };
  const openExternal = function (url, ...rest) {
    const matched = isUpdateLink(url);
    traceLink(url, matched);
    if (matched && fs.existsSync(SCRIPT)) {
      try {
        runUpdate(String(url));
        return Promise.resolve();
      } catch (e) {
        console.error("[arch-update-shim]", e);
      }
    }
    return origOpenExternal(url, ...rest);
  };
  try {
    shell.openExternal = openExternal;
  } catch {}
  if (shell.openExternal !== openExternal) {
    try {
      Object.defineProperty(shell, "openExternal", { value: openExternal, writable: true, configurable: true });
    } catch (e) {
      console.error("[arch-update-shim] could not wrap shell.openExternal:", e);
    }
  }
} catch (e) {
  console.error("[arch-update-shim] disabled:", e);
}

require("__ORIGINAL_MAIN__");
