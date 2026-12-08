"""Médiathèque NAS: browse films, series and albums stored on a NAS share.

All the code lives in core.py: this file only re-exports it.
"""

from .core import (
    CONFIG_SCHEMA,
    MediathequeConfigEntry,
    async_setup,
    async_setup_entry,
    async_unload_entry,
    get_library,
)

__all__ = [
    "CONFIG_SCHEMA",
    "MediathequeConfigEntry",
    "async_setup",
    "async_setup_entry",
    "async_unload_entry",
    "get_library",
]
