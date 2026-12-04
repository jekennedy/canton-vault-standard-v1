#!/usr/bin/env python3
"""Compare the inputs and compiled package IDs against Mystic's vendored build."""
import hashlib
import json
import os
import subprocess
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile

root = Path.cwd()
baseline = Path(os.environ["RUNNER_TEMP"]) / "mystic-baseline"
resolution = json.loads(subprocess.check_output(["dpm", "resolve", "-o", "json"]))
seen = []
for directory, package in resolution["Packages"].items():
    if package.get("Errors"):
        raise ValueError(f"{directory}: {package['Errors']}")
    original = baseline / Path(directory).relative_to(root) / "daml.yaml"
    expected = [line.strip().split("/")[-1] for line in original.read_text().splitlines()
                if "/dependencies/splice-" in line]
    resolved = [Path(p) for p in package["Imports"].get("resolved-data-dependencies", [])
                if Path(p).name.startswith("splice-")]
    if sorted(p.name for p in resolved) != sorted(expected):
        raise ValueError(f"Expected {expected} in {directory}; got {resolved}")
    for path in resolved:
        if path.read_bytes() != (baseline / "dependencies" / path.name).read_bytes():
            raise ValueError(f"Gitlink differs from original: {path.name}")
        seen.append(path.name)
assert (len(seen), len(set(seen))) == (49, 13), seen
print("All 49 references resolve to byte-identical copies of the 13 imported Splice DARs.")

def package_ids(directory):
    files = sorted(directory.glob("**/.daml/dist/*.dar"))
    result = {}
    for path in files:
        with ZipFile(path) as archive:
            manifest = archive.read("META-INF/MANIFEST.MF").replace(b"\r\n", b"\n").replace(b"\n ", b"")
            main = BytesParser().parsebytes(manifest)["Main-Dalf"]
            result[str(path.relative_to(directory))] = hashlib.sha256(archive.read(main)).hexdigest()
    return result

before, after = package_ids(baseline), package_ids(root)
assert len(before) == 9 and before == after, (before, after)
for name in before:
    print(f"Identical main DALF: {name}")
