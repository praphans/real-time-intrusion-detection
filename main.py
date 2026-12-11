"""Single-window Tkinter video intrusion monitor."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageTk

from alarm import AlarmManager
from detector import Detection, ModelLoadError, PersonDetector, PersonDetectorConfig
from zone_detector import Point, Polygon, ZoneDetector


ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = ROOT / "models" / "yolo11n.pt"
DEFAULT_ALARM = ROOT / "mixkit-classic-alarm-995.wav"
class IntrusionApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Real-time Intrusion Detection")
        self.root.geometry("1100x760")
        self.root.minsize(760, 540)

        self.detector: PersonDetector | None = None
        self.alarm = AlarmManager(DEFAULT_ALARM)
        self.alarm.initialize()
        self.alarm_enabled = tk.BooleanVar(value=True)
        self.alarm_enabled_event = threading.Event()
        self.alarm_enabled_event.set()
        self.audio_ready = self.alarm.status.available
        self.video_path: Path | None = None
        self.capture: cv2.VideoCapture | None = None
        self.worker: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.frames: queue.Queue[tuple[np.ndarray, list[Detection], bool, int, int] | None] = queue.Queue(maxsize=1)
        self.zone_points: list[Point] = []
        self.zone: Polygon = ()
        self.drawing_zone = False
        self.last_display_size = (1, 1)
        self._image: ImageTk.PhotoImage | None = None
        self.fps_value = tk.StringVar(value="0.0")
        self._last_frame_time: float | None = None

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._poll_frames()

    def _build_ui(self) -> None:
        self.root.configure(background="#edf1f5")
        style = ttk.Style(self.root)

        shell = ttk.Frame(self.root, padding=(12, 10), style="TFrame")
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.columnconfigure(1, weight=0, minsize=250)
        shell.rowconfigure(0, weight=1)

        video_frame = ttk.Frame(shell)
        video_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        video_frame.rowconfigure(0, weight=1)
        video_frame.columnconfigure(0, weight=1)
        self.preview = tk.Canvas(video_frame, background="#15191e", highlightthickness=0)
        self.preview.grid(row=0, column=0, sticky="nsew")
        self.preview.bind("<Button-1>", self.add_zone_point)
        self.preview.bind("<Double-Button-1>", self.finish_zone)
        self.preview.bind("<Configure>", self._on_preview_resize)

        side = ttk.Frame(shell, width=250)
        side.grid(row=0, column=1, sticky="nsew")
        side.grid_propagate(False)
        self.alert_card = tk.Frame(side, bg="#eb2020", height=190)
        self.alert_card.pack(fill="x", pady=(0, 12))
        self.alert_card.pack_propagate(False)
        self.alert_icon = tk.Label(self.alert_card, text="⚠", bg="#eb2020", fg="white", font=("Segoe UI Symbol", 48, "bold"))
        self.alert_icon.pack(pady=(18, 0))
        self.alert_text = tk.Label(self.alert_card, text="NORMAL", bg="#eb2020", fg="white", font=("Segoe UI", 21, "bold"), justify="center", wraplength=220)
        self.alert_text.pack(expand=True, fill="both", padx=12, pady=(0, 14))

        info = ttk.LabelFrame(side, text="System", padding=12)
        info.pack(fill="x")
        self.status = tk.StringVar(value="NORMAL")
        self.alarm_state = tk.StringVar(value="ALARM ON" if self.audio_ready else "AUDIO ERROR")
        ttk.Label(info, text="Status:", font=("Segoe UI", 12, "bold")).grid(row=0, column=0, sticky="w", pady=7)
        self.alarm_state_label = ttk.Label(info, textvariable=self.alarm_state, font=("Segoe UI", 11, "bold"), foreground="#d92323")
        self.alarm_state_label.grid(row=0, column=1, sticky="e", pady=7)
        self.audio_error = ttk.Label(info, text=self.alarm.status.error or "", foreground="#b42318", wraplength=220)
        self.audio_error.grid(row=1, column=0, columnspan=2, sticky="w")
        self.person_count = tk.StringVar(value="0")
        ttk.Label(info, text="People:", font=("Segoe UI", 11, "bold")).grid(row=2, column=0, sticky="w", pady=5)
        ttk.Label(info, textvariable=self.person_count, font=("Segoe UI", 11, "bold")).grid(row=2, column=1, sticky="e", pady=5)
        self.zone_debug = tk.StringVar(value="Zone: not set")
        ttk.Label(info, textvariable=self.zone_debug, font=("Segoe UI", 9), wraplength=220).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Label(info, text="FPS:", font=("Segoe UI", 12, "bold")).grid(row=4, column=0, sticky="w", pady=7)
        ttk.Label(info, textvariable=self.fps_value, font=("Segoe UI", 12, "bold")).grid(row=4, column=1, sticky="e", pady=7)
        ttk.Separator(info).grid(row=5, column=0, columnspan=2, sticky="ew", pady=12)
        self.alarm_switch = ttk.Checkbutton(info, text="Alarm Sound", variable=self.alarm_enabled, command=self.toggle_alarm)
        self.alarm_switch.grid(row=6, column=0, columnspan=2, sticky="w", pady=5)
        self._make_button(info, "🔊  Test Alarm", self.test_alarm, primary=True).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        info.columnconfigure(1, weight=1)

        controls = ttk.Frame(shell)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        for column in range(7):
            controls.columnconfigure(column, weight=1, uniform="control")
        self.start_button = self._make_button(controls, "▶  Play", self.start_detection, primary=True, state="disabled")
        self.start_button.grid(row=0, column=0, sticky="ew", padx=4)
        self._make_button(controls, "Ⅱ  Pause", self.pause_detection, primary=True).grid(row=0, column=1, sticky="ew", padx=4)
        self.stop_button = self._make_button(controls, "■  Stop", self.stop_detection, primary=True, state="disabled")
        self.stop_button.grid(row=0, column=2, sticky="ew", padx=4)
        self._make_button(controls, "▣  Draw Zone", self.begin_zone, primary=True).grid(row=0, column=3, sticky="ew", padx=4)
        self._make_button(controls, "✓  Finish Zone", self.finish_zone_button).grid(row=0, column=4, sticky="ew", padx=4)
        self._make_button(controls, "▤  Clear Zone", self.clear_zone).grid(row=0, column=5, sticky="ew", padx=4)
        self._make_button(controls, "📁  Select Video", self.open_video).grid(row=0, column=6, sticky="ew", padx=4)

        self.root.bind("<space>", self.toggle_playback)

    @staticmethod
    def _make_button(parent: tk.Widget, text: str, command: Any, *, primary: bool = False, state: str = "normal") -> tk.Button:
        background = "#0757b8" if primary else "#d5dbe4"
        foreground = "#ffffff" if primary else "#17212f"
        active_background = "#06458f" if primary else "#c1cad6"
        return tk.Button(
            parent,
            text=text,
            command=command,
            state=state,
            bg=background,
            fg=foreground,
            activebackground=active_background,
            activeforeground="#ffffff" if primary else "#111827",
            disabledforeground="#64748b",
            font=("Segoe UI", 11, "bold"),
            padx=12,
            pady=12,
            relief="flat",
            borderwidth=0,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground="#aab5c3",
            highlightcolor="#063f82",
        )

    def open_video(self) -> None:
        self.stop_detection()
        selected = filedialog.askopenfilename(
            title="Open video",
            filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv"), ("All files", "*.*")],
        )
        if not selected:
            return
        path = Path(selected)
        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            capture.release()
            messagebox.showerror("Cannot open video", f"OpenCV could not read:\n{path}")
            return
        self._release_capture()
        self.capture = capture
        self.video_path = path
        self.zone = ()
        self.zone_points.clear()
        self.drawing_zone = False
        self.zone_debug.set("Zone: draw and finish for this video")
        self.start_button.configure(state="normal")
        self.status.set(f"NORMAL — {path.name}")
        self._show_preview_frame()

    def start_detection(self) -> None:
        if self.drawing_zone:
            messagebox.showinfo("Finish the zone", "Click Finish Zone before starting playback.")
            return
        if self.capture is None or self.video_path is None or self.worker and self.worker.is_alive():
            return
        if self.detector is None:
            try:
                self.detector = PersonDetector(PersonDetectorConfig(model_path=DEFAULT_MODEL))
            except ModelLoadError as exc:
                messagebox.showerror("YOLO model unavailable", str(exc))
                return
        self.stop_event.clear()
        self.worker = threading.Thread(target=self._process_video, name="video-detection", daemon=True)
        self.worker.start()
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status.set("NORMAL — Detection running")

    def _process_video(self) -> None:
        assert self.capture is not None
        frame_index = 0
        cached_detections: list[Detection] = []
        active_count = 0
        while not self.stop_event.is_set():
            ok, frame = self.capture.read()
            if not ok:
                self._publish(None)
                return
            frame_index += 1
            inference_ran = False
            if frame_index % 3 == 1 or not cached_detections:
                try:
                    cached_detections = self.detector.detect(frame) if self.detector else []
                    inference_ran = True
                except Exception as exc:  # surface worker errors through UI status
                    self._publish_error(f"Detection error: {type(exc).__name__}")
                    cached_detections = []
            intrusions = [ZoneDetector.is_intrusion(item.bbox, self.zone) for item in cached_detections] if len(self.zone) >= 3 else []
            zone_hits = sum(intrusions)
            if inference_ran:
                active_count = active_count + 1 if any(intrusions) else 0
            intrusion = active_count >= 2
            if intrusion and self.alarm_enabled_event.is_set():
                if not self.alarm.start():
                    self._publish_error(self.alarm.status.error or "Alarm playback failed")
            else:
                self.alarm.stop()
            if len(self.zone) >= 3:
                overlay = frame.copy()
                cv2.fillPoly(overlay, [np.asarray(self.zone, dtype=np.int32)], (0, 0, 220))
                frame = cv2.addWeighted(overlay, 0.22, frame, 0.78, 0)
                cv2.polylines(frame, [np.asarray(self.zone, dtype=np.int32)], True, (0, 180, 255), 3)
            for detection, is_inside in zip(cached_detections, intrusions, strict=False):
                x1, y1, x2, y2 = detection.bbox
                color = (0, 0, 255) if is_inside else (40, 210, 90)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f"Person {detection.confidence:.2f}", (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                point = ZoneDetector.bottom_center(detection.bbox)
                cv2.circle(frame, point, 7, color, -1)
            self._publish((frame, cached_detections, intrusion, zone_hits, active_count))
            fps = self.capture.get(cv2.CAP_PROP_FPS) or 25.0
            self.stop_event.wait(max(0.001, 1.0 / min(fps, 30.0)))

    def _publish(self, result: tuple[np.ndarray, list[Detection], bool] | None) -> None:
        try:
            self.frames.put_nowait(result)
        except queue.Full:
            try:
                self.frames.get_nowait()
            except queue.Empty:
                pass
            try:
                self.frames.put_nowait(result)
            except queue.Full:
                pass

    def _publish_error(self, message: str) -> None:
        self.root.after(0, lambda: self.status.set(message))

    def _poll_frames(self) -> None:
        try:
            result = self.frames.get_nowait()
        except queue.Empty:
            result = ...
        if result is None:
            self.stop_detection(rewind=False)
            self._set_status("NORMAL", "NORMAL — End of video")
        elif result is not ...:
            frame, _detections, intrusion, zone_hits, confirmations = result
            self._set_status("INTRUSION DETECTED" if intrusion else "NORMAL")
            self.person_count.set(str(len(_detections)))
            if len(self.zone) < 3:
                self.zone_debug.set("Zone: not set")
            elif zone_hits:
                self.zone_debug.set(f"In zone: {zone_hits} • confirmation {min(confirmations, 2)}/2")
            else:
                self.zone_debug.set("In zone: 0")
            audio_status = self.alarm.status
            if audio_status.error:
                self.alarm_state.set("AUDIO ERROR")
                self.audio_error.configure(text=audio_status.error)
            elif audio_status.playing:
                self.alarm_state.set("ALARM ACTIVE")
                self.audio_error.configure(text="")
            elif not audio_status.enabled:
                self.alarm_state.set("ALARM OFF")
                self.audio_error.configure(text="")
            else:
                self.alarm_state.set("ALARM ON" if audio_status.available else "AUDIO ERROR")
            now = time.perf_counter()
            if self._last_frame_time is not None:
                self.fps_value.set(f"{1.0 / max(now - self._last_frame_time, 1e-6):.1f}")
            self._last_frame_time = now
            self._draw_frame(frame)
        self.root.after(20, self._poll_frames)

    def _show_preview_frame(self) -> None:
        if self.capture is None:
            return
        ok, frame = self.capture.read()
        if ok:
            self._draw_frame(frame)
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def _draw_frame(self, frame: np.ndarray) -> None:
        width, height = max(1, self.preview.winfo_width()), max(1, self.preview.winfo_height())
        h, w = frame.shape[:2]
        scale = min(width / w, height / h)
        size = (max(1, int(w * scale)), max(1, int(h * scale)))
        displayed = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(displayed, cv2.COLOR_BGR2RGB)
        self._image = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.last_display_size = size
        self.preview.delete("all")
        image_x, image_y = (width - size[0]) // 2, (height - size[1]) // 2
        self.preview.create_image(image_x, image_y, image=self._image, anchor="nw")
        if self.status.get() == "INTRUSION DETECTED":
            banner_width = min(size[0] - 24, 440)
            self.preview.create_rectangle(image_x + 14, image_y + 14, image_x + 14 + banner_width, image_y + 78, fill="#ef211b", outline="")
            self.preview.create_text(image_x + 28, image_y + 46, text="⚠  INTRUSION DETECTED", fill="white", anchor="w", font=("Segoe UI", 22, "bold"))

    def begin_zone(self) -> None:
        if self.capture is None:
            messagebox.showinfo("Open a video", "Open a video before drawing a restricted zone.")
            return
        self.stop_detection()
        self.drawing_zone = True
        self.zone_points.clear()
        self._show_preview_frame()
        self.status.set("Click points, then use Finish Zone (double-click also works)")

    def add_zone_point(self, event: tk.Event) -> None:
        if not self.drawing_zone or self.capture is None:
            return
        frame_w = self.capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        frame_h = self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        canvas_w, canvas_h = self.preview.winfo_width(), self.preview.winfo_height()
        shown_w, shown_h = self.last_display_size
        offset_x, offset_y = (canvas_w - shown_w) / 2, (canvas_h - shown_h) / 2
        point = ZoneDetector.canvas_to_frame(
            (event.x, event.y),
            frame_size=(int(frame_w), int(frame_h)),
            image_rect=(offset_x, offset_y, shown_w, shown_h),
        )
        if point is not None:
            self.zone_points.append(point)
            self._show_preview_frame()
            self._draw_zone_preview()

    def _draw_zone_preview(self) -> None:
        if len(self.zone_points) < 1:
            return
        canvas_w, canvas_h = self.preview.winfo_width(), self.preview.winfo_height()
        shown_w, shown_h = self.last_display_size
        offset_x, offset_y = (canvas_w - shown_w) / 2, (canvas_h - shown_h) / 2
        frame_w = self.capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        frame_h = self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        mapped = [
            ZoneDetector.frame_to_canvas(
                point,
                frame_size=(int(frame_w), int(frame_h)),
                image_rect=(offset_x, offset_y, shown_w, shown_h),
            )
            for point in self.zone_points
        ]
        for x, y in mapped:
            self.preview.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#ffb020", outline="")
        if len(mapped) > 1:
            self.preview.create_line(*[coordinate for point in mapped for coordinate in point], fill="#ffb020", width=2)

    def _on_preview_resize(self, _event: tk.Event) -> None:
        if self.drawing_zone and self.zone_points:
            self.root.after_idle(self._redraw_zone_draft)

    def _redraw_zone_draft(self) -> None:
        if self.drawing_zone and self.capture is not None:
            self._show_preview_frame()
            self._draw_zone_preview()

    def finish_zone(self, _event: tk.Event | None = None) -> None:
        if not self.drawing_zone:
            return
        try:
            committed_zone = ZoneDetector.commit(self.zone_points)
        except ValueError as exc:
            messagebox.showerror("Invalid zone", str(exc))
            return
        self.zone = committed_zone
        self.zone_points = list(committed_zone)
        self.drawing_zone = False
        self.zone_debug.set("Zone: active")
        self.status.set("NORMAL — Restricted zone set")
        self._show_preview_frame()
        self._draw_zone_preview()

    def finish_zone_button(self) -> None:
        self.finish_zone()

    def clear_zone(self) -> None:
        self.stop_detection(rewind=False)
        self.zone_points.clear()
        self.zone = ()
        self.drawing_zone = False
        self.zone_debug.set("Zone: not set")
        self._show_preview_frame()
        self.status.set("NORMAL")

    def toggle_alarm(self) -> None:
        enabled = self.alarm_enabled.get()
        if enabled:
            self.alarm_enabled_event.set()
        else:
            self.alarm_enabled_event.clear()
        self.root.after(0, lambda: self.alarm.set_enabled(enabled))
        self.alarm_state.set("ALARM ON" if enabled else "ALARM OFF")
        self.alarm_state_label.configure(foreground="#d92323" if enabled else "#475569")

    def test_alarm(self) -> None:
        if not self.alarm.status.available:
            messagebox.showwarning("Alarm unavailable", self.alarm.status.error or "The alarm audio could not be loaded.")
            return
        if not self.alarm_enabled.get():
            messagebox.showinfo("Alarm is off", "Turn Alarm Sound on before testing it.")
            return
        self.alarm.start()
        self.root.after(2500, self.alarm.stop)

    def toggle_playback(self, _event: tk.Event) -> None:
        if self.worker and self.worker.is_alive():
            self.stop_detection()
        else:
            self.start_detection()

    def pause_detection(self) -> None:
        if self.worker and self.worker.is_alive():
            self.stop_detection(rewind=False)
            self._set_status("NORMAL", "NORMAL — Paused")

    def _set_status(self, state: str, detail: str | None = None) -> None:
        self.status.set(detail or state)
        intrusion = state == "INTRUSION DETECTED"
        color = "#eb2020" if intrusion else "#16a34a"
        self.alert_card.configure(background=color)
        self.alert_icon.configure(background=color, text="⚠" if intrusion else "✓")
        self.alert_text.configure(background=color, text="INTRUSION\nDETECTED" if intrusion else "NORMAL")

    def stop_detection(self, *, rewind: bool = True) -> None:
        self.stop_event.set()
        if self.worker and self.worker.is_alive() and self.worker is not threading.current_thread():
            self.worker.join(timeout=2)
        self.worker = None
        self.alarm.stop()
        self.stop_button.configure(state="disabled")
        self.start_button.configure(state="normal" if self.capture else "disabled")
        if rewind and self.capture is not None:
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def _release_capture(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None

    def close(self) -> None:
        self.stop_detection()
        self._release_capture()
        self.alarm.shutdown()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    IntrusionApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
