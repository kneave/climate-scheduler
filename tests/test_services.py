"""Diagnostics registry regressions without an installed Home Assistant."""

import ast
import logging
from pathlib import Path
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch


class ModernDevice(SimpleNamespace):
    @property
    def config_entries(self):
        raise AssertionError("Deprecated DeviceEntry.config_entries read")


class DiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    async def diagnostics(self, devices, entries, *, modern):
        root = Path(__file__).resolve().parents[1] / "custom_components" / "climate_scheduler"
        source = root / "services.py"
        setup = next(
            node for node in ast.parse(source.read_text(encoding="utf-8")).body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "async_setup_services"
        )
        handler = next(
            node for node in setup.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "handle_diagnostics"
        )
        registry = SimpleNamespace(devices=tuple(devices) if modern else {
            device.id: device for device in devices
        })

        def entries_for_config_entry(registry, entry_id):
            return [
                device for device in devices
                if (device.config_entry_id == entry_id if modern
                    else entry_id in device.config_entries)
            ]

        device_registry = ModuleType("homeassistant.helpers.device_registry")
        device_registry.async_get = Mock(return_value=registry)
        device_registry.async_entries_for_config_entry = Mock(side_effect=entries_for_config_entry)
        entity_registry = ModuleType("homeassistant.helpers.entity_registry")
        entity_registry.async_get = Mock(return_value=SimpleNamespace(entities={}))
        helpers = ModuleType("homeassistant.helpers")
        helpers.device_registry = device_registry
        helpers.entity_registry = entity_registry
        # Avoid network access; HTTP diagnostics are outside these registry checks.
        aiohttp = ModuleType("aiohttp")
        aiohttp.ClientSession = Mock(side_effect=RuntimeError("HTTP disabled in registry tests"))
        hass = SimpleNamespace(
            data={"climate_scheduler": {"storage": SimpleNamespace(
                async_get_groups=AsyncMock(return_value={}),
            )}},
            config=SimpleNamespace(internal_url=None, external_url=None),
            config_entries=SimpleNamespace(
                async_entries=Mock(side_effect=lambda domain: [
                    entry for entry in entries.values() if entry.domain == domain
                ]),
                async_get_entry=Mock(side_effect=entries.get),
            ),
            async_add_executor_job=AsyncMock(side_effect=lambda func: func()),
        )
        namespace = {
            "hass": hass, "ServiceCall": object, "ScheduleStorage": object,
            "DOMAIN": "climate_scheduler", "Path": Path, "__file__": str(source),
            "_LOGGER": logging.getLogger(__name__),
        }
        # Run the real nested handler without stubbing every unrelated service schema.
        exec(compile(ast.Module(body=[handler], type_ignores=[]), str(source), "exec"), namespace)
        with patch.dict("sys.modules", {
            "homeassistant": ModuleType("homeassistant"),
            "homeassistant.helpers": helpers,
            "homeassistant.helpers.device_registry": device_registry,
            "homeassistant.helpers.entity_registry": entity_registry,
            "aiohttp": aiohttp,
        }):
            result = await namespace["handle_diagnostics"](SimpleNamespace(data={}))
        self.assertEqual(result["devices"]["status"], "loaded", result["devices"])
        return result["devices"]

    def device(self, device_id, *, modern, entry_ids):
        attributes = dict(
            id=device_id, name=device_id, name_by_user=None,
            manufacturer="Climate Scheduler", model="Schedule Manager",
            sw_version=None, hw_version=None, connections=set(),
            identifiers={("climate_scheduler", device_id)}, via_device_id=None,
            disabled_by=None, entry_type=None,
        )
        if modern:
            return ModernDevice(config_entry_id=entry_ids[0], **attributes)
        return SimpleNamespace(config_entries=set(entry_ids), **attributes)

    async def test_modern_registry_filters_devices_and_preserves_response_shape(self):
        entries = {
            "scheduler": SimpleNamespace(entry_id="scheduler", domain="climate_scheduler"),
            "other": SimpleNamespace(entry_id="other", domain="other"),
        }
        devices = [
            self.device("ours", modern=True, entry_ids=["scheduler"]),
            self.device("unrelated", modern=True, entry_ids=["other"]),
        ]
        result = await self.diagnostics(devices, entries, modern=True)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["devices"][0]["id"], "ours")
        self.assertEqual(result["devices"][0]["config_entries"], ["scheduler"])
        self.assertEqual(result["devices"][0]["identifiers"], [("climate_scheduler", "ours")])

    async def test_legacy_multi_entry_device_is_reported_once_with_all_owners(self):
        entries = {
            entry_id: SimpleNamespace(entry_id=entry_id, domain="climate_scheduler")
            for entry_id in ("first", "second")
        }
        device = self.device("shared", modern=False, entry_ids=list(entries))
        result = await self.diagnostics([device], entries, modern=False)
        self.assertEqual(result["count"], 1)
        self.assertEqual(set(result["devices"][0]["config_entries"]), set(entries))

    async def test_empty_registry_has_no_devices(self):
        result = await self.diagnostics([], {}, modern=True)
        self.assertEqual(result, {"status": "loaded", "count": 0, "devices": []})
