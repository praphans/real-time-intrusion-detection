"""Restricted-zone polygon geometry kept only in process memory."""

from __future__ import annotations

from typing import TypeAlias


Point: TypeAlias = tuple[int, int]
Polygon: TypeAlias = tuple[Point, ...]


class ZoneValidationError(ValueError):
    """Raised when a restricted zone cannot form a polygon."""


class ZoneDetector:
    @classmethod
    def commit(cls, points: list[Point] | Polygon) -> Polygon:
        """Validate a drawing draft and freeze it as active zone geometry."""
        polygon = tuple((int(x), int(y)) for x, y in points)
        cls.validate(polygon)
        return polygon

    @staticmethod
    def validate(polygon: Polygon) -> None:
        if len(polygon) < 3:
            raise ZoneValidationError("restricted zone needs at least three points")
        if len(set(polygon)) < 3:
            raise ZoneValidationError("restricted zone points must be distinct")

    @staticmethod
    def bottom_center(bbox: tuple[int, int, int, int]) -> Point:
        x1, _y1, x2, y2 = bbox
        return ((x1 + x2) // 2, y2)

    @staticmethod
    def canvas_to_frame(
        point: tuple[float, float],
        *,
        frame_size: tuple[int, int],
        image_rect: tuple[float, float, float, float],
    ) -> Point | None:
        """Map a canvas click into source pixels; return None in letterbox bars."""
        x, y = point
        offset_x, offset_y, shown_width, shown_height = image_rect
        frame_width, frame_height = frame_size
        if shown_width <= 0 or shown_height <= 0 or frame_width <= 0 or frame_height <= 0:
            return None
        relative_x, relative_y = x - offset_x, y - offset_y
        if not (0 <= relative_x < shown_width and 0 <= relative_y < shown_height):
            return None
        frame_x = min(frame_width - 1, int(relative_x * frame_width / shown_width))
        frame_y = min(frame_height - 1, int(relative_y * frame_height / shown_height))
        return frame_x, frame_y

    @staticmethod
    def frame_to_canvas(
        point: Point,
        *,
        frame_size: tuple[int, int],
        image_rect: tuple[float, float, float, float],
    ) -> tuple[float, float]:
        offset_x, offset_y, shown_width, shown_height = image_rect
        frame_width, frame_height = frame_size
        return (
            offset_x + point[0] * shown_width / frame_width,
            offset_y + point[1] * shown_height / frame_height,
        )

    @classmethod
    def contains(cls, point: Point, polygon: Polygon) -> bool:
        cls.validate(polygon)
        x, y = point
        inside = False
        for index, (x1, y1) in enumerate(polygon):
            x2, y2 = polygon[(index + 1) % len(polygon)]
            if _on_segment(point, (x1, y1), (x2, y2)):
                return True
            if (y1 > y) != (y2 > y):
                crossing_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
                if x < crossing_x:
                    inside = not inside
        return inside

    @classmethod
    def is_intrusion(cls, bbox: tuple[int, int, int, int], polygon: Polygon) -> bool:
        return cls.contains(cls.bottom_center(bbox), polygon)


def _on_segment(point: Point, start: Point, end: Point) -> bool:
    px, py = point
    x1, y1 = start
    x2, y2 = end
    cross = (px - x1) * (y2 - y1) - (py - y1) * (x2 - x1)
    return cross == 0 and min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2)
