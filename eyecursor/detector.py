"""Face detection, eye detection, eye-region tracking and pupil localisation (report sections 5.4 and 5.5).

Pipeline for every frame
    1. grayscale conversion
    2. face detection with an OpenCV Haar cascade (on a down-scaled copy for speed)
    3. eye detection with a Haar cascade, searched only in the upper part of the face
    4. tracking of the two eye rectangles over successive frames (exponential smoothing of the boxes)
    5. pupil localisation inside every eye rectangle (darkest compact region, intensity-weighted centroid)
    6. gaze ratio (gx, gy) = pupil position inside the eye rectangle, 0..1, averaged over the visible eyes
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np


def _cascade_path(name: str) -> str:
    base = getattr(getattr(cv2, "data", None), "haarcascades", None)
    if not base:
        base = os.path.join(os.path.dirname(cv2.__file__), "data")
    return os.path.join(base, name)


@dataclass
class EyeInfo:
    side: str                                   # "L"/"R" = left/right half of the image
    box: Tuple[int, int, int, int]              # x, y, w, h in frame coordinates
    pupil: Optional[Tuple[float, float]]        # pupil centre in frame coordinates
    ratio: Optional[Tuple[float, float]]        # pupil position inside the eye box (0..1)


@dataclass
class Observation:
    face: Optional[Tuple[int, int, int, int]] = None
    eyes: List[EyeInfo] = field(default_factory=list)
    gaze: Optional[Tuple[float, float]] = None


def estimate_pupil(eye_gray: np.ndarray, dark_percentile: float = 12.0) -> Optional[Tuple[float, float, float]]:
    """Return (cx, cy, confidence) of the pupil/iris in ``eye_gray`` (pixel coordinates of the crop)."""
    if eye_gray is None or eye_gray.ndim != 2:
        return None
    h, w = eye_gray.shape
    if h < 8 or w < 8:
        return None
    s = max(1, int(round(80.0 / w)))             # up-scale small crops -> sub-pixel centroid
    img = cv2.resize(eye_gray, (w * s, h * s), interpolation=cv2.INTER_CUBIC) if s > 1 else eye_gray
    img = cv2.GaussianBlur(img, (0, 0), sigmaX=0.75 * s + 0.5)
    H, W = img.shape
    y0, y1 = int(H * 0.22), int(H * 0.85)        # ignore eyebrow (top) and lower lid (bottom)
    x0, x1 = int(W * 0.08), int(W * 0.92)        # ignore the skin at the left/right border
    roi = img[y0:y1, x0:x1]
    if roi.size == 0:
        return None
    thr = float(np.percentile(roi, dark_percentile))
    mask = roi <= thr
    if mask.sum() < 0.02 * roi.size:
        return None
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n <= 1:
        return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))      # biggest dark blob = pupil / iris
    comp = labels == k
    weights = (thr + 1.0 - roi.astype(np.float32)) * comp
    total = float(weights.sum())
    if total <= 0:
        return None
    ys, xs = np.indices(roi.shape)
    cx = float((weights * xs).sum() / total)
    cy = float((weights * ys).sum() / total)
    conf = float(stats[k, cv2.CC_STAT_AREA]) / float(mask.sum())
    return (cx + x0) / s, (cy + y0) / s, conf


class _BoxTracker:
    """Follows one eye rectangle from frame to frame (exponential smoothing + short memory)."""

    def __init__(self, alpha: float = 0.35, hold: int = 6):
        self.alpha, self.hold = alpha, hold
        self.box: Optional[np.ndarray] = None
        self.miss = 0

    def update(self, det: Optional[Tuple[int, int, int, int]]) -> Optional[Tuple[float, ...]]:
        if det is not None:
            d = np.array(det, dtype=float)
            if self.box is None:
                self.box = d
            else:
                c0 = self.box[:2] + self.box[2:] / 2
                c1 = d[:2] + d[2:] / 2
                if np.hypot(*(c1 - c0)) > 0.6 * self.box[2]:      # large jump -> restart tracking
                    self.box = d
                else:
                    self.box = self.alpha * d + (1 - self.alpha) * self.box
            self.miss = 0
        else:
            self.miss += 1
            if self.miss > self.hold:
                self.box = None
        return None if self.box is None else tuple(self.box)


class FaceEyeDetector:
    def __init__(self, eye_box_alpha: float = 0.35):
        self.face_cascade = cv2.CascadeClassifier(_cascade_path("haarcascade_frontalface_default.xml"))
        self.eye_cascade = cv2.CascadeClassifier(_cascade_path("haarcascade_eye.xml"))
        if self.face_cascade.empty() or self.eye_cascade.empty():
            raise RuntimeError("OpenCV Haar cascade files were not found. Reinstall opencv-python.")
        self.trackers: Dict[str, _BoxTracker] = {"L": _BoxTracker(eye_box_alpha), "R": _BoxTracker(eye_box_alpha)}
        self._face: Optional[np.ndarray] = None
        self._face_miss = 0

    def set_eye_box_alpha(self, alpha: float) -> None:
        for t in self.trackers.values():
            t.alpha = alpha

    def reset(self) -> None:
        for t in self.trackers.values():
            t.box, t.miss = None, 0
        self._face, self._face_miss = None, 0

    # ------------------------------------------------------------------ face
    def _find_face(self, gray: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
        scale = min(1.0, 360.0 / gray.shape[1])
        small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
        small = cv2.equalizeHist(small)
        faces = self.face_cascade.detectMultiScale(small, scaleFactor=1.15, minNeighbors=5,
                                                   minSize=(max(40, int(small.shape[1] * 0.12)),) * 2)
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            d = np.array([x, y, w, h], dtype=float) / scale
            if self._face is None or np.hypot(*(d[:2] - self._face[:2])) > 0.5 * self._face[2]:
                self._face = d
            else:
                self._face = 0.5 * d + 0.5 * self._face
            self._face_miss = 0
        else:
            self._face_miss += 1
            if self._face_miss > 3:
                self._face = None
        return None if self._face is None else tuple(int(round(v)) for v in self._face)

    # ------------------------------------------------------------------ main entry
    def detect(self, frame: np.ndarray) -> Observation:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        H, W = gray.shape
        face = self._find_face(gray)
        if face is None:
            for t in self.trackers.values():
                t.update(None)
            return Observation()
        fx, fy, fw, fh = face
        ry0, ry1 = max(0, int(fy + 0.17 * fh)), min(H, int(fy + 0.60 * fh))
        rx0, rx1 = max(0, fx), min(W, fx + fw)
        roi = gray[ry0:ry1, rx0:rx1]
        best: Dict[str, Optional[Tuple[int, int, int, int]]] = {"L": None, "R": None}
        if roi.size:
            roi_eq = cv2.equalizeHist(roi)
            dets = self.eye_cascade.detectMultiScale(
                roi_eq, scaleFactor=1.1, minNeighbors=5,
                minSize=(max(12, int(0.13 * fw)), max(8, int(0.09 * fw))),
                maxSize=(int(0.45 * fw), int(0.35 * fw)))
            for (ex, ey, ew, eh) in dets:
                side = "L" if ex + ew / 2 < (rx1 - rx0) / 2 else "R"
                cur = best[side]
                if cur is None or ew * eh > cur[2] * cur[3]:
                    best[side] = (ex + rx0, ey + ry0, ew, eh)

        eyes: List[EyeInfo] = []
        for side in ("L", "R"):
            box = self.trackers[side].update(best[side])
            if box is None:
                continue
            bx, by, bw, bh = (int(round(v)) for v in box)
            bx, by = max(0, bx), max(0, by)
            bw, bh = min(bw, W - bx), min(bh, H - by)
            if bw < 8 or bh < 8:
                continue
            res = estimate_pupil(gray[by:by + bh, bx:bx + bw])
            if res is not None and res[2] >= 0.2:
                cx, cy, _ = res
                eyes.append(EyeInfo(side, (bx, by, bw, bh), (bx + cx, by + cy), (cx / bw, cy / bh)))
            else:
                eyes.append(EyeInfo(side, (bx, by, bw, bh), None, None))
        ratios = [e.ratio for e in eyes if e.ratio is not None]
        gaze = None
        if ratios:
            gaze = (float(np.mean([r[0] for r in ratios])), float(np.mean([r[1] for r in ratios])))
        return Observation(face=face, eyes=eyes, gaze=gaze)
