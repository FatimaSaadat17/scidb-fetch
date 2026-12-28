import { packager } from "@electron/packager";
import { execFileSync } from "node:child_process";
import {
  cpSync,
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  rmSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import path from "node:path";
import { tmpdir } from "node:os";

if (process.platform !== "darwin")
  throw Error("Build the macOS preview on a Mac.");
const run = (bin, ...args) => execFileSync(bin, args, { stdio: "inherit" });
run("sh", "freeze.sh");
const pkg = JSON.parse(readFileSync("package.json", "utf8"));
const stage = "build/shell";
mkdirSync(stage, { recursive: true });
copyFileSync("main.cjs", stage + "/main.cjs");
writeFileSync(
  stage + "/package.json",
  JSON.stringify({ name: pkg.name, main: pkg.main, version: pkg.version }),
);

const icons = "build/scidb.iconset";
mkdirSync(icons, { recursive: true });
for (const side of [16, 32, 128, 256, 512]) {
  for (const scale of [1, 2]) {
    run(
      "sips",
      "-Z",
      String(side * scale),
      "../assets/logo.png",
      "--out",
      icons +
        "/icon_" +
        side +
        "x" +
        side +
        (scale === 1 ? "" : "@2x") +
        ".png",
    );
  }
}
run("iconutil", "-c", "icns", icons);
const [directory] = await packager({
  dir: stage,
  out: "dist",
  name: "scidb-fetch",
  appBundleId: "dev.scidbfetch.preview",
  icon: path.resolve("build/scidb.icns"),
  electronVersion: pkg.devDependencies.electron,
  platform: "darwin",
  arch: process.arch,
  asar: true,
  overwrite: true,
  prune: false,
  extraResource: [path.resolve("../LICENSE")],
});
const bundle = path.join(directory, "scidb-fetch.app");
// Preserve relative framework links so the app works outside the build tree.
cpSync(
  "build/bundle/scidb-server",
  path.join(bundle, "Contents/Resources/scidb-server"),
  {
    recursive: true,
    verbatimSymlinks: true,
  },
);
// Sign outside cloud-synced Desktop folders that automatically add Finder metadata.
const temporary = mkdtempSync(path.join(tmpdir(), "scidb-sign-"));
try {
  const signed = path.join(temporary, "scidb-fetch.app");
  run("ditto", "--norsrc", bundle, signed);
  run("codesign", "--force", "--deep", "--sign", "-", signed);
  run("codesign", "--verify", "--deep", "--strict", signed);
  run(
    "ditto",
    "-c",
    "-k",
    "--keepParent",
    signed,
    "dist/scidb-fetch-" + process.arch + ".zip",
  );
  run("ditto", signed, bundle);
  run("codesign", "--verify", "--deep", bundle);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
console.log(bundle);
