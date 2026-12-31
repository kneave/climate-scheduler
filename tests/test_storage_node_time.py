"""Storage migration tests: legacy "24:00" node times are normalised (issue #186)."""
import importlib.util
import sys
import unittest
from datetime import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"


class FakeStore:
    def __init__(self, hass, version, key):
        self.hass = hass
        self.version = version
        self.key = key
        self.saved = []

    async def async_load(self):
        return None

    async def async_save(self, data):
        self.saved.append(data)


def load_storage():
    modules = {}

    def module(name, **attributes):
        result = ModuleType(name)
        result.__dict__.update(attributes)
        modules[name] = result
        return result

    module("homeassistant")
    module("homeassistant.core", HomeAssistant=object)
    module("homeassistant.helpers")
    module("homeassistant.helpers.storage", Store=FakeStore)
    module(
        "homeassistant.const",
        UnitOfTemperature=SimpleNamespace(CELSIUS="C", FAHRENHEIT="F"),
    )

    package_name = "_storage_time_test_backend"
    package = module(package_name)
    package.__path__ = [str(ROOT)]

    with patch.dict(sys.modules, modules):
        loaded = {}
        for name in ("const", "node_time", "storage"):
            full_name = f"{package_name}.{name}"
            spec = importlib.util.spec_from_file_location(full_name, ROOT / f"{name}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full_name] = mod
            spec.loader.exec_module(mod)
            loaded[name] = mod
    return loaded["storage"]


storage_module = load_storage()


class StorageNodeTimeMigrationTests(unittest.IsolatedAsyncioTestCase):
    def make_storage(self, data):
        hass = SimpleNamespace(
            config=SimpleNamespace(units=SimpleNamespace(temperature_unit="C"))
        )
        storage = storage_module.ScheduleStorage(hass)
        storage.async_save = AsyncMock()
        storage._data = data
        return storage

    async def test_normalises_24_00_in_groups_profiles_and_settings(self):
        storage = self.make_storage(
            {
                "groups": {
                    "Lounge": {
                        "schedules": {
                            "all_days": [
                                {"time": "24:00", "temp": 20.0},
                                {"time": "06:00", "temp": 18.0},
                            ]
                        },
                        "profiles": {
                            "Old": {
                                "schedules": {
                                    "all_days": [{"time": "24:00", "temp": 19.0}]
                                }
                            }
                        },
                    }
                },
                "profiles": {
                    "Default": {
                        "schedules": {"all_days": [{"time": "24:00", "temp": 21.0}]}
                    }
                },
                "settings": {"defaultSchedule": [{"time": "24:00", "temp": 18.0}]},
            }
        )
        await storage._migrate_normalise_node_times()

        self.assertEqual(
            storage._data["groups"]["Lounge"]["schedules"]["all_days"][0]["time"], "23:59"
        )
        self.assertEqual(
            storage._data["groups"]["Lounge"]["profiles"]["Old"]["schedules"]["all_days"][0]["time"],
            "23:59",
        )
        self.assertEqual(
            storage._data["profiles"]["Default"]["schedules"]["all_days"][0]["time"], "23:59"
        )
        self.assertEqual(
            storage._data["settings"]["defaultSchedule"][0]["time"], "23:59"
        )
        # a normal node is left alone
        self.assertEqual(
            storage._data["groups"]["Lounge"]["schedules"]["all_days"][1]["time"], "06:00"
        )
        storage.async_save.assert_awaited_once()

    async def test_no_change_does_not_save(self):
        storage = self.make_storage(
            {
                "groups": {
                    "Lounge": {
                        "schedules": {"all_days": [{"time": "06:00", "temp": 18.0}]}
                    }
                },
                "profiles": {"Default": {"schedules": {"all_days": []}}},
                "settings": {},
            }
        )
        await storage._migrate_normalise_node_times()
        storage.async_save.assert_not_awaited()

    async def test_24_00_does_not_duplicate_an_existing_23_59_node(self):
        """A schedule holding both spellings must not end up with two 23:59 nodes."""
        storage = self.make_storage(
            {
                "groups": {
                    "Lounge": {
                        "schedules": {
                            "all_days": [
                                {"time": "23:00", "temp": 18.0},
                                {"time": "23:59", "temp": 19.0},
                                {"time": "24:00", "temp": 21.5},
                            ]
                        }
                    }
                },
                "profiles": {},
                "settings": {},
            }
        )
        with self.assertLogs(storage_module.__name__, level="WARNING") as logs:
            await storage._migrate_normalise_node_times()

        nodes = storage._data["groups"]["Lounge"]["schedules"]["all_days"]
        times = [n["time"] for n in nodes]
        self.assertEqual(times, ["23:00", "23:59"])
        self.assertEqual(times.count("23:59"), 1)
        # The first node at the shared instant survives; the collapse is reported.
        self.assertEqual(nodes[1]["temp"], 19.0)
        self.assertTrue(any("Dropped duplicate node at 23:59" in m for m in logs.output))
        storage.async_save.assert_awaited_once()

    async def test_unparsable_node_time_is_kept_and_warned_about(self):
        """The migration must not silently delete data it cannot interpret."""
        storage = self.make_storage(
            {
                "groups": {
                    "Lounge": {
                        "schedules": {
                            "all_days": [
                                {"time": "06:00", "temp": 18.0},
                                {"time": "nonsense", "temp": 19.0},
                            ]
                        }
                    }
                },
                "profiles": {},
                "settings": {},
            }
        )
        with self.assertLogs(storage_module.__name__, level="WARNING") as logs:
            await storage._migrate_normalise_node_times()

        nodes = storage._data["groups"]["Lounge"]["schedules"]["all_days"]
        self.assertEqual([n["time"] for n in nodes], ["06:00", "nonsense"])
        self.assertTrue(any("invalid time 'nonsense'" in m for m in logs.output))
        # Nothing was rewritten, so nothing is persisted.
        storage.async_save.assert_not_awaited()

    async def test_default_schedule_duplicate_is_dropped(self):
        storage = self.make_storage(
            {
                "groups": {},
                "profiles": {},
                "settings": {
                    "defaultSchedule": [
                        {"time": "23:59", "temp": 19.0},
                        {"time": "24:00", "temp": 21.5},
                    ]
                },
            }
        )
        with self.assertLogs(storage_module.__name__, level="WARNING"):
            await storage._migrate_normalise_node_times()

        self.assertEqual(
            storage._data["settings"]["defaultSchedule"],
            [{"time": "23:59", "temp": 19.0}],
        )
        storage.async_save.assert_awaited_once()


class StorageTolerantNodeTimeTests(unittest.TestCase):
    """A malformed stored node must not abort a schedule resolution (issue #186)."""

    def make_storage(self):
        hass = SimpleNamespace(
            config=SimpleNamespace(units=SimpleNamespace(temperature_unit="C"))
        )
        return storage_module.ScheduleStorage(hass)

    def test_time_to_minutes_tolerates_malformed_values(self):
        storage = self.make_storage()
        for bad in ("24:01", "25:00", "23:60", "nonsense", "", None, 1439):
            with self.subTest(bad=bad):
                self.assertEqual(storage._time_to_minutes(bad), 0)

    def test_time_to_minutes_still_clamps_legacy_24_00(self):
        storage = self.make_storage()
        self.assertEqual(storage._time_to_minutes("24:00"), 23 * 60 + 59)

    def test_schedule_lookups_survive_a_single_bad_node(self):
        storage = self.make_storage()
        nodes = [
            {"time": "06:00", "temp": 18.0},
            {"time": "nonsense", "temp": 19.0},
            {"time": "23:00", "temp": 21.0},
        ]

        # Previously these raised ValueError out of the sort key, which surfaced
        # as UpdateFailed and stopped every group from updating. The bad node now
        # sorts as 00:00 instead of aborting the whole schedule.
        self.assertEqual(storage.get_active_node(nodes, time(7, 0))["temp"], 18.0)
        self.assertEqual(storage.get_next_node(nodes, time(7, 0))["temp"], 21.0)
        self.assertEqual(storage.interpolate_temperature(nodes, time(23, 30)), 21.0)
        # The surviving nodes keep resolving normally around the bad one.
        self.assertEqual(storage.get_active_node(nodes, time(5, 0))["temp"], 19.0)
        self.assertEqual(storage.get_active_node(nodes, time(23, 30))["temp"], 21.0)
