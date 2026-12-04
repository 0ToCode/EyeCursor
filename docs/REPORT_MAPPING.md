# Mapping between the project report and the program

Use these answers to fill the yellow `[CONFIRM]` items of the report (Chapter 5) and to explain the project in the viva.

| Report item | What this program does |
|---|---|
| Detection method (5.4, Fig 7) | OpenCV Haar cascades: `haarcascade_frontalface_default.xml` for the face (frame shrunk to 360 px width, `scaleFactor=1.15`, `minNeighbors=5`); `haarcascade_eye.xml` for the eyes inside the upper face region (`scaleFactor=1.1`, `minNeighbors=5`). Grayscale + histogram equalisation. |
| Pupil / eye position (5.5) | Inside each eye box: Gaussian blur, darkest 12 % of the pixels, largest connected blob, intensity-weighted centroid. Position relative to the eye box = gaze ratio. Both eyes are averaged. |
| Mirror image (5.3) | Yes, `cv2.flip(frame, 1)` (setting "Mirror image", default on). |
| Calibration (5.6) | 9 targets (3 x 3 grid, 8 % away from the screen edges). 0.9 s to settle + 1.3 s of recording per target, median per target. SPACE starts it, ESC cancels. x_min/x_max/y_min/y_max are extrapolated to the screen edges. |
| Smoothing factor a (5.8, Table 6) | Default **0.2**, adjustable 0.05 - 1.00 in the UI. Extra steadiness steps (mention in 5.8): median of the last 5 eye measurements before mapping, and a dead zone of 15 px (adjustable 0 - 60) after the exponential filter. |
| Camera resolution | Requested 640 x 480. |
| Calibration points (Table 6) | 9 |
| Detector settings (Table 6) | see "Detection method" above |
| Exit key | **ESC** or **F8** switches cursor control off (window in focus); closing the window ends the program and releases the camera. |
| PyAutoGUI fail-safe (5.9) | Fail-safe stays **on**. The cursor is clamped to 3 px inside the screen edges so that the eyes alone never trigger it; moving the physical mouse into a corner stops control. `pyautogui.PAUSE = 0`. |
| Click / blink / gesture | **Implemented as an optional feature (off by default):** *dwell click* (gaze still for 1.2 s inside a 60 px circle) and *long-blink click* (both eyes closed 0.2 - 1.2 s, measured while the face is still detected). `pyautogui.click()`. **The report currently says clicking is not implemented - update Chapter 1.6, 3.3, 5 (new section 'Click actions'), 7.3 and 8.4 before submitting.** No right-click, double-click, drag or scroll. |
| Backend structure (Chapter 4/5) | `camera.py` (acquisition), `detector.py` (detection/tracking/pupil), `calibration.py` (calibration + mapping), `mapper.py` (filter + clamp), `controller.py` (PyAutoGUI), `engine.py` (real-time loop). |
| Development environment (5.1) | Python 3.9+ ; OpenCV 4.x ; NumPy ; PyAutoGUI ; Tkinter (UI). *Fill in your own versions with `pip list`.* |

Results in Chapter 6 (frames per second, accuracy, test cases) must be measured **on your own computer** - run the tests in Chapter 6 and
write down the real numbers. The status panel of the program shows the current frames per second.
