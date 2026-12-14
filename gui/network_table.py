"""Tables that fit the window (Networks, History): columns are sized from the font, the low-priority flex column ("Used" /
"Location") shrinks first, then the DROP_ORDER columns disappear. The key columns (name, address, status, Action button) are never
hidden or clipped. A horizontal scrollbar only appears when even that cannot fit (very large fonts / tiny windows)."""
from PySide6.QtCore import QEvent, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QHeaderView, QPushButton, QStyledItemDelegate, QTableWidget, QWidget
from .theme import STATUS_COLORS

PAD = 12
# The shared table stylesheet adds 10 px to each side of an item.
NETWORK_TEXT_PAD = 30

C_NET, C_IP, C_LINK, C_INET, C_LAT, C_SPEED, C_USED, C_STATE, C_ACT = range(9)

class StatusBadge(QWidget):
    """Table status pill. Its geometry and paint share the same text metrics."""

    SHORT_TEXT = {"UNVERIFIED": "Check", "NO INTERNET": "Off", "DISCONNECTED": "Down",
                  "DIAGNOSTIC": "Info", "DISABLED": "Off", "UNKNOWN": "—", "ONLINE": "On", "ACTIVE": "Up"}

    def __init__(self, status="QUEUED", parent=None):
        super().__init__(parent)
        self.status = str(status or "QUEUED").upper()
        self.compact = False
        self.setMinimumHeight(26)

    def set_status(self, status):
        self.status = str(status or "QUEUED").upper()
        self.update()
        self.updateGeometry()

    @staticmethod
    def text_font(font):
        reduced = QFont(font)
        reduced.setBold(True)
        if reduced.pointSize() > 0:
            reduced.setPointSize(max(8, reduced.pointSize() - 1))
        return reduced

    @classmethod
    def dimensions(cls, font, status, compact=False):
        metrics = QFontMetrics(cls.text_font(font))
        text = cls.SHORT_TEXT.get(status, status.title()) if compact else status.title()
        padding = 22 if compact else 40
        return QSize(max(48 if compact else 78, metrics.horizontalAdvance(text) + padding), max(26, metrics.height() + 8))

    def sizeHint(self):
        return self.dimensions(self.font(), self.status, self.compact)

    def display_text(self):
        compact = self.compact or self.width() < self.dimensions(self.font(), self.status).width()
        text = self.SHORT_TEXT.get(self.status, self.status.title()) if compact else self.status.title()
        inset = 22 if compact else 37
        metrics = QFontMetrics(self.text_font(self.font()))
        return metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, self.width() - inset)), compact

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(self.text_font(self.font()))
        color = QColor(STATUS_COLORS.get(self.status, "#8b929c"))
        bg = QColor(color)
        bg.setAlpha(32)
        text, compact = self.display_text()
        hint = self.dimensions(self.font(), self.status, compact)
        height = min(self.height() - 4, hint.height() - 4)
        rect = QRect(4, (self.height() - height) // 2, min(self.width(), hint.width()) - 8, height)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, height / 2, height / 2)
        if not compact:
            p.setBrush(color)
            p.drawEllipse(QRect(rect.left() + 9, rect.center().y() - 3, 6, 6))
        p.setPen(color)
        text_rect = rect.adjusted(7, 0, -7, 0) if compact else rect.adjusted(21, 0, -8, 0)
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        p.end()


class FitTable(QTableWidget):
    HEADERS = (); NAME = 0; FLEX = 1; DROP_ORDER = ()

    def __init__(self, parent=None):
        super().__init__(0, len(self.HEADERS), parent)
        self.setHorizontalHeaderLabels(list(self.HEADERS))
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        h = self.horizontalHeader(); h.setStretchLastSection(False); h.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        h.setMinimumSectionSize(24); h.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._fitting = False

    def widths(self):
        """(fixed widths of the other columns, name_min, name_pref, flex_min, flex_pref) from the current font."""
        raise NotImplementedError

    def fit(self):
        if self._fitting:
            return
        self._fitting = True
        try:
            fixed, name_min, name_pref, flex_min, flex_pref = self.widths()
            avail = self.viewport().width(); hidden = set()
            for col in self.DROP_ORDER:
                if avail - 2 >= sum(w for c, w in fixed.items() if c not in hidden) + name_min + flex_min:
                    break
                hidden.add(col)
            room = avail - 2 - sum(w for c, w in fixed.items() if c not in hidden)
            flex = 0 if self.FLEX in hidden else min(flex_pref, max(flex_min, room - name_pref))  # the flex column absorbs the squeeze first
            name = max(24, min(name_min, room - flex)) if room - flex < name_min else room - flex
            for c in range(len(self.HEADERS)):
                self.setColumnHidden(c, c in hidden)
            for c, w in fixed.items():
                self.setColumnWidth(c, w)
            if self.FLEX not in hidden:
                self.setColumnWidth(self.FLEX, flex)
            self.setColumnWidth(self.NAME, name)
        finally:
            self._fitting = False

    def resizeEvent(self, e):
        super().resizeEvent(e); self.fit()

    def showEvent(self, e):
        super().showEvent(e); self.fit()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.fit()


class NetworkCellDelegate(QStyledItemDelegate):
    def updateEditorGeometry(self, editor, option, index):
        # Badges and button wrappers handle their own padding.
        editor.setGeometry(option.rect)


class NetworkTable(FitTable):
    HEADERS = ("Network", "Local IP", "Link", "Internet", "Latency", "Speed", "Used", "State", "Action")
    NAME, FLEX, DROP_ORDER = C_NET, C_USED, (C_LINK, C_SPEED, C_LAT, C_USED)

    def __init__(self, parent=None):
        super().__init__(parent)
        for col in (C_INET, C_STATE, C_ACT):
            self.setItemDelegateForColumn(col, NetworkCellDelegate(self))
        for col, name in enumerate(self.HEADERS):
            self.horizontalHeaderItem(col).setToolTip(name)
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.timeout.connect(self.fit)
        self._action_examples = [QPushButton(text, self) for text in ("Enable", "Disable")]
        for button, pill in zip(self._action_examples, ("off", "on")):
            button.setObjectName("netRowAction")
            button.setProperty("pill", pill)
            button.setMinimumSize(76, 30)
            button.hide()

    def viewportEvent(self, event):
        result = super().viewportEvent(event)
        if event.type() == QEvent.Type.Resize and hasattr(self, "_fit_timer"):
            self.queue_fit()
        return result

    def queue_fit(self):
        # Scrollbars can change the viewport while sections are being resized.
        # Recheck once the viewport layout settles.
        if not self._fit_timer.isActive():
            self._fit_timer.start(0)

    def fit(self):
        if self._fitting or not hasattr(self, "_action_examples"):
            return
        self._fitting = True
        try:
            fixed, name_min, name_pref, used_min, used_pref = self.widths()
            minimum = dict(fixed)
            minimum.update({C_NET: name_min, C_USED: used_min})
            preferred = {**minimum, C_NET: name_pref, C_USED: used_pref}
            row_height = max(int(self.fontMetrics().height() * 2.7), StatusBadge.dimensions(self.font(), "ACTIVE").height(),
                             max(max(b.minimumHeight(), b.sizeHint().height()) for b in self._action_examples))
            if self.verticalHeader().defaultSectionSize() != row_height:
                self.verticalHeader().setDefaultSectionSize(row_height)
            available = self.viewport().width() - 2
            hidden = set()
            for col in (C_LINK, C_SPEED, C_LAT):
                if sum(minimum[c] for c in range(len(minimum)) if c not in hidden) <= available:
                    break
                hidden.add(col)
            used = sum(minimum[c] for c in range(len(minimum)) if c not in hidden)
            compact = False
            if used > available:
                compact_widths = self.compact_widths(minimum)
                compact_total = sum(compact_widths[c] for c in minimum if c not in hidden)
                if compact_total <= available:
                    # Give headings spare width only after all essential columns fit.
                    header = self.horizontalHeader()
                    for col in (C_USED, C_NET, C_IP, C_INET, C_STATE):
                        styled = min(preferred[col], header.sectionSizeFromContents(col).width())
                        extra = max(0, styled - compact_widths[col])
                        if compact_total + extra <= available:
                            compact_widths[col] += extra
                            compact_total += extra
                    address_extra = min(minimum[C_IP] - compact_widths[C_IP], available - compact_total)
                    compact_widths[C_IP] += max(0, address_extra)
                    minimum = compact_widths
                    used = compact_total + max(0, address_extra)
                    compact = True
                else:
                    # A viewport smaller than the essential columns can scroll to every value.
                    hidden.clear()
                    used = sum(minimum.values())
            for row in range(self.rowCount()):
                for col in (C_INET, C_STATE):
                    badge = self.cellWidget(row, col)
                    if badge is not None and badge.compact != compact:
                        badge.compact = compact
                        badge.update()
            for col in range(len(self.HEADERS)):
                width = minimum[col]
                if self.isColumnHidden(col) != (col in hidden):
                    self.setColumnHidden(col, col in hidden)
                if col not in hidden:
                    extra = min(preferred[col] - width, max(0, available - used))
                    if self.columnWidth(col) != width + extra:
                        self.setColumnWidth(col, width + extra)
                    used += extra
        finally:
            self._fitting = False

    def compact_widths(self, minimum):
        widths = dict(minimum)
        heading = self.horizontalHeader().fontMetrics().horizontalAdvance
        for col, label in ((C_NET, "Network"), (C_IP, "IP"), (C_USED, "Used")):
            widths[col] = heading(label) + 14
        for col in (C_INET, C_STATE):
            widths[col] = max(heading(self.HEADERS[col]) + 14, self.badge_width(col, compact=True))
        return widths

    def badge_width(self, col, compact=False):
        fonts = [self.font()]
        for row in range(self.rowCount()):
            badge = self.cellWidget(row, col)
            if badge is not None and badge.font() not in fonts:
                fonts.append(badge.font())
        states = ("ONLINE", "UNVERIFIED", "DISABLED", "NO INTERNET", "DISCONNECTED", "UNKNOWN",
                  "ACTIVE", "DIAGNOSTIC") if compact else (
                      ("ONLINE", "UNVERIFIED", "DISABLED", "NO INTERNET", "DISCONNECTED", "UNKNOWN")
                      if col == C_INET else ("ACTIVE", "DIAGNOSTIC", "DISABLED", "DISCONNECTED", "NO INTERNET"))
        # Some styles inset index widgets by the item's horizontal padding.
        return max(StatusBadge.dimensions(font, status, compact).width() for font in fonts for status in states) + 24

    def widths(self):
        text = self.fontMetrics().horizontalAdvance
        heading = self.horizontalHeader().fontMetrics().horizontalAdvance
        samples = ("Adapter", "255.255.255.255", "1000 Mbps", "", "9999 ms", "999.9 MB/s", "Retry", "", "")
        # Native header size hints can include the platform's default section width.
        # Base each width on its actual label and content instead.
        minimum = {c: max(heading(self.HEADERS[c]) + NETWORK_TEXT_PAD, text(sample) + NETWORK_TEXT_PAD)
                   for c, sample in enumerate(samples)}
        button_width = max(max(b.minimumWidth(), b.sizeHint().width()) for b in self._action_examples)
        minimum[C_ACT] = max(minimum[C_ACT], button_width + 14)
        for col in (C_INET, C_STATE):
            minimum[col] = max(minimum[col], self.badge_width(col))
        name = minimum.pop(C_NET)
        used = minimum.pop(C_USED)
        return (minimum, name, max(name, text("USB mobile tethering") + NETWORK_TEXT_PAD),
                used, max(used, text("YES · 99.9 MB/s · 12 ranges") + NETWORK_TEXT_PAD))


class HistoryTable(FitTable):
    HEADERS = ("File Name", "Size", "Completed", "Duration", "Average Speed", "Peak Speed", "Networks Used", "Location", "Status")
    NAME, FLEX, DROP_ORDER = 0, 7, (5, 3, 6, 4, 7)      # Peak, Duration, Networks Used, Average speed, then Location go before horizontal scroll

    def widths(self):
        fm = self.fontMetrics(); ch = max(6, fm.horizontalAdvance("0"))
        fixed = {1: ch * 8 + PAD, 2: ch * 16 + PAD, 3: ch * 8 + PAD, 4: ch * 10 + PAD, 5: ch * 10 + PAD, 6: ch * 15 + PAD,
                 8: fm.horizontalAdvance("Completed") + 26 + PAD}
        return fixed, ch * 10 + PAD, ch * 24, ch * 6 + PAD, ch * 28
