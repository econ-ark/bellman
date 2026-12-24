"""Validate the encoding of every stage file that the tests of the recordings
elaborate against the JSON schema, and record the digests of each encoding,
each the first 16 hexadecimal characters of a SHA-256 digest.

Run this file from `packages/bellman` with the project interpreter after a
change has altered an encoding or the schema, once the differences that the
failing test names have been read:

    python tests/snapshot/validate_encodings.py

Run as a script, the file reads the package `bellman` of the repository that
holds it, whatever copy the environment has installed. It elaborates each
stage file that the tests of the recordings elaborate, validates the live
encoding against the schema, and only then writes `encoding_digests.json`:
the digest of the schema and, for each stage file, the digests that
`encoding_digests` returns. It writes no encoding; this command writes the
encodings in FOLDER, outside the repository:

    python tests/snapshot/record.py --encodings FOLDER
"""

from __future__ import annotations

import json
import sys
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
if __name__ == "__main__":
    from snapshot import put_this_checkout_first

    put_this_checkout_first()

from stage_builders import stage_from_file  # noqa: E402

from snapshot.record import (  # noqa: E402
    ELABORATED_FILES,
    WRITE_ENCODINGS_COMMAND,
    digest,
    digest_key,
    encoding_as_stored,
)

if TYPE_CHECKING:
    from bellman.stage import ElaboratedStage

DIGESTS_FILE = HERE / "encoding_digests.json"
# the command, run from packages/bellman, that records the digests again
RECORD_DIGESTS_COMMAND = "python tests/snapshot/validate_encodings.py"
# the instruction that says how to read the differences of two encodings
ENCODING_DIFFERENCE_INSTRUCTION = (
    "Where no printed text shows the change, read the differences by running from "
    f"packages/bellman {WRITE_ENCODINGS_COMMAND} at the commit before the change and at the "
    "commit after it, with a new FOLDER outside the repository each time, and by "
    "comparing the two folders."
)


def schema_bytes() -> bytes:
    """The bytes of the JSON schema of the encoding of a stage."""
    return files("bellman.display").joinpath("stage-encoding-2.8.schema.json").read_bytes()


def digests_of_text(text: str) -> dict[str, str]:
    """The digests of the stored text `text` of an encoding, by
    section, with the digest of the whole text under the key `encoding`."""
    encoding = json.loads(text)
    if "encoding" in encoding:
        raise ValueError(
            "The encoding has a top-level key named 'encoding'. Its digest would "
            "take the place of the digest of the whole text, which the table of "
            "digests keeps under that name."
        )
    sections = {key: value for key, value in encoding.items() if key != "derived"}
    for key, value in encoding.get("derived", {}).items():
        sections[f"derived.{key}"] = value
    digests = {"encoding": digest(text.encode("utf-8"))}
    for name, value in sections.items():
        section = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
        digests[name] = digest(section.encode("utf-8"))
    return digests


def encoding_digests(stage: ElaboratedStage) -> dict[str, str]:
    """The digests of the encoding of `stage`, by section, of the text
    that `record.py` stores for it."""
    return digests_of_text(encoding_as_stored(stage))


def recorded_digests(relative: str) -> dict[str, str]:
    """The digests that `encoding_digests.json` records for the stage file
    keyed `relative`; empty when the table or its entry is missing."""
    if not DIGESTS_FILE.is_file():
        return {}
    return json.loads(DIGESTS_FILE.read_text(encoding="utf-8"))["encodings"].get(relative, {})


def digest_message(relative: str, recorded: dict[str, str], live: dict[str, str]) -> str:
    """The failure message for the stage file `relative`, whose live digests
    `live` differ from its recorded digests `recorded`."""
    if not recorded:
        return (
            f"{relative}: {DIGESTS_FILE.name} records no digests of this stage file.\n"
            "After reading its encoding, run from packages/bellman the command "
            f"that records the digests: {RECORD_DIGESTS_COMMAND}"
        )
    # `encoding` is left out, since its digest differs whenever that of a
    # section does
    differing = sorted(
        key
        for key in set(recorded) | set(live)
        if key != "encoding" and recorded.get(key) != live.get(key)
    )
    lines = [
        f"{relative}: the digests of these sections of the encoding differ from "
        f"{DIGESTS_FILE.name}: {', '.join(differing or ['encoding'])}."
    ]
    if "package_version" in differing:
        lines.append(
            "The package's version changed; the encoding records the version in "
            "the sections package_version and provenance."
        )
    lines.append(ENCODING_DIFFERENCE_INSTRUCTION)
    lines.append(
        "After reading the differences, run from packages/bellman the command "
        f"that records the digests again: {RECORD_DIGESTS_COMMAND}"
    )
    return "\n".join(lines)


def validate_encodings_and_record_digests() -> dict[str, object]:
    """Validate the live encoding of every stage file of `ELABORATED_FILES`
    against the schema, then write the table of digests and return it."""
    from jsonschema import Draft202012Validator

    schema = schema_bytes()
    document = json.loads(schema)
    Draft202012Validator.check_schema(document)
    validator = Draft202012Validator(document)
    encodings = {}
    for src in ELABORATED_FILES:
        text = encoding_as_stored(stage_from_file(src))
        validator.validate(json.loads(text))
        encodings[digest_key(src)] = digests_of_text(text)
    table = {"schema_sha256": digest(schema), "encodings": encodings}
    text = json.dumps(table, indent=2, sort_keys=True) + "\n"
    DIGESTS_FILE.write_text(text, encoding="utf-8", newline="\n")
    return table


if __name__ == "__main__":
    table = validate_encodings_and_record_digests()
    print(f"Validated {len(table['encodings'])} live stage encodings; wrote {DIGESTS_FILE.name}")
