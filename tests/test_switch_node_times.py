"""Switch schedule-attribute tests for a legacy "24:00" node time (issue #186)."""
import importlib.util
import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"


class CoordinatorEntityBase:
    def __init__(self, coordinator):
        self.coordinator = coordinator


def load_switch():
    modules = {}

    def module(name, **attributes):
        result = ModuleType(name)
        result.__dict__.update(attributes)
        modules[name] = result
        return result

    module("homeassistant")
    module("homeassistant.components")
    module("homeassistant.components.switch", SwitchEntity=object)
    module("homeassistant.config_entries", ConfigEntry=object)
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.helpers")
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module(
        "homeassistant.helpers.update_coordinator",
        CoordinatorEntity=CoordinatorEntityBase,
    )
    clock = module("homeassistant.util.dt", now=Mock())
    module("homeassistant.util", dt=clock)

    package_name = "_switch_time_test_backend"
    package = module(package_name)
    package.__path__ = [str(ROOT)]

    with patch.dict(sys.modules, modules):
        loaded = {}
        for name in ("const", "node_time", "switch"):
            full_name = f"{package_name}.{name}"
            spec = importlib.util.spec_from_file_location(full_name, ROOT / f"{name}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full_name] = mod
            spec.loader.exec_module(mod)
            loaded[name] = mod
    return loaded["switch"], clock


switch_module, clock = load_switch()


class SwitchNodeTimeTests(unittest.TestCase):
    def setUp(self):
        clock.now.return_value = datetime(2026, 12, 14, 12, 0)
        self.group = {
            "entities": ["climate.lounge"],
            "active_profile": "Default",
            "profiles": {
                "Default": {
                    "schedule_mode": "all_days",
                    "schedules": {
                        "all_days": [
                            {"time": "06:00", "temp": 18.0},
                            {"time": "24:00", "temp": 21.0},
                        ]
                    },
                }
            },
        }
        self.entity = switch_module.ClimateSchedulerSwitch(
            SimpleNamespace(), None, None, "Lounge", self.group
        )

    def test_time_str_to_minutes_treats_24_00_as_23_59(self):
        self.assertEqual(self.entity._time_str_to_minutes("24:00"), 23 * 60 + 59)

    def test_compute_schedule_attributes_accepts_24_00_node(self):
        with self.assertNoLogs(switch_module.__name__, level="WARNING"):
            self.entity._compute_schedule_attributes()
        self.assertIsNotNone(self.entity._cached_next_trigger)
        self.assertEqual(self.entity._cached_next_trigger.hour, 23)
        self.assertEqual(self.entity._cached_next_trigger.minute, 59)

    def test_other_invalid_time_still_warns(self):
        self.group["profiles"]["Default"]["schedules"]["all_days"] = [
            {"time": "nonsense", "temp": 18.0}
        ]
        with self.assertLogs(switch_module.__name__, level="WARNING") as logs:
            self.entity._compute_schedule_attributes()
        self.assertTrue(any("Invalid time format: nonsense" in m for m in logs.output))
        self.assertIsNone(self.entity._cached_next_trigger)
