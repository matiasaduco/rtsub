from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from PyQt6.QtCore import Qt, QPoint, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QPushButton, QWidget


@dataclass
class Line:
    text: str
    speaker: str | None


class OverlayWindow(QWidget):
    transcript_received = pyqtSignal(str, object)  # text, speaker

    def __init__(self, font_size: int = 34, max_lines: int = 2, fade_ms: int = 8000) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self._font = QFont("Arial", font_size, QFont.Weight.Bold)
        self._lines: deque[Line] = deque(maxlen=max_lines)
        self._fade_ms = fade_ms
        self._drag_offset: QPoint | None = None

        self._clear_timer = QTimer(self)
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self._clear_lines)

        self.resize(1100, 180)
        self._position_bottom_center()

        self.transcript_received.connect(self._on_transcript)

        # Close button (top-right corner)
        self._close_btn = QPushButton("✕", self)
        self._close_btn.setFixedSize(28, 28)
        self._close_btn.setStyleSheet(
            "QPushButton { background: rgba(60,60,60,180); color: white; border: none; "
            "border-radius: 14px; font-size: 16px; font-weight: bold; }"
            "QPushButton:hover { background: rgba(200,50,50,220); }"
        )
        self._close_btn.move(self.width() - 34, 4)
        self._close_btn.clicked.connect(self._quit_app)

    def _quit_app(self) -> None:
        app = QApplication.instance()
        if app:
            app.quit()

    def _position_bottom_center(self) -> None:
        screen_obj = self.screen()
        if screen_obj is None:
            return
        screen = screen_obj.availableGeometry()
        x = screen.x() + (screen.width() - self.width()) // 2
        y = screen.y() + screen.height() - self.height() - 80
        self.move(x, y)

    def push_transcript(self, text: str, speaker: str | None) -> None:
        self.transcript_received.emit(text, speaker)

    def _on_transcript(self, text: str, speaker: object) -> None:
        sp = speaker if isinstance(speaker, str) else None
        self._lines.append(Line(text=text, speaker=sp))
        self._clear_timer.start(self._fade_ms)
        self.update()
        if not self.isVisible():
            self.show()

    def _clear_lines(self) -> None:
        self._lines.clear()
        self.update()

    # Drag
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._close_btn.move(self.width() - 34, 4)

    def paintEvent(self, event):
        if not self._lines:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(self._font)
        fm = QFontMetrics(self._font)
        line_h = fm.height() + 6

        total_h = line_h * len(self._lines)
        y = (self.height() - total_h) // 2 + fm.ascent()

        for line in self._lines:
            text = f"{line.speaker}: {line.text}" if line.speaker else line.text
            path = QPainterPath()
            x = (self.width() - fm.horizontalAdvance(text)) // 2
            path.addText(x, y, self._font, text)
            p.setPen(QPen(QColor(0, 0, 0, 230), 6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.fillPath(path, QColor(255, 255, 255, 240))
            y += line_h
