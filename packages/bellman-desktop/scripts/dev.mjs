// `npm run dev -- /path/to/model`: runs `tauri dev -- -- <arguments>`, the
// form in which Tauri gives the arguments to the application.
//
// With `--print` as its first argument, the script prints that command and
// starts nothing.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const packageRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
// The Tauri program is a Node script. Node runs it directly, so no shell
// reads the arguments on any system.
const tauri = join(packageRoot, "node_modules", "@tauri-apps", "cli", "tauri.js");

// The printed command shows an empty argument, or one holding a space or a
// quotation mark, inside quotation marks.
function printed(argument) {
  return argument === "" || /[\s"]/.test(argument) ? JSON.stringify(argument) : argument;
}

const given = process.argv.slice(2);
const printOnly = given[0] === "--print";
const args = ["dev", "--", "--", ...(printOnly ? given.slice(1) : given)];

if (printOnly) {
  console.log(["tauri", ...args.map(printed)].join(" "));
  process.exit(0);
}
if (!existsSync(tauri)) {
  console.error(`Could not find ${tauri}. Run \`npm ci\` first.`);
  process.exit(1);
}

const result = spawnSync(process.execPath, [tauri, ...args], {
  cwd: packageRoot,
  stdio: "inherit",
});
if (result.error) {
  console.error(`Could not run ${tauri}: ${result.error.message}.`);
  process.exit(1);
}
process.exit(result.status ?? 1);
