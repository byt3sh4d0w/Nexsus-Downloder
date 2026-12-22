"""Every page and the main dialogs must keep their buttons usable at the supported window sizes, in both themes:
no squeezed / clipped / overlapping / off-window buttons, and no horizontal scrolling on the page tables at 980 px and wider
(Networks + History at their default font)."""
import os, sys, tempfile, time, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QPainter
from PySide6.QtWidgets import QAbstractButton, QAbstractScrollArea, QApplication, QTableWidget

from core.network_monitor import NetworkInfo
import test_nexus as TN
from gui import main_window as M
from gui.network_table import C_ACT, C_INET, C_IP, C_NET, C_STATE, C_USED

SIZES = [(980, 640), (1024, 768), (1280, 720), (1440, 900), (1920, 1080)]


def button_problems(root, bounds):
    """Every visible button under root: not squeezed below its minimum hint, inside bounds, not cut by a scroll viewport, not overlapping a sibling."""
    out = []; btns = [b for b in root.findChildren(QAbstractButton) if b.isVisible()]
    for b in btns:
        name = b.text() or b.accessibleName() or b.objectName() or b.toolTip() or type(b).__name__
        m = b.minimumSizeHint()
        if b.width() < m.width() - 1 or b.height() < m.height() - 1:
            out.append(f"squeezed '{name}' {b.width()}x{b.height()} < {m.width()}x{m.height()}")
        if not bounds.contains(QRect(b.mapTo(root, QPoint(0, 0)), b.size())):
            out.append(f"outside '{name}'")
        p = b.parentWidget()
        while p is not None and p is not root:
            if isinstance(p, QAbstractScrollArea) and p.viewport().isAncestorOf(b):
                if not p.viewport().rect().contains(QRect(b.mapTo(p.viewport(), QPoint(0, 0)), b.size())):
                    out.append(f"clipped by scroll area '{name}'")
                break
            p = p.parentWidget()
    groups = {}
    for b in btns: groups.setdefault(b.parentWidget(), []).append(b)
    for bl in groups.values():
        for i in range(len(bl)):
            for j in range(i + 1, len(bl)):
                x = bl[i].geometry().intersected(bl[j].geometry())
                if x.width() > 2 and x.height() > 2: out.append(f"overlap '{bl[i].text()}' / '{bl[j].text()}'")
    return out


class PageLayouts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.win = TN.get_window(); cls.win.show(); cls.win.net_timer.stop()
        cls.addClassCleanup(cls.win.net_timer.start)
        # Block new scans and deliver the existing worker's queued result before applying fixtures.
        no_scan = mock.patch.object(cls.win, "refresh_networks")
        no_scan.start(); cls.addClassCleanup(no_scan.stop)
        scan = cls.win._last_scan_thread
        if scan is not None:
            scan.join(timeout=15)
            if scan.is_alive():
                raise RuntimeError("Network scan did not stop before the layout fixture was applied")
        TN.APP.processEvents()
        cls.infos = [NetworkInfo("Ethernet 2", "Ethernet 2", "192.168.1.20", 1000, "ONLINE", 14, 0, True, "ACTIVE"),
                     NetworkInfo("Wi-Fi", "Wi-Fi", "192.168.1.21", 300, "ONLINE", 22, 0, True, "ACTIVE"),
                     NetworkInfo("Ethernet 3", "Ethernet 3", "192.168.42.129", 480, "NO INTERNET", None, 0, False, "NO INTERNET")]
        cls.theme = M.theme.appearance_state() if hasattr(M.theme, "appearance_state") else {}

    @classmethod
    def tearDownClass(cls):
        M.apply_theme(QApplication.instance(), {"theme": "dark"}); cls.win.nav_buttons["downloads"].click()

    def sweep(self, theme_name):
        w = self.win; M.apply_theme(QApplication.instance(), {"theme": theme_name}); TN.pump(0.2)
        w.net_rows = {}; w._set_network_status(""); w._apply_network_update(self.infos, True)
        for idx, key in enumerate(w.nav_buttons):
            for W, H in SIZES:
                w.tabs.setCurrentIndex(idx); w.resize(W, H); TN.pump(0.15)
                with self.subTest(theme=theme_name, page=key, size=f"{W}x{H}"):
                    self.assertLessEqual(w.width(), W, "window can shrink to the requested size")
                    problems = button_problems(w.tabs.currentWidget(), w.tabs.currentWidget().rect())
                    for t in w.tabs.currentWidget().findChildren(QTableWidget):
                        if t.isVisible() and t in (w.net_table, w.history_table):
                            hb = t.horizontalScrollBar()
                            problems += [f"{key} table scrolls horizontally by {hb.maximum()} px"] if hb.isVisible() and hb.maximum() > 0 else []
                    self.assertEqual(problems, [])

    def test_combiner_paint_keeps_compact_labels_and_chart_separate(self):
        widget = self.win.combiner
        self.win.nav_buttons["networks"].click()
        self.win.resize(980, 640)
        previous = widget.font()
        self.addCleanup(widget.setFont, previous)
        self.addCleanup(M.apply_theme, TN.APP, M.theme.appearance_state())
        font = widget.font()
        font.setPointSizeF(15)
        widget.setFont(font)
        adapters = [
            {"name": "WideWideWideWireless Adapter", "rate": 7.25e9, "state": "ACTIVE"},
            {"name": "Disconnected Adapter", "rate": None, "state": "DISCONNECTED"},
            {"name": "Disabled Adapter", "rate": None, "state": "DISABLED", "enabled": False},
            {"name": "Unmeasured Adapter", "rate": None},
        ]
        text_rects, charts = [], []

        class RecordingPainter(QPainter):
            def drawText(self, *args):
                metrics = self.fontMetrics()
                if isinstance(args[0], QRect):
                    rect, flags, text = args
                    bounds = metrics.boundingRect(rect, flags, text)
                else:
                    x, y, text = args
                    bounds = metrics.boundingRect(text).translated(x, y)
                text_rects.append((text, bounds))
                super().drawText(*args)

            def drawRoundedRect(self, *args):
                if self.brush().color() == QColor(M.theme.BG):
                    charts.append(QRect(*args[:4]) if isinstance(args[0], int) else args[0].toRect())
                super().drawRoundedRect(*args)

        for scheme in ("dark", "light"):
            with self.subTest(scheme=scheme):
                M.apply_theme(TN.APP, {"theme": scheme, "reduced_motion": True})
                TN.APP.processEvents()
                widget.update_metrics(adapters, 9.25e9, torrent_rate=1.75e9, unattributed=2e9)
                text_rects.clear()
                charts.clear()
                with mock.patch.object(M.theme, "QPainter", RecordingPainter):
                    image = widget.grab()
                self.assertFalse(image.isNull())
                for index, (text, bounds) in enumerate(text_rects):
                    self.assertTrue(widget.rect().contains(bounds), (text, bounds))
                    for other, other_bounds in text_rects[index + 1:]:
                        self.assertFalse(bounds.intersects(other_bounds), (text, other))
                    for chart in charts:
                        self.assertFalse(bounds.intersects(chart), (text, chart))
                self.assertGreaterEqual(len(text_rects), 12)
                shown = [text for text, _ in text_rects]
                for label in ("9.25 GB/s", "Torrents: 1.75 GB/s (not included)", "Unattributed HTTP: 2.00 GB/s",
                              "Disabled", "Disconnected", "—"):
                    self.assertIn(label, shown)
                self.assertIn(adapters[0]["name"], widget.accessibleDescription())
                narrow = M.theme.NetworkCombiner()
                narrow.resize(460, 210)
                narrow.update_metrics(adapters, 9.25e9, torrent_rate=1.75e9, unattributed=2e9)
                charts.clear()
                with mock.patch.object(M.theme, "QPainter", RecordingPainter):
                    narrow.grab()
                self.assertEqual(charts, [], "a narrow combiner must give the readout precedence over the chart")

    def test_combiner_elided_adapter_name_never_overlaps_rate_across_fonts_and_sizes(self):
        adapters = [
            {"name": "WideWideWideWireless Adapter With Long Label", "rate": 7.25e9, "state": "ACTIVE"},
            {"name": "Disconnected Adapter", "rate": None, "state": "DISCONNECTED"},
            {"name": "Disabled Adapter", "rate": None, "state": "DISABLED", "enabled": False},
            {"name": "Unmeasured Adapter", "rate": None},
        ]
        installed = set(QFontDatabase.families())
        families = [None, *[f for f in ("DejaVu Sans", "Liberation Sans", "Noto Sans") if f in installed]]
        text_rects = []

        class RecordingPainter(QPainter):
            def drawText(self, *args):
                metrics = self.fontMetrics()
                if isinstance(args[0], QRect):
                    rect, flags, text = args
                    bounds = metrics.boundingRect(rect, flags, text)
                else:
                    x, y, text = args
                    bounds = metrics.boundingRect(text).translated(x, y)
                text_rects.append((text, bounds))
                super().drawText(*args)

        widget = M.theme.NetworkCombiner()
        widget.resize(708, 210)
        M.apply_theme(TN.APP, {"theme": "dark", "reduced_motion": True})
        self.addCleanup(M.apply_theme, TN.APP, M.theme.appearance_state())
        widget.update_metrics(adapters, 9.25e9, torrent_rate=1.75e9, unattributed=2e9)

        for family in families:
            for pt in (10, 15, 18, 22):
                with self.subTest(family=family or "default", pt=pt):
                    font = widget.font()
                    if family:
                        font.setFamily(family)
                    font.setPointSizeF(pt)
                    widget.setFont(font)
                    text_rects.clear()
                    with mock.patch.object(M.theme, "QPainter", RecordingPainter):
                        image = widget.grab()
                    self.assertFalse(image.isNull())
                    for index, (text, bounds) in enumerate(text_rects):
                        self.assertTrue(widget.rect().contains(bounds), (text, bounds))
                        for other, other_bounds in text_rects[index + 1:]:
                            self.assertFalse(bounds.intersects(other_bounds), (text, other, bounds, other_bounds))
                    shown = [text for text, _ in text_rects]
                    self.assertTrue(any(t.endswith("…") for t in shown), shown)
                    self.assertIn("9.25 GB/s", shown)
                    self.assertIn("Torrents: 1.75 GB/s (not included)", shown)
                    self.assertIn("Unattributed HTTP: 2.00 GB/s", shown)

        # Simulate a wider platform font where readout fits only if center_x shifts left.
        wide_font = widget.font()
        wide_font.setPointSizeF(15)
        wide_font.setLetterSpacing(wide_font.SpacingType.AbsoluteSpacing, 3.0)
        widget.setFont(wide_font)
        detail_font = QFont(wide_font); detail_font.setPointSize(9); detail_font.setBold(False)
        title_font = QFont(detail_font); title_font.setPointSize(10)
        rate_font = QFont(detail_font); rate_font.setPointSize(22); rate_font.setBold(True)
        readout_needed = max(
            QFontMetrics(title_font).horizontalAdvance("HTTP DOWNLOAD THROUGHPUT"),
            QFontMetrics(rate_font).horizontalAdvance("9.25 GB/s"),
            QFontMetrics(detail_font).horizontalAdvance("Torrents: 1.75 GB/s (not included)"),
            QFontMetrics(detail_font).horizontalAdvance("Unattributed HTTP: 2.00 GB/s"),
        )
        # Ensure the widget can fit the readout beside the minimum left column + node (276 px).
        widget.resize(max(708, readout_needed + 276), 210)
        text_rects.clear()
        with mock.patch.object(M.theme, "QPainter", RecordingPainter):
            widget.grab()
        shown = [text for text, _ in text_rects]
        for label in ("HTTP DOWNLOAD THROUGHPUT", "9.25 GB/s",
                      "Torrents: 1.75 GB/s (not included)", "Unattributed HTTP: 2.00 GB/s"):
            self.assertIn(label, shown)
        for index, (text, bounds) in enumerate(text_rects):
            self.assertTrue(widget.rect().contains(bounds), (text, bounds))
            for other, other_bounds in text_rects[index + 1:]:
                self.assertFalse(bounds.intersects(other_bounds), (text, other, bounds, other_bounds))

    def test_all_pages_all_sizes_dark(self):
        self.sweep("dark")

    def test_all_pages_all_sizes_light(self):
        self.sweep("light")

    def test_networks_page_keeps_key_columns_and_all_action_buttons_at_980(self):
        w = self.win; w.nav_buttons["networks"].click(); w.resize(980, 640); w._set_network_status(""); w._apply_network_update(self.infos, True); TN.pump(0.3)
        t = w.net_table; self.assertEqual(t.horizontalScrollBar().maximum(), 0)
        self.assertEqual(t.rowCount(), len(self.infos))
        for col in (0, 1, 3, 7, 8, 6): self.assertFalse(t.isColumnHidden(col), f"column {col} stays visible (Used is shrunk, not removed)")
        self.assertLess(t.columnWidth(6), 140, "the low-priority Used column is the one that gives way")
        for r in range(t.rowCount()):
            action_cell = t.cellWidget(r, 8)
            self.assertIsNotNone(action_cell, f"missing action cell for {t.item(r, 0).text()}")
            b = action_cell.findChild(QAbstractButton)
            self.assertIsNotNone(b)
            self.assertGreaterEqual(b.width(), b.sizeHint().width()); self.assertTrue(t.viewport().rect().contains(QRect(b.mapTo(t.viewport(), QPoint(0, 0)), b.size())))

    def test_network_badges_and_buttons_fit_and_survive_refresh_and_window_states(self):
        w = self.win
        w.nav_buttons["networks"].click()
        self.addCleanup(w.showNormal)
        w.resize(1920, 1080)
        rows = [NetworkInfo("A very long wireless adapter label", "wlan3", "192.168.100.250", 300, "UNVERIFIED"),
                NetworkInfo("USB tether", "usb0", "192.168.42.129", enabled=False, state="DISABLED", internet="DISABLED")]
        w._apply_network_update(rows, True)
        TN.pump(0.15)
        table = w.net_table
        self.assertLess(table.columnWidth(0), table.viewport().width() // 3)
        self.assertFalse(any(table.isColumnHidden(c) for c in range(9)))
        for col, text in ((1, "192.168.100.250"), (2, "1000 Mbps"), (5, "999.9 MB/s")):
            self.assertGreaterEqual(table.columnWidth(col), table.fontMetrics().horizontalAdvance(text) + 24)
        badge = table.cellWidget(0, 3)
        action = table.cellWidget(1, 8).findChild(QAbstractButton)
        self.assertEqual(action.text(), "Enable")
        before = [table.columnWidth(c) for c in range(9)]
        rows[0].speed_bps = 123_456_789
        w._apply_network_update(rows, False)
        TN.pump(0.1)
        self.assertEqual(before, [table.columnWidth(c) for c in range(9)])
        self.assertIs(table.cellWidget(0, 3), badge)
        self.assertIs(table.cellWidget(1, 8).findChild(QAbstractButton), action)
        self.assertIn("unverified", badge.toolTip())
        self.assertIn("192.168.100.250", table.item(0, 0).toolTip())
        for show in (w.showMaximized, w.showMinimized, w.showNormal, w.showFullScreen, w.showNormal):
            show()
            TN.pump(0.1)
            if w.isMinimized():
                continue
            for r in range(table.rowCount()):
                for c in (3, 7):
                    status = table.cellWidget(r, c)
                    caption, compact = status.display_text()
                    self.assertTrue(caption.strip("…"), "status has a readable caption at the current size")
                    self.assertTrue(status.toolTip(), "status retains its complete explanation")
                    if not compact:
                        self.assertGreaterEqual(status.width(), status.sizeHint().width())
                    self.assertGreaterEqual(status.height(), status.sizeHint().height())
            self.assertGreaterEqual(action.width(), action.sizeHint().width())
        original_limits = table.minimumWidth(), table.maximumWidth()
        try:
            table.setFixedWidth(360)
            TN.pump(0.15)
            self.assertGreater(table.horizontalScrollBar().maximum(), 0)
            self.assertFalse(any(table.isColumnHidden(c) for c in range(9)))
            table.horizontalScrollBar().setValue(table.horizontalScrollBar().maximum())
            TN.pump(0.1)
            self.assertTrue(table.viewport().rect().contains(QRect(action.mapTo(table.viewport(), QPoint()), action.size())))
        finally:
            table.setMinimumWidth(original_limits[0])
            table.setMaximumWidth(original_limits[1])

    def test_compact_used_heading_fits_its_styled_width(self):
        w = self.win
        w.nav_buttons["networks"].click()
        table = w.net_table
        limits = table.minimumWidth(), table.maximumWidth()
        try:
            w._apply_network_update(self.infos, True)
            header = table.horizontalHeader()
            fixed, name_min, _, used_min, _ = table.widths()
            compact = table.compact_widths({**fixed, C_NET: name_min, C_USED: used_min})
            compact[C_USED] = header.sectionSizeFromContents(C_USED).width()
            needed = sum(compact[c] for c in (C_NET, C_IP, C_INET, C_USED, C_STATE, C_ACT))
            table.setFixedWidth(needed + 2 * table.frameWidth() + 2)
            TN.pump(0.15)
            self.assertEqual(table.horizontalScrollBar().maximum(), 0)
            self.assertTrue(table.cellWidget(0, C_INET).compact)
            self.assertGreaterEqual(table.columnWidth(C_USED), header.sectionSizeHint(C_USED))
        finally:
            table.setMinimumWidth(limits[0])
            table.setMaximumWidth(limits[1])

    def test_network_filters_shared_by_table_combiner_and_sidebar(self):
        w = self.win
        w.nav_buttons["networks"].click()
        self.addCleanup(w.net_show_all.setChecked, False)
        w.net_show_all.setChecked(False)
        wifi = NetworkInfo("Wi-Fi", "wlan0", "192.168.0.1", internet="UNVERIFIED", probe_valid_until=time.perf_counter() + 20)
        usb = NetworkInfo("USB tether", "usb0", "192.168.42.129", internet="ONLINE")
        eth = NetworkInfo("Ethernet", "eth0", "192.168.0.2", enabled=False, state="DISABLED")
        stale = NetworkInfo("Offline", "eth1", "192.168.0.3", connected=False, enabled=False, state="DISCONNECTED")
        virtual = NetworkInfo("Bridge", "br0", "10.7.0.1", enabled=False, virtual=True, diagnostic_only=True)
        rows = [wifi, usb, eth, stale, virtual]
        w._apply_network_update(rows, True)
        self.assertEqual(w._combined_network_ips(), [wifi.ip, usb.ip])
        self.assertEqual([entry["ip"] for entry in w.combiner.adapters], [wifi.ip, usb.ip, eth.ip])
        self.assertEqual(w.net_table.rowCount(), 3)
        self.assertIn("2 eligible · 3 shown", w.side_status.text())
        w.net_show_all.setChecked(True)
        self.assertEqual(w.net_table.rowCount(), 5)
        self.assertEqual(len(w.combiner.adapters), 5)
        self.assertIn("2 eligible · 5 shown", w.side_status.text())
        self.assertIsNone(w.net_table.cellWidget(4, 8))
        usb.connected = False
        usb.state = "DISCONNECTED"
        w.net_show_all.setChecked(False)
        w._apply_network_update(rows, False)
        self.assertEqual(w._combined_network_ips(), [wifi.ip])
        self.assertEqual([entry["ip"] for entry in w.combiner.adapters], [wifi.ip, eth.ip])
        usb.connected = True
        usb.state = "ACTIVE"
        w._apply_network_update(rows, False)
        self.assertEqual(w._combined_network_ips(), [wifi.ip, usb.ip])
        self.assertEqual(w.net_table.item(2, 0).data(Qt.ItemDataRole.UserRole), "usb0")

    def test_header_buttons_use_short_labels_only_when_the_row_would_not_fit(self):
        w = self.win
        w.nav_buttons["networks"].click()
        w.resize(1920, 1080)
        TN.pump(0.2)
        enable, disable = w.net_buttons[2:]
        self.assertEqual(enable.text(), "Enable all online")
        self.assertEqual(disable.text(), "Disable all online")

        # Fonts and style padding differ across runners. Measure the full labels
        # so both cases straddle the same fit threshold on every platform.
        margins = w.net_page.layout().contentsMargins()
        full_width = sum(widget.sizeHint().width() for widget in (w.net_title, *w.net_buttons))
        full_width += margins.left() + margins.right() + 4 * w.net_head.spacing()
        with mock.patch.object(w.net_page, "width", return_value=full_width - 1):
            w._fit_network_header()
            self.assertEqual(enable.text(), "Enable all")
            self.assertEqual(disable.text(), "Disable all")
        with mock.patch.object(w.net_page, "width", return_value=full_width):
            w._fit_network_header()
            self.assertEqual(enable.text(), "Enable all online")
            self.assertEqual(disable.text(), "Disable all online")
        self.assertEqual(enable.toolTip(), "Enable all online")
        self.assertEqual(enable.accessibleName(), "Enable all online")


class Dialogs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.win = TN.get_window()

    def check(self, dlg, label):
        dlg.show(); TN.pump(0.2)
        for size in (dlg.sizeHint(), dlg.minimumSize()):
            dlg.resize(size.expandedTo(dlg.minimumSize())); TN.pump(0.15)
            with self.subTest(dialog=label, size=f"{dlg.width()}x{dlg.height()}"):
                self.assertGreaterEqual(dlg.width(), 400); self.assertGreaterEqual(dlg.height(), 120)
                self.assertGreater(len([b for b in dlg.findChildren(QAbstractButton) if b.isVisible()]), 0, "has visible controls")
                self.assertEqual(button_problems(dlg, dlg.rect()), [])
        dlg.close()

    def test_dialogs_have_usable_dimensions_and_visible_controls(self):
        from gui.settings_dialog import SettingsDialog
        from gui.new_download import NewDownloadDialog
        from gui.choice_dialog import ChoiceDialog
        from gui.conflict_dialog import ConflictDialog
        from gui.delete_dialog import DeleteDownloadsDialog
        for theme_name in ("dark", "light"):
            M.apply_theme(QApplication.instance(), {"theme": theme_name})
            self.check(SettingsDialog(dict(self.win.settings), self.win), f"settings/{theme_name}")
            self.check(NewDownloadDialog("https://example.com/a.bin", self.win), f"new download/{theme_name}")
            self.check(ChoiceDialog(self.win, "Title", "Headline", "Detail text " * 12, [("a", "Keep both"), ("b", "Replace the existing file")]), f"choice/{theme_name}")
            self.check(ConflictDialog(self.win, os.path.join(tempfile.gettempdir(), "exists.bin"), "File"), f"conflict/{theme_name}")
            rows = [{"id": 1, "name": "a.bin", "path": os.path.join(tempfile.gettempdir(), "a.bin"), "status": "COMPLETED", "size": 10, "downloaded": 10}]
            self.check(DeleteDownloadsDialog(rows, self.win), f"delete/{theme_name}")
        M.apply_theme(QApplication.instance(), {"theme": "dark"})

    def test_settings_folder_button_follows_the_icon_size_hint(self):
        from gui.settings_dialog import SettingsDialog
        from PySide6.QtCore import QSize
        dlg = SettingsDialog(dict(self.win.settings), self.win)
        browse = next(button for button in dlg.dl_dir.findChildren(QAbstractButton)
                      if button.accessibleName() == "Choose folder")
        browse.setIconSize(QSize(44, 44))
        self.addCleanup(dlg.close)
        dlg.show()
        TN.pump(0.2)
        self.assertGreaterEqual(browse.width(), browse.minimumSizeHint().width())


if __name__ == "__main__":
    unittest.main()
