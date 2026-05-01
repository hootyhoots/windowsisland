from .base import EventProvider
from .battery import BatteryProvider
from .demo import DemoProvider
from .file_watcher import FileWatcherProvider
from .stdin import StdinProvider
from .timer import TimerProvider

__all__ = [
    "EventProvider",
    "BatteryProvider",
    "DemoProvider",
    "FileWatcherProvider",
    "StdinProvider",
    "TimerProvider",
    "build_provider",
]


def build_provider(name: str, **kwargs) -> EventProvider:
    """Factory used by the app to construct providers from settings."""
    name = (name or "demo").lower()
    if name == "demo":
        return DemoProvider(**kwargs)
    if name == "battery":
        return BatteryProvider(**kwargs)
    if name == "timer":
        return TimerProvider(**kwargs)
    if name in ("file", "file_watcher", "filewatcher"):
        return FileWatcherProvider(**kwargs)
    if name == "stdin":
        return StdinProvider(**kwargs)
    raise ValueError(f"Unknown provider: {name!r}")
