"""Build the same PyInstaller onedir application on each target host."""
import importlib.metadata as metadata
import json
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
    for license_file in (ROOT / "distribution/licenses").iterdir():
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
        licenses = [file for file in dependency.files or ()
                    if ".dist-info" in str(file) and
                    any(part.upper().startswith(("LICENSE", "COPYING", "NOTICE")) for part in file.parts[1:])]
        for file in licenses:
            target = output / name / Path(*file.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dependency.locate_file(file), target)
        components.append({
            "type": "library", "name": name, "version": dependency.version,
            "purl": f"pkg:pypi/{name.lower()}@{dependency.version}",
        })
    data = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "metadata": {"component": {"type": "application", "name": NAME, "version": VERSION}},
        "components": components,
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
    subprocess.run(command, cwd=ROOT, check=True)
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
