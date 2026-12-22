"""SettingsDialog regressions (N108-06): folder-error routing, paint_palette icon,
Appearance swatch labels/focus, and large-font layout at the minimum window size."""
import os, sys, tempfile, unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import _isolate  # noqa: F401,E402  (keeps tests out of the real ~/NexusDownloader; must stay first)
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from gui import theme
from gui.icons import icon
from gui.settings_dialog import PAGES, SettingsDialog


def app():
    return QApplication.instance() or QApplication([])


def page_row(name):
    return [n for n, _ in PAGES].index(name)


class FakeParent(QWidget):
    """Minimal stand-in for MainWindow: records apply_settings instead of touching real settings."""

    def __init__(self):
        super().__init__()
        self.net = None
        self.net_rows = {}
        self.applied = None

    def apply_settings(self, settings, interfaces=None):
        self.applied = (dict(settings), interfaces)


def opaque_count(ic):
    """Painted pixels: offscreen Qt renders transparency opaquely, so count pixels
    differing from the (untouched) corner instead of trusting the alpha channel."""
    img = QImage(64, 64, QImage.Format.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    ic.paint(p, QRect(0, 0, 64, 64))
    p.end()
    bg = img.pixel(0, 0)
    return sum(1 for y in range(img.height()) for x in range(img.width()) if img.pixel(x, y) != bg)


class SettingsRouting(unittest.TestCase):
    def setUp(self):
        app()
        self.parent = FakeParent()
        self.settings = {"download_dir": "", "torrent_dir": "", "theme": "dark", "accent": "orange"}

    def dialog(self):
        return SettingsDialog(dict(self.settings), self.parent)

    def invalid_dir(self, tmp):
        blocker = Path(tmp) / "blocker"
        blocker.write_text("x")
        return str(blocker / "sub")          # mkdir() under a regular file always fails

    def test_invalid_default_folder_routes_to_general_and_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.dialog()
            d.dl_dir.edit.setText(self.invalid_dir(tmp))
            d.torrent_dir.edit.setText("")
            d.accept_settings()
            self.assertEqual(d.nav.currentRow(), page_row("General"))
            self.assertEqual(d.stack.currentIndex(), page_row("General"))
            self.assertIn("Default download folder", d.error.text())
            self.assertIsNone(self.parent.applied, "nothing is applied/saved on a folder error")
            self.assertEqual(d.settings["download_dir"], "")

    def test_invalid_torrent_folder_routes_to_torrents_and_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.dialog()
            d.dl_dir.edit.setText(tmp)                       # valid: exists and is writable
            d.torrent_dir.edit.setText(self.invalid_dir(tmp))
            d.accept_settings()
            self.assertEqual(d.nav.currentRow(), page_row("Torrents"),
                             "Torrent folder errors belong to Torrents, not Network")
            self.assertEqual(d.stack.currentIndex(), page_row("Torrents"))
            self.assertIn("Torrent download folder", d.error.text())
            self.assertIsNone(self.parent.applied, "nothing is applied/saved on a folder error")
            self.assertEqual(d.settings["torrent_dir"], "")

    def test_valid_folders_still_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.dialog()
            d.dl_dir.edit.setText(tmp)
            d.torrent_dir.edit.setText("")
            d.accept_settings()
            self.assertIsNotNone(self.parent.applied)
            self.assertEqual(self.parent.applied[0]["download_dir"], str(Path(tmp)))
            self.assertEqual(self.parent.applied[0]["torrent_dir"], "")


class PaintPaletteIcon(unittest.TestCase):
    def setUp(self):
        app()

    def test_paint_palette_is_a_real_glyph_not_the_unknown_dot(self):
        real = icon("paint_palette", theme.MUTED)
        unknown = icon("definitely_unknown_xyz", theme.MUTED)
        self.assertNotEqual(real.pixmap(64, 64).toImage(), unknown.pixmap(64, 64).toImage())
        self.assertGreater(opaque_count(real), opaque_count(unknown))

    def test_appearance_nav_entry_uses_paint_palette(self):
        parent = FakeParent()
        d = SettingsDialog({"theme": "dark", "accent": "orange"}, parent)
        item = d.nav.item(page_row("Appearance"))
        self.assertGreater(opaque_count(item.icon()), opaque_count(icon("definitely_unknown_xyz", theme.MUTED)))


class AppearanceSwatches(unittest.TestCase):
    def setUp(self):
        app()
        self.parent = FakeParent()      # kept alive: Qt deletes the dialog with its parent
        self.dlg = SettingsDialog({"theme": "dark", "accent": "orange"}, self.parent)
        self.addCleanup(self.dlg.close)

    def test_accessible_names_preserved_and_not_duplicated_on_labels(self):
        names = [b.accessibleName() for b in self.dlg.accent_buttons.values()]
        self.assertEqual(sorted(names), sorted(f"{n} accent" for n in theme.ACCENT_PRESETS))
        self.assertEqual(len(set(names)), len(names))
        for name, b in self.dlg.accent_buttons.items():
            with self.subTest(accent=name):
                labels = [l for l in self.dlg.findChildren(QLabel) if l.text() == name.capitalize()]
                self.assertEqual(len(labels), 1)
                self.assertIs(labels[0].buddy(), b, "the visible label is the button's buddy")
                self.assertNotEqual(labels[0].accessibleName(), b.accessibleName(),
                                    "label must not duplicate the button's accessible name")
                self.assertNotEqual(b.focusPolicy(), Qt.FocusPolicy.NoFocus, "swatch stays keyboard-focusable")

    def test_focus_shows_a_ring_despite_inline_border(self):
        # Offscreen Qt changes focusWidget without delivering FocusIn, so deliver the
        # event a real platform sends; the handler under test is the dialog's.
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QFocusEvent
        for name, b in self.dlg.accent_buttons.items():
            with self.subTest(accent=name):
                color = theme.TEXT if b.isChecked() else theme.ACCENT
                app().sendEvent(b, QFocusEvent(QEvent.Type.FocusIn))
                self.assertIn(f"border: 3px solid {color}", b.styleSheet())
                app().sendEvent(b, QFocusEvent(QEvent.Type.FocusOut))
                self.assertNotIn("border: 3px solid", b.styleSheet())

    def test_checked_and_unchecked_swatches_keep_distinct_focused_rings(self):
        self.addCleanup(theme.apply_appearance_from_settings, theme.appearance_state())
        self.dlg.nav.setCurrentRow(page_row("Appearance"))
        self.dlg.show()
        self.dlg.activateWindow()
        checked = self.dlg.accent_buttons["orange"]
        unchecked = self.dlg.accent_buttons["blue"]

        def focused_state(button):
            button.setFocus()
            app().processEvents()
            self.assertTrue(button.hasFocus())
            image = button.grab().toImage()
            return button.styleSheet(), image.pixelColor(round(image.devicePixelRatio()), image.height() // 2)

        for scheme in ("dark", "light"):
            with self.subTest(scheme=scheme):
                theme.apply_appearance_from_settings({"theme": scheme, "accent": "orange"})
                self.dlg._select_accent("orange")
                checked_style, checked_pixel = focused_state(checked)
                self.assertTrue(checked.isChecked())
                unchecked_style, unchecked_pixel = focused_state(unchecked)
                self.assertFalse(unchecked.isChecked())
                self.assertIn(f"border: 3px solid {theme.TEXT}", checked_style)
                self.assertIn(f"border: 3px solid {theme.ACCENT}", unchecked_style)
                self.assertEqual(checked_pixel, QColor(theme.TEXT))
                self.assertEqual(unchecked_pixel, QColor(theme.ACCENT))


class LargeFontLayout(unittest.TestCase):
    def test_minimum_size_grows_with_large_fonts_so_swatches_do_not_overlap(self):
        a = app()
        self.parent = FakeParent()      # on self: a local would be GC'd before addCleanup(close) runs
        d = SettingsDialog({"download_dir": "", "torrent_dir": "", "theme": "dark", "accent": "orange"}, self.parent)
        self.addCleanup(d.close)
        # Simulate a large-font user on every widget (explicit fonts beat any app stylesheet).
        big = QFont(); big.setPointSize(20)
        d.setFont(big)
        for w in d.findChildren(QWidget):
            w.setFont(big)
        a.processEvents(); a.processEvents()
        d.show()
        d.resize(QSize(780, 560))               # the historic floor: Qt must clamp up to the content
        a.processEvents(); a.processEvents()
        self.assertGreater(d.minimumSizeHint().height(), 560, "the fixture must exceed the historic height floor")
        self.assertGreaterEqual(d.height(), d.minimumSizeHint().height() - 1)
        d.nav.setCurrentRow(page_row("Appearance"))
        a.processEvents()
        buttons = list(d.accent_buttons.values())
        for b in buttons:
            with self.subTest(button=b.accessibleName()):
                self.assertGreaterEqual(b.width(), b.minimumSizeHint().width() - 1)
                self.assertGreaterEqual(b.height(), b.minimumSizeHint().height() - 1)
        for i in range(len(buttons)):
            for j in range(i + 1, len(buttons)):
                x = buttons[i].geometry().intersected(buttons[j].geometry())
                self.assertFalse(x.width() > 2 and x.height() > 2,
                                 f"swatches overlap: {buttons[i].accessibleName()} / {buttons[j].accessibleName()}")
        for name, b in d.accent_buttons.items():
            with self.subTest(label=name):
                lbl = next(l for l in d.findChildren(QLabel) if l.text() == name.capitalize())
                self.assertGreaterEqual(lbl.height(), lbl.minimumSizeHint().height() - 1)
                self.assertGreaterEqual(lbl.width(), lbl.minimumSizeHint().width() - 1)


if __name__ == "__main__":
    unittest.main()
