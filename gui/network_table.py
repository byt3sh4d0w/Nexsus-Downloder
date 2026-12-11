"""Tables that fit the window (Networks, History): columns are sized from the font, the low-priority flex column ("Used" /
"Location") shrinks first, then the DROP_ORDER columns disappear. The key columns (name, address, status, Action button) are never
hidden or clipped. A horizontal scrollbar only appears when even that cannot fit (very large fonts / tiny windows)."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QHeaderView, QStyledItemDelegate, QTableWidget

PAD = 12

C_NET, C_IP, C_LINK, C_INET, C_LAT, C_SPEED, C_USED, C_STATE, C_ACT = range(9)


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


class ActionCellDelegate(QStyledItemDelegate):
    def updateEditorGeometry(self, editor, option, index):
        # Give the button wrapper the full cell. Its layout owns the button margins.
        editor.setGeometry(option.rect)


class NetworkTable(FitTable):
    HEADERS = ("Network", "Local IP", "Link", "Internet", "Latency", "Speed", "Used", "State", "Action")
    NAME, FLEX, DROP_ORDER = C_NET, C_USED, (C_LINK, C_SPEED, C_LAT, C_USED)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setItemDelegateForColumn(C_ACT, ActionCellDelegate(self))

    def widths(self):
        fm = self.fontMetrics(); ch = max(6, fm.horizontalAdvance("0"))
        inet_w = fm.horizontalAdvance("No Internet") + 10 + PAD
        state_w = fm.horizontalAdvance("Disabled") + 10 + PAD
        action_cells = (self.cellWidget(row, C_ACT) for row in range(self.rowCount()))
        action_width = max((cell.sizeHint().width() for cell in action_cells if cell is not None), default=0)
        act_w = max(action_width + int(self.showGrid()), self.horizontalHeader().sectionSizeHint(C_ACT))
        ip_w = fm.horizontalAdvance("192.168.1.1") + PAD
        fixed = {C_IP: ip_w, C_LINK: ch * 9 + PAD, C_LAT: ch * 6 + PAD, C_SPEED: ch * 9 + PAD,
                 C_INET: inet_w, C_STATE: state_w, C_ACT: act_w}
        return fixed, ch * 4 + PAD, ch * 14, ch * 2 + PAD, ch * 20


class HistoryTable(FitTable):
    HEADERS = ("File Name", "Size", "Completed", "Duration", "Average Speed", "Peak Speed", "Networks Used", "Location", "Status")
    NAME, FLEX, DROP_ORDER = 0, 7, (5, 3, 6, 4, 7)      # Peak, Duration, Networks Used, Average speed, then Location go before horizontal scroll

    def widths(self):
        fm = self.fontMetrics(); ch = max(6, fm.horizontalAdvance("0"))
        fixed = {1: ch * 8 + PAD, 2: ch * 16 + PAD, 3: ch * 8 + PAD, 4: ch * 10 + PAD, 5: ch * 10 + PAD, 6: ch * 15 + PAD,
                 8: fm.horizontalAdvance("Completed") + 26 + PAD}
        return fixed, ch * 10 + PAD, ch * 24, ch * 6 + PAD, ch * 28
