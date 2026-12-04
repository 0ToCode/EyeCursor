"""Exponential filtering and coordinate clamping (report sections 5.8 and 5.9)."""
from __future__ import annotations


def clamp(value: float, lo: float, hi: float) -> float:
    """Limit ``value`` to the range [lo, hi]."""
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


class ExponentialFilter:
    """Exponential smoothing of a 2-D point:  f(t) = a * x(t) + (1 - a) * f(t-1)."""

    def __init__(self, alpha: float = 0.25):
        self.alpha = 0.25
        self.set_alpha(alpha)
        self._x = None
        self._y = None

    def set_alpha(self, alpha: float) -> None:
        self.alpha = clamp(float(alpha), 0.01, 1.0)

    def reset(self) -> None:
        self._x = None
        self._y = None

    def update(self, x: float, y: float):
        if self._x is None:
            self._x, self._y = float(x), float(y)
        else:
            a = self.alpha
            self._x = a * x + (1.0 - a) * self._x
            self._y = a * y + (1.0 - a) * self._y
        return self._x, self._y
