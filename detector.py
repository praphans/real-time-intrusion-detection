"""Small local YOLO adapter for person detection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


class ModelLoadError(RuntimeError):
    """Raised when the configured local YOLO model cannot be loaded."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonDetectorConfig:
    model_path: Path
    confidence_threshold: float = 0.45

    def __post_init__(self) -> None:
        if not 0.0 < self.confidence_threshold <= 1.0:
            raise ValueError("confidence threshold must be between 0 and 1")


@dataclass(frozen=True, slots=True)
class Detection:
    bbox: tuple[int, int, int, int]
    confidence: float


class PersonDetector:
    """Load one local YOLO model and return only class-0 person detections."""

    def __init__(
        self,
        config: PersonDetectorConfig,
        *,
        model_loader: Callable[[str], Any] | None = None,
    ) -> None:
        if model_loader is None and not config.model_path.is_file():
            raise ModelLoadError(f"local YOLO model is missing: {config.model_path}")
        try:
            self._model = (model_loader or _load_yolo)(str(config.model_path))
        except Exception as exc:  # noqa: BLE001 - backend errors vary by install
            raise ModelLoadError("local YOLO model could not be initialized") from exc
        self._confidence_threshold = config.confidence_threshold

    def detect(self, frame: Any) -> list[Detection]:
        results = self._model.predict(
            source=frame,
            classes=[0],
            conf=self._confidence_threshold,
            verbose=False,
        )
        if not results or getattr(results[0], "boxes", None) is None:
            return []

        boxes = results[0].boxes
        coordinates = _as_rows(getattr(boxes, "xyxy", []))
        confidences = _as_values(getattr(boxes, "conf", []))
        classes = _as_values(getattr(boxes, "cls", []))
        detections: list[Detection] = []
        for row, confidence, class_id in zip(coordinates, confidences, classes, strict=False):
            if int(class_id) != 0 or confidence < self._confidence_threshold:
                continue
            x1, y1, x2, y2 = (int(round(value)) for value in row[:4])
            detections.append(Detection(bbox=(x1, y1, x2, y2), confidence=confidence))
        return detections


def _load_yolo(path: str) -> Any:
    from ultralytics import YOLO

    return YOLO(path)


def _as_rows(values: Any) -> list[list[float]]:
    values = _to_list(values)
    return [list(row) for row in values]


def _as_values(values: Any) -> list[float]:
    return [float(value) for value in _to_list(values)]


def _to_list(values: Any) -> Any:
    if hasattr(values, "detach"):
        return values.detach().cpu().tolist()
    if hasattr(values, "tolist"):
        return values.tolist()
    return values
