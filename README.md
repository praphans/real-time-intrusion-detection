# Real-time Intrusion Detection

A small local desktop application that opens a video file, detects people with
a local YOLO model, checks a user-drawn restricted polygon, and plays the
supplied alarm when an intrusion is confirmed. The interface is one Tkinter
window; frames, polygon points, and detections are kept in memory only.

## Screenshots

### Automatic monitoring dashboard

![PyroGuard automatic monitoring dashboard](img.png)

## Requirements

- Python 3.10 or newer
- Windows/macOS/Linux with a Tk-enabled Python installation
- A compatible local Ultralytics YOLO model at `models/yolo11n.pt`
- The supplied `mixkit-classic-alarm-995.wav` file in the project root

No model is fabricated. The existing local `models/yolo11n.pt` is retained.

## Install

```powershell
cd D:\project\real-time-intrusion-detection
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If `.venv` already exists, skip the `py -3 -m venv .venv` line. Always
activate `.venv` before installing or running the app. The error
`ModuleNotFoundError: No module named 'cv2'` means the selected Python
interpreter does not have this project's OpenCV dependency; it does not mean
the import name should be changed. The pip package is `opencv-python`, while
its Python import name is `cv2`.

## Run

```powershell
.\.venv\Scripts\python.exe main.py
```

Alternatively, after activating the environment, run `python main.py`.

Choose **Open Video**, then **Start Detection**. Choose **Draw Restricted
Zone**, click at least three points on the preview, and double-click to finish.
The point at the bottom-center of each person box is used for zone membership.
Use **Clear Restricted Zone** to remove it. Press Space to start/pause processing.

Supported inputs are MP4, AVI, MOV, and MKV when the installed OpenCV backend
can decode them. The supplied `worker-zone-detection.mp4` is retained as a
read-only test video. The application never records or exports video.

The default model path is `models/yolo11n.pt`. If using different weights,
update `DEFAULT_MODEL` near the top of `main.py`; do not enable runtime model
downloads. The alarm always uses the supplied WAV file. Alarm playback can be
disabled with **Alarm ON**.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests cover local person-result parsing, polygon geometry, and alarm
playback behavior. GUI/video integration should also be checked manually with
the included test video because Tkinter display and audio devices are platform
dependent.

## Privacy

There is no database, API server, event history, configuration persistence,
snapshot capture, video recording, cloud service, or external inference API.
Video frames and zones are processed locally and discarded when the program
closes.
