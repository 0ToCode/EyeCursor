"""Tests of the computer-vision part: pupil localisation and face/eye detection."""
import os

import cv2
import numpy as np
import pytest

from eyecursor.detector import FaceEyeDetector, estimate_pupil

HERE = os.path.dirname(os.path.abspath(__file__))


def synthetic_eye(px, py, w=64, h=40):
    """Light skin, a white sclera ellipse and a dark pupil disc at (px, py)."""
    img = np.full((h, w), 170, np.uint8)
    cv2.ellipse(img, (w // 2, h // 2), (26, 13), 0, 0, 360, 235, -1)
    cv2.circle(img, (int(px), int(py)), 8, 25, -1)
    return cv2.GaussianBlur(img, (3, 3), 0)


@pytest.mark.parametrize("px,py", [(22, 20), (32, 20), (42, 20), (32, 17), (32, 24)])
def test_pupil_found_near_true_position(px, py):
    cx, cy, conf = estimate_pupil(synthetic_eye(px, py))
    assert abs(cx - px) < 1.5 and abs(cy - py) < 1.5
    assert conf > 0.5


def test_pupil_position_is_monotonic_with_eye_movement():
    xs = [estimate_pupil(synthetic_eye(px, 20))[0] for px in range(20, 46, 4)]
    assert all(b > a for a, b in zip(xs, xs[1:]))


def test_pupil_none_on_empty_input():
    assert estimate_pupil(np.zeros((4, 4), np.uint8)) is None
    assert estimate_pupil(None) is None


FACE = os.path.join(HERE, "data", "face_sample.png")


@pytest.mark.skipif(not os.path.exists(FACE), reason="put a photo of your own face at tests/data/face_sample.png to enable this test")
def test_detector_finds_face_eyes_and_pupils_on_real_photo():
    img = cv2.imread(FACE)
    assert img is not None
    det = FaceEyeDetector()
    for _ in range(5):                                   # let the box tracker settle
        obs = det.detect(img)
    assert obs.face is not None
    assert len(obs.eyes) == 2
    assert obs.gaze is not None
    fx, fy, fw, fh = obs.face
    for e in obs.eyes:                                   # both eyes lie in the upper half of the face
        ex, ey, ew, eh = e.box
        assert fx <= ex and ex + ew <= fx + fw
        assert fy < ey < fy + 0.6 * fh
        assert e.ratio is not None and 0.2 < e.ratio[0] < 0.8


def test_detector_returns_nothing_for_blank_image():
    obs = FaceEyeDetector().detect(np.full((480, 640, 3), 128, np.uint8))
    assert obs.face is None and obs.gaze is None and obs.eyes == []
