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

from build import DIST, NAME, RUNTIME, WORK, spdx_license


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
    elif names[0].startswith("/lib/"):
        names.append("/usr" + names[0])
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


def platform_runtime(filename: str) -> dict | None:
    name = filename.casefold()
    if name.startswith(("api-ms-win-", "ext-ms-win-")):
        return {
            "component": "Windows API set / Universal CRT",
            "license": "Microsoft Software License Terms (Windows SDK / UCRT redistribution)",
            "note": "Windows API set stub. Verify file provenance and redistribution rights separately.",
        }
    if name == "ucrtbase.dll":
        return {
            "component": "Microsoft Universal C Runtime",
            "license": "Microsoft Software License Terms (Windows SDK / UCRT redistribution)",
            "note": "Microsoft UCRT runtime. Verify file provenance and redistribution rights separately.",
        }
    if name.startswith(("vcruntime", "msvcp", "concrt", "msvcr")):
        return {
            "component": "Microsoft Visual C++ Redistributable Runtime",
            "license": "Microsoft Software License Terms (Visual C++ Redistributable)",
            "note": "Microsoft C/C++ runtime. Identification does not establish redistribution rights.",
        }
    return None


def wheel_file_license(package: str, filename: str, licenses: dict) -> str | None:
    # Wheel-bundled OpenSSL libraries (e.g. the libssl/libcrypto dylibs inside
    # the macOS libtorrent wheel) are OpenSSL code under Apache-2.0, not
    # covered by the carrying wheel's own license.
    if filename.casefold().startswith(("libssl", "libcrypto")):
        return "Apache-2.0"
    return licenses.get(package)


def python_runtime_license(filename: str) -> str:
    # OpenSSL libraries inside the CPython distribution are Apache-2.0
    # (OpenSSL 3.x), unlike the PSF-2.0 CPython runtime files around them.
    name = filename.casefold()
    if name.startswith(("libssl", "libcrypto")):
        return "Apache-2.0"
    if name == "libffi-8.dll":
        return "MIT"
    if name == "sqlite3.dll":
        return "LicenseRef-SQLite-Public-Domain"
    if name.startswith("libncursesw.so."):
        return "X11"
    return "PSF-2.0"


def wrap_platform_runtime(resolution: dict, component: dict, source: Path) -> dict:
    bundled_by = resolution
    if bundled_by.get("kind") == "toolchain-or-unresolved":
        bundled_by = {**bundled_by, "source_path": str(source)}
    return {"kind": "platform-runtime", **component, "bundled_by": bundled_by}


def copy_common_licenses(notices: Path) -> None:
    common = Path("/usr/share/common-licenses")
    if not common.is_dir():
        return
    target = notices / "common-licenses"
    target.mkdir(exist_ok=True)
    for item in sorted(common.iterdir()):
        if item.is_file():
            shutil.copyfile(item, target / item.name)


def record(notices: Path) -> None:
    app = DIST / f"{NAME}.app"
    bundle = app if app.is_dir() else DIST / NAME
    collected = ast.literal_eval((WORK / "work" / NAME / "COLLECT-00.toc").read_text(encoding="utf-8"))[0]
    by_filename = defaultdict(set)
    by_filename_casefold = defaultdict(set)
    by_path = defaultdict(set)
    entrypoints = set()
    for destination, source, kind in collected:
        if kind not in {"BINARY", "EXTENSION", "EXECUTABLE"}:
            continue
        origin = Path(source).resolve()
        by_filename[Path(destination).name].add(origin)
        by_filename_casefold[Path(destination).name.casefold()].add(origin)
        if kind == "EXECUTABLE":
            entrypoints.add(origin)
        for base in (bundle, bundle / "_internal", bundle / "Contents/MacOS",
                     bundle / "Contents/Frameworks", bundle / "Contents/Resources"):
            candidate = base / destination
            if candidate.is_file():
                by_path[candidate.resolve()].add(origin)

    wheels = {}
    wheel_licenses = {}
    for name in RUNTIME:
        distribution = metadata.distribution(name)
        wheel_licenses[name] = spdx_license(distribution)
        for file in distribution.files or ():
            wheels[Path(distribution.locate_file(file)).resolve()] = (name, distribution.version)
    copy_common_licenses(notices)

    records = []
    origins = {}
    python_homes = {Path(sys.base_prefix).resolve(), Path(sys.prefix).resolve()}
    python_build_file = Path(sys.base_prefix) / "BUILD"
    python_build = python_build_file.read_text(encoding="ascii").strip() if python_build_file.is_file() else None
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
            if not candidates and sys.platform in {"win32", "darwin"}:
                candidates = by_filename_casefold.get(name.casefold(), set())
            origin = {"kind": "unresolved"}
            if len(candidates) != 1 and platform_runtime(name):
                raise RuntimeError(
                    f"Microsoft runtime collected from an unverified location: {path} "
                    f"({len(candidates)} candidate origins)")
            if len(candidates) == 1:
                source = next(iter(candidates))
                if source not in origins:
                    platform_component = platform_runtime(source.name)
                    if source in wheels:
                        package, version = wheels[source]
                        resolution = {"kind": "wheel", "package": package, "version": version}
                        license_name = wheel_file_license(package, source.name, wheel_licenses)
                        if license_name:
                            resolution["license"] = license_name
                    elif source in entrypoints:
                        resolution = {
                            "kind": "application-executable",
                            "bootloader_version": metadata.version("pyinstaller"),
                            "license": "GPL-2.0-or-later with PyInstaller Bootloader Exception",
                        }
                    elif any(source.is_relative_to(prefix) for prefix in python_homes):
                        resolution = {"kind": "python-runtime-distribution", "python_version": platform.python_version(),
                                      "license": python_runtime_license(source.name)}
                        if python_build:
                            resolution["python_build"] = python_build
                        if resolution["license"] == "PSF-2.0":
                            resolution["license_scope"] = "CPython code; embedded dependencies have separate notices."
                    else:
                        resolution = dpkg_source(source, notices) or {"kind": "toolchain-or-unresolved"}
                    if platform_component:
                        if resolution["kind"] == "toolchain-or-unresolved":
                            raise RuntimeError(f"Microsoft runtime collected from an unverified location: {source}")
                        resolution = wrap_platform_runtime(resolution, platform_component, source)
                    if resolution["kind"] == "toolchain-or-unresolved":
                        resolution["source_path"] = str(source)
                    origins[source] = {"source_filename": source.name, **resolution}
                origin = origins[source]
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            records.append({"path": relative, "bytes": path.stat().st_size, "sha256": digest, "origin": origin})

    if not any("sha256" in item for item in records):
        raise RuntimeError("No native files were discovered in the assembled bundle")
    records.sort(key=lambda item: item["path"])
    (notices / "native-inventory.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
