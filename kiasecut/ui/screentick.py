"""A timer that goes at the screen's refresh rate while something moves (the sound displays while playing), and
slowly otherwise."""
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

DEFAULT_HZ = 60.0                       # when the screen says nothing sensible
LO_HZ, HI_HZ = 30.0, 240.0


class ScreenTimer(QObject):
    tick = Signal()

    def __init__(self, widget, idle_ms=33):
        """widget: the one drawn on (its screen's rate counts); idle_ms: the interval while not live."""
        super().__init__(widget)
        self.widget = widget
        self.idle_ms = idle_ms
        self.live = False
        self.due = 0.0                  # when the next tick is meant to be (monotonic)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._fire)
        self.running = False

    def period(self):
        """Seconds between ticks now."""
        if not self.live:
            return self.idle_ms / 1000.0
        screen = self.widget.screen()
        hz = screen.refreshRate() if screen is not None else 0.0
        return 1.0 / min(HI_HZ, max(LO_HZ, hz if hz > 1.0 else DEFAULT_HZ))

    def start(self):
        if not self.running:
            self.running = True
            self.due = time.monotonic()
            self._next()

    def stop(self):
        self.running = False
        self.timer.stop()

    def isActive(self):
        return self.running

    def set_live(self, on):
        if on != self.live:
            self.live = on
            if self.running:
                self.due = time.monotonic()
                self._next()

    def _next(self):
        # (a timer takes whole milliseconds and a screen's period is none: each wait is counted to when the tick is
        # meant to be, so the rate comes out right; ticks that were missed are not made up for)
        now = time.monotonic()
        self.due += self.period()
        if self.due < now:
            self.due = now + self.period()
        self.timer.start(max(1, round((self.due - now) * 1000)))

    def _fire(self):
        if self.running:
            self._next()
            self.tick.emit()
