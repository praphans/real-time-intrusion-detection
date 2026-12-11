# Project Structure & Runtime Inspection

## Scope and constraints

- Inspected project: `D:\project\real-time-intrusion-detection`
- Runtime type: standalone Python/Tkinter desktop application
- Source files were not changed during Phase 1.
- No backend, database, server, or persistent zone/configuration storage exists.
- User-provided video, alarm WAV, local model, images, and Git metadata are retained.

## Directory tree

```text
real-time-intrusion-detection/
├── main.py                         Tkinter UI, video worker, zone state, alarm coordination
├── detector.py                     Local Ultralytics YOLO person adapter
├── zone_detector.py                Polygon validation and bottom-center geometry
├── alarm.py                        Pygame mixer alarm lifecycle
├── requirements.txt                Python runtime/test packages
├── README.md                       Install/run/user instructions
├── .gitignore
├── mixkit-classic-alarm-995.wav    Supplied alarm audio
├── worker-zone-detection.mp4       User-provided test video
├── img.png                         Existing image/reference asset
├── models/
│   ├── README.md
│   └── yolo11n.pt                  Local YOLO weights
├── tests/
│   ├── test_detector.py
│   ├── test_zone_detector.py
│   └── test_alarm.py
└── docs/
    ├── CLEANUP_REPORT.md
    └── PROJECT_INSPECTION.md
```

`.git/`, `.venv/`, `__pycache__/`, and `.pytest_cache/` also exist. The last
three are development environment/cache directories, not application source.
Legacy `core/`, `modules/`, `ui/`, and `assets/` directories exist but contain
no source files after the previously approved cleanup.

## Technology stack and dependencies

| Concern | Existing technology |
|---|---|
| Language / desktop UI | Python 3.12 in local `.venv`; Tkinter/ttk and Tk Canvas |
| Video decode / drawing | OpenCV (`opencv-python`) |
| Image arrays | NumPy |
| Local person inference | Ultralytics YOLO using `models/yolo11n.pt` |
| Audio | Pygame Mixer |
| Tk image conversion | Pillow |
| Tests | Pytest |

`requirements.txt` contains OpenCV, NumPy, Ultralytics, Pygame, Pillow, and
Pytest. There is no `package.json`, `pyproject.toml`, Vite/Electron config, or
other application framework manifest. No storage dependency or server framework
is present.

## Application architecture

The design is a single Tkinter process. `IntrusionApp` in `main.py` owns the
window, `VideoCapture`, ephemeral zone points/polygon, inference worker, and
status presentation. `PersonDetector`, `ZoneDetector`, and `AlarmManager` are
small local helpers. A max-size-one `queue.Queue` transfers rendered frames
from the worker to Tk's polling callback. All zone, detection, and alarm state
is in RAM.

## Startup flow

```text
python main.py
  -> main() creates Tk root
  -> IntrusionApp initializes AlarmManager and Tk state
  -> _build_ui() creates preview, status panel, and controls
  -> _poll_frames() is scheduled every 20 ms
  -> Open Video selects a local file and opens cv2.VideoCapture
  -> Start Detection loads the local YOLO model once and starts a worker thread
```

## Video processing flow

```text
VideoCapture.read()
  -> every third frame (or while no cached detections), PersonDetector.detect()
  -> detection bbox/confidence in source-frame pixel coordinates
  -> ZoneDetector checks each bottom-center against self.zone
  -> two consecutive inference results inside the zone confirm intrusion
  -> OpenCV draws zone, person boxes, confidence, and foot-point marker
  -> bounded queue drops stale frame and keeps newest result
  -> _poll_frames() updates Tk status/FPS/count and displays the frame
```

The supplied video is 1920x1080, approximately 59.94 FPS, 4,548 frames; OpenCV
reports it opens successfully.

## Zone drawing flow

`begin_zone()` sets `drawing_zone`, clears previous points and polygon, and
shows a preview frame. Canvas mouse clicks are converted from the fitted image
area back to source-frame coordinates using the displayed dimensions and letterbox
offset. Points are stored in `zone_points` (RAM). `finish_zone()` validates the
polygon and copies it to `self.zone`; only `self.zone` is consumed by the
intrusion worker and by the persistent video overlay. `_draw_frame()` deletes
all Canvas items before drawing the next video image.

Current completion UI is only the `<Double-Button-1>` binding on the preview;
there is no explicit Finish/Complete Zone button. This makes the transition
from temporary points to the active zone implicit.

## Intrusion detection flow

YOLO class-0 detections become `Detection(bbox, confidence)`. The foot point is
`((x1+x2)//2, y2)`. `ZoneDetector.contains()` performs a ray-crossing polygon
test and treats polygon-edge points as inside. In `main.py`, `zone_hits` is
computed only when `len(self.zone) >= 3`; otherwise there can be no intrusion.
An `active_count` increments on inference results with any in-zone detection,
resets on an inference with none, and confirms at two results. Each person box
is colored red if its foot point is inside and green otherwise.

## Alarm and notification flow

`AlarmManager.initialize()` checks/loads the supplied WAV into Pygame Mixer.
The video worker calls `start()` after intrusion confirmation when the alarm
event is enabled, otherwise it calls `stop()`. `start()` loops audio and avoids
duplicate playback using in-memory status. The Tk poll callback displays
`ALARM ACTIVE` or an `AUDIO ERROR` if the manager reports one. There is no OS
notification subsystem; the in-app alert card is the notification mechanism.

## Existing configuration/state storage

- Model/alarm paths are Python constants in `main.py`.
- Polygon points and the committed polygon are `IntrusionApp` instance fields.
- Detection confirmation, current detections, queue frames, and alarm status are
  process memory only.
- No JSON/YAML/CSV/database/local-storage persistence is implemented.

## Components relevant to the reported issues

- `main.py`: `_build_ui`, `begin_zone`, `add_zone_point`, `finish_zone`,
  `_draw_zone_preview`, `_draw_frame`, `_process_video`, `_poll_frames`.
- `zone_detector.py`: `validate`, `bottom_center`, `contains`, `is_intrusion`.
- `detector.py`: `PersonDetector.detect` and YOLO output-to-frame coordinates.
- `alarm.py`: `initialize`, `start`, `stop`, `status`.
- `tests/test_zone_detector.py`, `tests/test_detector.py`,
  `tests/test_alarm.py`.

