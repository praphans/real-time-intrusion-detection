"""One-owner, non-overlapping local alarm playback."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class AlarmStatus:
    available: bool = False
    enabled: bool = True
    playing: bool = False
    error: str | None = None


class AlarmManager:
    def __init__(self, audio_path: Path, *, mixer: Any | None = None, enabled: bool = True) -> None:
        self._audio_path = audio_path
        self._mixer = mixer
        self._status = AlarmStatus(enabled=enabled)

    @property
    def status(self) -> AlarmStatus:
        return self._status

    def initialize(self) -> bool:
        if not self._audio_path.is_file():
            self._status = AlarmStatus(enabled=self._status.enabled, error="alarm file is missing")
            return False
        try:
            if self._mixer is None:
                import pygame.mixer

                self._mixer = pygame.mixer
            self._mixer.init()
            self._mixer.music.load(str(self._audio_path))
        except Exception as exc:  # noqa: BLE001 - audio backends vary by machine
            self._status = AlarmStatus(enabled=self._status.enabled, error=f"audio unavailable: {type(exc).__name__}")
            return False
        self._status = AlarmStatus(available=True, enabled=self._status.enabled)
        return True

    def set_enabled(self, enabled: bool) -> None:
        self._status = AlarmStatus(
            available=self._status.available,
            enabled=enabled,
            playing=self._status.playing,
            error=self._status.error,
        )
        if not enabled:
            self.stop()

    def start(self) -> bool:
        if not self._status.available or not self._status.enabled:
            return False
        if self._status.playing:
            return True
        try:
            self._mixer.music.play(loops=-1)
        except Exception as exc:  # noqa: BLE001 - audio backends vary by machine
            self._status = AlarmStatus(available=True, enabled=self._status.enabled, error=f"alarm failed: {type(exc).__name__}")
            return False
        self._status = AlarmStatus(available=True, enabled=True, playing=True)
        return True

    def stop(self) -> None:
        if self._status.playing and self._mixer is not None:
            self._mixer.music.stop()
        self._status = AlarmStatus(
            available=self._status.available,
            enabled=self._status.enabled,
            error=self._status.error,
        )

    def shutdown(self) -> None:
        self.stop()
        if self._mixer is not None:
            try:
                self._mixer.quit()
            except Exception:  # noqa: BLE001 - shutdown should remain safe
                pass
