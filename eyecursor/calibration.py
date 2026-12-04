"""Calibration: learns the range of eye positions that corresponds to the screen (report section 5.6).

The detector produces a *gaze ratio* (gx, gy) - the pupil position inside the eye rectangle, 0..1.
During calibration the user looks at targets placed at known screen positions.  From the recorded
ratios the program derives x_min, x_max, y_min, y_max, the eye coordinates that correspond to the
screen edges, and the mapping of report section 5.7 is then

    x_s = (x_e - x_min) / (x_max - x_min) * W
    y_s = (y_e - y_min) / (y_max - y_min) * H
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from statistics import median
from typing import List, Optional, Sequence, Tuple

from .config import CALIBRATION_PATH

MIN_RANGE = 0.012   # smallest usable change of the gaze ratio between the left/right (top/bottom) targets


@dataclass
class Calibration:
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    mirror: bool = True
    created: str = ""
    points: int = 0
    fit_error: float = 0.0   # RMS error of the calibration targets, as a fraction of the screen size

    # ------------------------------------------------------------------ mapping
    def map(self, gx: float, gy: float, width: int, height: int) -> Tuple[float, float]:
        nx = (gx - self.x_min) / (self.x_max - self.x_min)
        ny = (gy - self.y_min) / (self.y_max - self.y_min)
        return nx * width, ny * height

    def normalised(self, gx: float, gy: float) -> Tuple[float, float]:
        return ((gx - self.x_min) / (self.x_max - self.x_min),
                (gy - self.y_min) / (self.y_max - self.y_min))

    # ------------------------------------------------------------------ building
    @classmethod
    def from_samples(cls, points: Sequence[Tuple[float, float, List[Tuple[float, float]]]],
                     mirror: bool = True, min_samples: int = 8) -> Tuple[Optional["Calibration"], str]:
        """``points`` is a list of (fx, fy, samples) where (fx, fy) is the target position as a fraction
        of the screen and ``samples`` the gaze ratios measured while the user looked at it."""
        if len(points) < 4:
            return None, "Too few calibration targets."
        med = []
        for fx, fy, samples in points:
            if len(samples) < min_samples:
                return None, (f"Not enough eye data at target ({fx:.2f}, {fy:.2f}): "
                              f"{len(samples)} samples. Face the camera in even light and keep both eyes visible.")
            med.append((fx, fy, median(s[0] for s in samples), median(s[1] for s in samples)))

        fxs = sorted({round(p[0], 4) for p in med})
        fys = sorted({round(p[1], 4) for p in med})
        if len(fxs) < 2 or len(fys) < 2:
            return None, "Calibration targets must span the screen horizontally and vertically."

        def column(axis_index, value):   # mean ratio of all targets lying on one edge line
            vals = [p[2 + axis_index] for p in med if abs(p[axis_index] - value) < 1e-3]
            return sum(vals) / len(vals)

        gl, gr = column(0, fxs[0]), column(0, fxs[-1])
        gt, gb = column(1, fys[0]), column(1, fys[-1])
        if abs(gr - gl) < MIN_RANGE or abs(gb - gt) < MIN_RANGE:
            return None, ("Eye movement range too small. Move your EYES (not your head) to look at each dot, "
                          "sit closer to the camera and try again.")

        # extrapolate from the inset targets to the true screen edges (fraction 0 and 1)
        sx = (gr - gl) / (fxs[-1] - fxs[0])
        sy = (gb - gt) / (fys[-1] - fys[0])
        x_min = gl - fxs[0] * sx
        y_min = gt - fys[0] * sy
        cal = cls(x_min=x_min, x_max=x_min + sx, y_min=y_min, y_max=y_min + sy, mirror=mirror,
                  created=time.strftime("%Y-%m-%d %H:%M:%S"), points=len(med))
        err = 0.0
        for fx, fy, gx, gy in med:
            nx, ny = cal.normalised(gx, gy)
            err += (nx - fx) ** 2 + (ny - fy) ** 2
        cal.fit_error = (err / len(med)) ** 0.5
        return cal, f"Calibration complete ({len(med)} targets, fit error {cal.fit_error * 100:.1f}% of screen)."

    # ------------------------------------------------------------------ persistence
    def save(self, path: Optional[str] = None) -> None:
        with open(path or CALIBRATION_PATH, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)

    @classmethod
    def load(cls, path: Optional[str] = None) -> Optional["Calibration"]:
        try:
            with open(path or CALIBRATION_PATH, "r", encoding="utf-8") as f:
                return cls(**json.load(f))
        except (OSError, ValueError, TypeError):
            return None
