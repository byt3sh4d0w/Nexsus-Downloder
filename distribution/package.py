"""Produce and smoke-test native installers from the frozen tree."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from build import DIST, NAME, ROOT, VERSION, WORK
from inventory import record

ARTIFACTS = DIST / "packages"
BUNDLE = DIST / NAME
PREFIX = f"Nexus-Downloader-v{VERSION}"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(*command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def tls_fixture(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    openssl = shutil.which("openssl")
    if not openssl and sys.platform == "win32":
        git = shutil.which("git")
        if git:
            openssl = str(Path(git).resolve().parents[1] / "usr/bin/openssl.exe")
    if not openssl:
        raise RuntimeError("OpenSSL is required to generate the disposable HTTPS fixture")
    config = folder / "openssl.cnf"
    config.write_text(
        "[req]\nprompt=no\ndistinguished_name=dn\nx509_extensions=tls\n"
        "[dn]\nCN=127.0.0.1\n[tls]\nsubjectAltName=IP:127.0.0.1\n",
        encoding="ascii",
    )
    run(openssl, "req", "-new", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
        "-config", str(config), "-out", str(folder / "cert.pem"), "-keyout", str(folder / "key.pem"),
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)


def smoke(executable: Path, label: str, *, env=None) -> None:
    report = ARTIFACTS / f"{label}-smoke.json"
    report.unlink(missing_ok=True)
    with TemporaryDirectory(prefix="nexus-smoke-tls-") as folder:
        tls_fixture(Path(folder))
        test_env = {**(os.environ if env is None else env), "NEXUS_SMOKE_TLS_DIR": folder}
        run(str(executable), "--packaging-smoke", str(report), timeout=150, env=test_env)
    result = json.loads(report.read_text(encoding="utf-8"))
    if result.get("status") != "passed" or result.get("version") != VERSION or result.get("https_loopback") != "passed":
        raise RuntimeError(result)
    print(label, result, flush=True)


def windows(compiler: Path) -> None:
    executable = BUNDLE / f"{NAME}.exe"
    portable = ARTIFACTS / f"{PREFIX}-Windows-x64-Portable"
    setup = ARTIFACTS / f"{PREFIX}-Windows-x64-Setup.exe"
    shutil.make_archive(str(portable), "zip", DIST, NAME)
    with TemporaryDirectory(prefix="nexus-portable-") as folder:
        shutil.unpack_archive(f"{portable}.zip", folder)
        smoke(Path(folder) / executable.relative_to(DIST), "windows-portable")
    run(str(compiler), f"/DAppVersion={VERSION}", f"/O{ARTIFACTS}", str(ROOT / "distribution/windows.iss"))
    with TemporaryDirectory(prefix="nexus-install-") as folder:
        installed = Path(folder) / NAME
        run(str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
            f"/DIR={installed}", "/NOICONS", timeout=180)
        smoke(installed / executable.name, "windows-installed")
        run(str(installed / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", timeout=180)
        if (installed / executable.name).exists():
            raise RuntimeError("Uninstall left the application executable")


def linux(tool: Path, runtime: Path) -> None:
    staging = WORK / "AppDir"
    if staging.exists():
        shutil.rmtree(staging)
    payload = staging / "usr/lib/nexus-downloader"
    shutil.copytree(BUNDLE, payload, symlinks=True)
    desktop = ROOT / "distribution/nexus-downloader.desktop"
    icon = ROOT / "assets/logo.png"
    for source, relative in (
        (desktop, "nexus-downloader.desktop"),
        (desktop, "usr/share/applications/nexus-downloader.desktop"),
        (icon, "nexus-downloader.png"),
        (icon, "usr/share/icons/hicolor/256x256/apps/nexus-downloader.png"),
        (ROOT / "distribution/AppRun", "AppRun"),
    ):
        dest = staging / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    (staging / "AppRun").chmod(0o755)
    (staging / ".DirIcon").symlink_to("nexus-downloader.png")
    appimage = ARTIFACTS / f"{PREFIX}-Linux-x86_64.AppImage"
    env = {**os.environ, "APPIMAGE_EXTRACT_AND_RUN": "1", "ARCH": "x86_64"}
    run(str(tool), "--runtime-file", str(runtime), "--comp", "zstd",
        "--mksquashfs-opt=-Xcompression-level", "--mksquashfs-opt=19",
        "--mksquashfs-opt=-b", "--mksquashfs-opt=256K", str(staging), str(appimage), env=env, timeout=300)
    smoke(appimage, "linux-appimage", env=env)

    arch = WORK / "arch"
    arch.mkdir(exist_ok=True)
    tarball = Path(shutil.make_archive(str(arch / "nexus-bundle"), "gztar", staging, "usr"))
    recipe = (ROOT / "distribution/PKGBUILD").read_text(encoding="utf-8")
    (arch / "PKGBUILD").write_text(recipe.replace("@BUNDLE_SHA256@", digest(tarball)), encoding="utf-8")

    highest = (0, 0)
    for path in BUNDLE.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as stream:
            if stream.read(4) != b"\x7fELF":
                continue
        result = run("readelf", "--version-info", str(path), capture_output=True, text=True)
        needs = result.stdout.partition("Version needs section")[2]
        for major, minor in re.findall(r"Name: GLIBC_(\d+)\.(\d+)", needs):
            highest = max(highest, (int(major), int(minor)))
    evidence = {"highest_bundled_ELF_glibc_requirement": ".".join(map(str, highest))}
    (ARTIFACTS / "linux-elf-compatibility.json").write_text(json.dumps(evidence) + "\n", encoding="utf-8")
    print(evidence, flush=True)


def macos() -> None:
    arch = platform.machine()
    app = DIST / f"{NAME}.app"
    image = ARTIFACTS / f"{PREFIX}-macOS-{arch}.dmg"
    with TemporaryDirectory(prefix="nexus-dmg-") as folder:
        staging = Path(folder) / "image"
        staging.mkdir()
        run("ditto", str(app), str(staging / app.name))
        (staging / "Applications").symlink_to("/Applications")
        run("hdiutil", "create", "-volname", NAME, "-srcfolder", str(staging), "-format", "UDZO", str(image), timeout=240)
        run("hdiutil", "verify", str(image), timeout=120)
        mount = Path(folder) / "mount"
        mount.mkdir()
        run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", str(mount), str(image), timeout=90)
        try:
            bundle = mount / app.name
            run("codesign", "--verify", "--deep", "--strict", str(bundle))
            executable = bundle / "Contents/MacOS" / NAME
            run("lipo", str(executable), "-verify_arch", arch)
            smoke(executable, f"macos-{arch}")
        finally:
            run("hdiutil", "detach", str(mount), timeout=90)


def checksums() -> None:
    paths = sorted(path for path in ARTIFACTS.iterdir() if path.is_file() and path.name != "SHA256SUMS.txt")
    (ARTIFACTS / "SHA256SUMS.txt").write_text("".join(f"{digest(path)}  {path.name}\n" for path in paths), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inno-setup", type=Path)
    parser.add_argument("--appimagetool", type=Path)
    parser.add_argument("--appimage-runtime", type=Path)
    parser.add_argument("--checksums-only", action="store_true")
    parser.add_argument("--tls-fixture", type=Path)
    args = parser.parse_args()
    if args.tls_fixture:
        tls_fixture(args.tls_fixture.resolve())
        return
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    if not args.checksums_only:
        if sys.platform == "win32":
            if args.inno_setup is None:
                parser.error("--inno-setup is required on Windows")
            windows(args.inno_setup.resolve())
        elif sys.platform == "darwin":
            macos()
        elif sys.platform == "linux":
            if args.appimagetool is None or args.appimage_runtime is None:
                parser.error("--appimagetool and --appimage-runtime are required on Linux")
            linux(args.appimagetool.resolve(), args.appimage_runtime.resolve())
        else:
            parser.error(f"Unsupported target {sys.platform}")
        record(WORK / "notices")
        shutil.make_archive(str(ARTIFACTS / "licenses-and-sbom"), "zip", WORK, "notices")
    checksums()


if __name__ == "__main__":
    main()
