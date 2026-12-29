"""Climate entity backend tests without an installed Home Assistant."""

import asyncio
import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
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
        return self._attr_native_temperature_unit

    @property
    def current_temperature(self):
        return self._attr_native_current_temperature

    @property
    def target_temperature(self):
        return self._attr_native_target_temperature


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
    clock = module("homeassistant.util.dt", now=Mock())
    # #218 resolves the next node with dt_util.now(); give the mock a real datetime.
    clock.now.return_value = datetime(2026, 12, 14, 12, 0)
    module("homeassistant.util", dt=clock)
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
            async_get_group_schedule=AsyncMock(
                return_value={"nodes": [{"time": "00:00", "temp": 18.0}]}
            ),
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
                self.states["climate.member"].attributes["temperature"] = 22.0
                self.group["schedules"]["all_days"][0]["temp"] = scheduled
                entity = self.entity()
                await entity.async_added_to_hass()
                self.assertEqual(entity.native_temperature_unit, unit)
                self.assertEqual(entity.native_current_temperature, current)
                # Member target (22.0) wins over the scheduled setpoint (#218 contract).
                self.assertEqual(entity.native_target_temperature, 22.0)
                # With no member target the scheduled setpoint is the fallback.
                del self.states["climate.member"].attributes["temperature"]
                entity._update_state()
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
        # Member targets win under the thermostat entity contract (#218).
        self.assertEqual(entity.target_temperature, 22.0)
        await entity.async_set_temperature(temperature=23.0)
        self.assertEqual(entity.target_temperature, 23.0)


class CoordinatorBase:
    def __init__(self, hass, *args, **kwargs):
        self.hass = hass


class EntityBase:
    def __init__(self, coordinator):
        self.coordinator = coordinator


def load_backend():
    """Stub only HA boundaries; execute the real storage, coordinator and entity."""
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
        ClimateEntity=type("ClimateEntity", (), {}),
        ClimateEntityFeature=SimpleNamespace(
            TARGET_TEMPERATURE=1, TURN_ON=256, TURN_OFF=128, PRESET_MODE=16
        ),
        HVACMode=SimpleNamespace(
            AUTO="auto", OFF="off", HEAT="heat", COOL="cool",
            HEAT_COOL="heat_cool", DRY="dry", FAN_ONLY="fan_only"
        ),
        HVACAction=SimpleNamespace(
            OFF="off", HEATING="heating", COOLING="cooling", IDLE="idle"
        ),
    )
    module("homeassistant.config_entries", ConfigEntry=object)
    module(
        "homeassistant.const",
        ATTR_TEMPERATURE="temperature",
        STATE_UNAVAILABLE="unavailable",
        STATE_UNKNOWN="unknown",
        UnitOfTemperature=SimpleNamespace(CELSIUS="C", FAHRENHEIT="F"),
    )
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.helpers")
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module("homeassistant.helpers.storage", Store=Mock())
    module(
        "homeassistant.helpers.update_coordinator",
        CoordinatorEntity=EntityBase,
        DataUpdateCoordinator=CoordinatorBase,
        UpdateFailed=RuntimeError,
    )
    clock = module("homeassistant.util.dt", now=Mock())
    module("homeassistant.util", dt=clock)
    module("homeassistant.util.unit_conversion", TemperatureConverter=object)

    root = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"
    package_name = "_thermostat_test_backend"
    package = module(package_name)
    package.__path__ = [str(root)]
    loaded = []
    with patch.dict("sys.modules", modules):
        for name in ("const", "storage", "coordinator", "climate"):
            full_name = f"{package_name}.{name}"
            spec = importlib.util.spec_from_file_location(full_name, root / f"{name}.py")
            backend = importlib.util.module_from_spec(spec)
            sys.modules[full_name] = backend
            spec.loader.exec_module(backend)
            loaded.append(backend)
    return loaded[1], loaded[2], loaded[3], clock


storage_module, coordinator_module, climate_module, clock = load_backend()


class ThermostatTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 14, 12, tzinfo=timezone(timedelta(hours=2)))
        clock.now.return_value = self.now
        self.member_ids = ["climate.lounge", "climate.kitchen"]
        self.states = {
            member: SimpleNamespace(
                state="heat",
                attributes={
                    "temperature": 18.0, "current_temperature": 17.0,
                    "supported_features": 1, "hvac_modes": ["heat", "off"],
                },
            )
            for member in self.member_ids
        }

        async def service_call(domain, service, data, **kwargs):
            if service == "set_temperature":
                self.states[data["entity_id"]].attributes["temperature"] = data["temperature"]

        self.tasks = []
        self.hass = SimpleNamespace(
            states=SimpleNamespace(get=self.states.get),
            services=SimpleNamespace(async_call=AsyncMock(side_effect=service_call)),
            bus=SimpleNamespace(async_fire=Mock()),
            async_create_task=lambda coroutine: self.tasks.append(asyncio.create_task(coroutine)),
        )
        self.storage = storage_module.ScheduleStorage(self.hass)
        self.storage.async_save = AsyncMock()
        self.storage._data = {
            "groups": {
                "Downstairs": {
                    "entities": self.member_ids, "enabled": True,
                    "profiles": {"Default": {"legacy": True}},
                    "active_profile": "Default", "active_profile_global": "Comfort",
                    "schedule_mode": "all_days",
                    "schedules": {"all_days": [
                        {"time": "06:00", "temp": 18.0},
                        {"time": "18:00", "temp": 20.0},
                    ]},
                }
            },
            "profiles": {
                "Comfort": {
                    "schedule_mode": "all_days",
                    "schedules": {"all_days": [{"time": "00:00", "temp": 21.0}]},
                },
                "Away": {
                    "schedule_mode": "all_days",
                    "schedules": {"all_days": [{"time": "00:00", "temp": 15.0}]},
                },
            },
            "settings": {},
        }
        self.group = self.storage._data["groups"]["Downstairs"]
        self.set_schedule(self.group["schedule_mode"], self.group["schedules"])
        self.coordinator = coordinator_module.HeatingSchedulerCoordinator(
            self.hass, self.storage, timedelta(minutes=1)
        )
        self.entity = climate_module.ClimateSchedulerGroupEntity(
            self.coordinator, self.storage, "Downstairs", self.group
        )
        self.entity.hass = self.hass
        self.entity.async_write_ha_state = Mock()

    def set_schedule(self, mode, schedules):
        self.group.update(schedule_mode=mode, schedules=schedules)
        self.storage._data["profiles"]["Comfort"].update(
            schedule_mode=mode, schedules=schedules
        )

    async def asyncTearDown(self):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def test_global_profiles_survive_refresh_and_switch(self):
        self.assertEqual(self.entity._attr_preset_modes, ["Comfort", "Away"])
        self.assertEqual(self.entity._attr_preset_mode, "Comfort")
        self.entity._handle_coordinator_update()
        self.assertEqual(self.entity._attr_preset_modes, ["Comfort", "Away"])
        self.assertEqual(self.entity._attr_preset_mode, "Comfort")
        self.coordinator.async_request_refresh = AsyncMock(
            side_effect=self.entity._handle_coordinator_update
        )
        await self.entity.async_set_preset_mode("Away")
        self.assertEqual(self.entity._attr_preset_mode, "Away")
        self.assertEqual(self.group["active_profile"], "Default")
        del self.storage._data["profiles"]["Comfort"]
        self.entity._handle_coordinator_update()
        self.assertEqual(self.entity._attr_preset_modes, ["Away"])

    async def test_manual_target_survives_delayed_and_coordinator_refresh(self):
        # A constant all-day schedule makes this independent of the host clock.
        self.set_schedule("all_days", {"all_days": [{"time": "00:00", "temp": 18.0}]})
        await self.entity.async_set_temperature(temperature=22.0)
        self.entity._handle_coordinator_update()
        self.assertEqual(self.entity._attr_native_target_temperature, 22.0)
        await asyncio.gather(*self.tasks)
        self.assertEqual(self.entity._attr_native_target_temperature, 22.0)

    async def test_selecting_profile_cancels_override_and_applies_current_node(self):
        async def refresh():
            await self.coordinator._async_update_data()
            self.entity._handle_coordinator_update()

        self.coordinator.async_request_refresh = AsyncMock(side_effect=refresh)
        for override in ("manual", "advance"):
            with self.subTest(override=override):
                await self.entity.async_set_preset_mode("Comfort")
                if override == "manual":
                    await self.entity.async_set_temperature(temperature=22.0)
                else:
                    await self.coordinator.advance_to_next_node(self.member_ids[0])
                self.assertTrue(self.coordinator.override_until)

                await self.entity.async_set_preset_mode("Away")
                self.assertEqual(self.coordinator.override_until, {})
                self.assertEqual(self.entity._attr_preset_mode, "Away")
                self.assertEqual(self.entity._attr_native_target_temperature, 15.0)
                for member in self.member_ids:
                    self.assertEqual(self.states[member].attributes["temperature"], 15.0)
                if override == "advance":
                    history = self.coordinator.advance_history[self.member_ids[0]]
                    self.assertEqual(history[-1]["cancelled_at"], self.now.isoformat())
                await self.entity.async_set_preset_mode("Comfort")
                self.assertEqual(self.entity._attr_native_target_temperature, 18.0)

    async def test_invalid_profile_preserves_manual_override(self):
        await self.entity.async_set_temperature(temperature=22.0)
        overrides = self.coordinator.override_until.copy()
        self.coordinator.async_request_refresh = AsyncMock()
        with self.assertLogs(climate_module.__name__, level="ERROR"):
            await self.entity.async_set_preset_mode("Missing")
        self.assertEqual(self.coordinator.override_until, overrides)
        self.assertEqual(self.entity._attr_native_target_temperature, 22.0)
        self.coordinator.async_request_refresh.assert_not_awaited()

    async def test_failed_profile_member_retries_without_resetting_successful_members(self):
        for number in range(3):
            member = f"climate.extra_{number}"
            self.member_ids.append(member)
            self.states[member] = SimpleNamespace(
                state="heat", attributes=dict(self.states[self.member_ids[0]].attributes)
            )
        self.set_schedule("all_days", {"all_days": [{"time": "00:00", "temp": 20.0}]})
        self.storage._data["profiles"]["Away"]["schedules"] = {
            "all_days": [{"time": "00:00", "temp": 14.0}]
        }

        async def refresh():
            result = await self.coordinator._async_update_data()
            self.entity._handle_coordinator_update()
            return result

        self.coordinator.async_request_refresh = AsyncMock(side_effect=refresh)
        await self.entity.async_set_preset_mode("Away")
        failed_member = self.member_ids[1]
        apply = self.hass.services.async_call.side_effect

        async def fail_one_member(domain, service, data, **kwargs):
            if service == "set_temperature" and data["entity_id"] == failed_member:
                raise RuntimeError("Thermostat temporarily unreachable")
            await apply(domain, service, data, **kwargs)

        self.hass.services.async_call.side_effect = fail_one_member
        with self.assertLogs(coordinator_module.__name__, level="ERROR"):
            await self.entity.async_set_preset_mode("Comfort")
        self.assertEqual(
            [self.states[member].attributes["temperature"] for member in self.member_ids],
            [20.0, 14.0, 20.0, 20.0, 20.0],
        )
        self.assertEqual(self.entity._attr_native_target_temperature, 18.8)

        self.hass.services.async_call.side_effect = apply
        self.hass.services.async_call.reset_mock()
        await refresh()
        self.hass.services.async_call.assert_awaited_once_with(
            "climate", "set_temperature",
            {"entity_id": failed_member, "temperature": 20.0}, blocking=True,
        )
        self.assertEqual(self.entity._attr_native_target_temperature, 20.0)

        # A later member-level manual change must still survive deduplication.
        self.states[self.member_ids[0]].attributes["temperature"] = 19.0
        self.hass.services.async_call.reset_mock()
        await refresh()
        self.hass.services.async_call.assert_not_awaited()
        self.assertEqual(self.states[self.member_ids[0]].attributes["temperature"], 19.0)

    async def test_failed_scheduled_transition_retries_and_emits_activation_event(self):
        await self.coordinator._async_update_data()
        clock.now.return_value = self.now.replace(hour=18)
        failed_member = self.member_ids[0]
        apply = self.hass.services.async_call.side_effect

        async def fail_one_member(domain, service, data, **kwargs):
            if service == "set_temperature" and data["entity_id"] == failed_member:
                raise RuntimeError("Thermostat temporarily unreachable")
            await apply(domain, service, data, **kwargs)

        self.hass.services.async_call.side_effect = fail_one_member
        with self.assertLogs(coordinator_module.__name__, level="ERROR"):
            result = await self.coordinator._async_update_data()
        self.assertFalse(result[failed_member]["updated"])
        self.assertTrue(result[self.member_ids[1]]["updated"])
        self.hass.services.async_call.side_effect = apply
        self.hass.bus.async_fire.reset_mock()
        await self.coordinator._async_update_data()
        self.assertEqual(self.states[failed_member].attributes["temperature"], 20.0)
        self.hass.bus.async_fire.assert_called_once()
        event_name, payload = self.hass.bus.async_fire.call_args.args
        self.assertEqual(event_name, "climate_scheduler_node_activated")
        self.assertEqual(payload["entity_id"], failed_member)
        self.assertEqual(payload["entities"], self.member_ids)
        self.assertEqual(payload["group_name"], "Downstairs")
        self.assertEqual(payload["node"]["time"], "18:00")
        self.assertEqual(payload["node"]["temp"], 20.0)
        self.assertEqual(payload["day"], "mon")
        self.assertEqual(payload["trigger_type"], "scheduled")

    async def test_manual_override_uses_day_aware_timezone_aware_expiry(self):
        cases = [
            ("all_days", {"all_days": [{"time": "18:00", "temp": 20.0}]},
             self.now, self.now.replace(hour=18)),
            ("all_days", {"all_days": [{"time": "06:00", "temp": 20.0}]},
             self.now, (self.now + timedelta(days=1)).replace(hour=6)),
            ("5/2", {
                "weekday": [{"time": "06:00", "temp": 18.0}],
                "weekend": [{"time": "09:00", "temp": 20.0}],
            }, self.now.replace(day=18, hour=23), self.now.replace(day=19, hour=9)),
            ("individual", {
                "mon": [{"time": "06:00", "temp": 18.0}],
                "tue": [],
                "wed": [{"time": "08:00", "temp": 20.0}],
            }, self.now, self.now.replace(day=16, hour=8)),
            ("individual", {"mon": [{"time": "06:00", "temp": 18.0}]},
             self.now, (self.now + timedelta(days=7)).replace(hour=6)),
        ]
        for mode, schedules, now, expected in cases:
            with self.subTest(mode=mode, now=now):
                clock.now.return_value = now
                self.set_schedule(mode, schedules)
                self.coordinator.override_until.clear()
                await self.entity.async_set_temperature(temperature=22.0)
                self.assertEqual(
                    self.coordinator.override_until,
                    dict.fromkeys(self.member_ids, expected),
                )
                result = await self.coordinator._async_update_data()
                for member in self.member_ids:
                    self.assertEqual(result[member]["reason"], "advance_override_active")

    async def test_target_tracks_members_and_schedule_fallback(self):
        self.states[self.member_ids[0]].attributes["temperature"] = 22.0
        self.states[self.member_ids[1]].attributes["temperature"] = 24.0
        self.entity._update_state()
        self.assertEqual(self.entity._attr_native_target_temperature, 23.0)
        for state in self.states.values():
            del state.attributes["temperature"]
        self.set_schedule("all_days", {"all_days": [{"time": "00:00", "temp": 18.0}]})
        self.entity._update_state()
        self.assertEqual(self.entity._attr_native_target_temperature, 18.0)

    async def test_override_expires_and_cancel_restores_schedule(self):
        self.set_schedule("all_days", {"all_days": [{"time": "00:00", "temp": 18.0}]})
        await self.coordinator._async_update_data()
        await self.entity.async_set_temperature(temperature=22.0)
        result = await self.coordinator._async_update_data()
        self.assertEqual(result[self.member_ids[0]]["reason"], "advance_override_active")
        clock.now.return_value = self.now + timedelta(days=1)
        await self.coordinator._async_update_data()
        self.entity._handle_coordinator_update()
        self.assertEqual(self.entity._attr_native_target_temperature, 18.0)
        self.assertEqual(self.coordinator.override_until, {})

        await self.entity.async_set_temperature(temperature=23.0)
        self.coordinator.async_request_refresh = AsyncMock(
            side_effect=self.coordinator._async_update_data
        )
        await self.coordinator.cancel_advance("Downstairs")
        self.entity._handle_coordinator_update()
        self.assertEqual(self.entity._attr_native_target_temperature, 18.0)
        event_name, payload = self.hass.bus.async_fire.call_args.args
        self.assertEqual(event_name, "climate_scheduler_node_activated")
        self.assertEqual(payload["entities"], self.member_ids)
        self.assertEqual(payload["group_name"], "Downstairs")
        self.assertEqual(payload["day"], "mon")
        self.assertEqual(payload["trigger_type"], "scheduled")
        self.assertIn("time", payload["node"])
        self.assertIn("temp", payload["node"])

    async def test_advance_still_applies_next_node_and_cancel_restores_current(self):
        await self.coordinator._async_update_data()
        member = self.member_ids[0]
        result = await self.coordinator.advance_to_next_node(member)
        self.assertTrue(result["success"])
        self.assertEqual(self.states[member].attributes["temperature"], 20.0)
        event_name, payload = self.hass.bus.async_fire.call_args.args
        self.assertEqual(event_name, "climate_scheduler_node_activated")
        self.assertEqual(payload["trigger_type"], "manual_advance")
        self.assertEqual(payload["entities"], self.member_ids)
        self.assertEqual(payload["group_name"], "Downstairs")
        self.assertEqual(payload["day"], "mon")
        self.assertEqual(payload["node"]["time"], "18:00")
        self.assertEqual(payload["node"]["temp"], 20.0)
        await self.coordinator._async_update_data()
        self.assertEqual(self.states[member].attributes["temperature"], 20.0)
        self.coordinator.async_request_refresh = AsyncMock(
            side_effect=self.coordinator._async_update_data
        )
        await self.coordinator.cancel_advance(member)
        self.assertEqual(self.states[member].attributes["temperature"], 18.0)

    async def test_range_only_entity_is_not_preset_only_and_gets_low_high(self):
        member = self.member_ids[0]
        self.states[member].state = "heat_cool"
        self.states[member].attributes.pop("temperature", None)
        self.states[member].attributes.update(
            supported_features=386,  # TURN_ON | TURN_OFF | TARGET_TEMPERATURE_RANGE
            target_temp_low=20.0,
            target_temp_high=24.0,
        )
        self.set_schedule("all_days", {"all_days": [
            {"time": "00:00", "temp": 21.0, "target_temp_low": 19.0,
             "target_temp_high": 23.0, "hvac_mode": "heat_cool"},
        ]})
        await self.coordinator._async_update_data()
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature"
        ]
        self.assertIn(
            {"entity_id": member, "target_temp_low": 19.0, "target_temp_high": 23.0},
            calls,
        )

    async def test_dual_capable_entity_uses_scalar_in_heat_and_range_in_heat_cool(self):
        member = self.member_ids[0]
        self.states[member].attributes.update(
            supported_features=3,
            target_temp_low=20.0,
            target_temp_high=24.0,
        )
        self.set_schedule("all_days", {"all_days": [
            {"time": "00:00", "temp": 18.0, "hvac_mode": "heat"},
        ]})
        await self.coordinator._async_update_data()
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature" and call.args[2]["entity_id"] == member
        ]
        self.assertEqual(calls[-1], {"entity_id": member, "temperature": 18.0})

        self.hass.services.async_call.reset_mock()
        self.coordinator.last_node_states.clear()
        self.states[member].state = "heat_cool"
        self.set_schedule("all_days", {"all_days": [
            {"time": "00:00", "temp": 21.0, "target_temp_low": 19.0,
             "target_temp_high": 23.0, "hvac_mode": "heat_cool"},
        ]})
        await self.coordinator._async_update_data()
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature" and call.args[2]["entity_id"] == member
        ]
        self.assertEqual(
            calls[-1],
            {"entity_id": member, "target_temp_low": 19.0, "target_temp_high": 23.0},
        )

    async def test_range_edit_triggers_reapply_via_signature(self):
        member = self.member_ids[0]
        self.states[member].state = "heat_cool"
        self.states[member].attributes.update(supported_features=3)
        node = {"time": "00:00", "temp": 21.0, "target_temp_low": 19.0,
                "target_temp_high": 23.0, "hvac_mode": "heat_cool"}
        self.set_schedule("all_days", {"all_days": [dict(node)]})
        await self.coordinator._async_update_data()
        self.hass.services.async_call.reset_mock()

        node["target_temp_low"] = 18.0
        node["target_temp_high"] = 24.0
        self.set_schedule("all_days", {"all_days": [dict(node)]})
        await self.coordinator._async_update_data()
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature"
        ]
        self.assertIn(
            {"entity_id": member, "target_temp_low": 18.0, "target_temp_high": 24.0},
            calls,
        )

    async def test_group_entity_forwards_range_to_dual_members(self):
        member = self.member_ids[0]
        self.states[member].state = "heat_cool"
        self.states[member].attributes.update(supported_features=3)
        await self.entity.async_set_temperature(
            target_temp_low=19.0, target_temp_high=23.0
        )
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature" and call.args[2]["entity_id"] == member
        ]
        self.assertEqual(
            calls[-1],
            {"entity_id": member, "target_temp_low": 19.0, "target_temp_high": 23.0},
        )

    async def test_group_entity_range_falls_back_to_scalar_for_single_only_members(self):
        member = self.member_ids[0]
        # Default test members advertise TARGET_TEMPERATURE only (bit 1) in heat mode.
        await self.entity.async_set_temperature(
            target_temp_low=19.0, target_temp_high=23.0
        )
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature" and call.args[2]["entity_id"] == member
        ]
        # Heat uses the low bound as the single setpoint.
        self.assertEqual(calls[-1], {"entity_id": member, "temperature": 19.0})

        self.hass.services.async_call.reset_mock()
        self.states[member].state = "heat_cool"
        await self.entity.async_set_temperature(
            target_temp_low=19.0, target_temp_high=23.0
        )
        calls = [
            call.args[2]
            for call in self.hass.services.async_call.await_args_list
            if call.args[1] == "set_temperature" and call.args[2]["entity_id"] == member
        ]
        # heat_cool has no single setpoint preference, so the midpoint is used.
        self.assertEqual(calls[-1], {"entity_id": member, "temperature": 21.0})


if __name__ == "__main__":
    unittest.main()
