"""Bellman Workbench.

The package holds fourteen Python files:

- `__init__.py`, this description of the package;
- `app.py`, the Solara page: the four regions over the stage files of one
  folder;
- `command.py`, the console command `bellman-workbench <folder>`, which
  starts Solara's server on the page;
- `creation.py`, the creation of a model folder from templates of the
  application corpus;
- `desktop.py`, the file requests shared by the desktop application and
  the browser page;
- `icons.py`, the icons of Bellman Workbench;
- `matsya_client.py`, the requests to the Bellman Matsya service through
  its separate command-line client;
- `matsya_window.py`, the Matsya window, drawn as Matsya's column at the
  right of the window;
- `matsya_work.py`, the Workbench's work with Matsya in one model folder;
- `model.py`, the backend;
- `navigation.py`, the places of one tab, its history of them and the
  breadcrumb;
- `recipe.py`, the recipe and the bindings of a model folder;
- `returned.py`, a saved copy of the files a Matsya job returned;
- `trellis.py`, the trellis of a model folder.

Of these, only `app.py`, `icons.py` and `matsya_window.py` import Solara or
its components.
"""
