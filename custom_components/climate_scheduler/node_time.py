"""Schedule node time helpers.

Node times are stored as ``"HH:MM"`` strings.  ``"24:00"`` is a legacy spelling
of the last minute of the day (it was written by older frontends and is still
accepted by ``validate_node``); it means 23:59, not midnight of the next day.
See issues #150 and #186.
"""
from __future__ import annotations

from typing import Any, Tuple

LAST_MINUTE: Tuple[int, int] = (23, 59)


def parse_node_time(time_str: str) -> Tuple[int, int]:
    """Return ``(hour, minute)`` for an ``"HH:MM"`` node time.

    ``"24:00"`` is clamped to 23:59; any other out-of-range value raises
    ``ValueError`` (as does a malformed string).
    """
    hours, minutes = time_str.split(":")
    h, m = int(hours), int(minutes)
    if h == 24 and m == 0:
        return LAST_MINUTE
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError(f"Time out of range: {time_str}")
    return h, m


def time_str_to_minutes(time_str: str) -> int:
    """Minutes since midnight for an ``"HH:MM"`` node time (24:00 -> 1439)."""
    h, m = parse_node_time(time_str)
    return h * 60 + m


def normalise_node_time(time_str: str) -> str:
    """Return the canonical ``"HH:MM"`` spelling: ``"24:00"`` -> ``"23:59"``."""
    h, m = parse_node_time(time_str)
    return f"{h:02d}:{m:02d}"


def try_time_str_to_minutes(time_str: Any, default: int = 0) -> int:
    """Like :func:`time_str_to_minutes`, but returns ``default`` instead of raising.

    Sorting and active-node lookups run over stored data the integration does not
    control (a hand-edited service payload can persist a bad node).  One bad node
    must not abort the whole schedule, so callers use this tolerant variant.
    """
    try:
        return time_str_to_minutes(time_str)
    except (AttributeError, TypeError, ValueError):
        return default
