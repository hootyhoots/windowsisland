from .base import EventProvider
from .mock import MockEventProvider
from .file_watcher import FileWatcherProvider
from .stdin import StdinProvider

__all__ = [
    "EventProvider",
    "MockEventProvider",
    "FileWatcherProvider",
    "StdinProvider",
    "build_provider",
]


def build_provider(name: str, **kwargs) -> EventProvider:
    """Factory used by the app to construct providers from settings."""
    name = (name or "mock").lower()
    if name == "mock":
        return MockEventProvider(**kwargs)
    if name in ("file", "file_watcher", "filewatcher"):
        return FileWatcherProvider(**kwargs)
    if name == "stdin":
        return StdinProvider(**kwargs)
    raise ValueError(f"Unknown provider: {name!r}")
