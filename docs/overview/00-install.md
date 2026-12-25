---
title: Install Bellman Workbench
audience: user
type: user-guide
---
# Install Bellman Workbench

Bellman Workbench lets you edit Bellman-SYM model files and inspect their diagrams. You can use it in a browser or in the **desktop application**, which opens the same interface in its own window.

> [!note] Pre-release
> Project Bellman is in pre-release. The syntax of the language and the interfaces of the packages may still change between versions, with no promise of backward compatibility. The documentation and the applications are under active development.

The browser version needs the Python packages `bellman` and `bellman-workbench`, installed together as in §1. **The desktop application carries its own Python**, with these two packages and the model templates, so it needs no Python installed on your computer. On a Mac with Apple silicon you install it from a download in three steps, as in §3.1. You can also build it from the source, as in §3.2. You do not need the desktop application to use the browser version.

## 1 Install the Python packages

Install [Python](https://www.python.org/downloads/) **3.12 or later** and [Git](https://git-scm.com/downloads), then open Terminal on macOS/Linux or PowerShell on Windows. Download the source:

```sh
git clone https://github.com/econ-ark/bellman.git
cd bellman
```

Create a **virtual environment**, a folder that keeps this installation's Python packages together, and install both packages. Keep this terminal in the `bellman` folder for the commands below.

On **macOS or Linux**:

```sh
python3 --version
python3 -m venv venv
venv/bin/python -m pip install --upgrade pip
venv/bin/python -m pip install -e packages/bellman -e packages/bellman-workbench
```

If `python3 --version` reports a version older than 3.12, use the newer Python executable in the next line, for example `python3.13 -m venv venv`.

On **Windows**:

```powershell
py -3 --version
py -3 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -e packages/bellman -e packages/bellman-workbench
```

If `py -3 --version` reports a version older than 3.12, select your installed newer version when creating the environment, for example `py -3.13 -m venv venv`.

The commands install Bellman, the Workbench interface and their Python dependencies. The `-e` option uses the code in your downloaded folder, so keep that folder and `venv/` in place.

### 1.1 Install from built wheels

A **wheel** is a file that holds one built Python package. The route from built wheels installs the two packages without the source. You need Python 3.12 or later and the two wheels, `bellman-0.1.7-py3-none-any.whl` and `bellman_workbench-0.1.0-py3-none-any.whl`. Open a terminal in the folder that holds them.

On **macOS or Linux**:

```sh
python3 -m venv venv
venv/bin/python -m pip install bellman-0.1.7-py3-none-any.whl bellman_workbench-0.1.0-py3-none-any.whl
```

On **Windows**:

```powershell
py -3 -m venv venv
.\venv\Scripts\python.exe -m pip install bellman-0.1.7-py3-none-any.whl bellman_workbench-0.1.0-py3-none-any.whl
```

pip installs the two packages and fetches their dependencies from the network. The interface files of the Workbench, its fonts among them, and those of Solara, the Python library on which the Workbench's page is built, are installed with the Workbench. Start the Workbench as in §2, with your own model folder in place of the example.

### 1.2 Install on a machine without network access

The route without network access installs the two packages and all their dependencies on a machine that cannot reach the network. You need the two wheels of §1.1 and a connected machine, one with network access. The connected machine must have the same Python version and the same operating system as the machine without network access.

1. On the connected machine, in the folder that holds the two wheels, gather them and all the wheels of their dependencies into a new folder `wheels`. On Windows, write `py -3` in place of `python3`.

    ```sh
    python3 -m pip download --dest wheels bellman-0.1.7-py3-none-any.whl bellman_workbench-0.1.0-py3-none-any.whl
    ```

2. Copy the folder `wheels` to the machine without network access.
3. On that machine, create the virtual environment as in §1.1, in the folder that holds `wheels`. Then install from that folder alone:

    ```sh
    venv/bin/python -m pip install --no-index --find-links wheels wheels/bellman-0.1.7-py3-none-any.whl wheels/bellman_workbench-0.1.0-py3-none-any.whl
    ```

    On Windows, write `.\venv\Scripts\python.exe` in place of `venv/bin/python`.

The option `--no-index` keeps pip from searching the network, and `--find-links wheels` names the folder it reads instead. The installation then needs nothing from the network. Start the Workbench as in §2.

## 2 Open the browser version

On **macOS or Linux**:

```sh
venv/bin/bellman-workbench applications/cons-port
```

On **Windows**:

```powershell
.\venv\Scripts\bellman-workbench.exe applications/cons-port
```

Your browser opens at [localhost:8765](http://localhost:8765/). The command starts a server on your own computer; keep the terminal open while you work, and press **Ctrl+C** there to stop it. Replace `applications/cons-port` with your own model folder when ready.

Choose a `.bl` model file in the file tree to edit it and see its diagram. **Save** writes the edited text to disk. Follow the [Workbench quickstart](../workbench/00-quickstart.md) to inspect the portfolio stage in the supplied model.

## 3 Install the desktop application

The desktop application holds its own Python, the packages `bellman` and `bellman-workbench` and the model templates. You do not need §1 for it. Install it from a download, as in §3.1, or build it from the source, as in §3.2. Then open a first model, as in §3.3.

### 3.1 Download for a Mac

The download is for a Mac with Apple silicon and macOS 14 or later. **Apple menu → About This Mac** shows both: the line **Chip** names an Apple chip, such as Apple M1, and the line **macOS** gives the version.

1. Open the [releases page](https://github.com/econ-ark/bellman/releases) and choose the newest release of Bellman Workbench. Under **Assets**, download the disk image, the file whose name ends in `aarch64.dmg`. If the page holds no release, or the release holds no disk image, build the application as in §3.2.
2. If an earlier copy of Bellman Workbench stands in **Applications**, quit it and move it to the Trash. Then open the downloaded disk image, and drag **Bellman Workbench** onto **Applications** in the window that opens.
3. Open **Bellman Workbench** from **Applications**. macOS refuses the first opening of a downloaded copy, since the application carries no Apple signature yet. Close the warning, but do not choose **Move to Trash**. Then open **System Settings → Privacy & Security**, scroll down to **Security**, and click **Open Anyway** beside Bellman Workbench. Confirm, with your login password where macOS asks for it. From then on the application opens by a double click.

Then open a first model, as in §3.3.

### 3.2 Build from the source

The steps below are for a Mac with Apple silicon, the one system on which the build has been checked, and the built application needs macOS 14 or later. Open Terminal and install four tools, in this order; the commands of this list work in any folder.

1. The Xcode Command Line Tools, which also supply Git. The command opens a window; choose **Install** and wait until the installation ends. If the command reports that the tools are already installed, go on to the next tool:

    ```sh
    xcode-select --install
    ```

2. Rust, with the command of [rustup.rs](https://rustup.rs/). When the installer asks, press **Enter** for the standard installation. If Rust is already installed, run `rustup update` instead.

    ```sh
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
    ```

3. Node.js 22, which includes npm. On the [Node.js download page](https://nodejs.org/en/download), choose version 22 for macOS, download the macOS installer, open it and follow its steps.
4. uv, a Python package manager that the build uses, with the command of [its site](https://docs.astral.sh/uv/getting-started/installation/):

    ```sh
    curl -LsSf https://astral.sh/uv/install.sh | sh
    ```

Open a new terminal, so that it finds the new tools. If you did not download the source in §1, download it now; the command puts a folder `bellman` in the folder where the terminal stands, your home folder in a new terminal:

```sh
git clone https://github.com/econ-ark/bellman.git
```

Go to the folder of the desktop application. If you downloaded the source in §1 into a folder other than your home folder, first `cd` to the folder that holds `bellman`:

```sh
cd bellman/packages/bellman-desktop
```

The build needs about 4 GB of free disk space. The first build takes several minutes, and a later build about a minute.

In that folder, build the application with two commands:

```sh
npm ci
npm run build
```

`npm ci` installs the build program. `npm run build` downloads a Python and the packages' dependencies, puts them with the two packages and the templates into the application, and builds it. Its last lines name the built application and its disk image, which stand under `packages/bellman-desktop/src-tauri/target/release/bundle/` in the downloaded `bellman` folder.

Quit Bellman Workbench if an earlier copy is open. Copy the application into **Applications** with these two commands, in the same folder. The first removes an earlier copy, since `ditto` would otherwise leave the old files beside the new ones:

```sh
rm -rf "/Applications/Bellman Workbench.app"
ditto "src-tauri/target/release/bundle/macos/Bellman Workbench.app" "/Applications/Bellman Workbench.app"
```

### 3.3 First model

Open **Bellman Workbench** from **Applications**. The first model window after a new installation can take up to a minute to open; later windows open in a few seconds.

- If you have a model folder, choose **File → Open Project…** and select it, for example `applications/cons-port` of the source. The folder normally contains `declaration/`; see [Model directory layout](../Bellman-Sym/reference/model-directory-layout.md). If you installed from a download and have no source, the file **Source code (zip)** under **Assets** of the release unpacks to it.
- If you have none yet, make an empty folder, for example `bellman-models` in **Documents**, and open it with **File → Open Project…**. The window reads `No stage file.` Choose **New trellis** under it, type a **Name**, choose one or more **Templates**, and choose **Write the folder**. The Workbench writes the new model folder beside the folder that you opened, from the templates that the application carries, and opens it; see [Create and connect stages](../workbench/05-create-and-connect.md) §1.
- To open one file, use **File → Open File…** for a `.bl` file, a model recipe (`spec.yml` or `spec.<name>.yml`, which names the files used to assemble a model) or a trellis file (`trellis.yml` or `trellis.<name>.yml`).

Previously opened folders appear under **Recent projects**.

The application starts its own Workbench server for you; no terminal command is needed. Closing a model window stops its server. The editor and diagrams work as described in §2. To run a Workbench that you installed in a Python environment of your own instead, such as one from §1, choose **Settings → External Workbench…** and select that environment's `bellman-workbench`; **Settings → Built-in Workbench** returns to the application's own.

## 4 Update an installation

To update a desktop application that you installed from a download, install the disk image of the newer release as in §3.1. macOS may ask again for the approval of step 3, since each download is a new copy. Your settings and recent projects stay, as the last paragraph of this section says. The paragraphs between are for an installation from the source.

Close the Workbench's model windows or stop its browser command. In the downloaded `bellman` folder, run:

```sh
git pull --ff-only
```

If you use the browser version, repeat the two `pip install` commands in §1 and reopen the Workbench. If Git reports conflicting local edits, keep those edits and resolve them before updating.

The desktop application keeps its own copy of the packages, so `git pull` alone does not change it. To update an application that you built:

1. Pull as above.
2. Install any of the four tools of §3.2 that you do not yet have.
3. Run `npm ci` and `npm run build` again in `packages/bellman-desktop`.
4. Quit Bellman Workbench.
5. Copy the new build into **Applications** with the `rm -rf` and `ditto` commands of §3.2.

Your settings and recent projects are stored outside the application, so replacing it keeps them, with one exception: a Workbench command saved by an earlier build that carried no Python of its own is no longer read. The application then runs its own Workbench, and **Settings → External Workbench…** chooses another. There is no automatic updater.

## 5 If something does not open

| What happens | What to check |
|---|---|
| macOS refuses to open the downloaded application | The application carries no Apple signature yet. Approve it under **System Settings → Privacy & Security**, as in step 3 of §3.1; macOS asks for each copy that you download. If the page of settings shows no **Open Anyway**, open the application again and look again: the button shows for about an hour after a refusal. |
| macOS says that Bellman Workbench is damaged and cannot be opened | The copy in **Applications** is incomplete or altered. Move it to the Trash, open the disk image again and drag the application onto **Applications**, as in step 2 of §3.1. If the message returns, download the disk image again. |
| The desktop application cannot start the Workbench | Read the error and the log that it names. If the opening screen shows no line `External Workbench:`, the application ran its own Workbench; open the project again, since the first start after a new installation can take up to a minute and a start of over 90 seconds ends with `Workbench did not finish starting within the allowed time`. If the line shows and you chose that Workbench under **Settings → External Workbench…**, choose another command there or choose **Settings → Built-in Workbench**, then open the project again. If you started the application with the variable `BELLMAN_DESKTOP_COMMAND`, that variable names the Workbench and comes before Settings: correct the variable, or quit the application and start it without the variable. |
| Python reports that `bellman` is missing | Install both packages with the command in §1, using the same environment. |
| The page says `No stage file.` | The folder that you opened holds no `.bl` file. Open a model folder that holds them, such as the supplied example in §2, or choose **New trellis** to write a new model folder, as in §3.3. |
