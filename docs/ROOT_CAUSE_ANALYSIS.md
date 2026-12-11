# Root Cause Analysis: Zone Overlay and Intrusion Alarm

## Scope/evidence

Analysis is limited to the existing standalone Tkinter/OpenCV application in
this project. No server, database, or persistent state is required. The
project structure and runtime flows are documented in
[PROJECT_INSPECTION.md](./PROJECT_INSPECTION.md).

## Issue A — zone overlay disappears during playback

### Root cause

Zone drawing has two distinct states:

1. Clicked points are added to `IntrusionApp.zone_points` and drawn as temporary
   Tk Canvas items by `_draw_zone_preview()`.
2. Only `finish_zone()` copies those points into `IntrusionApp.zone`.

`finish_zone()` is currently bound only to a double-click event. There is no
visible Finish Zone control. Meanwhile `_draw_frame()` calls
`self.preview.delete("all")` for every video frame, removing the temporary
Canvas lines. Therefore, if the user starts/resumes playback without the
double-click commit having fired, the polygon disappears on the next rendered
frame. This matches the supplied screenshot: the polygon is visible as the
temporary orange Canvas outline, while the committed-zone red fill used by the
worker is absent.

For a committed polygon, the worker draws the zone into each processed frame
before publishing it; resizing that complete frame preserves alignment. The
loss occurs at the drawing-to-committed-state transition, not from a video
resize transform.

### Related lifecycle findings

- `begin_zone()` clears both the active polygon and draft points, so starting a
  new drawing intentionally replaces the previous zone.
- `open_video()` currently leaves an existing zone in source-pixel coordinates;
  a zone drawn for a different resolution may therefore misalign with another
  video.
- No seek control/API exists in the current UI. Pause currently stops the worker
  at the current capture position; Stop rewinds. Seek behavior is therefore not
  currently implemented or testable through the application.

## Issue B — intrusion alarm does not trigger

### Root cause

This is downstream of the same uncommitted-zone state. `_process_video()` checks
`len(self.zone) >= 3`, not `zone_points`. If the user sees draft points but
`finish_zone()` did not commit them, `intrusions` is always an empty list,
`active_count` resets to zero on every inference, and the worker calls
`AlarmManager.stop()` on every frame. Person detection can still display a box,
which explains the screenshot showing one detected person and NORMAL status
while the drawn draft zone overlaps the person.

The point-in-polygon implementation itself passes a regression case matching
the approximate screen geometry in the screenshot: the person's bottom-center
falls inside the shown quadrilateral. AlarmManager's Pygame loop/duplicate guard
also passes its unit tests and a local mixer playback smoke check. Thus neither
is the primary cause for the screenshot state.

## Detection-to-alarm path checked

```text
YOLO class 0
  -> bbox in source-frame pixel coordinates
  -> bottom-center = ((x1+x2)//2, y2)
  -> point-in-polygon against committed `self.zone`
  -> two consecutive inference results inside
  -> AlarmManager.start() if alarm-enabled event is set
```

Secondary limitations are that confidence/model errors are not consistently
visible in the main status panel, and confirmation count is not reset when the
zone is cleared/replaced or video source is changed. These can produce stale
state or poor diagnostics, but do not explain the supplied screenshot as
directly as the uncommitted-zone issue.

## Planned minimal correction

1. Add an explicit **Finish Zone** action in the existing UI, retaining
   double-click completion as a shortcut.
2. Keep the committed zone as the authoritative geometry and always render it
   from that state on each playback frame; draft points remain visible until
   completion/cancel.
3. Make playback refuse to start while a draft polygon is incomplete, with a
   clear instruction to finish or clear the draft.
4. Reset intrusion confirmation when zone/video state changes.
5. Surface the current inside-person count and confirmation progress; expose
   detection/alarm failures without swallowing exceptions.
6. Add video seek support or explicitly keep it out of the supported controls;
   if implemented, zone points remain in source-frame coordinates and are
   rendered through the same frame-to-canvas transform after seeking/resizing.

## Implemented correction

- Added an explicit **Finish Zone** button; double-click remains a shortcut.
- Kept the existing committed zone while a replacement draft is being drawn.
- Prevented playback from starting while a draft is incomplete.
- Added `ZoneDetector.commit()` so validation and the draft-to-active transition
  are a single operation.
- Centralized frame/canvas transforms and reject clicks in letterbox bars.
- Cleared active zone state when selecting a different video to prevent stale
  source-pixel coordinates from being reused at a different resolution.
- Added visible zone-hit and confirmation progress, a translucent active-zone
  overlay, and a marker at every detected bottom-center reference point.

## Verification results

- Pytest suite: 15 passed.
- Python compile check: passed.
- `git diff --check`: passed.
- Local YOLO on the supplied video at frame 2,070: detected 2 persons; one
  sample bbox was `(1281, 599, 1581, 1078)` with confidence `0.862`.
- Tkinter + real OpenCV video + real Pygame Mixer runtime loop was exercised
  with a deterministic detector seam; active intrusion started the real mixer.
- A full-resolution YOLO+Tk hidden-window harness exceeded 60 seconds and was
  terminated. The YOLO/video and Tk/video/alarm parts were verified separately;
  an interactive desktop run with the user's exact polygon/video remains the
  final environment-dependent check.

## Remaining scope limitation

The application still has no seek slider, and Pause currently stops frame
processing at the current capture position. Zone geometry remains tied to the
selected video's source resolution; switching files clears the zone and asks
the user to draw it again. The currently requested disappearing-zone/alarm
path is corrected without adding persistence or a new architecture.

