"""A line plot for one measure of the run, drawn with the shared cursor of the timeline."""

import math
from bisect import bisect_left
from dataclasses import dataclass, field
from itertools import pairwise

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from je_load_density.gui.theme import DARK, Theme, base_font

_LEFT, _RIGHT, _TOP = 56, 14, 38
_AXIS_HEIGHT, _GAP = 24, 8
_NEAR_SECONDS = 1.5

Point = tuple[float, float | None]


@dataclass(frozen=True)
class Series:
    """One line. ``color`` names a colour of the theme; a ``None`` value leaves a gap."""

    name: str
    color: str
    points: list[Point] = field(default_factory=list)
    fill: bool = False
    dashed: bool = False

    def segments(self) -> list[list[tuple[float, float]]]:
        """Split the line at its gaps."""
        parts: list[list[tuple[float, float]]] = [[]]
        for second, value in self.points:
            if value is None:
                parts.append([])
            else:
                parts[-1].append((second, value))
        return [part for part in parts if part]

    def value_at(self, second: float | None) -> float | None:
        """Return the value nearest to a second, or the newest one without a second.

        A dashed line is an outline of a few corners: it is read between them, and at its highest without a second.
        """
        if not self.points:
            return None
        if self.dashed:
            return max(value for _second, value in self.points) if second is None else self._between(second)
        if second is None:
            return next((value for _second, value in reversed(self.points) if value is not None), None)
        index = bisect_left(self.points, second, key=lambda point: point[0])
        near = min(self.points[max(0, index - 1):index + 1], key=lambda point: abs(point[0] - second))
        return near[1] if abs(near[0] - second) <= _NEAR_SECONDS else None

    def _between(self, second: float) -> float | None:
        for (start, low), (end, high) in pairwise(self.points):
            if start <= second <= end and end > start:
                return low + (high - low) * (second - start) / (end - start)
        return None


def nice_step(span: float, parts: int) -> float:
    """Return a round step (1, 2 or 5 times a power of ten) that divides ``span`` into few parts."""
    rough = max(span, 1e-9) / parts
    power = 10 ** math.floor(math.log10(rough))
    return next(factor * power for factor in (1, 2, 5, 10) if factor * power >= rough * 0.999)


def time_step(span: float, parts: int) -> int:
    """Return a step in whole seconds that reads well on a clock."""
    return next((step for step in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800) if step * parts >= span), 3600)


def clock(seconds: float) -> str:
    """Write seconds as ``m:ss``, or ``h:mm:ss`` from one hour on."""
    whole = max(0, round(seconds))
    hours, minutes = divmod(whole // 60, 60)
    return f"{hours}:{minutes:02}:{whole % 60:02}" if hours else f"{minutes}:{whole % 60:02}"


def short_number(value: float | None) -> str:
    """Write a value the way a reader compares it: compact when large, one decimal when small."""
    if value is None:
        return "–"
    if value >= 10000:
        return f"{value / 1000:,.0f}K" if value < 1_000_000 else f"{value / 1_000_000:,.1f}M"
    return f"{value:,.1f}" if value < 10 and value != int(value) else f"{value:,.0f}"


class Plot(QWidget):
    """Draw series over seconds. The title row names every line and gives its value at the cursor."""

    pointed = Signal(object)

    def __init__(self, *, shows_time: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme: Theme = DARK
        self.title, self.message = "", ""
        self.series: list[Series] = []
        self.span = (0.0, 10.0)
        self.cursor_second: float | None = None
        self._shows_time = shows_time
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(100 + (_AXIS_HEIGHT if shows_time else 0))

    def sizeHint(self) -> QSize:
        return QSize(560, 150)

    def show_series(self, series: list[Series], span: tuple[float, float]) -> None:
        """Replace the lines and the visible seconds."""
        self.series, self.span = series, (span[0], max(span[1], span[0] + 1))
        self._describe()
        self.update()

    def set_cursor_second(self, second: float | None) -> None:
        """Move the cursor that all plots share."""
        self.cursor_second = second
        self._describe()
        self.update()

    def legend(self) -> list[tuple[Series, str]]:
        """Return each line with its value at the cursor, or the newest one."""
        return [(line, short_number(line.value_at(self.cursor_second))) for line in self.series]

    def _describe(self) -> None:
        self.setAccessibleName(self.title)
        self.setAccessibleDescription(", ".join(f"{line.name} {value}" for line, value in self.legend()))

    def _area(self) -> QRectF:
        bottom = _AXIS_HEIGHT if self._shows_time else _GAP
        return QRectF(_LEFT, _TOP, max(1, self.width() - _LEFT - _RIGHT), max(1, self.height() - _TOP - bottom))

    def _top_value(self) -> tuple[float, float]:
        largest = max((value for line in self.series for _second, value in line.points if value is not None), default=0)
        step = nice_step(max(largest, 1) * 1.05, 3)
        return math.ceil(max(largest, 1) * 1.05 / step) * step, step

    def _to_second(self, x: float) -> float:
        area = self._area()
        return self.span[0] + (x - area.left()) / area.width() * (self.span[1] - self.span[0])

    def mouseMoveEvent(self, event) -> None:
        second = self._to_second(event.position().x())
        self.pointed.emit(second if self.span[0] <= second <= self.span[1] else None)

    def leaveEvent(self, event) -> None:
        self.pointed.emit(None)
        super().leaveEvent(event)

    def keyPressEvent(self, event) -> None:
        """Arrow keys move the cursor second by second; Escape takes it away."""
        if event.key() == Qt.Key_Escape and self.cursor_second is not None:
            self.pointed.emit(None)
        elif event.key() in (Qt.Key_Left, Qt.Key_Right):
            step = 1 if event.key() == Qt.Key_Right else -1
            newest = max((line.points[-1][0] for line in self.series if line.points and not line.dashed),
                         default=self.span[1])
            second = newest if self.cursor_second is None else self.cursor_second + step
            self.pointed.emit(min(max(second, self.span[0]), self.span[1]))
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setFont(base_font())
        painter.fillRect(self.rect(), QColor(self.theme.surface))
        area = self._area()
        top, step = self._top_value()
        self._paint_grid(painter, area, top, step)
        painter.save()
        painter.setClipRect(area.adjusted(0, -4, 6, 2))
        for line in self.series:
            self._paint_line(painter, area, top, line)
        painter.restore()
        self._paint_cursor(painter, area, top)
        self._paint_title(painter)
        if self.message:
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(area, Qt.AlignCenter | Qt.TextWordWrap, self.message)
        if self.hasFocus():
            painter.setPen(QPen(QColor(self.theme.answer), 2))
            painter.drawRect(self.rect().adjusted(1, 1, -1, -1))

    def _paint_grid(self, painter: QPainter, area: QRectF, top: float, step: float) -> None:
        measured = any(line.points for line in self.series)
        for index in range(round(top / step) + 1 if measured else 1):
            y = area.bottom() - area.height() * index * step / top
            painter.setPen(QPen(QColor(self.theme.line if index == 0 else self.theme.grid), 1))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(QRectF(0, y - 10, _LEFT - 8, 20), Qt.AlignRight | Qt.AlignVCenter,
                             short_number(index * step))
        if not self._shows_time:
            return
        first, last = self.span
        step_seconds = time_step(last - first, max(2, int(area.width() // 90)))
        second = math.ceil(first / step_seconds) * step_seconds
        while second <= last + 1e-6:
            x = area.left() + (second - first) / (last - first) * area.width()
            painter.drawText(QRectF(min(x - 40, self.width() - 80), area.bottom() + 4, 80, 18),
                             Qt.AlignRight if x + 40 > self.width() else Qt.AlignHCenter, clock(second))
            second += step_seconds

    def _place(self, area: QRectF, top: float, second: float, value: float) -> QPointF:
        first, last = self.span
        return QPointF(area.left() + (second - first) / (last - first) * area.width(),
                       area.bottom() - value / top * area.height())

    def _paint_line(self, painter: QPainter, area: QRectF, top: float, line: Series) -> None:
        color = QColor(getattr(self.theme, line.color))
        for segment in line.segments():
            points = [self._place(area, top, *point) for point in segment]
            if len(points) == 1:
                painter.setPen(Qt.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(points[0], 3, 3)
                continue
            if line.fill:
                wash = QColor(color)
                wash.setAlphaF(0.16)
                painter.setPen(Qt.NoPen)
                painter.setBrush(wash)
                painter.drawPolygon(QPolygonF([QPointF(points[0].x(), area.bottom()), *points,
                                               QPointF(points[-1].x(), area.bottom())]))
            painter.setBrush(Qt.NoBrush)
            painter.setPen(self._pen(color, line.dashed))
            painter.drawPolyline(QPolygonF(points))

    @staticmethod
    def _pen(color: QColor, dashed: bool) -> QPen:
        pen = QPen(color, 1.5 if dashed else 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        if dashed:
            pen.setCapStyle(Qt.FlatCap)
            pen.setDashPattern([4, 2.7])
        return pen

    def _paint_cursor(self, painter: QPainter, area: QRectF, top: float) -> None:
        if self.cursor_second is None or not self.span[0] <= self.cursor_second <= self.span[1]:
            return
        x = self._place(area, top, self.cursor_second, 0).x()
        painter.setPen(QPen(QColor(self.theme.muted), 1))
        painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        for line in self.series:
            value = None if line.dashed else line.value_at(self.cursor_second)
            if value is not None:
                painter.setPen(QPen(QColor(self.theme.surface), 2))
                painter.setBrush(QColor(getattr(self.theme, line.color)))
                painter.drawEllipse(self._place(area, top, self.cursor_second, value), 5, 5)

    def _paint_title(self, painter: QPainter) -> None:
        bold = base_font()
        bold.setWeight(bold.Weight.DemiBold)
        painter.setFont(bold)
        painter.setPen(QColor(self.theme.ink))
        painter.drawText(QPointF(8, 20), self.title)
        x = 8 + QFontMetricsF(bold).horizontalAdvance(self.title) + 24
        plain = QFontMetricsF(base_font())
        for line, value in self.legend():
            painter.setPen(self._pen(QColor(getattr(self.theme, line.color)), line.dashed))
            painter.drawLine(QPointF(x, 15.5), QPointF(x + 16, 15.5))
            painter.setFont(base_font())
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(QPointF(x + 22, 20), line.name)
            x += 22 + plain.horizontalAdvance(line.name) + 6
            painter.setFont(bold)
            painter.setPen(QColor(self.theme.ink))
            painter.drawText(QPointF(x, 20), value)
            x += QFontMetricsF(bold).horizontalAdvance(value) + 18
