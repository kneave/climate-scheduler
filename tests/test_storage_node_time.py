"""Storage migration tests: legacy "24:00" node times are normalised (issue #186)."""
import importlib.util
import sys
import unittest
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
