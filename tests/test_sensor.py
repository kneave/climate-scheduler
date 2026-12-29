"""Sensor units without an installed Home Assistant."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch


def load_sensor():
    modules = {}

    def module(name, **attributes):
        result = ModuleType(name)
        result.__dict__.update(attributes)
        modules[name] = result
        return result

    module("homeassistant")
    module("homeassistant.components")
    module(
        "homeassistant.components.sensor",
        SensorDeviceClass=SimpleNamespace(TEMPERATURE="temperature"),
        SensorEntity=type("SensorEntity", (), {}),
        SensorStateClass=SimpleNamespace(MEASUREMENT="measurement"),
    )
    module("homeassistant.config_entries", ConfigEntry=object)
    module(
        "homeassistant.const", MAJOR_VERSION=2026, MINOR_VERSION=12,
        UnitOfTemperature=SimpleNamespace(CELSIUS="°C", FAHRENHEIT="°F"),
    )
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    device_registry = module("homeassistant.helpers.device_registry")
    module("homeassistant.helpers", device_registry=device_registry)
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module("homeassistant.helpers.event", async_track_state_change_event=Mock())
    module("homeassistant.util", dt=SimpleNamespace(utcnow=Mock()))
    root = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"
    package = module("_sensor_unit_test")
    package.__path__ = [str(root)]
    module("_sensor_unit_test.const", DOMAIN="climate_scheduler")
    spec = importlib.util.spec_from_file_location("_sensor_unit_test.sensor", root / "sensor.py")
    sensor = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(sensor)
    return sensor


class SensorUnitTests(unittest.IsolatedAsyncioTestCase):
    async def test_units_match_the_member_temperatures(self):
        sensor = load_sensor()
        storage = SimpleNamespace(
            async_get_all_entities=AsyncMock(return_value=["climate.hall", "climate.attic"]),
            async_is_ignored=AsyncMock(return_value=False),
        )
        for unit, hall, attic in (("°C", 19.0, 26.0), ("°F", 66.0, 79.0)):
            with self.subTest(unit=unit):
                # Climate states already report temperatures in the system unit.
                states = {
                    "climate.hall": SimpleNamespace(attributes={"current_temperature": hall}),
                    "climate.attic": SimpleNamespace(attributes={"current_temperature": attic}),
                }
                hass = SimpleNamespace(
                    config=SimpleNamespace(units=SimpleNamespace(temperature_unit=unit)),
                    states=SimpleNamespace(get=states.get),
                )
                for cls, expected in (
                    (sensor.ColdestEntitySensor, hall), (sensor.WarmestEntitySensor, attic),
                ):
                    entity = cls(hass, storage, None)
                    entity.async_write_ha_state = Mock()
                    await entity._async_update()
                    self.assertEqual(entity._attr_native_value, expected)
                    self.assertEqual(entity._attr_native_unit_of_measurement, unit)
                rate = sensor.ClimateSchedulerRateSensor(hass, "climate.hall", "climate.hall")
                self.assertEqual(rate._attr_native_unit_of_measurement, f"{unit}/h")
