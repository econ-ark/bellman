# Bellman Workbench

Bellman Workbench is a page on your own machine that reads a stage file as you type it. Beside the text, it draws the operators that the file's equations denote. Every box of the drawing comes from a line of the file, and a click on a box takes you to that line. A line that the language refuses is marked at its line and column, and the last good drawing stays, dimmed. The Workbench solves nothing, and git is the only history of the model's files. The [Workbench guide](../../docs/workbench/index.md) describes the window.

## Installation and start

Install the Workbench beside `bellman`, which provides the graph exporter, by one of the routes of [Install Bellman Workbench](../../docs/overview/00-install.md). The command `bellman-workbench` serves one model folder. It runs the server of Solara, the Python library that serves the page, and opens the browser at `http://localhost:8765/`:

```sh
bellman-workbench applications/portfolio-choice
```

The options `--port`, `--host` and `--no-open` change the port, the host and the opening of the browser.

## Python modules

The folder `bellman_workbench/` holds fourteen Python modules:

- `__init__.py`: the package Bellman Workbench.
- `app.py`: the Solara page, with the four regions over the stage files of one folder, the reading loop and its four states, and Matsya's column.
- `command.py`: the console command `bellman-workbench <folder>`, which starts Solara's server on the page `app.py` and opens the browser at the local address.
- `creation.py`: the creation of a model folder from templates of the application corpus.
- `desktop.py`: the file requests shared by the desktop application and the browser page.
- `icons.py`: the icons of Bellman Workbench, drawn from Codicons, the icon set of VS Code.
- `matsya_client.py`: the questions to the Bellman Matsya service, asked through its separate command-line client.
- `matsya_window.py`: the Matsya window, drawn as Matsya's column at the right of the window.
- `matsya_work.py`: the Workbench's work with Matsya in one model folder, from the prepared inputs of a job to the download of its products.
- `model.py`: the backend of Bellman Workbench, without Solara.
- `navigation.py`: the places of one tab, its history of them, and the breadcrumb.
- `recipe.py`: the recipe and the bindings of a model folder, with the rows of the tabs Parameters, Settings and Methods.
- `returned.py`: a saved copy of the files a Matsya job returned, and the adoption of its reviewed files.
- `trellis.py`: the trellis of a model folder, read, elaborated, bound and drawn without Solara.

The page reaches Matsya only by running its command-line client, `bellman-matsya` unless `BELLMAN_WORKBENCH_MATSYA` names another command. In a folder connected to Matsya, `matsya_work.py` sends each question as a turn of the folder's project session, through `matsya_client.run`, the function by which it runs each command of the client. In a folder not connected, `matsya_client.ask_cited` asks in a conversation named by a digest of the folder's path.

The `.vue` files beside the modules are the page's components for Vue, the browser framework on which Solara builds.

## Environment variables

The Workbench reads these environment variables:

| Variable | Effect |
|---|---|
| `BELLMAN_WORKBENCH_MATSYA` | The command that runs the Matsya client. The value `off` removes Matsya's column and runs no client. Where it is unset, the Workbench runs `bellman-matsya` beside its own Python interpreter, or else on the command search path. |
| `BELLMAN_WORKBENCH_MATSYA_STATE_DIR` | The folder of the files that keep the service's session identifier for each folder not connected to Matsya; by default `~/.config/bellman-matsya/workbench-sessions/`. |
| `BELLMAN_MATSYA_SERVER`, `BELLMAN_MATSYA_TOKEN` | The client's service address and token. The Workbench reads them, with the client's `config.toml`, only to tell one service from another, and saves no token. |
| `BELLMAN_WORKBENCH_EDITOR` | A JSON list of an editor's command and its arguments, such as `["code", "--goto"]`. Where it is set, Details offers `Open in editor`, which adds the file's absolute path and line as one last argument. On Windows, a `.cmd` or `.bat` command is refused. |
| `BELLMAN_STAGE_LIBRARY` | The folders of the library of stages, joined by the path separator; by default `~/.bellman/library/`. |
| `XDG_CACHE_HOME` | The user's cache folder, which holds the views of a trellis's stages and the bound trellis under `bellman-workbench/`; by default `~/.cache`. |
| `BELLMAN_WORKBENCH_FOLDER` | The model folder that the page opens. The command sets it; without it, the page opens the working directory. |
| `BELLMAN_WORKBENCH_DESKTOP` | Set to `1` by the desktop application. The command then has the server print the message, after its socket is bound, for which the desktop application waits. |
| `BELLMAN_WORKBENCH_RESOURCES` | The folder that holds `applications/`, from which New trellis reads its templates, and `editor/dynspec-vscode/snippets/dynspec.json`, the table of Unicode shortcuts. The desktop application sets it to the `resources/` folder of its runtime, the folder holding the Python that the application carries. Without it, the Workbench reads both from the checkout three folders above the package. The Workbench reads it once, when the process starts. |
| `BELLMAN_WORKBENCH_DELAY_MARKER` | A hook of the page tests: where the buffer holds the text it names, the reading loop waits 1.5 s before writing its result. |
| `BELLMAN_WORKBENCH_CHROMIUM` | The headless Chromium that the page tests run, in place of Playwright's own. |

## Browser files

The page loads the files under `bellman_workbench/public/`, which Solara serves at `/static/assets/`. No file there is edited by hand:

- `codemirror/`: the editor, built from `js/codemirror/` by `js/codemirror/build.sh`, recorded in [js/codemirror/README.md](js/codemirror/README.md).
- `flow/`: the graph's bundle with ELK, its base stylesheet and the font STIX Two Math, built from `js/flow/` by `js/flow/build.sh`, recorded in [js/flow/README.md](js/flow/README.md).
- `fonts/`: Archivo and IBM Plex Mono with their licenses, copied by `js/fonts/build.sh`, recorded in [js/fonts/README.md](js/fonts/README.md).
- `codicons/` and `vscode-elements/`: files of the npm packages `@vscode/codicons` and `@vscode-elements/elements`, copied unmodified; the `LICENSES.txt` of each folder names the package and its version.
- `notebook/template.ipynb`: the cells that the button `notebook` writes.
- `brand/`: the brand's mark and favicon, copied from `docs/_assets/brand/`.

Solara's own interface files and their notices are package data under `bellman_workbench/solara-cdn/`. The script `js/solara-cdn/fetch.py` fetches them, and [js/solara-cdn/README.md](js/solara-cdn/README.md) records them. The command serves them locally through `SOLARA_ASSETS_PROXY_CACHE_DIR`. `brand.css` holds every color and size of the page as a custom property, which the editor's theme reads. The test file `tests/test_built_files.py` checks each built file against the size and the digest that its record gives.
