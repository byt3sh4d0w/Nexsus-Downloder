# Qt and PySide6

This application uses Qt and PySide6 Essentials 6.12.1 under the GNU Lesser General Public
License version 3 (LGPL-3.0-only), the license option selected from the upstream
`LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` expression. The accompanying files contain
the LGPL-3.0 and GPL-3.0 texts. Qt and PySide6 copyright belongs to The Qt Company and
their respective contributors.

The package keeps the Qt shared libraries and plugins as separate dynamic files under
`_internal/PySide6` (Windows and Linux), `usr/lib/nexus-downloader/_internal/PySide6`
(extracted AppImage) or `Contents/Frameworks` (macOS). The upstream Qt and PySide6
CycloneDX SBOMs collected from the wheels are included under
`notices/PySide6-Essentials/sboms` and `notices/shiboken6/sboms`.

Upstream references:

- Qt 6.12.1 source and release archives — https://download.qt.io/official_releases/qt/6.12/6.12.1/
- Qt module and third-party license information — https://doc.qt.io/qt-6.12/licensing.html
- Qt for Python source — https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1
- PySide6 Essentials wheel metadata — https://pypi.org/project/PySide6-Essentials/6.12.1/
- Qt LGPL open-source obligations — https://www.qt.io/development/open-source-lgpl-obligations
- libtorrent 2.1.3 source and notices — https://github.com/arvidn/libtorrent/tree/v2.1.3

## Replacing Qt libraries

Use an unpacked portable directory, an extracted AppImage, or a copied macOS app bundle.
Replace the relevant Qt shared libraries and plugins with builds compatible with
the pinned Qt 6.12.1 ABI and package architecture. Keep the original filenames and
dynamic link dependencies so the application continues to load the replacements.

- **Windows portable/installed:** replace files in `_internal/PySide6` (and matching
  `_internal/PySide6/plugins` files). The installer also copies the portable tree.
- **Linux AppImage:** extract with `./Nexus-Downloader-v10.7.0-Linux-x86_64.AppImage --appimage-extract`,
  replace the files under
  `squashfs-root/usr/lib/nexus-downloader/_internal/PySide6`, and run the extracted
  tree (`squashfs-root/AppRun`) or a repacked AppImage built with the pinned
  `appimagetool`/`runtime-x86_64`. Note `APPIMAGE_EXTRACT_AND_RUN=1` runs the embedded
  tree, so it does not prove a modified extracted tree works. The Arch package installs
  the same replaceable tree under `/usr/lib/nexus-downloader`.
- **macOS:** copy the app bundle, replace matching files under `Contents/Frameworks`, then
  re-sign each changed nested framework or library, then sign the enclosing copy with
  `codesign --force --sign - "Nexus Downloader.app"` for local testing. Check the result
  with `codesign --verify --deep --strict "Nexus Downloader.app"`.

The application source and packaging scripts are available in the Nexus Downloader
repository, so users can also rebuild against a modified Qt. Source references
and verification status are documented in `SOURCE_OFFER.md` (included in
the notices archive). The exact build configuration and patch set of the upstream
Qt/PySide6 wheels still requires corresponding-source verification before public binary
distribution; see `docs/PACKAGING.md`.
