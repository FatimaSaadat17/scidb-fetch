const { app, BrowserWindow, dialog, shell } = require("electron");
const { spawn } = require("node:child_process");
const path = require("node:path");
const { createInterface } = require("node:readline");

const smoke = process.argv.includes("--smoke-test");
let backend,
  win,
  quitting = false;
app.setName("scidb-fetch");
if (smoke) {
  const fs = require("node:fs");
  app.setPath(
    "userData",
    fs.mkdtempSync(path.join(app.getPath("temp"), "scidb-test-")),
  );
}

function startBackend() {
  return new Promise((resolve, reject) => {
    const root = path.resolve(__dirname, "..");
    const executable = app.isPackaged
      ? path.join(process.resourcesPath, "scidb-server", "scidb-server")
      : path.join(__dirname, ".venv", "bin", "python");
    const args = app.isPackaged ? [] : ["-m", "desktop.backend"];
    if (smoke) args.push("--smoke-test");
    backend = spawn(executable, args, {
      cwd: app.isPackaged ? process.resourcesPath : root,
      stdio: ["pipe", "pipe", "ignore"],
    });
    const timer = setTimeout(
      () => reject(new Error("Dashboard startup timed out.")),
      30000,
    );
    backend.once("error", () =>
      reject(
        new Error("Dashboard runtime missing. Check the desktop installation."),
      ),
    );
    backend.once("exit", () => {
      clearTimeout(timer);
      if (!quitting)
        fail(
          "Dashboard stopped. Close any scidb-research server using port 8511 and try again.",
        );
    });
    createInterface({ input: backend.stdout }).on("line", (line) => {
      const match = /^READY (\d+) ([\w-]+)$/.exec(line);
      if (match) {
        clearTimeout(timer);
        resolve({ origin: "http://127.0.0.1:" + match[1], token: match[2] });
      }
    });
  });
}

function fail(message) {
  if (quitting) return;
  if (smoke) {
    console.error(message);
    app.exit(1);
    return;
  } else dialog.showErrorBox("scidb-fetch", message);
  app.quit();
}

async function launch() {
  const { origin, token } = await startBackend();
  win = new BrowserWindow({
    title: "scidb-fetch",
    width: 1220,
    height: 860,
    minWidth: 380,
    minHeight: 500,
    show: false,
    backgroundColor: "#fffcf1",
    webPreferences: {
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
      webviewTag: false,
    },
  });
  const contents = win.webContents;
  const session = contents.session;
  session.setPermissionRequestHandler((_wc, _permission, done) => done(false));
  session.setPermissionCheckHandler(() => false);
  session.webRequest.onBeforeSendHeaders((details, done) => {
    if (new URL(details.url).origin !== origin) return done({ cancel: true });
    done({ requestHeaders: { ...details.requestHeaders, "X-Desktop": token } });
  });
  contents.on("will-navigate", (event, url) => {
    if (url !== origin + "/") event.preventDefault();
  });
  contents.setWindowOpenHandler(({ url }) => {
    const link = new URL(url);
    const login =
      link.origin === origin &&
      /^\/desktop\/login\/[\w-]+$/.test(link.pathname);
    if (
      (login || link.protocol === "https:") &&
      !link.username &&
      !link.password
    ) {
      shell
        .openExternal(link.href)
        .catch(() =>
          dialog.showErrorBox("scidb-fetch", "Could not open your browser."),
        );
    }
    return { action: "deny" };
  });
  await win.loadURL(origin + "/");
  if (!smoke) return win.show();
  const ok = await contents.executeJavaScript(`(async()=>{
    const button=[...document.querySelectorAll("button")].find(b=>b.textContent.includes("View offline example"));
    if (!button || typeof require!=="undefined") return false;
    button.click();
    for(let i=0;i<100;i++){
      if(document.querySelector("article h3")) return true;
      await new Promise(r=>setTimeout(r,50));
    }
    return false;
  })()`);
  if (!ok) throw Error("Offline search failed");
  const probe = await fetch(origin + "/api/options", {
    headers: { "X-Research": "1" },
  });
  if (probe.status !== 403) throw Error("Untrusted request accepted");
  console.log("Desktop smoke test passed");
  app.quit();
}

app.on("window-all-closed", () => app.quit());
app.on("before-quit", (event) => {
  if (quitting) return;
  quitting = true;
  if (backend?.pid && backend.exitCode === null && !backend.signalCode) {
    event.preventDefault();
    backend.once("exit", () => app.quit());
    backend.stdin.end();
    setTimeout(() => backend.kill("SIGKILL"), 5000).unref();
  }
});
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", () => {
    win?.restore();
    win?.focus();
  });
  app
    .whenReady()
    .then(launch)
    .catch(() => fail("Unable to start the desktop dashboard."));
}
