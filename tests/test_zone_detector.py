from __future__ import annotations

import pytest

from zone_detector import ZoneDetector, ZoneValidationError


SQUARE = ((0, 0), (100, 0), (100, 100), (0, 100))


def test_bottom_center_is_used_as_person_reference_point() -> None:
    assert ZoneDetector.bottom_center((20, 20, 40, 80)) == (30, 80)


def test_zone_contains_inside_outside_and_boundary_points() -> None:
    assert ZoneDetector.contains((50, 50), SQUARE) is True
    assert ZoneDetector.contains((150, 50), SQUARE) is False
    assert ZoneDetector.contains((0, 50), SQUARE) is True


def test_zone_rejects_polygons_with_fewer_than_three_points() -> None:
    with pytest.raises(ZoneValidationError, match="three"):
        ZoneDetector.validate(((0, 0), (1, 1)))


def test_zone_detects_intrusion_from_bottom_center() -> None:
    assert ZoneDetector.is_intrusion((40, 0, 60, 80), SQUARE) is True
    assert ZoneDetector.is_intrusion((140, 0, 160, 80), SQUARE) is False


def test_person_bottom_center_inside_drawn_quadrilateral_triggers_zone() -> None:
    drawn_zone = ((255, 380), (744, 237), (950, 416), (625, 664))

    assert ZoneDetector.bottom_center((530, 128, 654, 539)) == (592, 539)
    assert ZoneDetector.is_intrusion((530, 128, 654, 539), drawn_zone) is True


def test_finishing_zone_commits_points_as_playback_geometry() -> None:
    draft = [(0, 0), (100, 0), (100, 100), (0, 100)]

    committed = ZoneDetector.commit(draft)

    assert committed == ((0, 0), (100, 0), (100, 100), (0, 100))
    assert ZoneDetector.is_intrusion((40, 0, 60, 80), committed) is True


def test_finishing_invalid_zone_does_not_commit_partial_points() -> None:
    with pytest.raises(ZoneValidationError):
        ZoneDetector.commit(((0, 0), (1, 1)))


def test_canvas_and_frame_coordinates_round_trip_after_resize() -> None:
    frame_size = (1920, 1080)
    image_rect = (20.0, 40.0, 960.0, 540.0)
    source_point = (640, 720)

    canvas_point = ZoneDetector.frame_to_canvas(source_point, frame_size=frame_size, image_rect=image_rect)
    restored = ZoneDetector.canvas_to_frame(canvas_point, frame_size=frame_size, image_rect=image_rect)

    assert restored == source_point


def test_canvas_click_in_letterbox_area_is_rejected() -> None:
    assert ZoneDetector.canvas_to_frame(
        (5, 100),
        frame_size=(1920, 1080),
        image_rect=(20, 40, 960, 540),
    ) is None

