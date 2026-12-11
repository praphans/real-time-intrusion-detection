# Cleanup Report: Simplified Tkinter Rebuild

## Inspection scope

- Target: `D:\project\real-time-intrusion-detection`
- Requested runtime: Python, Tkinter, OpenCV, NumPy, local YOLO, Pygame
- Current runtime: Streamlit application with a multi-package pipeline
- Reference skills: `D:\project\arissa-erp\.agents\skills` (read-only)
- Incorrect requested reference path: `D:\project\arissa-erp.agents\skills`
  does not exist on this machine.

No target files have been deleted, moved, or overwritten during this inspection.

## Current findings

### Existing implementation

The target currently contains:

- Streamlit entry point in `app.py`.
- Orchestration/configuration in `core/`.
- Camera, motion, YOLO, tracking, zone, intrusion, audio, and monitoring code
  in `modules/`.
- Streamlit dashboard, monitoring, settings, and zone editor in `ui/`.
- 29 Pytest tests covering the existing pipeline.
- `requirements.txt` containing OpenCV, NumPy, Ultralytics, Streamlit, Pygame,
  Pillow, and Pytest.

The existing detection and geometry code is reusable in principle, but its
interfaces are coupled to the Streamlit/session-state architecture and are
larger than the requested single-window desktop application. The new design
will use a small Tkinter controller and retain only the useful detection,
zone, and alarm behavior.

### Assets verified

| Asset | Evidence | Proposed action |
|---|---:|---|
| `mixkit-classic-alarm-995.wav` | 886,612 bytes; valid WAV used by the current alarm tests | Retain unchanged |
| `models/yolo11n.pt` | 5,613,764 bytes; local YOLO weight used by real inference smoke tests | Retain unchanged |
| `worker-zone-detection.mp4` | 12,596,893 bytes; OpenCV opens it at 1920x1080, 59.94 FPS, 4,548 frames | Retain unchanged as user-provided test input |
| `img.png` | 1,536x1,024 image; only referenced by the old README screenshot | Retain for now; not safe to delete without ownership confirmation |
| `img.jpg` | 1,366x876 image; no source reference found | Retain for now; not safe to delete without ownership confirmation |

## Proposed destructive cleanup

The following items are proposed for deletion because they implement or document
the incompatible Streamlit architecture and are not needed by the requested
Tkinter application:

| Path | Reason |
|---|---|
| `app.py` | Streamlit entry point; replaced by `main.py`. |
| `core/` | Multi-module orchestration/configuration layer coupled to the old UI. |
| `modules/` | Existing modules will be replaced by smaller root-level desktop modules; useful algorithms will be reimplemented or selectively ported after tests. |
| `ui/` | Streamlit-only dashboard, settings, monitoring, and zone editor. |
| `tests/` | Existing tests target the old architecture; they will be replaced with focused tests for `detector.py`, `zone_detector.py`, and `alarm.py`. |
| `docs/SKILL_MAPPING.md` | Documents the old Streamlit architecture and prior workflow, not the simplified application. |
| `docs/TECHNICAL_DESIGN.md` | Describes the old Streamlit pipeline and must be replaced with Tkinter design documentation. |
| `docs/USER_GUIDE.md` | Describes Streamlit operation and must be replaced with desktop-app instructions. |
| `requirements.txt` | Will be rewritten to remove Streamlit, Pillow, and Pytest-only runtime assumptions; this is a replacement, not an immediate deletion. |
| `.pytest_cache/` and Python `__pycache__/` directories | Generated tooling caches, not source or user data. |

### Files explicitly not proposed for deletion

- `.git/` repository metadata.
- `mixkit-classic-alarm-995.wav`.
- `models/yolo11n.pt` and `models/README.md`.
- `worker-zone-detection.mp4`.
- `img.jpg` and `img.png`, pending user ownership clarification.
- `.venv/`, which is a local development environment and is not application
  source; it will remain outside the simplified source structure unless the
  user separately requests environment cleanup.

## Target structure after approved cleanup

```text
real-time-intrusion-detection/
├── main.py
├── detector.py
├── zone_detector.py
├── alarm.py
├── requirements.txt
├── README.md
├── models/
│   └── README.md
├── assets/
│   └── (optional; the supplied WAV remains at its requested root path)
└── tests/
    ├── test_detector.py
    ├── test_zone_detector.py
    └── test_alarm.py
```

The test video and YOLO weight remain available in their current locations.
Runtime polygons, frames, detections, and alarm state remain in RAM only.

## Verification performed during inspection

- Existing Pytest suite: `29 passed in 0.35s`.
- OpenCV opened the supplied MP4 and reported 4,548 frames.
- Existing source references show Streamlit is a runtime dependency and the
  current entry point is `app.py`.
- Reference skill manifest: 272 files, SHA-256 unchanged before/after reading.

## Approval gate

This report intentionally stops before destructive cleanup. Approval is required
before deleting the proposed obsolete source and documentation files.

