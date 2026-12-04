"""Image acquisition from a webcam, a video file or a still image (report section 5.3)."""
from __future__ import annotations

import os
import sys
from typing import Optional, Tuple

import cv2
import numpy as np

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".bmp")


class FrameSource:
    def __init__(self, source: str = "0", width: int = 640, height: int = 480):
        self.source = str(source).strip()
        self.width, self.height = width, height
        self._cap: Optional[cv2.VideoCapture] = None
        self._image: Optional[np.ndarray] = None
        self.live = True            # True for a real camera (the camera itself paces the loop)

    def open(self) -> Tuple[bool, str]:
        s = self.source
        if s.isdigit():
            index = int(s)
            cap = None
            if sys.platform.startswith("win"):
                cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if cap is None or not cap.isOpened():
                cap = cv2.VideoCapture(index)
            if not cap.isOpened():
                return False, f"Could not open camera {index}. Is it connected and not used by another program?"
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._cap = cap
            self.live = True
            return True, f"Camera {index} opened."
        if os.path.isfile(s):
            self.live = False
            if s.lower().endswith(IMAGE_EXT):
                img = cv2.imread(s)
                if img is None:
                    return False, f"Could not read image: {s}"
                self._image = img
                return True, f"Using still image: {os.path.basename(s)}"
            cap = cv2.VideoCapture(s)
            if not cap.isOpened():
                return False, f"Could not open video: {s}"
            self._cap = cap
            return True, f"Playing video file: {os.path.basename(s)}"
        return False, f"Unknown video source: {s!r} (use a camera number such as 0, or a file path)."

    def read(self) -> Optional[np.ndarray]:
        if self._image is not None:
            return self._image.copy()
        if self._cap is None:
            return None
        ok, frame = self._cap.read()
        if not ok and not self.live:                 # loop video files
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._cap.read()
        return frame if ok else None

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
        self._cap = None
        self._image = None
