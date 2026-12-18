"""Build the same PyInstaller onedir application on each target host."""
import importlib.metadata as metadata
import json
import os
import platform
import plistlib
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build" / "distribution"
DIST = ROOT / "dist"
NAME = "Nexus Downloader"
VERSION = runpy.run_path(str(ROOT / "core/version.py"))["APP_VERSION"]
RUNTIME = ("PySide6-Essentials", "shiboken6", "httpx", "httpcore",
           "anyio", "certifi", "h11", "idna", "psutil", "libtorrent", "typing-extensions")
LICENSE_ALIASES = {
    "apache-2.0": "Apache-2.0",
    "bsd-3-clause": "BSD-3-Clause",
    "mit": "MIT",
    "mpl-2.0": "MPL-2.0",
    "psf-2.0": "PSF-2.0",
}
# Pinned wheels whose metadata is ambiguous: libtorrent declares a bare "BSD",
# which could be BSD-2-Clause or BSD-3-Clause. The pinned COPYING text shipped
# in distribution/licenses/libtorrent-COPYING.txt is the three-clause license.
LICENSE_OVERRIDES = {"libtorrent": "BSD-3-Clause"}


_BARE_SPDX_IDS = {"0bsd", "isc", "mit", "unlicense", "wtfpl", "zlib"}


def _looks_like_spdx(expression: str) -> bool:
    # Fail closed: every license token must look like an SPDX license id
    # (hyphenated, a "+" suffix, a LicenseRef, or a known bare id). Bare words
    # such as "BSD" or prose such as "Some Proprietary License" are ambiguous.
    tokens = expression.replace("(", " ( ").replace(")", " ) ").split()
    if not tokens:
        return False
    for token in tokens:
        if token in ("(", ")", "AND", "OR", "WITH"):
            continue
        token = token.removesuffix("+")
        if "-" in token or token.casefold() in _BARE_SPDX_IDS:
            if all(char.isalnum() or char in ".+-" for char in token):
                continue
        return False
    return True


def spdx_license(dependency) -> str | None:
    metadata = dependency.metadata
    expression = (metadata.get("License-Expression") or "").strip()
    if expression and _looks_like_spdx(expression):
        return expression
    declared = (metadata.get("License") or "").strip()
    if declared:
        if declared.casefold() == "bsd" and (metadata.get("Name") or "").casefold() in LICENSE_OVERRIDES:
            return LICENSE_OVERRIDES[(metadata.get("Name") or "").casefold()]
        alias = LICENSE_ALIASES.get(declared.casefold())
        if alias:
            return alias
        return declared if _looks_like_spdx(declared) else None
    classifiers = {
        "License :: OSI Approved :: Apache Software License": "Apache-2.0",
        "License :: OSI Approved :: MIT License": "MIT",
        "License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    }
    for classifier in metadata.get_all("Classifier") or ():
        if classifier in classifiers:
            return classifiers[classifier]
    return None


def upstream_sbom_properties(name: str) -> list[dict] | None:
    # Upstream ships one macosx universal2 wheel whose bundled SBOMs describe
    # an arm64 target. Keep those files verbatim and annotate the
    # discrepancy on our own BOM components instead of rewriting upstream data.
    if sys.platform != "darwin" or name not in ("PySide6-Essentials", "shiboken6"):
        return None
    return [
        {"name": "nexus:upstream-sbom-build-label",
         "value": "Darwin (arm64) - upstream metadata.component.description in the "
                  "single macosx universal2 wheel's verbatim SBOM"},
        {"name": "nexus:target", "value": f"Darwin ({platform.machine()})"},
    ]


def strip_linux_symbols() -> None:
    root = DIST / NAME / "_internal"
    # Keep dynamic exports intact. These two binaries account for most of the
    # removable symbol bytes in the audited Linux payload.
    targets = [root / "libpython3.12.so.1.0", *sorted((root / "libtorrent").glob("*.so"))]
    if len(targets) != 2:
        raise RuntimeError("Expected exactly one bundled libtorrent extension")
    for binary in targets:
        if not binary.is_file() or binary.is_symlink():
            raise RuntimeError(f"Expected a regular binary at {binary}")
        command = ["readelf", "--dyn-syms", "--wide", str(binary)]
        exports = subprocess.check_output(command)
        subprocess.run(["strip", "--strip-unneeded", str(binary)], check=True)
        if subprocess.check_output(command) != exports:
            raise RuntimeError(f"Stripping changed dynamic symbols in {binary.name}")


def notices() -> Path:
    output = WORK / "notices"
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    for filename in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(ROOT / filename, output / filename)
    shutil.copyfile(ROOT / "docs/SOURCE_OFFER.md", output / "SOURCE_OFFER.md")
    for license_file in sorted((ROOT / "distribution/licenses").iterdir()):
        if license_file.name.startswith("AppImage-") and sys.platform != "linux":
            continue
        shutil.copyfile(license_file, output / license_file.name)
    bootloader = metadata.distribution("pyinstaller")
    for file in bootloader.files or ():
        if file.name == "COPYING.txt" and ".dist-info" in str(file):
            shutil.copyfile(bootloader.locate_file(file), output / "PyInstaller-COPYING.txt")
    components = []
    for name in RUNTIME:
        try:
            dependency = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            if name == "typing-extensions":
                continue
            raise
        copied_license = False
        copied_sbom = False
        for file in dependency.files or ():
            if ".dist-info" not in str(file):
                continue
            license_file = any(part.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
                               for part in file.parts[1:])
            upstream_sbom = "sboms" in file.parts and file.name.endswith(".cdx.json")
            if not (license_file or upstream_sbom):
                continue
            copied_license = copied_license or license_file
            copied_sbom = copied_sbom or upstream_sbom
            target = output / name / Path(*file.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dependency.locate_file(file), target)
        if name in ("PySide6-Essentials", "shiboken6"):
            if not copied_sbom:
                raise RuntimeError(f"Upstream CycloneDX SBOM missing from the {name} wheel")
        elif name == "libtorrent":
            # The pinned libtorrent-COPYING.txt above is the shipped license text.
            pass
        elif not copied_license:
            raise RuntimeError(f"No license file found in the {name} wheel; refusing to build notices")
        component = {
            "type": "library", "name": name, "version": dependency.version,
            "bom-ref": f"pypi:{name.lower()}@{dependency.version}",
            "purl": f"pkg:pypi/{name.lower()}@{dependency.version}",
        }
        expression = spdx_license(dependency)
        if not expression:
            raise RuntimeError(f"No SPDX license expression could be determined for {name}; refusing to build notices")
        component["licenses"] = [{"expression": expression}]
        properties = upstream_sbom_properties(name)
        if properties:
            component["properties"] = properties
        components.append(component)
    application_ref = f"{NAME.lower().replace(' ', '-')}@{VERSION}"
    data = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "metadata": {"component": {
            "type": "application", "name": NAME, "version": VERSION, "bom-ref": application_ref,
        }},
        "components": components,
        "dependencies": [{
            "ref": application_ref, "dependsOn": [component["bom-ref"] for component in components],
        }],
    }
    (output / "bom.cdx.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return output


def windows_version() -> Path:
    path = WORK / "windows-version.txt"
    version = (*map(int, VERSION.split(".")), 0)
    path.write_text(
        f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={version}, prodvers={version}, mask=0x3f, flags=0,
                    OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', '{NAME}'),
      StringStruct('ProductName', '{NAME}'),
      StringStruct('FileVersion', '{VERSION}'),
      StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""", encoding="utf-8")
    return path


def macos_icon() -> Path:
    iconset = WORK / "Nexus.iconset"
    iconset.mkdir(exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        for suffix, resolution in (("", size), ("@2x", size * 2)):
            subprocess.run(
                ["sips", "-z", str(resolution), str(resolution), str(ROOT / "assets/logo_source.png"),
                 "--out", str(iconset / f"icon_{size}x{size}{suffix}.png")], check=True, stdout=subprocess.DEVNULL)
    icon = WORK / "Nexus.icns"
    subprocess.run(["iconutil", "-c", "icns", "-o", str(icon), str(iconset)], check=True)
    return icon


def windows_build_env(environ) -> dict:
    # Pin OpenSSL collection to the DLLs shipped with the pinned PBS CPython
    # build (OpenSSL 3.5.10). Without this, PyInstaller's PATH fallback can
    # collect libssl/libcrypto from unrelated PATH entries (e.g. the CI
    # runner's MySQL Server bin directory).
    dlls_dir = Path(sys.base_prefix) / "DLLs"
    for name in ("libssl-3-x64.dll", "libcrypto-3-x64.dll"):
        if not (dlls_dir / name).is_file():
            raise SystemExit(f"Missing pinned CPython DLL: {dlls_dir / name}")
    entries = [str(dlls_dir), str(sys.base_prefix)]
    entries += [entry for entry in environ.get("PATH", "").split(os.pathsep)
                if entry and "mysql server" not in entry.casefold()]
    cleaned = {key: value for key, value in environ.items() if key.casefold() != "path"}
    return {**cleaned, "PATH": os.pathsep.join(entries)}


def remove_windows_system_crt(bundle: Path) -> None:
    # Windows 10 and later provide these DLLs. PyInstaller's PATH fallback
    # can otherwise collect app-local copies from unrelated applications.
    for path in bundle.rglob("*"):
        name = path.name.casefold()
        if name.endswith(".dll") and (name == "ucrtbase.dll" or name.startswith(("api-ms-win-", "ext-ms-win-"))):
            if path.is_file():
                path.unlink()


def build() -> None:
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Packaging requires the pinned Python 3.12 build environment.")
    # Fail up front if the wheel is missing or its shared libraries cannot load.
    import libtorrent

    print(f"{platform.system()} {platform.machine()}, libtorrent {libtorrent.version}", flush=True)
    license_dir = notices()
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
        "--noupx", "--name", NAME, "--paths", str(ROOT), "--distpath", str(DIST),
        "--workpath", str(WORK / "work"), "--specpath", str(WORK),
        "--add-data", f"{ROOT / 'assets/logo.png'}:assets",
        "--add-data", f"{license_dir}:notices",
        "--hidden-import", "libtorrent",
    ]
    if sys.platform == "win32":
        command += ["--windowed", "--icon", str(ROOT / "assets/nexus.ico"),
                    "--version-file", str(windows_version())]
    elif sys.platform == "darwin":
        command += ["--windowed", "--icon", str(macos_icon()),
                    "--osx-bundle-identifier", "io.github.byt3sh4d0w.NexusDownloader"]
    command.append(str(ROOT / "distribution/launcher.py"))
    env = windows_build_env(os.environ) if sys.platform == "win32" else None
    subprocess.run(command, cwd=ROOT, check=True, env=env)
    if sys.platform == "win32":
        remove_windows_system_crt(DIST / NAME)
    if sys.platform == "linux":
        strip_linux_symbols()
    if sys.platform == "darwin":
        app = DIST / f"{NAME}.app"
        info_path = app / "Contents/Info.plist"
        info = plistlib.loads(info_path.read_bytes())
        info.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION, LSMinimumSystemVersion="15.0")
        info_path.write_bytes(plistlib.dumps(info))
        subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True)
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)


if __name__ == "__main__":
    build()
