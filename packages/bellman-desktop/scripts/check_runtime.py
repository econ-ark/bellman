"""Checks a runtime of the desktop application without Python or Git, and
with the proxy variables naming a closed port.

Run from packages/bellman-desktop:

    uv run --no-project --python 3.12 scripts/check_runtime.py <runtime>

or with any Python 3.12 or later. The script uses the standard library
alone. It copies the runtime to a read-only folder whose name holds a space,
runs the Workbench and the creation of models from that copy, prints one line
for each check, and ends with status 0 only where every check passes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# The Tauri configuration, which declares the lowest macOS of the application.
TAURI_CONFIG = Path(__file__).resolve().parents[1] / "src-tauri" / "tauri.conf.json"
# The relative path of the interpreter file in a runtime.
INTERPRETER = "python/python.exe" if os.name == "nt" else "python/bin/python3"
# The longest wait for the page, in seconds, of any start: the START_TIMEOUT
# of src-tauri/src/server.rs, after which the shell abandons a start.
START_LIMIT = 90
# The longest time to the page, in seconds, of a second start.
SECOND_START_LIMIT = 30
# The line that Solara's server logs where it fails to fetch a file.
FETCH_FAILURE = "Could not load URL"

# The program that the check runs in the runtime's Python: a model created
# from each template of the Workbench, and the static drawing of one stage.
CREATION = r"""
import json, os, sys
from pathlib import Path
from bellman.factory.elaboration import elaborate_stage
from bellman.factory.loading import load_stage
from bellman_workbench import creation

parent, drawing = Path(sys.argv[1]), Path(sys.argv[2])
made = []
for entry in creation.template_entries():
    if not isinstance(entry, creation.StageTemplate):
        raise SystemExit(f"the template {entry.id} is refused: {entry.sentence}")
    created = creation.create_trellis(parent, f"model-{entry.key}", [(entry.key, entry.id)], "period", 1)
    gits = [str(Path(root) / name) for root, folders, files in os.walk(created.folder)
            for name in folders + files if name == ".git"]
    made.append({"template": entry.id, "title": entry.model, "repository": created.repository, "git": gits})
stage_file = Path(os.environ["BELLMAN_WORKBENCH_RESOURCES"]) / "applications/cons-port/declaration/stages/cons/cons.bl"
stage = elaborate_stage(load_stage(stage_file))
drawing.write_text(stage.builder.bwd.diagram().svg(), encoding="utf-8")
print(json.dumps(made))
"""

# The modules that the Workbench's server imports, imported under `python -v`.
IMPORTS = (
    "import bellman_workbench.command, bellman_workbench.app, "
    "solara.server.starlette, solara.server.server"
)


class Report:
    """The printed result of each check, and whether every check passed."""

    def __init__(self):
        self.failed = 0

    def line(self, passed: bool, text: str) -> bool:
        if not passed:
            self.failed += 1
        print(f"{'passed' if passed else 'failed'}: {text}", flush=True)
        return passed


def walk(root: Path):
    """Every file, folder and link under `root`, without following a link."""
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            yield Path(folder) / name


def tree_digest(root: Path) -> str:
    """The SHA-256 of the relative path, the kind and the content of every
    entry under `root`."""
    digest = hashlib.sha256()
    for path in sorted(walk(root)):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            digest.update(f"link {relative} {os.readlink(path)}\n".encode())
        elif path.is_dir():
            digest.update(f"folder {relative}\n".encode())
        else:
            digest.update(
                f"file {relative} {hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode()
            )
    return digest.hexdigest()


def set_writable(root: Path, writable: bool) -> None:
    """Every file and folder under `root`, and `root`, made writable by the
    owner or read-only for everyone."""
    for path in [*walk(root), root]:
        if path.is_symlink():
            continue
        mode = path.stat().st_mode
        path.chmod(
            mode | stat.S_IWUSR
            if writable
            else mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
        )


def closed_port() -> int:
    """A port of 127.0.0.1 at which no program listens."""
    for port in (9, 1, 7):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no closed port found for the proxies")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


# The inherited variables that the shell removes before it starts the runtime:
# REMOVED_PREFIXES and REMOVED_NAMES of src-tauri/src/runtime.rs.
REMOVED_PREFIXES = ("PYTHON", "SOLARA_", "DYLD_", "LD_")
REMOVED_NAMES = (
    "VIRTUAL_ENV",
    "CONDA_PREFIX",
    "__PYVENV_LAUNCHER__",
    "OPENSSL_CONF",
    "OPENSSL_MODULES",
    "OPENSSL_ENGINES",
)


def environment(home: Path, resources: Path, proxy_port: int) -> dict:
    """The environment of every program that the check starts: this
    process's environment without the variables that the shell removes, a
    search path whose folders hold no Git and no Python, proxies at a closed
    port, a home folder of the check's own, and the resources variable naming
    `resources`."""
    kept = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith(REMOVED_PREFIXES)
        and name.upper() not in (*REMOVED_NAMES, "NO_PROXY")
        and not name.upper().endswith("_PROXY")
    }
    folders = [
        folder
        for folder in os.environ.get("PATH", "").split(os.pathsep)
        if folder
        and not any(shutil.which(name, path=folder) for name in ("git", "python3", "python"))
    ]
    kept["PATH"] = os.pathsep.join(folders)
    proxy = f"http://127.0.0.1:{proxy_port}"
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        kept[name] = kept[name.lower()] = proxy
    for name in (
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
    ):
        kept[name] = str(home)
    kept["BELLMAN_WORKBENCH_RESOURCES"] = str(resources)
    return kept


# An opener that reaches 127.0.0.1 directly, whatever proxies this process has.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(address: str) -> tuple[int, str]:
    """The status and the text of the answer at `address`; status 0 where
    no answer came."""
    try:
        with OPENER.open(address, timeout=10) as answer:
            return answer.status, answer.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as refused:
        return refused.code, ""
    except (urllib.error.URLError, OSError):
        return 0, ""


class Server:
    """One start of the Workbench from the runtime's copy, on the model
    folder `model`, with its output in `log`."""

    def __init__(self, interpreter: Path, model: Path, env: dict, work: Path, log: Path):
        self.port = free_port()
        self.address = f"http://127.0.0.1:{self.port}/"
        self.log = log
        command = [str(interpreter), "-m", "bellman_workbench.command", str(model)]
        command += ["--port", str(self.port), "--host", "127.0.0.1", "--no-open"]
        options = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if os.name == "nt"
            else {"start_new_session": True}
        )
        self.started = time.monotonic()
        with open(log, "w", encoding="utf-8") as output:
            self.process = subprocess.Popen(
                command, cwd=work, env=env, stdout=output, stderr=subprocess.STDOUT, **options
            )

    def wait_for_page(self) -> tuple[float | None, str]:
        """The seconds from the start to status 200 of the page, and the
        page's text; None where the page did not answer within the limit."""
        while time.monotonic() - self.started < START_LIMIT:
            if self.process.poll() is not None:
                return None, ""
            status, text = fetch(self.address)
            if status == 200:
                return time.monotonic() - self.started, text
            time.sleep(0.25)
        return None, ""

    def stop(self) -> None:
        """The server and the process of Solara that it started, stopped."""
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self.process.pid)], capture_output=True
            )
        else:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            self.process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            if os.name != "nt":
                os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait(timeout=15)
        if os.name != "nt":
            # Solara's process stands in the server's session; it ends after
            # the signal to the whole group.
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline and processes_under(Path(self.log).parent):
                time.sleep(0.25)


def processes_under(folder: Path) -> list[str]:
    """The command lines of the running processes that name `folder`."""
    if os.name == "nt":
        listing = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | ForEach-Object { $_.CommandLine }",
            ],
            capture_output=True,
            text=True,
        ).stdout
    else:
        listing = subprocess.run(
            ["ps", "-A", "-o", "command="], capture_output=True, text=True
        ).stdout
    return [line for line in listing.splitlines() if str(folder) in line]


def page_assets(page: str, base: str) -> list[str]:
    """The addresses under /_solara/cdn/ and /static/ that the page names in
    an attribute src or href."""
    found = []
    for reference in re.findall(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", page):
        address = urllib.parse.urljoin(base, reference)
        path = urllib.parse.urlparse(address).path
        if path.startswith(("/_solara/cdn/", "/static/")) and address not in found:
            found.append(address)
    return found


def compiled_from_source(trace: str, root: Path) -> list[str]:
    """The modules under `root` that a trace of `python -v` shows compiled
    from their source rather than read from their bytecode."""
    found = []
    for line in trace.splitlines():
        match = re.match(r"# code object from '?(.+?)'?$", line)
        if match and match.group(1).endswith(".py") and str(root) in match.group(1):
            found.append(match.group(1))
    return found


def version_key(text: str) -> tuple:
    return tuple(int(part) for part in text.split("."))


def installed_macos(runtime: Path) -> set[str]:
    """Each distribution of `runtime` whose WHEEL file names a macOS, as
    `numpy 14.0`, with the lowest macOS among the tags of that file."""
    found = set()
    for wheel in runtime.glob("python/lib/python*/site-packages/*.dist-info/WHEEL"):
        tags = re.findall(r"macosx_(\d+)_(\d+)_", wheel.read_text(encoding="utf-8"))
        if tags:
            metadata = (wheel.parent / "METADATA").read_text(encoding="utf-8", errors="replace")
            name = re.search(r"^Name: (.+)$", metadata, flags=re.M).group(1).strip()
            major, minor = min((int(first), int(second)) for first, second in tags)
            found.add(f"{name} {major}.{minor}")
    return found


def check(runtime: Path) -> int:
    report = Report()
    if not (runtime / INTERPRETER).is_file():
        report.line(False, f"{runtime} holds no interpreter file {INTERPRETER}")
        return 1
    scratch = Path(tempfile.mkdtemp(prefix="bellman-check-"))
    copy = scratch / "runtime copy"
    home, work, models = scratch / "home", scratch / "work", scratch / "models"
    for folder in (home, work, models):
        folder.mkdir()
    try:
        # 1. The read-only copy.
        shutil.copytree(runtime, copy, symlinks=True)
        before = tree_digest(copy)
        set_writable(copy, False)
        # Windows applies the read-only attribute to a file and not to a folder,
        # so the probe there opens a file of the copy for appending.
        try:
            if os.name == "nt":
                with open(copy / "versions.json", "a", encoding="utf-8"):
                    pass
            else:
                probe = copy / "probe"
                probe.write_text("")
                probe.unlink()
            writable = True
        except OSError:
            writable = False
        report.line(
            " " in copy.name and not writable,
            f"the runtime is copied to the read-only folder '{copy}'",
        )

        # 2. The environment of every program started from the copy.
        interpreter = copy / INTERPRETER
        proxy_port = closed_port()
        env = environment(home, copy / "resources", proxy_port)
        model = models / "cons-port"
        shutil.copytree(copy / "resources" / "applications" / "cons-port", model)
        set_writable(model, True)
        python_names = [name for name in env if name.upper().startswith("PYTHON")]
        programs = [
            found
            for name in ("git", "python3", "python")
            if (found := shutil.which(name, path=env["PATH"]))
        ]
        report.line(
            not python_names and not programs,
            f"the Workbench starts on a copy of cons-port with no variable of Python, "
            f"a search path of {len(env['PATH'].split(os.pathsep))} folders that holds no Git "
            f"and no Python {programs}, and proxies at the closed port 127.0.0.1:{proxy_port}",
        )

        # 3 and 4. The page and its files, at a first and a second start.
        seconds = []
        assets_passed, assets_text = False, "the page did not answer"
        for start in (1, 2):
            server = Server(interpreter, model, env, work, scratch / f"server-{start}.log")
            try:
                took, page = server.wait_for_page()
                seconds.append(took)
                if start == 1 and took is not None:
                    assets = page_assets(page, server.address)
                    statuses = {address: fetch(address)[0] for address in assets}
                    wrong = {address: code for address, code in statuses.items() if code != 200}
                    log = server.log.read_text(encoding="utf-8", errors="replace")
                    assets_passed = bool(assets) and not wrong and FETCH_FAILURE not in log
                    assets_text = (
                        f"the page and its {len(assets)} files under /_solara/cdn/ and /static/ "
                        f"answer status 200 ({len(wrong)} other), and the log holds "
                        f"{log.count(FETCH_FAILURE)} lines '{FETCH_FAILURE}'"
                    )
            finally:
                server.stop()
        if seconds[0] is None:
            sys.stdout.write(
                (scratch / "server-1.log").read_text(encoding="utf-8", errors="replace")
            )
        report.line(assets_passed, assets_text)
        first, second = seconds
        report.line(
            second is not None and second <= SECOND_START_LIMIT,
            "seconds to the page: first start "
            + (f"{first:.1f}" if first is not None else "none")
            + ", second start "
            + (f"{second:.1f}" if second is not None else "none")
            + f" (limit {SECOND_START_LIMIT})",
        )

        # 5. Imports read from bytecode.
        trace_env = dict(env)
        trace_env["SOLARA_ASSETS_PROXY_CACHE_DIR"] = str(work / "solara-cdn")
        traced = subprocess.run(
            [str(interpreter), "-v", "-c", IMPORTS],
            cwd=work,
            env=trace_env,
            capture_output=True,
            text=True,
        )
        from_source = compiled_from_source(traced.stderr, copy)
        loaded = len(re.findall(r"^# code object from", traced.stderr, flags=re.M))
        report.line(
            traced.returncode == 0 and loaded > 0 and not from_source,
            f"the imports of the server read {loaded} modules, and compile "
            f"{len(from_source)} from source {from_source[:3]}",
        )

        # 6 and 7. Models from each template, and one drawing.
        drawing = work / "cons.svg"
        created = subprocess.run(
            [str(interpreter), "-c", CREATION, str(models), str(drawing)],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )
        if created.returncode == 0:
            made = json.loads(created.stdout.strip().splitlines()[-1])
            gits = [entry for entry in made if entry["git"] or entry["repository"]]
            untitled = sorted(
                {
                    entry["template"].split("/")[0]
                    for entry in made
                    if entry["title"] == entry["template"].split("/")[0]
                }
            )
            report.line(
                bool(made) and not gits and not untitled,
                f"create_trellis creates {len(made)} models, one from each template, "
                f"{len(gits)} hold a .git folder, and the applications without a title "
                f"page are {untitled}",
            )
            svg = drawing.read_text(encoding="utf-8") if drawing.is_file() else ""
            report.line(
                "<svg" in svg,
                f"Drawing.svg() writes the drawing of the stage cons ({len(svg)} characters)",
            )
        else:
            sys.stdout.write(created.stdout + created.stderr)
            report.line(False, "create_trellis creates a model from each template")
            report.line(False, "Drawing.svg() writes the drawing of the stage cons")

        # 8. The macOS that the installed wheels require.
        if sys.platform == "darwin":
            declared = json.loads(TAURI_CONFIG.read_text(encoding="utf-8"))["bundle"]["macOS"][
                "minimumSystemVersion"
            ]
            versions = json.loads((copy / "versions.json").read_text(encoding="utf-8"))
            recorded = {
                f"{entry['name']} {entry['macos']}"
                for entry in versions["distributions"]
                if entry["macos"]
            }
            installed = installed_macos(copy)
            later = sorted(
                item
                for item in recorded | installed
                if version_key(item.rsplit(" ", 1)[1]) > version_key(declared)
            )
            report.line(
                not later and recorded == installed,
                f"the WHEEL files of {len(installed)} installed distributions name a macOS, "
                f"versions.json records {'the same' if recorded == installed else 'another'} "
                f"set, and the application declares {declared}; later: {later}",
            )
        else:
            report.line(True, "the check of the macOS version applies to macOS alone")

        # 9. No process left, and the copy unchanged.
        left = processes_under(copy)
        unchanged = tree_digest(copy) == before
        report.line(
            not left and unchanged,
            f"the server is stopped, {len(left)} processes of the copy are left, "
            f"and the copy is {'unchanged' if unchanged else 'changed'}",
        )
    finally:
        if copy.exists():
            set_writable(copy, True)
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"{9 - report.failed} of 9 checks passed.", flush=True)
    return 0 if report.failed == 0 else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runtime", type=Path, help="the folder of the runtime")
    arguments = parser.parse_args(argv)
    return check(arguments.runtime.resolve())


if __name__ == "__main__":
    sys.exit(main())
