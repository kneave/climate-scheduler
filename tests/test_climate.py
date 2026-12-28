"""Climate temperature API compatibility without an installed Home Assistant."""

import asyncio
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch


class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator

    async def async_added_to_hass(self):
        pass


class ModernClimateEntity:
    @property
    def native_temperature_unit(self):
        return self._attr_native_temperature_unit

    @property
    def native_current_temperature(self):
        return self._attr_native_current_temperature

    @property
    def native_target_temperature(self):
        return self._attr_native_target_temperature

    def __setattr__(self, name, value):
        if name in {
            "_attr_temperature_unit", "_attr_current_temperature",
            "_attr_target_temperature",
        }:
            raise AssertionError(f"Deprecated climate attribute: {name}")
        super().__setattr__(name, value)


class LegacyClimateEntity:
    @property
    def temperature_unit(self):
        return self._attr_temperature_unit

    @property
    def current_temperature(self):
        return self._attr_current_temperature

    @property
    def target_temperature(self):
        return self._attr_target_temperature


class TemperatureConverter:
    @staticmethod
    def convert(value, from_unit, to_unit):
        assert from_unit == "C"
        return value if to_unit == "C" else value * 1.8 + 32


def load_climate(climate_base):
    modules = {}

    def module(name, **attributes):
        result = ModuleType(name)
        result.__dict__.update(attributes)
        modules[name] = result
        return result

    module("homeassistant")
    module("homeassistant.components")
    module(
        "homeassistant.components.climate",
        ClimateEntity=climate_base,
        ClimateEntityFeature=SimpleNamespace(
            TARGET_TEMPERATURE=1, TURN_ON=256, TURN_OFF=128, PRESET_MODE=16,
        ),
        HVACMode=SimpleNamespace(AUTO="auto", OFF="off"),
        HVACAction=SimpleNamespace(OFF="off", HEATING="heating", COOLING="cooling", IDLE="idle"),
    )
    module("homeassistant.config_entries", ConfigEntry=object)
    module(
        "homeassistant.const", ATTR_TEMPERATURE="temperature",
        UnitOfTemperature=SimpleNamespace(CELSIUS="C", FAHRENHEIT="F"),
    )
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.helpers")
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module("homeassistant.helpers.update_coordinator", CoordinatorEntity=CoordinatorEntity)
    module("homeassistant.util")
    module("homeassistant.util.unit_conversion", TemperatureConverter=TemperatureConverter)
    root = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"
    package_name = f"_climate_api_test_{climate_base.__name__}"
    package = module(package_name)
    package.__path__ = [str(root)]
    module(f"{package_name}.const", DOMAIN="climate_scheduler")
    module(f"{package_name}.coordinator", HeatingSchedulerCoordinator=object)
    module(f"{package_name}.storage", ScheduleStorage=object)
    spec = importlib.util.spec_from_file_location(f"{package_name}.climate", root / "climate.py")
    climate = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(climate)
    return climate


class ClimateAPITests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = []
        self.states = {
            "climate.member": SimpleNamespace(
                attributes={"current_temperature": 19.0, "temperature": 22.0},
            ),
        }
        self.hass = SimpleNamespace(
            config=SimpleNamespace(units=SimpleNamespace(temperature_unit="C")),
            states=SimpleNamespace(get=self.states.get),
            services=SimpleNamespace(async_call=AsyncMock()),
            async_create_task=lambda coroutine: self.tasks.append(asyncio.create_task(coroutine)),
        )
        self.group = {
            "entities": list(self.states), "enabled": True,
            "schedule_mode": "all_days",
            "schedules": {"all_days": [{"time": "00:00", "temp": 18.0}]},
        }
        self.storage = SimpleNamespace(
            _data={"groups": {"Test": self.group}},
            get_active_node=Mock(side_effect=lambda nodes, now: nodes[0]),
            get_group_preset_state=Mock(return_value=(["Default"], "Default")),
        )

    def entity(self, climate_base=ModernClimateEntity):
        climate = load_climate(climate_base)
        entity = climate.ClimateSchedulerGroupEntity(
            SimpleNamespace(override_until={}), self.storage, "Test", self.group,
        )
        entity.hass = self.hass
        entity.entity_id = "climate.test"
        entity.async_write_ha_state = Mock()
        return entity

    async def asyncTearDown(self):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def test_native_temperatures_preserve_units_and_scheduled_target(self):
        for unit, current, scheduled in (("C", 19.0, 18.0), ("F", 66.0, 64.0)):
            with self.subTest(unit=unit):
                self.hass.config.units.temperature_unit = unit
                self.states["climate.member"].attributes["current_temperature"] = current
                self.group["schedules"]["all_days"][0]["temp"] = scheduled
                entity = self.entity()
                await entity.async_added_to_hass()
                self.assertEqual(entity.native_temperature_unit, unit)
                self.assertEqual(entity.native_current_temperature, current)
                self.assertEqual(entity.native_target_temperature, scheduled)

    async def test_range_and_default_target_follow_the_system_unit(self):
        self.group["schedules"] = {}
        self.states.clear()
        for unit, low, high, default in (("C", 5.0, 35.0, 20.0), ("F", 41.0, 95.0, 68.0)):
            with self.subTest(unit=unit):
                self.hass.config.units.temperature_unit = unit
                entity = self.entity()
                await entity.async_added_to_hass()
                self.assertEqual(entity._attr_min_temp, low)
                self.assertEqual(entity._attr_max_temp, high)
                self.assertEqual(entity.native_target_temperature, default)

    async def test_native_temperatures_preserve_missing_state_fallbacks(self):
        entity = self.entity()
        self.group["schedules"] = {}
        await entity.async_added_to_hass()
        self.assertEqual(entity.native_target_temperature, 22.0)
        self.states.clear()
        entity._handle_coordinator_update()
        self.assertIsNone(entity.native_current_temperature)
        self.assertEqual(entity.native_target_temperature, 20.0)

    async def test_manual_temperature_writes_native_target_and_calls_members(self):
        entity = self.entity()
        await entity.async_set_temperature(temperature=23.0)
        self.assertEqual(entity.native_target_temperature, 23.0)
        self.hass.services.async_call.assert_awaited_once_with(
            "climate", "set_temperature",
            {"entity_id": "climate.member", "temperature": 23.0}, blocking=True,
        )

    async def test_older_ha_reads_native_values_through_legacy_properties(self):
        entity = self.entity(LegacyClimateEntity)
        await entity.async_added_to_hass()
        self.assertEqual(entity.temperature_unit, "C")
        self.assertEqual(entity.current_temperature, 19.0)
        self.assertEqual(entity.target_temperature, 18.0)
        await entity.async_set_temperature(temperature=23.0)
        self.assertEqual(entity.target_temperature, 23.0)
