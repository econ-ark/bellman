// `npm run build`: assembles the runtime in src-tauri/runtime/ with uv, then
// runs `tauri build` with the configuration that bundles the runtime as the
// resource `runtime`, and then with the arguments given to this script.
//
// CI=true makes the bundler write the disk image without asking Finder to
// arrange its window, so the build needs no permission to control Finder.
// On macOS, /usr/bin stands first on the search path, since the bundler runs
// `xattr` and expects the system's program of that name.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const packageRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
// The Tauri program is a Node script. Node runs it directly, so no shell
// reads the arguments on any system.
const tauri = join(packageRoot, "node_modules", "@tauri-apps", "cli", "tauri.js");
if (!existsSync(tauri)) {
  console.error(`Could not find ${tauri}. Run \`npm ci\` first.`);
  process.exit(1);
}

// cargo compiles the shell after the assembly; its absence is reported first.
const cargo = spawnSync("cargo", ["--version"], { cwd: packageRoot, stdio: "ignore" });
if (cargo.error) {
  console.error(
    cargo.error.code === "ENOENT"
      ? "cargo is not on the search path. Install Rust from https://rustup.rs/, then open a new terminal and run `npm run build` again."
      : `Could not run cargo: ${cargo.error.message}.`,
  );
  process.exit(1);
}

// The assembly ends at once where the runtime's inputs and the runtime folder are unchanged.
const assembly = spawnSync(
  "uv",
  ["run", "--no-project", "--python", "3.12", join("scripts", "assemble_runtime.py")],
  { cwd: packageRoot, stdio: "inherit" },
);
if (assembly.error) {
  console.error(
    assembly.error.code === "ENOENT"
      ? "uv is not on the search path. Install it from https://docs.astral.sh/uv/, then open a new terminal and run `npm run build` again."
      : `Could not run uv: ${assembly.error.message}.`,
  );
  process.exit(1);
}
if (assembly.status !== 0) {
  process.exit(assembly.status ?? 1);
}

const env = { ...process.env, CI: "true" };
if (process.platform === "darwin") {
  env.PATH = env.PATH ? `/usr/bin${delimiter}${env.PATH}` : "/usr/bin";
}

const runtimeConfig = join("src-tauri", "tauri.runtime.conf.json");
const buildArguments = [tauri, "build", "--config", runtimeConfig, ...process.argv.slice(2)];
const result = spawnSync(process.execPath, buildArguments, {
  cwd: packageRoot,
  env,
  stdio: "inherit",
});
if (result.error) {
  console.error(`Could not run ${tauri}: ${result.error.message}.`);
  process.exit(1);
}
process.exit(result.status ?? 1);
