from __future__ import annotations

from pathlib import Path

import pytest

from detector import Detection, PersonDetector, PersonDetectorConfig, ModelLoadError


class FakeBoxes:
    xyxy = [[1, 2, 31, 42], [4, 5, 15, 20]]
    conf = [0.91, 0.88]
    cls = [0, 2]


class FakeResult:
    boxes = FakeBoxes()


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def predict(self, **kwargs: object) -> list[FakeResult]:
        self.calls.append(kwargs)
        return [FakeResult()]


def test_person_detector_returns_only_person_class() -> None:
    model = FakeModel()
    detector = PersonDetector(
        PersonDetectorConfig(model_path=Path("local.pt"), confidence_threshold=0.4),
        model_loader=lambda _path: model,
    )

    detections = detector.detect("frame")

    assert detections == [Detection(bbox=(1, 2, 31, 42), confidence=0.91)]
    assert model.calls[0]["classes"] == [0]
    assert model.calls[0]["conf"] == 0.4


def test_person_detector_rejects_missing_model(tmp_path: Path) -> None:
    with pytest.raises(ModelLoadError, match="missing"):
        PersonDetector(PersonDetectorConfig(model_path=tmp_path / "missing.pt"))


def test_person_detector_rejects_invalid_confidence() -> None:
    with pytest.raises(ValueError, match="confidence"):
        PersonDetectorConfig(model_path=Path("local.pt"), confidence_threshold=1.1)

