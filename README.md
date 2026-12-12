# Real-time Intrusion Detection

A desktop app that detects people in video and alerts when they enter a defined restricted zone. All processing runs locally.

## Screenshots

### Automatic monitoring dashboard

![Automatic monitoring dashboard](img.png)

## Run

Install Python 3.10 or later, then install the dependencies and start the app:

```bash
python -m pip install -r requirements.txt
python main.py
```

Python must include Tkinter. The project also requires `models/yolo11n.pt` and `mixkit-classic-alarm-995.wav`.

## Usage

1. Select **Open Video**.
2. Select **Draw Restricted Zone**, click at least three points, then double-click to finish.
3. Select **Start Detection**.

Press Space to start or pause detection. Supported formats are MP4, AVI, MOV, and MKV, depending on the installed OpenCV video backend.

## Tests

```bash
python -m pytest -q
```
