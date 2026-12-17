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


class PlatformRuntimeTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
