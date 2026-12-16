"""Record final native file hashes and trace their collected sources."""
import ast
import hashlib
import importlib.metadata as metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from build import DIST, NAME, RUNTIME, WORK


def binary_file(path: Path) -> bool:
    with path.open("rb") as stream:
        magic = stream.read(4)
    return magic.startswith((b"MZ", b"\x7fELF")) or magic in {
        b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf", b"\xcf\xfa\xed\xfe",
        b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce",
    }


def dpkg_source(path: Path, notices: Path) -> dict | None:
    if not shutil.which("dpkg-query"):
        return None
    names = [str(path)]
    if names[0].startswith("/usr/lib/"):
        names.append(names[0].removeprefix("/usr"))
    for name in names:
        owner = subprocess.run(["dpkg-query", "-S", name], capture_output=True, text=True)
        lines = owner.stdout.splitlines()
        if owner.returncode != 0 or len(lines) != 1:
            continue
        package, separator, _ = lines[0].partition(": ")
        if not separator:
            continue
        details = subprocess.check_output(
            ["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}", package],
            text=True,
        ).split("\t")
        filename = f"{package.replace(':', '-')}.copyright"
        copyright_file = Path("/usr/share/doc") / package.split(":")[0] / "copyright"
        if copyright_file.is_file():
            (notices / "os-licenses").mkdir(exist_ok=True)
            shutil.copyfile(copyright_file, notices / "os-licenses" / filename)
        else:
            filename = None
        return {"kind": "deb", "package": details[0], "version": details[1],
                "source_package": details[2], "source_version": details[3], "notice": filename}
    return None


def record(notices: Path) -> None:
    app = DIST / f"{NAME}.app"
    bundle = app if app.is_dir() else DIST / NAME
    collected = ast.literal_eval((WORK / "work" / NAME / "COLLECT-00.toc").read_text(encoding="utf-8"))[0]
    by_filename = defaultdict(set)
    by_path = defaultdict(set)
    entrypoints = set()
    for destination, source, kind in collected:
        if kind not in {"BINARY", "EXTENSION", "EXECUTABLE"}:
            continue
        origin = Path(source).resolve()
        by_filename[Path(destination).name].add(origin)
        if kind == "EXECUTABLE":
            entrypoints.add(origin)
        for base in (bundle, bundle / "_internal", bundle / "Contents/MacOS",
                     bundle / "Contents/Frameworks", bundle / "Contents/Resources"):
            candidate = base / destination
            if candidate.is_file():
                by_path[candidate.resolve()].add(origin)

    wheels = {}
    for name in RUNTIME:
        distribution = metadata.distribution(name)
        for file in distribution.files or ():
            wheels[Path(distribution.locate_file(file)).resolve()] = (name, distribution.version)

    records = []
    origins = {}
    python_home = Path(sys.base_prefix).resolve()
    for parent, directories, names in os.walk(bundle, followlinks=False):
        for name in sorted([*directories, *names]):
            path = Path(parent) / name
            relative = path.relative_to(bundle).as_posix()
            if path.is_symlink():
                records.append({"path": relative, "symlink": os.readlink(path)})
                continue
            if not path.is_file() or not binary_file(path):
                continue
            candidates = by_path.get(path.resolve()) or by_filename[name]
            origin = {"kind": "unresolved"}
            if len(candidates) == 1:
                source = next(iter(candidates))
                if source not in origins:
                    if source in wheels:
                        package, version = wheels[source]
                        resolution = {"kind": "wheel", "package": package, "version": version}
                    elif source in entrypoints:
                        resolution = {"kind": "application-executable", "bootloader_version": metadata.version("pyinstaller")}
                    elif source.is_relative_to(python_home):
                        resolution = {"kind": "python-runtime-distribution", "python_version": platform.python_version()}
                    else:
                        resolution = dpkg_source(source, notices) or {"kind": "toolchain-or-unresolved"}
                    origins[source] = {"source_filename": source.name, **resolution}
                origin = origins[source]
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            records.append({"path": relative, "bytes": path.stat().st_size, "sha256": digest, "origin": origin})

    if not any("sha256" in item for item in records):
        raise RuntimeError("No native files were discovered in the assembled bundle")
    records.sort(key=lambda item: item["path"])
    (notices / "native-inventory.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
