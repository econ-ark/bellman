"""Assembles the runtime of the desktop application in src-tauri/runtime/.

The runtime is a folder that holds a relocatable Python with the packages
bellman and bellman-workbench and their pinned dependencies in its
site-packages, the resources that the Workbench reads, versions.json, the
record of versions and digests, and inputs.sha256, the digest of the inputs.
Beside the runtime folder, runtime.sha256 holds the digest of the paths and
sizes of the files that the assembly wrote.

Run from packages/bellman-desktop:

    uv run --no-project --python 3.12 scripts/assemble_runtime.py [--force]

The script uses the standard library alone. It ends at once where
inputs.sha256 equals the digest of the present inputs and runtime.sha256
equals the digest of the present runtime folder; --force assembles the
runtime again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

# The folder packages/bellman-desktop.
PACKAGE_ROOT = Path(__file__).resolve().parents[1]
# The root of the checkout.
REPOSITORY = PACKAGE_ROOT.parents[1]
# The folder that the assembly writes.
RUNTIME = PACKAGE_ROOT / "src-tauri" / "runtime"
# The digest of the paths and sizes of the files under RUNTIME at the end of
# the last assembly, kept outside RUNTIME so that the bundle does not hold it.
RUNTIME_RECORD = PACKAGE_ROOT / "src-tauri" / "runtime.sha256"
# The pinned dependencies of the two packages, with their hashes.
REQUIREMENTS = PACKAGE_ROOT / "runtime-requirements.txt"
# The pinned build backend of the two packages, with its hashes.
BUILD_REQUIREMENTS = PACKAGE_ROOT / "build-requirements.txt"
# The Tauri configuration, which holds the version of the application and the
# lowest macOS that the application declares.
TAURI_CONFIG = PACKAGE_ROOT / "src-tauri" / "tauri.conf.json"
# The two packages, as folders relative to the checkout.
PACKAGES = ("packages/bellman", "packages/bellman-workbench")
# The resources of the Workbench, relative to the checkout: two template
# folders, the page from which the Workbench reads the title of each, and the
# table of Unicode shortcuts.
RESOURCES = (
    "applications/cons-port/declaration",
    "applications/cons-port/README.md",
    "applications/pension-retirement/declaration",
    "applications/pension-retirement/economics.md",
    "editor/dynspec-vscode/snippets/dynspec.json",
)
# The Python that uv installs, as a request of uv.
PYTHON_REQUEST = "3.12"
# The lowest macOS for which the packages are installed.
MACOS_TARGET = "14.0"
# The relative path of the interpreter file in the runtime.
INTERPRETER = "python/python.exe" if os.name == "nt" else "python/bin/python3"
# The relative paths, under the Python's library folder, of the standard
# library's parts that the Workbench never imports.
UNUSED_LIBRARY = ("ensurepip", "tkinter", "idlelib")
# The relative path, under site-packages, of the debugger's programs that
# attach to another process, which hold libraries and programs of macOS,
# Windows and Linux.
ATTACH_PROGRAMS = "debugpy/_vendored/pydevd/pydevd_attach_to_process"


def say(text: str) -> None:
    print(f"assemble_runtime: {text}", flush=True)


def fail(text: str) -> None:
    print(f"assemble_runtime: {text}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def uv_program() -> str:
    """The uv program: the one that `uv run` names in the variable UV, else
    the one on the search path."""
    named = os.environ.get("UV") or shutil.which("uv")
    if not named:
        fail("uv is not on the search path; install it from https://docs.astral.sh/uv/.")
    return named


def run(command: list, *, env: dict | None = None, capture: bool = False):
    """The completed process of `command`, which must end with status 0."""
    result = subprocess.run(
        [str(part) for part in command], env=env, text=True, capture_output=capture
    )
    if result.returncode != 0:
        if capture:
            sys.stderr.write(result.stdout + result.stderr)
        fail(f"the command {' '.join(map(str, command))} ended with status {result.returncode}.")
    return result


def clean_environment() -> dict:
    """This process's environment without any variable that changes a
    Python: each name that begins with PYTHON, and VIRTUAL_ENV, CONDA_PREFIX
    and __PYVENV_LAUNCHER__."""
    return {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith("PYTHON")
        and name.upper() not in ("VIRTUAL_ENV", "CONDA_PREFIX", "__PYVENV_LAUNCHER__")
    }


def tracked_files(paths) -> list[tuple[str, bool]]:
    """The files that Git tracks under `paths`, relative to the checkout, in
    sorted order, each with whether Git records it as a symbolic link. A
    tracked file that the working tree no longer holds is left out."""
    listing = run(
        ["git", "-C", REPOSITORY, "ls-files", "-s", "-z", "--", *paths], capture=True
    ).stdout
    found = []
    for entry in listing.split("\0"):
        if not entry:
            continue
        mode, _, path = entry.partition("\t")
        if os.path.lexists(REPOSITORY / path):
            found.append((path, mode.split()[0] == "120000"))
    missing = [
        path for path in paths if not any(f == path or f.startswith(path + "/") for f, _ in found)
    ]
    if missing:
        fail(
            f"the checkout holds no file under {', '.join(missing)}. The assembly reads "
            "packages/, applications/ and editor/dynspec-vscode/snippets/ of the repository; "
            "in a sparse checkout, run: "
            "git sparse-checkout add /applications/ /editor/dynspec-vscode/snippets/"
        )
    return sorted(found)


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def platform_name() -> str:
    """The system and the processor of this machine, as `macos-arm64`."""
    system = {"darwin": "macos", "win32": "windows"}.get(sys.platform, sys.platform)
    return f"{system}-{platform.machine().lower()}"


def inputs_digest(uv: str) -> str:
    """The SHA-256 of the inputs of the assembly: the tracked files of the two
    packages and of the resources, the two requirements files, this script, the
    platform, the Python request, the macOS target, the version of the
    application and the version of uv, which fixes the release of Python
    that the request answers."""
    digest = hashlib.sha256()
    uv_version = run([uv, "--version"], capture=True).stdout.strip()
    application = json.loads(TAURI_CONFIG.read_text(encoding="utf-8"))["version"]
    for label in (platform_name(), PYTHON_REQUEST, MACOS_TARGET, uv_version, application):
        digest.update(f"{label}\n".encode())
    for path in (REQUIREMENTS, BUILD_REQUIREMENTS, Path(__file__).resolve()):
        digest.update(f"{path.name} {file_digest(path)}\n".encode())
    for relative, is_link in tracked_files(PACKAGES + RESOURCES):
        source = REPOSITORY / relative
        content = os.readlink(source) if is_link else file_digest(source)
        digest.update(f"{relative} {content}\n".encode())
    return digest.hexdigest()


def runtime_digest() -> str:
    """The SHA-256 of the sorted lines `<relative path> <size>` of every file
    under RUNTIME; the content of a file is not read."""
    lines = sorted(
        f"{path.relative_to(RUNTIME).as_posix()} {path.lstat().st_size}"
        for path in walk(RUNTIME)
        if path.is_symlink() or not path.is_dir()
    )
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def copy_tracked(folder: str, target: Path) -> None:
    """The tracked files of `folder`, a folder of the checkout, copied under
    `target` at their paths relative to `folder`. A symbolic link is copied
    as the file that it names, and a link that names a file outside `folder`
    is refused."""
    root = (REPOSITORY / folder).resolve()
    for relative, is_link in tracked_files((folder,)):
        source = REPOSITORY / relative
        if is_link:
            named = source.resolve()
            if root not in named.parents or not named.is_file():
                fail(f"{relative} is a link to {named}, which is not a file inside {folder}.")
            source = named
        destination = target / Path(relative).relative_to(folder)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)


def build_wheels(uv: str, scratch: Path) -> list[Path]:
    """The wheels of the two packages, each built by `uv build --wheel` from a
    copy of the package's tracked files in `scratch`, so that the checkout
    gains no build folder. The build backend is the one that
    BUILD_REQUIREMENTS pins, checked against its hashes."""
    wheels = scratch / "wheels"
    for package in PACKAGES:
        source = scratch / "sources" / Path(package).name
        copy_tracked(package, source)
        run(
            [uv, "build", "--wheel", "--python", PYTHON_REQUEST]
            + ["--build-constraints", BUILD_REQUIREMENTS, "--require-hashes"]
            + ["--out-dir", wheels, source]
        )
    built = sorted(wheels.glob("*.whl"))
    if len(built) != len(PACKAGES):
        fail(f"expected {len(PACKAGES)} wheels in {wheels}, found {len(built)}.")
    return built


def install_python(uv: str, scratch: Path) -> tuple[str, str | None]:
    """The Python installed by uv into `scratch` and moved to the runtime's
    folder `python`; answers its version and the address of its archive."""
    folder = scratch / "pythons"
    command = [uv, "python", "install", PYTHON_REQUEST, "--install-dir", folder, "--no-bin"]
    if os.name == "nt":
        command.append("--no-registry")
    run(command)
    installed = [
        entry
        for entry in folder.iterdir()
        if re.fullmatch(r"cpython-\d+\.\d+\.\d+.*", entry.name)
        and entry.is_dir()
        and not entry.is_symlink()
    ]
    if len(installed) != 1:
        fail(f"expected one Python in {folder}, found {[entry.name for entry in installed]}.")
    key = installed[0].name
    version = re.match(r"cpython-(\d+\.\d+\.\d+)", key).group(1)
    shutil.move(str(installed[0]), RUNTIME / "python")
    listed = subprocess.run(
        [uv, "python", "list", key, "--only-downloads", "--show-urls", "--output-format", "json"],
        capture_output=True,
        text=True,
    )
    try:
        address = json.loads(listed.stdout)[0]["url"]
    except (ValueError, LookupError, KeyError):
        address = None
    return version, address


def install_packages(uv: str, wheels: list[Path]) -> None:
    """The pinned dependencies, then the two wheels, installed into the
    runtime's Python without resolution, and checked by `uv pip check`. On
    macOS the packages are those for MACOS_TARGET on this processor."""
    interpreter = RUNTIME / INTERPRETER
    env = clean_environment()
    options = ["--python", interpreter, "--break-system-packages", "--link-mode", "copy"]
    if sys.platform == "darwin":
        env["MACOSX_DEPLOYMENT_TARGET"] = MACOS_TARGET
        machine = "aarch64" if platform.machine() == "arm64" else platform.machine()
        options += ["--python-platform", f"{machine}-apple-darwin"]
    dependencies = subprocess.run(
        [uv, "pip", "install", *options, "--require-hashes", "--no-deps"]
        + ["--only-binary", ":all:", "-r", REQUIREMENTS],
        env=env,
    )
    if dependencies.returncode != 0:
        header = REQUIREMENTS.read_text(encoding="utf-8").splitlines()[1].lstrip("# ").strip()
        fail(
            "the pinned dependencies did not install; uv names the distribution above. "
            f"Write {REQUIREMENTS.name} again from packages/bellman-desktop with: {header}"
        )
    run([uv, "pip", "install", *options, "--no-deps", *wheels], env=env)
    run([uv, "pip", "check", "--python", interpreter], env=env)


def library_folder() -> Path:
    """The standard library of the runtime's Python, which on macOS and Linux
    also holds site-packages."""
    if os.name == "nt":
        return RUNTIME / "python" / "Lib"
    return RUNTIME / "python" / "lib" / f"python{PYTHON_REQUEST}"


def site_packages() -> Path:
    return library_folder() / "site-packages"


def remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def delete_unused_parts() -> None:
    """The parts of the Python that the Workbench never imports, deleted:
    pip, Tcl and Tk with tkinter and idlelib, ensurepip, the C headers, the
    manual pages and the debugger's programs that attach to another process;
    then every program of the Python's program folder but the interpreter
    file, and every remaining symbolic link."""
    python = RUNTIME / "python"
    for entry in site_packages().glob("pip*"):
        if entry.name == "pip" or re.fullmatch(r"pip-[^-]+\.dist-info", entry.name):
            remove(entry)
    remove(site_packages() / ATTACH_PROGRAMS)
    for name in UNUSED_LIBRARY:
        remove(library_folder() / name)
    if os.name == "nt":
        remove(python / "tcl")
        remove(python / "Scripts")
        remove(python / "pythonw.exe")
        for entry in (python / "DLLs").glob("*"):
            if entry.name.lower().startswith(("_tkinter", "tcl", "tk")):
                remove(entry)
    else:
        for entry in (python / "lib").iterdir():
            if re.match(r"(lib)?(tcl|tk|itcl|thread)\d", entry.name):
                remove(entry)
        for entry in (library_folder() / "lib-dynload").glob("_tkinter*"):
            remove(entry)
        keep_single_interpreter(python / "bin")
    remove(python / "include")
    remove(python / "share" / "man")
    links = [path for path in walk(RUNTIME) if path.is_symlink()]
    for link in links:
        # an alias of a file that the folder holds under its own name, such as
        # lib/pkgconfig/python3.pc beside python-3.12.pc
        link.unlink()


def keep_single_interpreter(programs: Path) -> None:
    """The folder `programs` left with one file, python3: the file that
    python3 links to is renamed python3, and every other entry is deleted."""
    interpreter = (programs / "python3").resolve()
    if interpreter.parent != programs.resolve() or not interpreter.is_file():
        fail(f"{programs / 'python3'} names no file of {programs}.")
    kept = programs / ".interpreter"
    interpreter.rename(kept)
    for entry in programs.iterdir():
        if entry != kept:
            remove(entry)
    kept.rename(programs / "python3")


def walk(root: Path):
    """Every file, folder and link under `root`, without following a link."""
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            yield Path(folder) / name


def copy_resources() -> None:
    """The resources of the Workbench copied under runtime/resources at their
    paths in the checkout."""
    target = RUNTIME / "resources"
    for resource in RESOURCES:
        if (REPOSITORY / resource).is_dir():
            copy_tracked(resource, target / resource)
        else:
            tracked_files((resource,))
            (target / resource).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPOSITORY / resource, target / resource)


def compile_bytecode() -> None:
    """The bytecode of the standard library and of site-packages, written in
    the unchecked-hash mode, which stays valid whatever times the files of a
    copy carry."""
    run(
        [RUNTIME / INTERPRETER, "-m", "compileall", "-q", "-j", "0"]
        + ["--invalidation-mode", "unchecked-hash", library_folder()],
        env=clean_environment(),
    )


def size(root: Path) -> int:
    return sum(
        path.stat().st_size for path in walk(root) if path.is_file() and not path.is_symlink()
    )


def megabytes(count: int) -> str:
    return f"{count / 1e6:.1f} MB"


def macos_required(tags: list[str]) -> str | None:
    """The lowest macOS that a wheel with `tags` requires, as `14.0`, or None
    for a wheel that names no macOS."""
    found = [
        (int(major), int(minor))
        for tag in tags
        for major, minor in re.findall(r"macosx_(\d+)_(\d+)_", tag)
    ]
    if not found:
        return None
    major, minor = min(found)
    return f"{major}.{minor}"


def distributions() -> list[dict]:
    """Each installed distribution, by name, with its version, the tags of its
    wheel, and the lowest macOS that its wheel requires."""
    found = []
    for record in sorted(site_packages().glob("*.dist-info")):
        metadata = (record / "METADATA").read_text(encoding="utf-8", errors="replace")
        fields = dict(re.findall(r"^(Name|Version): (.+)$", metadata, flags=re.M))
        wheel = record / "WHEEL"
        tags = (
            re.findall(r"^Tag: (.+)$", wheel.read_text(encoding="utf-8"), flags=re.M)
            if wheel.is_file()
            else []
        )
        found.append(
            {
                "name": fields.get("Name", record.name).strip(),
                "version": fields.get("Version", "").strip(),
                "tags": tags,
                "macos": macos_required(tags),
            }
        )
    return found


def version_key(text: str) -> tuple:
    return tuple(int(part) for part in text.split("."))


def wheel_generator(wheel: Path) -> str:
    """The line Generator of the WHEEL file of `wheel`, which names the build
    backend that wrote the wheel and its version."""
    with zipfile.ZipFile(wheel) as archive:
        name = next(entry for entry in archive.namelist() if entry.endswith(".dist-info/WHEEL"))
        text = archive.read(name).decode("utf-8")
    found = re.search(r"^Generator: (.+)$", text, flags=re.M)
    return found.group(1).strip() if found else ""


def write_versions(python_version: str, address: str | None, wheels: list[Path]) -> dict:
    """versions.json: the versions that the shell reads at the top level, and
    beside them the version of the application, the build backend of the two
    wheels, the Python's archive, the digests of the wheels and of the
    interpreter file, each installed distribution and the latest macOS that an
    installed wheel requires. The fields runtime_commit and
    runtime_commit_has_changes name the commit of the checkout at which the
    runtime was assembled, and whether the packages or the resources differed
    from it; a later build with unchanged inputs keeps them."""
    installed = distributions()
    by_name = {entry["name"].lower().replace("_", "-"): entry["version"] for entry in installed}
    commit = run(["git", "-C", REPOSITORY, "rev-parse", "HEAD"], capture=True).stdout.strip()
    changed = run(
        ["git", "-C", REPOSITORY, "status", "--porcelain", "--", *PACKAGES, *RESOURCES],
        capture=True,
    ).stdout.strip()
    required = [entry["macos"] for entry in installed if entry["macos"]]
    record = {
        "bellman": by_name["bellman"],
        "bellman_workbench": by_name["bellman-workbench"],
        "python": python_version,
        "application": json.loads(TAURI_CONFIG.read_text(encoding="utf-8"))["version"],
        "runtime_commit": commit,
        "runtime_commit_has_changes": bool(changed),
        "build_backend": sorted({wheel_generator(wheel) for wheel in wheels}),
        "platform": platform_name(),
        "python_archive": address,
        "wheels": {wheel.name: file_digest(wheel) for wheel in wheels},
        "interpreter": {"path": INTERPRETER, "sha256": file_digest(RUNTIME / INTERPRETER)},
        "macos_target": MACOS_TARGET if sys.platform == "darwin" else None,
        "macos_required": max(required, key=version_key) if required else None,
        "distributions": installed,
    }
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    (RUNTIME / "versions.json").write_text(text, encoding="utf-8")
    return record


def confirm_layout() -> None:
    """Refuses a runtime that holds a symbolic link, or whose interpreter file
    does not start or names another file as sys.executable."""
    links = [str(path) for path in walk(RUNTIME) if path.is_symlink()]
    if links:
        fail(f"the runtime holds symbolic links: {links[:5]}")
    interpreter = RUNTIME / INTERPRETER
    answer = run(
        [interpreter, "-c", "import sys; print(sys.executable)"],
        env=clean_environment(),
        capture=True,
    ).stdout.strip()
    if Path(answer).resolve() != interpreter.resolve():
        fail(f"sys.executable answers {answer}, not {interpreter}.")
    say(f"the interpreter {INTERPRETER} starts, and sys.executable answers {answer}.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--force", action="store_true", help="assemble even where the inputs are unchanged"
    )
    arguments = parser.parse_args(argv)
    started = time.monotonic()
    uv = uv_program()
    digest = inputs_digest(uv)
    recorded = RUNTIME / "inputs.sha256"
    if (
        not arguments.force
        and recorded.is_file()
        and recorded.read_text(encoding="utf-8").strip() == digest
        and (RUNTIME / INTERPRETER).is_file()
    ):
        if (
            RUNTIME_RECORD.is_file()
            and RUNTIME_RECORD.read_text(encoding="utf-8").strip() == runtime_digest()
        ):
            say(f"the runtime is up to date: {RUNTIME} ({megabytes(size(RUNTIME))}).")
            return 0
        say(
            f"the runtime folder {RUNTIME} was changed after the last assembly; assembling it again."
        )
    RUNTIME_RECORD.unlink(missing_ok=True)
    if RUNTIME.exists():
        for path in [RUNTIME, *walk(RUNTIME)]:
            if not path.is_symlink():
                path.chmod(path.stat().st_mode | 0o200)
        shutil.rmtree(RUNTIME)
    RUNTIME.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="bellman-runtime-") as scratch:
        wheels = build_wheels(uv, Path(scratch))
        python_version, address = install_python(uv, Path(scratch))
        install_packages(uv, wheels)
        say(f"size with every part: {megabytes(size(RUNTIME))}.")
        delete_unused_parts()
        say(f"size after the deletions: {megabytes(size(RUNTIME))}.")
        copy_resources()
        compile_bytecode()
        say(f"size with the bytecode: {megabytes(size(RUNTIME))}.")
        record = write_versions(python_version, address, wheels)
        confirm_layout()
    recorded.write_text(digest + "\n", encoding="utf-8")
    RUNTIME_RECORD.write_text(runtime_digest() + "\n", encoding="utf-8")
    say(
        f"assembled {RUNTIME} ({megabytes(size(RUNTIME))}) in {time.monotonic() - started:.0f} s: "
        f"bellman {record['bellman']}, bellman-workbench {record['bellman_workbench']}, "
        f"Python {record['python']}, latest macOS required {record['macos_required']}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
