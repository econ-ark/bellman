"""The browser files committed in the Workbench's package, checked against
the records of the builds that wrote them, without a browser: each file a
build writes has the size in bytes and the SHA-256 that the table of its
README records. The records are those of the graph's bundle
(`js/flow/README.md`), of the editor's bundle (`js/codemirror/README.md`),
of Solara's own interface files (`js/solara-cdn/README.md`) and of the
runtime fonts (`js/fonts/README.md`).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from workbench_support import (
    ELK_SHA256,
    FLOW_FILES,
    FLOW_README,
    FONT_FILES,
    FONTS_README,
    SOLARA_CDN,
    SOLARA_CDN_README,
    WORKBENCH,
    build_record,
)

# the README that records the build of the editor's bundle, and the folder
# that js/codemirror/build.sh writes
CODEMIRROR_README = WORKBENCH / "js/codemirror/README.md"
CODEMIRROR = WORKBENCH / "bellman_workbench/public/codemirror"


def differing_files(base: Path, record: dict[str, tuple[int, str]]) -> list[str]:
    """The paths of the record `record`, each the path of a file from the
    folder `base`, whose file is missing there or has another size or
    another SHA-256 than the record names."""
    differing = []
    for relpath, (size, digest) in record.items():
        path = base / relpath
        data = path.read_bytes() if path.is_file() else None
        if data is None or (len(data), hashlib.sha256(data).hexdigest()) != (size, digest):
            differing.append(relpath)
    return differing


def test_the_files_of_the_graphs_bundle_are_the_files_its_record_names():
    """The seven files that js/flow/build.sh writes are the files the record
    of js/flow/README.md names, each with the recorded size and SHA-256, and
    elk.bundled.js is the file of the npm package elkjs 0.12.0 unchanged."""
    record = build_record(FLOW_README)
    assert len(FLOW_FILES) == 7
    assert set(record) == set(FLOW_FILES.values())
    assert differing_files(WORKBENCH, record) == []
    assert record[FLOW_FILES["elk"]][1] == ELK_SHA256


def test_the_notices_of_the_graphs_bundle_name_every_package_of_its_lockfile():
    """LICENSES.txt beside the bundle holds the notice of every package of
    js/flow/package-lock.json, and the licenses of ELK and of the
    mathematics font stand beside the files they cover."""
    lock = json.loads((WORKBENCH / "js/flow/package-lock.json").read_text(encoding="utf-8"))
    notices = (WORKBENCH / FLOW_FILES["notices"]).read_text(encoding="utf-8")
    for key, entry in lock["packages"].items():
        if key.startswith("node_modules/"):
            name = key[len("node_modules/") :]
            assert f"\n{name} {entry['version']}\nlicense: " in notices, key
    elk_license = (WORKBENCH / FLOW_FILES["elk license"]).read_text(encoding="utf-8")
    assert elk_license.startswith("# Eclipse Public License - v 2.0")
    stix_license = (WORKBENCH / FLOW_FILES["stix license"]).read_text(encoding="utf-8")
    assert "SIL Open Font License, Version 1.1" in stix_license


def test_the_files_of_the_editors_bundle_are_the_files_its_record_names():
    """The files that js/codemirror/build.sh writes, every file of the
    folder public/codemirror, are the files the record of
    js/codemirror/README.md names, each with the recorded size and
    SHA-256."""
    record = build_record(CODEMIRROR_README)
    held = {p.relative_to(WORKBENCH).as_posix() for p in CODEMIRROR.rglob("*") if p.is_file()}
    assert len(record) == 4
    assert set(record) == held
    assert differing_files(WORKBENCH, record) == []


def test_solaras_interface_files_are_the_files_their_record_names_with_their_notices():
    """The files of the folder solara-cdn are the files the record of
    js/solara-cdn/README.md names, each with the recorded size and SHA-256,
    and its LICENSES.txt holds the notice of each package they come from."""
    record = build_record(SOLARA_CDN_README)
    held = {p.relative_to(WORKBENCH).as_posix() for p in SOLARA_CDN.rglob("*") if p.is_file()}
    assert set(record) == held
    assert differing_files(WORKBENCH, record) == []
    licenses = (SOLARA_CDN / "LICENSES.txt").read_text(encoding="utf-8")
    for folder in ("requirejs@2.3.6", "@widgetti/solara-vuetify3-app@5.2.0"):
        assert f"\n\n{folder}\nlicense: " in licenses, folder


def test_the_runtime_fonts_are_the_files_their_record_names_with_their_licenses():
    """The files that js/fonts/build.sh writes are the files the record of
    js/fonts/README.md names, each with the recorded size and SHA-256, and
    the license beside each font is the SIL Open Font License."""
    record = build_record(FONTS_README)
    assert set(record) == set(FONT_FILES.values())
    assert differing_files(WORKBENCH, record) == []
    for name in ("archivo license", "plex license"):
        text = (WORKBENCH / FONT_FILES[name]).read_text(encoding="utf-8")
        assert "SIL Open Font License, Version 1.1" in text, name


def test_a_built_file_with_one_byte_changed_differs_from_its_record(tmp_path):
    """A copy of the graph's bundle agrees with its record, and the same
    copy with one byte changed is named as differing from it."""
    relpath = FLOW_FILES["bundle"]
    record = {relpath: build_record(FLOW_README)[relpath]}
    copy = tmp_path / relpath
    copy.parent.mkdir(parents=True)
    shutil.copyfile(WORKBENCH / relpath, copy)
    assert differing_files(tmp_path, record) == []
    data = bytearray(copy.read_bytes())
    data[len(data) // 2] ^= 0x01
    copy.write_bytes(bytes(data))
    assert differing_files(tmp_path, record) == [relpath]
