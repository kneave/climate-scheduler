"""Unit tests for schedule node time parsing (issue #186).

Loaded by file path so the climate_scheduler package (which imports Home
Assistant) does not have to be installed.
"""
import importlib.util
from pathlib import Path

import pytest

_MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "climate_scheduler"
    / "node_time.py"
)
_spec = importlib.util.spec_from_file_location("node_time", _MODULE_PATH)
node_time = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(node_time)

parse_node_time = node_time.parse_node_time
time_str_to_minutes = node_time.time_str_to_minutes
normalise_node_time = node_time.normalise_node_time


@pytest.mark.parametrize(
    "time_str,expected",
    [
        ("00:00", (0, 0)),
        ("06:30", (6, 30)),
        ("23:59", (23, 59)),
        ("24:00", (23, 59)),  # legacy spelling of the end of the day
    ],
)
def test_parse_node_time(time_str, expected):
    assert parse_node_time(time_str) == expected


@pytest.mark.parametrize("time_str", ["24:01", "25:00", "23:60", "12", "ab:cd", ""])
def test_parse_node_time_rejects_out_of_range(time_str):
    with pytest.raises(ValueError):
        parse_node_time(time_str)


def test_24_00_is_the_last_minute_of_the_day():
    assert time_str_to_minutes("24:00") == 23 * 60 + 59
    assert time_str_to_minutes("24:00") == time_str_to_minutes("23:59")
    assert time_str_to_minutes("06:00") == 360


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("24:00", "23:59"),
        ("23:59", "23:59"),
        ("6:5", "06:05"),
        ("00:00", "00:00"),
    ],
)
def test_normalise_node_time(raw, expected):
    assert normalise_node_time(raw) == expected


def test_normalise_node_time_rejects_invalid():
    with pytest.raises(ValueError):
        normalise_node_time("12:75")


@pytest.mark.parametrize(
    "value",
    ["24:01", "25:00", "23:60", "12", "ab:cd", "", None, 1439, {"time": "06:00"}],
)
def test_try_time_str_to_minutes_is_tolerant(value):
    assert node_time.try_time_str_to_minutes(value) == 0
    assert node_time.try_time_str_to_minutes(value, default=1439) == 1439


def test_try_time_str_to_minutes_matches_strict_parsing():
    for time_str in ("00:00", "06:30", "23:59", "24:00"):
        assert node_time.try_time_str_to_minutes(time_str) == time_str_to_minutes(time_str)
