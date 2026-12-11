# Bellman Workbench desktop

For setup and first use, see [Install Bellman Workbench](../../docs/overview/00-install.md). On a Mac with Apple silicon, §3.1 of that page installs the application from the disk image of a release, and §3.2 builds it from the source.

The desktop application opens the Workbench page in its own window. The built application carries its own **runtime**, a folder that holds a relocatable Python, the packages `bellman` and `bellman-workbench` with their dependencies, and the model templates; on macOS it stands at `Contents/Resources/runtime/` inside `Bellman Workbench.app`. The application therefore needs no Python on the machine. It starts a local server for each model folder and stops that server when its window closes.

The opening screen has **Start** and **Recent projects** sections. **Open Project…** chooses a model folder; **Open File…** chooses a stage or recipe. Both use the native file chooser. Cancelling restores the actions, and opening a project displays progress until its window is ready. Recent projects lists up to eight successfully opened folders, newest first, with their paths; selecting one opens it again. Missing folders remain listed and show an error if selected. Where an external Workbench is in use, the opening screen shows the line `External Workbench: <command>`. The About window shows the versions of `bellman`, `bellman-workbench` and Python that the runtime holds.

Use **File → Welcome** to return to the opening screen and see the latest projects. If a file chooser is cancelled, the control that opened it keeps keyboard focus.

The same actions are available through **File → Open Project…** (⌘O on macOS, Ctrl+O elsewhere) or **Open File…** (add Shift), or through a link of this form:

```text
bellman://open?folder=<absolute-folder>&file=<relative-file>&line=<positive-line>
```

URL-encode each value. A link received while that folder is open selects the file and line in an existing window showing it. Creating a trellis can change a window's displayed folder; later links use that current folder. If two existing windows come to show the same folder, both keep their text and later links consistently reuse one. Unsaved files keep the Workbench's normal navigation behaviour. A close request asks before discarding unsaved changes.

The application declares `.bl` files as its documents, so the operating system offers it for them. Open a `spec.yml` or `spec.<name>.yml` recipe through the file dialog or a link. The application does not associate every YAML file with Bellman.

## Choose the installed commands

The application starts its runtime by default, and no setting is needed.

An **external Workbench** is a `bellman-workbench` command outside the application, such as the one in a Python environment that holds a checkout under change. **Settings → External Workbench…** chooses its executable and saves it as `external_workbench` in `commands.json`, in the operating system's application configuration directory. **Settings → Built-in Workbench** clears that choice; the item is disabled where the application holds no runtime. The earlier saved name `workbench_command` is no longer read, so a command saved by an earlier build selects nothing. The recent-project list is stored separately in `recent-projects.json`.

The application chooses the command of a new model window in this order:

1. `BELLMAN_DESKTOP_COMMAND`, a contributor's choice for one launch from a terminal, which is never saved;
2. the saved `external_workbench`;
3. the runtime, run as `<runtime>/python/bin/python3 -m bellman_workbench.command` (`python.exe` on Windows);
4. the command `bellman-workbench` of the search path, which only a build without the runtime, such as `npm run dev`, reaches.

Before it starts the runtime, the application removes every inherited variable whose name begins with `PYTHON`, `SOLARA_`, `DYLD_` or `LD_`, and `VIRTUAL_ENV`, `CONDA_PREFIX`, `__PYVENV_LAUNCHER__`, `OPENSSL_CONF`, `OPENSSL_MODULES` and `OPENSSL_ENGINES`. It then sets `PYTHONNOUSERSITE`, `PYTHONDONTWRITEBYTECODE` and `PYTHONSAFEPATH` to `1`, and `BELLMAN_WORKBENCH_RESOURCES` to the runtime's `resources/` folder, from which the Workbench reads its templates and its table of Unicode shortcuts. An environment of the terminal therefore cannot replace the packages of the runtime. An external Workbench runs with the inherited environment.

Use **Settings → Editor command…** to choose the `code` or `cursor` command-line executable. This saves the command with `--goto`. On Windows, select `Code.exe` or `Cursor.exe`; batch scripts are refused. Newly opened model windows then offer **open in editor** beside the source block. An editor runs separately from the Workbench's server and remains open when its model window closes.

A command with additional arguments can be set as a JSON list in the environment, or for the editor as `editor_command` in `commands.json`:

```sh
export BELLMAN_DESKTOP_COMMAND='["/path/to/python", "-m", "bellman_workbench.command"]'
export BELLMAN_WORKBENCH_EDITOR='["code", "-g"]'
```

Each variable comes before the saved choice. Commands receive arguments directly; no command shell evaluates them. Incoming links cannot change these commands. Server logs are kept in the application's log directory and their path is included in startup errors.

## Updates

The runtime holds the packages and templates of the checkout from which the application was built. A change to the Python packages, to the templates or to the native application therefore reaches the application only through a new build and the replacement of the installed application. The new build is one made with `npm run build`, or the disk image of a newer release. Settings and the recent-project list are stored outside the application, and a replacement keeps them.

An external Workbench runs whatever its environment holds. Where its command uses an editable checkout, a new model window takes up the changes in that checkout without a rebuild, and newly required Python dependencies must be installed in that environment.

No automatic application updater is configured.

## Build and check

The opening screen’s `assets/logo.svg` copies the [Workbench mark](../bellman-workbench/bellman_workbench/public/brand/logo.svg); keep them in sync when the mark changes. The typography follows the Project Bellman brand guide, kept with the brand package: PP Monument Extended for the name, PP Monument for headings, Archivo for controls and IBM Plex Mono for paths and shortcuts. `assets/fonts/` includes the open Archivo and IBM Plex Mono fonts and their licences.

For a local build with the brand headings, copy `PPMonumentExtended-Regular.otf` and `PPMonumentNormal-Regular.otf` from your licensed brand-font folder into `assets/fonts/` before building. The brand package keeps local copies under `theme/docs/_assets/brand/fonts/`. These commercial files are ignored by Git and must never be committed. Builds without them use Archivo as the fallback. The installed local macOS build includes them; a public distribution needs the appropriate font licence.

The layout was informed by the official [JetBrains welcome screen](https://www.jetbrains.com/help/clion/welcome-screen.html) and [VS Code welcome page](https://code.visualstudio.com/docs/editing/getting-started/tips-and-tricks#getting-started): small opening actions, visible keyboard shortcuts and a list of recent projects.

The application icon uses the Project Bellman two-triangle mark from the brand package's vector source, `Bellman Logo Wire A.svg`. Its continuous outlines keep the module joins aligned at every icon size. The PNG, macOS and Windows icons use its [ice-faced variant](../../docs/_assets/brand/logo.svg). Regenerate them with `npm run tauri -- icon ../../docs/_assets/brand/logo.svg --fit contain --output <temporary-directory>`, then copy the six existing desktop icon files into `src-tauri/icons/`.

To build the application, follow §3.2 of [Install Bellman Workbench](../../docs/overview/00-install.md#32-build-from-the-source). The build needs four tools: on macOS the Xcode Command Line Tools, then Rust, Node.js 22 and uv. From this directory:

```sh
npm ci
npm run build
```

`npm run build` runs `scripts/build.mjs`. The script first assembles the runtime in `src-tauri/runtime/`, which Git ignores, with `uv run --no-project --python 3.12 scripts/assemble_runtime.py`. The assembly installs a Python 3.12 and the dependencies pinned with their hashes in `runtime-requirements.txt`, and installs the two packages from wheels built from their tracked files with the setuptools pinned with its hashes in `build-requirements.txt`. It deletes the parts of the Python that the Workbench never imports and the debugger's programs that attach to another process, copies the templates, and records the versions and digests in `runtime/versions.json`; under `runtime_commit` it records the commit of the checkout at which the runtime was assembled, which a later build with unchanged inputs keeps. A second assembly ends at once where its inputs are unchanged and the runtime folder is the folder that the last assembly wrote, and `--force` assembles again. The script then runs `tauri build` with `src-tauri/tauri.runtime.conf.json`, which bundles the folder as the resource `runtime`. The output's last lines name each bundle under `src-tauri/target/release/bundle/`; on macOS these are `Bellman Workbench.app` and its disk image. The application declares macOS 14 as its lowest system and carries an ad hoc signature.

`npm run dev -- /path/to/model` runs the shell from the source and opens that folder. It carries no runtime, so it starts the command of `BELLMAN_DESKTOP_COMMAND`, the saved external Workbench, or else `bellman-workbench` of the search path. To test it against the current Workbench, set `BELLMAN_DESKTOP_COMMAND` to a JSON list naming that environment's `bellman-workbench`, such as `'["/path/to/venv/bin/bellman-workbench"]'`, and `BELLMAN_WORKBENCH_MATSYA=off` before the command. A built binary also accepts a model folder, stage file, recipe file or encoded `bellman://` URL as its argument.

`scripts/check_runtime.py` checks a runtime folder without Python or Git, and with the proxy variables naming a closed port:

```sh
uv run --no-project --python 3.12 scripts/check_runtime.py src-tauri/runtime
```

The check prints one line for each of its checks: it starts the Workbench from a read-only copy of the runtime, loads the page and the files that its HTML names, creates a model from each template, and confirms that no process is left.

To run the shell's Rust tests:

```sh
cargo test --locked --manifest-path src-tauri/Cargo.toml
```

Where `BELLMAN_DESKTOP_TEST_RUNTIME` names an assembled `runtime` folder, one test also starts that runtime with `PYTHONPATH` set to a folder holding a false `bellman_workbench`, and checks that the server started is the runtime's.

The workflow `.github/workflows/desktop.yml` runs the Rust tests at each change of this folder. Run by hand or at a tag `desktop-v*`, it assembles the runtime and builds the application on macOS, Windows and Linux, checks each runtime with `scripts/check_runtime.py`, and uploads the installers with their checksums and `versions.json`. At a tag it attaches them to a draft release, which a person publishes. No installer has passed a manual installation check on a clean machine.

The ad hoc signature seals the application, so macOS offers a downloaded copy under Privacy & Security. A signature that macOS accepts without that step needs an Apple developer account and notarization; Windows signing is likewise a separate release step. The built bundle must be registered with the operating system to test links opened by other applications.
