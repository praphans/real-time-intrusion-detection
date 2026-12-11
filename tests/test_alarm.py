from __future__ import annotations

from pathlib import Path

from alarm import AlarmManager


class FakeMusic:
    def __init__(self) -> None:
        self.play_count = 0
        self.stop_count = 0
        self.loaded: str | None = None

    def load(self, path: str) -> None:
        self.loaded = path

    def play(self, loops: int) -> None:
        self.play_count += 1

    def stop(self) -> None:
        self.stop_count += 1


class FakeMixer:
    def __init__(self) -> None:
        self.music = FakeMusic()
        self.init_count = 0
        self.quit_count = 0

    def init(self) -> None:
        self.init_count += 1

    def quit(self) -> None:
        self.quit_count += 1


def test_alarm_loops_without_overlapping_playback(tmp_path: Path) -> None:
    audio = tmp_path / "alarm.wav"
    audio.write_bytes(b"wav")
    mixer = FakeMixer()
    alarm = AlarmManager(audio, mixer=mixer)

    assert alarm.initialize() is True
    assert alarm.start() is True
    assert alarm.start() is True
    alarm.stop()
    alarm.shutdown()

    assert mixer.music.play_count == 1
    assert mixer.music.stop_count == 1
    assert mixer.quit_count == 1


def test_alarm_handles_missing_file(tmp_path: Path) -> None:
    alarm = AlarmManager(tmp_path / "missing.wav", mixer=FakeMixer())

    assert alarm.initialize() is False
    assert alarm.start() is False


def test_alarm_switch_can_disable_playback(tmp_path: Path) -> None:
    audio = tmp_path / "alarm.wav"
    audio.write_bytes(b"wav")
    mixer = FakeMixer()
    alarm = AlarmManager(audio, mixer=mixer, enabled=False)

    assert alarm.initialize() is True
    assert alarm.start() is False
    assert mixer.music.play_count == 0

