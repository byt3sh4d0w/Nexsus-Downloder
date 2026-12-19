"""Checks for packaging metadata and license/SBOM inputs."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "distribution"))

import build as distribution_build  # noqa: E402
import inventory as distribution_inventory  # noqa: E402


class FakeMetadata:
    def __init__(self, values=None, classifiers=()):
        self.values = values or {}
        self.classifiers = list(classifiers)

    def get(self, key):
        return self.values.get(key)

    def get_all(self, key):
        return self.classifiers if key == "Classifier" else None


class FakeDistribution:
    def __init__(self, metadata):
        self.metadata = metadata


class SpdxMetadataTests(unittest.TestCase):
    def test_prefers_pep639_expression(self):
        dependency = FakeDistribution(FakeMetadata({
            "License-Expression": "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only",
        }))
        self.assertEqual(distribution_build.spdx_license(dependency),
                         "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only")

    def test_bare_bsd_license_is_ambiguous(self):
        dependency = FakeDistribution(FakeMetadata({"License": "BSD"}))
        self.assertIsNone(distribution_build.spdx_license(dependency))

    def test_invalid_license_expression_fails_closed_to_declared(self):
        dependency = FakeDistribution(FakeMetadata({
            "License-Expression": "BSD", "License": "MIT"}))
        self.assertEqual(distribution_build.spdx_license(dependency), "MIT")

    def test_libtorrent_override_requires_bare_bsd_declaration(self):
        dependency = FakeDistribution(FakeMetadata({"Name": "libtorrent", "License": "MIT"}))
        self.assertEqual(distribution_build.spdx_license(dependency), "MIT")

    def test_libtorrent_bare_bsd_uses_pinned_copying_text(self):
        dependency = FakeDistribution(FakeMetadata({"Name": "libtorrent", "License": "BSD"}))
        self.assertEqual(distribution_build.spdx_license(dependency), "BSD-3-Clause")

    def test_unrecognized_declared_license_fails_closed(self):
        dependency = FakeDistribution(FakeMetadata({"License": "Some Proprietary License"}))
        self.assertIsNone(distribution_build.spdx_license(dependency))

    def test_bsd_classifier_is_ambiguous(self):
        dependency = FakeDistribution(FakeMetadata(
            {}, ["License :: OSI Approved :: BSD License"]))
        self.assertIsNone(distribution_build.spdx_license(dependency))

    def test_falls_back_to_license_classifier(self):
        dependency = FakeDistribution(FakeMetadata(
            {}, ["License :: OSI Approved :: MIT License"]))
        self.assertEqual(distribution_build.spdx_license(dependency), "MIT")

    def test_missing_license_returns_none(self):
        self.assertIsNone(distribution_build.spdx_license(FakeDistribution(FakeMetadata())))


class UpstreamSbomAnnotationTests(unittest.TestCase):
    def test_darwin_qt_components_are_annotated(self):
        from unittest import mock
        with mock.patch.object(distribution_build.sys, "platform", "darwin"):
            properties = distribution_build.upstream_sbom_properties("PySide6-Essentials")
        self.assertIsNotNone(properties)
        names = {prop["name"] for prop in properties}
        self.assertEqual(names, {"nexus:upstream-sbom-build-label", "nexus:target"})

    def test_non_darwin_and_other_components_are_not_annotated(self):
        from unittest import mock
        with mock.patch.object(distribution_build.sys, "platform", "darwin"):
            self.assertIsNone(distribution_build.upstream_sbom_properties("httpx"))
        with mock.patch.object(distribution_build.sys, "platform", "linux"):
            self.assertIsNone(distribution_build.upstream_sbom_properties("PySide6-Essentials"))


class WindowsBuildEnvTests(unittest.TestCase):
    def test_missing_pinned_openssl_dlls_fail(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(distribution_build.sys, "base_prefix", tmp):
                with self.assertRaises(SystemExit):
                    distribution_build.windows_build_env({"PATH": "C:\\Windows"})

    def test_openssl_dlls_are_pinned_first_and_mysql_removed(self):
        import tempfile
        from pathlib import Path as _P
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            dlls = _P(tmp) / "DLLs"
            dlls.mkdir()
            for name in ("libssl-3-x64.dll", "libcrypto-3-x64.dll"):
                (dlls / name).touch()
            sep = distribution_build.os.pathsep
            environ = {"PATH": sep.join(["/opt/mysql server/bin", "/Windows/System32"]),
                       "OTHER": "x"}
            with mock.patch.object(distribution_build.sys, "base_prefix", tmp):
                env = distribution_build.windows_build_env(environ)
            entries = env["PATH"].split(distribution_build.os.pathsep)
            self.assertEqual(entries[0], str(dlls))
            self.assertEqual(entries[1], tmp)
            self.assertIn("/Windows/System32", entries)
            self.assertFalse(any("mysql" in e.casefold() for e in entries))
            self.assertEqual(env["OTHER"], "x")

    def test_case_variant_path_keys_are_dropped(self):
        import tempfile
        from pathlib import Path as _P
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            dlls = _P(tmp) / "DLLs"
            dlls.mkdir()
            for name in ("libssl-3-x64.dll", "libcrypto-3-x64.dll"):
                (dlls / name).touch()
            environ = {"Path": "/opt/mysql server/bin", "PATH": "/opt/mysql server/bin"}
            with mock.patch.object(distribution_build.sys, "base_prefix", tmp):
                env = distribution_build.windows_build_env(environ)
            self.assertEqual([k for k in env if k.casefold() == "path"], ["PATH"])
            self.assertNotIn("mysql", env["PATH"].casefold())


class WheelFileLicenseTests(unittest.TestCase):
    def test_separate_python_native_libraries_use_upstream_licenses(self):
        for filename, license_id in (
            ("libffi-8.dll", "MIT"),
            ("sqlite3.dll", "LicenseRef-SQLite-Public-Domain"),
            ("libncursesw.so.6", "X11"),
        ):
            with self.subTest(filename=filename):
                self.assertEqual(distribution_inventory.python_runtime_license(filename), license_id)

    def test_python_runtime_openssl_files_use_apache_license(self):
        self.assertEqual(distribution_inventory.python_runtime_license("libssl-3-x64.dll"), "Apache-2.0")
        self.assertEqual(distribution_inventory.python_runtime_license("libcrypto-3-x64.dll"), "Apache-2.0")
        self.assertEqual(distribution_inventory.python_runtime_license("_ssl.pyd"), "PSF-2.0")
        self.assertEqual(distribution_inventory.python_runtime_license("python312.dll"), "PSF-2.0")

    def test_wheel_bundled_openssl_files_use_apache_license(self):
        licenses = {"libtorrent": "BSD-3-Clause"}
        self.assertEqual(
            distribution_inventory.wheel_file_license("libtorrent", "libssl.4.dylib", licenses),
            "Apache-2.0")
        self.assertEqual(
            distribution_inventory.wheel_file_license("libtorrent", "libtorrent.abi3.so", licenses),
            "BSD-3-Clause")


class PlatformRuntimeTests(unittest.TestCase):
    def test_frozen_windows_bundle_uses_system_crt_and_keeps_vc_runtime(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            nested = root / "_internal" / "PySide6"
            nested.mkdir(parents=True)
            system_files = [root / "UCRTBASE.DLL", nested / "api-ms-win-crt-heap-l1-1-0.dll",
                            nested / "ext-ms-win-example.dll"]
            app_files = [nested / "VCRUNTIME140.dll", nested / "Qt6Core.dll",
                         root / "libssl-3-x64.dll", root / "api-ms-win-license.txt"]
            for path in system_files + app_files:
                path.touch()
            distribution_build.remove_windows_system_crt(root)
            self.assertTrue(all(not path.exists() for path in system_files))
            self.assertTrue(all(path.is_file() for path in app_files))

    def test_windows_api_set_and_ucrt_are_identified(self):
        for name in ("api-ms-win-crt-runtime-l1-1-0.dll", "ucrtbase.dll", "VCRUNTIME140.dll"):
            component = distribution_inventory.platform_runtime(name)
            self.assertIsNotNone(component, name)
            self.assertIn("Microsoft", component["license"])
        self.assertNotIn("Microsoft", distribution_inventory.platform_runtime("Qt6Core.dll") or "")

    def test_platform_runtime_is_not_identified_for_other_libraries(self):
        self.assertIsNone(distribution_inventory.platform_runtime("libssl-3-x64.dll"))

    def test_platform_wrap_preserves_unresolved_source_path(self):
        component = distribution_inventory.platform_runtime("api-ms-win-crt-utility-l1-1-0.dll")
        source = Path(r"C:\Windows\system32\api-ms-win-crt-utility-l1-1-0.dll")
        wrapped = distribution_inventory.wrap_platform_runtime(
            {"kind": "toolchain-or-unresolved"}, component, source)
        self.assertEqual(wrapped["kind"], "platform-runtime")
        self.assertEqual(wrapped["bundled_by"]["source_path"], str(source))

    def test_platform_wrap_keeps_wheel_provenance(self):
        component = distribution_inventory.platform_runtime("VCRUNTIME140.dll")
        resolution = {"kind": "wheel", "package": "PySide6-Essentials", "version": "6.12.1"}
        wrapped = distribution_inventory.wrap_platform_runtime(resolution, component, Path("VCRUNTIME140.dll"))
        self.assertEqual(wrapped["bundled_by"], resolution)


class PackagingNoticeInputTests(unittest.TestCase):
    def test_runtime_packages_are_pinned_with_hashes(self):
        text = (ROOT / "distribution/requirements-build.txt").read_text(encoding="utf-8")
        requirements = []
        for raw in text.splitlines():
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if raw[0].isspace() and requirements:
                requirements[-1] += " " + stripped
            else:
                requirements.append(stripped)
        lowered = " ".join(requirements).lower()
        for name in distribution_build.RUNTIME:
            self.assertIn(f"{name.lower()}==", lowered, name)
        for requirement in requirements:
            self.assertIn("==", requirement)
            self.assertIn("--hash=sha256:", requirement)

    def test_notices_document_lists_runtime_packages(self):
        text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for name in distribution_build.RUNTIME:
            self.assertIn(name, text)

    def test_required_license_texts_are_present(self):
        required = {
            "LGPL-3.0-only.txt",
            "GPL-3.0-only.txt",
            "Python-LICENSE.txt",
            "libtorrent-COPYING.txt",
            "Qt-open-source.md",
            "AppImage-runtime-LICENSE.txt",
            "AppImage-runtime-third-party-LICENSE.txt",
        }
        present = {path.name for path in (ROOT / "distribution/licenses").iterdir() if path.is_file()}
        self.assertTrue(required <= present, sorted(required - present))

    def test_source_offer_lists_verified_archive_hashes(self):
        text = (ROOT / "docs/SOURCE_OFFER.md").read_text(encoding="utf-8")
        for digest in (
            "cedb7a6dd4aec5d1c9d03df46028a523c9a274869528a6f3041667f47d14966f",
            "70589cfd5e1cff7ccd6ac91c86c01be340b227285c5e200baa284e401eea2ca0",
            "dd6cebedcbddde9c82f89b011e8e1d40b6e43868",
        ):
            self.assertIn(digest, text)


if __name__ == "__main__":
    unittest.main()
