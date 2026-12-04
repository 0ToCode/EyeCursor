"""Application settings and file locations."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
CALIBRATION_PATH = os.path.join(APP_DIR, "calibration.json")


@dataclass
class Settings:
    # --- input ---
    camera_source: str = "0"          # camera index ("0", "1", ...) or path to a video/image file
    frame_width: int = 640
    frame_height: int = 480
    mirror: bool = True               # flip the frame so that moving the eyes right moves the cursor right

    # --- processing ---
    smoothing_alpha: float = 0.2      # exponential filter factor (0 < a <= 1); small = smoother but slower
    gaze_median_n: int = 5            # median of the last N eye measurements before mapping (1 = off); removes spikes
    deadzone_px: int = 15             # cursor ignores changes smaller than this many pixels (hand-tremor style steadiness)
    eye_box_alpha: float = 0.35       # smoothing of the tracked eye rectangles
    show_overlay: bool = True         # draw face / eye / pupil markers on the preview

    # --- calibration ---
    calib_grid: int = 3               # grid x grid targets (3 -> 9 points)
    calib_inset: float = 0.08         # targets are placed this fraction away from the screen edges
    calib_settle_s: float = 0.9       # time given to the eyes to reach a target
    calib_collect_s: float = 1.3      # time during which samples are recorded
    calib_min_samples: int = 8        # minimum valid samples per target

    # --- clicking (optional) ---
    click_mode: str = "off"           # "off", "dwell" or "blink"
    dwell_time_s: float = 1.2         # dwell click: gaze must stay still this long
    dwell_radius_px: int = 60         # ... inside a circle of this radius
    blink_min_s: float = 0.2          # blink click: eyes must stay closed at least this long (eye detector lost the eyes)
    blink_max_s: float = 1.2          # ... and at most this long
    click_cooldown_s: float = 1.0     # minimum time between two clicks

    # --- cursor ---
    edge_margin_px: int = 3           # keep the cursor this many pixels inside the screen (avoids PyAutoGUI's corner fail-safe)

    @classmethod
    def load(cls, path: str = SETTINGS_PATH) -> "Settings":
        s = cls()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            names = {f.name for f in fields(cls)}
            for k, v in data.items():
                if k in names:
                    setattr(s, k, type(getattr(s, k))(v))
        except (OSError, ValueError, TypeError):
            pass
        return s

    def save(self, path: str = SETTINGS_PATH) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, indent=2)
        except OSError:
            pass
