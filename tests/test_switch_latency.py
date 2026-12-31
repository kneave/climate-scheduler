"""Switch entity state latency (issue #175).

Toggling `switch.schedule_<group>` enabled the schedule immediately, but the
entity kept reporting its previous state until the next coordinator cycle
(~60 s), because `async_turn_on`/`async_turn_off` re-wrote state from the
*stale* cached `_group_data` after refreshing it only asynchronously.

The switch must report its new state as soon as the toggle completes.
"""
import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"


class _CoordinatorEntity:
    def __init__(self, coordinator=None):
        self.coordinator = coordinator


class _SwitchEntity:
    pass


def load_switch():
    modules = {}

    def module(name, **attributes):
        result = ModuleType(name)
        result.__dict__.update(attributes)
        modules[name] = result
        return result

    module("homeassistant")
    module("homeassistant.components")
    module("homeassistant.components.switch", SwitchEntity=_SwitchEntity)
    module("homeassistant.config_entries", ConfigEntry=object)
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.helpers")
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module(
        "homeassistant.helpers.update_coordinator",
        CoordinatorEntity=_CoordinatorEntity,
    )
    module("homeassistant.util", dt=module("homeassistant.util.dt"))

    package_name = "_switch_latency_test_backend"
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
    return loaded["switch"]


switch_module = load_switch()


class FakeStorage:
    """Storage whose mutators flip the enabled flag synchronously."""

    def __init__(self, enabled):
        self.group = {"entities": ["climate.kitchen"], "enabled": enabled}

    def get_group(self, group_name):
        return dict(self.group)

    async def async_get_group(self, group_name):
        return dict(self.group)

    async def async_enable_schedule(self, group_name):
        self.group["enabled"] = True

    async def async_disable_schedule(self, group_name):
        self.group["enabled"] = False


class FakeCoordinator:
    def __init__(self):
        self.refresh_count = 0

    async def async_request_refresh(self):
        self.refresh_count += 1


class SwitchStateLatencyTests(unittest.IsolatedAsyncioTestCase):
    def make_entity(self, enabled, storage=None):
        storage = storage or FakeStorage(enabled)
        # The entity starts from a snapshot taken at platform setup time.
        entity = switch_module.ClimateSchedulerSwitch(
            SimpleNamespace(loop=None),
            FakeCoordinator(),
            storage,
            "Kitchen",
            dict(storage.group),
        )
        entity.async_write_ha_state = lambda: None
        self.writes = []
        entity.async_write_ha_state = lambda: self.writes.append(entity.state)
        return entity, storage

    async def test_turn_on_reports_on_immediately(self):
        entity, _ = self.make_entity(enabled=False)
        self.assertEqual(entity.state, "off")

        await entity.async_turn_on()

        self.assertEqual(
            entity.state,
            "on",
            "switch must report 'on' as soon as the toggle completes, not a "
            "minute later when the coordinator next runs (#175)",
        )

    async def test_turn_off_reports_off_immediately(self):
        entity, _ = self.make_entity(enabled=True)
        self.assertEqual(entity.state, "on")

        await entity.async_turn_off()

        self.assertEqual(entity.state, "off")

    async def test_state_write_uses_fresh_data(self):
        """The state written after a toggle must not come from the stale cache."""
        entity, _ = self.make_entity(enabled=False)
        self.writes.clear()

        await entity.async_turn_on()

        self.assertTrue(self.writes, "a state write is expected after toggling")
        self.assertEqual(
            self.writes[-1],
            "on",
            f"wrote stale state after enabling: {self.writes}",
        )

    async def test_toggle_does_not_wait_for_a_coordinator_refresh(self):
        """`is_on` must be truthful without relying on the 60 s cycle."""
        entity, storage = self.make_entity(enabled=False)

        await entity.async_turn_on()
        # Simulate the coordinator never running again.
        entity.coordinator.async_request_refresh = lambda: None

        self.assertEqual(entity.state, "on")

    async def test_coordinator_update_picks_up_external_changes(self):
        """A change made outside the entity (automation/service) still lands."""
        entity, storage = self.make_entity(enabled=True)
        self.assertEqual(entity.state, "on")

        # Something else disables the group without touching this entity.
        storage.group["enabled"] = False
        await entity._async_refresh_group_data()

        self.assertEqual(
            entity.state,
            "off",
            "the entity must reflect changes made by automations or the card",
        )

    async def test_attributes_read_live_group_data(self):
        """Extra state attributes must not come from the setup-time snapshot."""
        from datetime import datetime

        switch_module.dt_util.now = lambda: datetime(2026, 5, 1, 14, 0, 0)
        entity, storage = self.make_entity(enabled=True)
        # The entity was constructed with entities=..., the storage now differs.
        storage.group["entities"] = ["climate.kitchen", "climate.hall"]

        attrs = entity.extra_state_attributes

        self.assertEqual(attrs["entities"], ["climate.kitchen", "climate.hall"])


if __name__ == "__main__":
    unittest.main()
