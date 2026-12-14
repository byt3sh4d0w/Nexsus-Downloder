"""Networks page: the Action button must never be cut off, at any window width or font scale.
Regression: the Action column (110 px) was exactly as wide as the button's minimum width and the other columns were fixed,
so a narrow window or a larger font clipped the pill (and pushed it off the right edge)."""
import os, sys, time, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QApplication, QPushButton

from core.network_monitor import NetworkInfo
import test_nexus as TN

ACTION = 8


def info(name, enabled):
    return NetworkInfo(name=name, ifname=name, ip="192.168.1.5", link_mbps=1000.0, internet="ONLINE", latency_ms=12.0,
                       speed_bps=0.0, enabled=enabled, state="ACTIVE", virtual=False)


class NetworkActionButtons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.win = TN.get_window(); cls.win.show()
        cls.win.net_timer.stop()                          # a real scan landing mid-test would replace the fixture rows
        end = time.time() + 5
        while cls.win._net_running and time.time() < end: TN.pump(0.05)
        TN.pump(0.5)                                      # deliver the finished scan's queued result BEFORE the fixtures go in
        cls._no_scan = mock.patch.object(cls.win, "_run_network_scan", lambda *a, **k: None); cls._no_scan.start()   # opening the Networks tab also scans

    @classmethod
    def tearDownClass(cls):
        cls._no_scan.stop(); cls.win._net_running = False; cls.win._net_next = None; cls.win.net_timer.start(); cls.win.nav_buttons["downloads"].click()      # leave the shared window as other suites expect it

    def setUp(self):
        self.addCleanup(self.restore, QApplication.instance().font(), self.win.size())

    def restore(self, font, size):
        self.win.net_table.setStyleSheet("")
        QApplication.instance().setFont(font); self.win.resize(size); TN.pump(0.1)

    def check(self, width, point_size=None, action_style="", force_drop=False):
        app = QApplication.instance()
        if point_size:
            f = app.font(); f.setPointSize(point_size); app.setFont(f)
            style = f"font-size: {point_size}pt;"
            self.win.net_table.setStyleSheet(f"* {{ {style} }} {action_style}" if action_style else style)
        else:
            self.win.net_table.setStyleSheet("")
        self.win.resize(width, 700); self.win.tabs.setCurrentIndex(3 if self.win.tabs.count() > 3 else 0)
        for i in range(self.win.tabs.count()):
            if self.win.tabs.widget(i).findChild(type(self.win.net_table), "") is self.win.net_table or self.win.net_table.parent() is self.win.tabs.widget(i) or self.win.tabs.widget(i).isAncestorOf(self.win.net_table):
                self.win.tabs.setCurrentIndex(i)
        self.win._apply_network_update([info("Ethernet 2", True), info("Wi-Fi", False)], True)
        TN.pump(0.3)
        t = self.win.net_table
        if force_drop:
            fixed, name_min, _, flex_min, _ = t.widths()
            t.setFixedWidth(sum(fixed.values()) + name_min + flex_min - fixed[2] // 2)
            TN.pump(0.1)
        self.assertFalse(t.isColumnHidden(ACTION), "the Action column itself is never dropped")
        right = t.columnViewportPosition(ACTION) + t.columnWidth(ACTION)
        self.assertLessEqual(right, t.viewport().width(),
                             f"Action inside the viewport at {width}; widths {[t.columnWidth(c) for c in range(9)]}, "
                             f"measured minimums {t.widths()}")
        for r in range(t.rowCount()):
            cell = t.cellWidget(r, ACTION); b = cell.findChild(QPushButton)
            self.assertGreaterEqual(b.width(), b.sizeHint().width(), "button is not squeezed below its natural width")
            self.assertGreaterEqual(b.x(), 4); self.assertLessEqual(b.x() + b.width(), cell.width() - 4, "padding on both sides")
            self.assertGreaterEqual(b.height(), b.sizeHint().height()); self.assertLessEqual(b.height(), t.rowHeight(r))
        return t

    def test_action_button_fits_at_minimum_and_common_widths(self):
        for w in (980, 1100, 1366, 1920):
            self.check(w)

    def test_action_button_fits_with_larger_fonts_and_narrow_window(self):
        for pt in (10, 11):
            self.check(980, pt)

    def test_action_column_fits_the_styled_button(self):
        self.check(1366, 11, "QPushButton#netRowAction { padding-left: 70px; padding-right: 70px; }")

    def test_large_native_header_hints_do_not_push_out_the_action_column(self):
        table = self.check(980)
        with mock.patch.object(table.horizontalHeader(), "sectionSizeHint", return_value=200):
            table.fit()
        self.assertEqual(table.horizontalScrollBar().maximum(), 0)
        right = table.columnViewportPosition(ACTION) + table.columnWidth(ACTION)
        self.assertLessEqual(right, table.viewport().width())

    def test_adapter_refresh_refits_even_without_a_viewport_resize(self):
        table = self.check(1920)
        viewport_width = table.viewport().width()
        name_width = table.columnWidth(0)
        table.setColumnWidth(0, name_width + 100)
        self.assertEqual(table.columnWidth(0), name_width + 100)
        self.win._apply_network_update([info("Ethernet 2", True), info("Wi-Fi", False)], False)
        TN.pump(0.1)
        self.assertEqual(table.viewport().width(), viewport_width)
        self.assertEqual(table.columnWidth(0), name_width)

    def test_wide_font_metrics_keep_actions_and_full_status_tooltips_at_980(self):
        table = self.check(980)
        measured = ({1: 255, 2: 165, 3: 198, 4: 135, 5: 180, 7: 198, 8: 133}, 135, 330, 105, 435)
        with (mock.patch.object(table, "widths", return_value=measured),
              mock.patch.object(table.horizontalHeader(), "sectionSizeFromContents", return_value=QSize(200, 24))):
            table.fit()
        self.assertEqual(table.horizontalScrollBar().maximum(), 0)
        self.assertLessEqual(table.columnViewportPosition(ACTION) + table.columnWidth(ACTION), table.viewport().width())
        badge = table.cellWidget(0, 3)
        self.assertTrue(badge.compact)
        self.assertEqual(badge.toolTip(), "Online")

    def test_fit_measures_badges_with_their_widget_font(self):
        table = self.check(1920)
        badge = table.cellWidget(0, 3)
        original_font = badge.font()
        font = badge.font()
        font.setPixelSize(30)
        try:
            badge.setFont(font)
            badge.set_status("DISCONNECTED")
            table.fit()
            TN.pump(0.1)
            self.assertGreaterEqual(table.columnWidth(3), badge.sizeHint().width())
        finally:
            badge.setFont(original_font)
            badge.set_status("ONLINE")
            table.fit()

    def test_low_priority_columns_drop_before_action_is_cut(self):
        t = self.win.net_table
        original_limits = t.minimumWidth(), t.maximumWidth()
        try:
            self.check(980, 11, force_drop=True)
            self.assertTrue(t.isColumnHidden(2), "the Link column drops first")
        finally:
            t.setMinimumWidth(original_limits[0])
            t.setMaximumWidth(original_limits[1])
        t = self.check(1920)
        self.assertFalse(any(t.isColumnHidden(c) for c in range(9)), "a wide window shows every column")


if __name__ == "__main__":
    unittest.main()
