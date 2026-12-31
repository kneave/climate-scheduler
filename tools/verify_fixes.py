"""Cross-tree verification harness for fixed regressions.

Every check here asserts a user-visible behaviour that once regressed, so the
harness is most useful when run against *different* trees: it works on a bare
checkout, needs no Home Assistant install, and no longer relies on the pytest
suite being present. Typical use:

    git checkout develop            && python tools/verify_fixes.py
    git checkout v1.15.1            && python tools/verify_fixes.py   # expects FAIL
    git checkout fix/some-branch    && python tools/verify_fixes.py

That makes it usable for bisecting or for proving a bug existed before a fix
landed. Exit code is 0 only when every scenario passes.

Covered:
  #186  legacy "24:00" node times (switch warning, active-node lookup,
        load-time migration, tolerant parsing of malformed times)
  #175  switch entity reports its new state immediately after toggling

#214 (duplicate Lovelace resources) is unit-tested directly in
tests/test_lovelace_resources.py and needs no stubs; #232 (timeline drag) needs
a real browser, so it lives in tests/ui/panel.spec.mjs.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import importlib.util
import json
import sys
from datetime import datetime, time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

ROOT = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "climate_scheduler"
)
PACKAGE = "_climate_scheduler_verify"

results: list[dict] = []


def record(name: str, ok: bool, detail: str) -> None:
    results.append({"scenario": name, "ok": bool(ok), "detail": detail})


# ---------------------------------------------------------------------------
# Home Assistant stubs
#
# Enough surface for const/node_time/storage/switch to import. Anything the
# scenarios do not exercise is deliberately minimal.
# ---------------------------------------------------------------------------
class _FakeStore:
    def __init__(self, *args, **kwargs) -> None:
        self.saved: list = []

    async def async_load(self):
        return None

    async def async_save(self, data) -> None:
        self.saved.append(data)


def _build_stub_modules() -> dict[str, ModuleType]:
    modules: dict[str, ModuleType] = {}

    def module(name: str, **attrs) -> ModuleType:
        mod = ModuleType(name)
        mod.__dict__.update(attrs)
        modules[name] = mod
        return mod

    class _CoordinatorEntity:
        def __init__(self, coordinator=None):
            self.coordinator = coordinator

    class _SwitchEntity:
        pass

    clock = module("homeassistant.util.dt", now=Mock(return_value=datetime(2026, 5, 1, 14, 0, 0)))

    module("homeassistant")
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.components")
    module("homeassistant.components.switch", SwitchEntity=_SwitchEntity)
    module("homeassistant.components.http", HomeAssistantView=type("V", (), {}))
    module("homeassistant.config_entries", ConfigEntry=object)
    module("homeassistant.helpers")
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module("homeassistant.helpers.event", async_track_time_interval=lambda *a, **k: None)
    module("homeassistant.helpers.storage", Store=_FakeStore)
    module("homeassistant.helpers.typing", ConfigType=object)
    module("homeassistant.helpers.update_coordinator", CoordinatorEntity=_CoordinatorEntity)
    module("homeassistant.util", dt=clock)
    module(
        "homeassistant.const",
        UnitOfTemperature=SimpleNamespace(CELSIUS="C", FAHRENHEIT="F"),
        __version__="2026.5.0",
    )
    module("homeassistant.exceptions", HomeAssistantError=Exception)
    return modules


def load_package() -> dict[str, object]:
    """Import the integration modules under a throwaway package name."""
    modules = _build_stub_modules()
    pkg = ModuleType(PACKAGE)
    pkg.__path__ = [str(ROOT)]
    modules[PACKAGE] = pkg

    loadable = [
        name
        for name in ("const", "node_time", "mode_guard", "storage", "switch")
        if (ROOT / f"{name}.py").exists()
    ]

    loaded: dict[str, object] = {}
    with patch.dict(sys.modules, modules):
        for name in loadable:
            full = f"{PACKAGE}.{name}"
            spec = importlib.util.spec_from_file_location(full, ROOT / f"{name}.py")
            if spec is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full] = mod
            try:
                spec.loader.exec_module(mod)
            except Exception as exc:  # noqa: BLE001 - report, do not abort
                loaded[name] = exc
                continue
            loaded[name] = mod
    return loaded


MODULES = load_package()


def module(name: str):
    value = MODULES.get(name)
    return None if isinstance(value, Exception) or value is None else value


storage_mod = module("storage")
switch_mod = module("switch")


def make_storage():
    return storage_mod.ScheduleStorage(
        SimpleNamespace(
            config=SimpleNamespace(
                units=SimpleNamespace(temperature_unit="C"),
                internal_url="http://localhost:8123",
                external_url=None,
            )
        )
    )


# ---------------------------------------------------------------------------
# #186 - legacy "24:00" node times
# ---------------------------------------------------------------------------
REPORTER_DATA = {
    "groups": {
        "Dressing room": {
            "entities": ["climate.dressing_room_radiator"],
            "enabled": True,
            "schedule_mode": "all_days",
            "schedules": {"all_days": [{"time": "24:00", "temp": 21.5}]},
            "profiles": {
                "NoLaundry": {
                    "schedule_mode": "all_days",
                    "schedules": {"all_days": [{"time": "24:00", "temp": 21.5}]},
                    "legacy": True,
                }
            },
            "active_profile": "NoLaundry",
            "active_profile_legacy": "NoLaundry",
            "active_profile_global": "Dressing room - NoLaundry",
            "_is_single_entity_group": True,
        }
    },
    "profiles": {
        "Dressing room - NoLaundry": {
            "schedule_mode": "all_days",
            "schedules": {"all_days": [{"time": "24:00", "temp": 21.5}]},
        }
    },
    "settings": {"min_temp": 5, "max_temp": 30},
    "advance_history": {},
}


def scenario_switch_warning() -> None:
    """The reported symptom: 'Invalid time format: 24:00' every cycle."""
    if switch_mod is None or not hasattr(switch_mod, "ClimateSchedulerSwitch"):
        record("#186 switch warning", False, "switch module unavailable")
        return

    switch_mod.dt_util.now.return_value = datetime(2026, 5, 1, 14, 36, 28)

    group = {
        "entities": ["climate.dressing_room_radiator"],
        "active_profile": "Default",
        "profiles": {
            "Default": {
                "schedule_mode": "all_days",
                "schedules": {"all_days": [{"time": "24:00", "temp": 21.5}]},
            }
        },
    }
    entity = switch_mod.ClimateSchedulerSwitch(
        SimpleNamespace(loop=None), None, SimpleNamespace(get_group=lambda _n: dict(group)),
        "Dressing room", dict(group),
    )

    with patch.object(switch_mod._LOGGER, "warning") as warn:
        # The group argument was added when the switch began reading live data
        # (#175); older trees only accept the no-argument form.
        try:
            entity._compute_schedule_attributes(dict(group))
        except TypeError:
            entity._compute_schedule_attributes()

    warnings = [
        (call.args[0] % call.args[1:]) if len(call.args) > 1 else str(call.args[0])
        for call in warn.call_args_list
        if call.args
    ]
    offenders = [w for w in warnings if "24:00" in w]
    if offenders:
        record("#186 switch warning", False, f"still warns: {offenders}")
    elif entity._cached_next_trigger is None:
        record("#186 switch warning", False, "next_trigger is None (node dropped)")
    else:
        record(
            "#186 switch warning",
            True,
            f"no warning; next_trigger={entity._cached_next_trigger:%H:%M}",
        )


def scenario_lookup() -> None:
    """A 24:00 node must still activate during the last minute of the day."""
    if storage_mod is None:
        record("#186 lookup", False, "storage module unavailable")
        return
    storage = make_storage()
    nodes = [{"time": "06:00", "temp": 18.0}, {"time": "24:00", "temp": 21.5}]
    try:
        before = storage.get_active_node(nodes, time(23, 30))
        at_end = storage.get_active_node(nodes, time(23, 59))
        interp = storage.interpolate_temperature(nodes, time(23, 59))
    except Exception as exc:  # noqa: BLE001
        record("#186 lookup", False, f"raised {type(exc).__name__}: {exc}")
        return

    problems = []
    if not before or before["temp"] != 18.0:
        problems.append(f"at 23:30 expected 18.0, got {before}")
    # Pre-fix, "24:00" parsed to 1440 minutes, which is never <= the current
    # minute, so the node was silently never applied for the final minute.
    if not at_end or at_end["temp"] != 21.5:
        problems.append(f"at 23:59 expected the 24:00 node (21.5), got {at_end}")
    if interp != 21.5:
        problems.append(f"interpolate at 23:59 expected 21.5, got {interp}")
    record("#186 lookup", not problems, "; ".join(problems) or "24:00 node activates at 23:59")


def scenario_migration() -> None:
    """Load-time migration rewrites stored 24:00 and never leaves duplicates."""
    if storage_mod is None:
        record("#186 migration", False, "storage module unavailable")
        return
    storage = make_storage()
    storage._data = copy.deepcopy(REPORTER_DATA)
    # Also cover the collision case: a schedule holding both spellings.
    storage._data["groups"]["Dressing room"]["schedules"]["all_days"] = [
        {"time": "23:59", "temp": 19.0},
        {"time": "24:00", "temp": 21.5},
    ]

    if not hasattr(storage, "_migrate_normalise_node_times"):
        record("#186 migration", False, "no migration method on this tree")
        return

    try:
        asyncio.run(storage._migrate_normalise_node_times())
    except Exception as exc:  # noqa: BLE001
        record("#186 migration", False, f"migration raised {type(exc).__name__}: {exc}")
        return

    problems = []
    blob = json.dumps(storage._data)
    if "24:00" in blob:
        problems.append("24:00 still present")
    for label, nodes in (
        ("group", storage._data["groups"]["Dressing room"]["schedules"]["all_days"]),
        (
            "profile",
            storage._data["profiles"]["Dressing room - NoLaundry"]["schedules"]["all_days"],
        ),
    ):
        times = [n["time"] for n in nodes]
        if any(t != "23:59" for t in times):
            problems.append(f"{label} nodes {times}")
        if len(times) != len(set(times)):
            problems.append(f"{label} has duplicate times {times}")
    record(
        "#186 migration",
        not problems,
        "; ".join(problems) or "24:00 rewritten to 23:59, duplicates dropped",
    )


def scenario_tolerant_parse() -> None:
    """One malformed stored node must not abort a whole schedule."""
    if storage_mod is None:
        record("#186 tolerant parse", False, "storage module unavailable")
        return
    storage = make_storage()
    nodes = [
        {"time": "06:00", "temp": 18.0},
        {"time": "nonsense", "temp": 19.0},
        {"time": "23:00", "temp": 21.0},
    ]
    try:
        storage.get_active_node(nodes, time(7, 0))
        storage.interpolate_temperature(nodes, time(7, 0))
    except Exception as exc:  # noqa: BLE001
        record("#186 tolerant parse", False, f"raised {type(exc).__name__}: {exc}")
        return
    record("#186 tolerant parse", True, "sorted/looked up without raising")


# ---------------------------------------------------------------------------
# #175 - switch state after toggling
# ---------------------------------------------------------------------------
class _ToggleStorage:
    def __init__(self, enabled: bool) -> None:
        self.group = {"entities": ["climate.kitchen"], "enabled": enabled}

    def get_group(self, _name: str):
        view = dict(self.group)
        view.setdefault("active_profile", "Default")
        view.setdefault("profiles", {"Default": {"schedule_mode": "all_days", "schedules": {}}})
        return view

    async def async_get_group(self, _name: str):
        return self.get_group(_name)

    async def async_enable_schedule(self, _name: str) -> None:
        self.group["enabled"] = True

    async def async_disable_schedule(self, _name: str) -> None:
        self.group["enabled"] = False


class _NoRefreshCoordinator:
    async def async_request_refresh(self) -> None:
        return None


def scenario_switch_toggle() -> None:
    """Toggling must be visible immediately, not after the next cycle."""
    if switch_mod is None or not hasattr(switch_mod, "ClimateSchedulerSwitch"):
        record("#175 switch toggle", False, "switch module unavailable")
        return

    problems = []
    for start, action, expected in (
        (False, "async_turn_on", "on"),
        (True, "async_turn_off", "off"),
    ):
        storage = _ToggleStorage(start)
        entity = switch_mod.ClimateSchedulerSwitch(
            SimpleNamespace(loop=None),
            _NoRefreshCoordinator(),
            storage,
            "Kitchen",
            dict(storage.group),
        )
        entity.async_write_ha_state = lambda: None
        before = entity.state
        asyncio.run(getattr(entity, action)())
        after = entity.state
        if after != expected:
            problems.append(f"{action}: {before!r} -> {after!r}, expected {expected!r}")
    record(
        "#175 switch toggle",
        not problems,
        "; ".join(problems) or "state reflects the toggle immediately",
    )


SCENARIOS = (
    scenario_switch_warning,
    scenario_lookup,
    scenario_migration,
    scenario_tolerant_parse,
    scenario_switch_toggle,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    args = parser.parse_args(argv)

    if not ROOT.exists():
        print(f"Integration not found at {ROOT}", file=sys.stderr)
        return 2

    for scenario in SCENARIOS:
        try:
            scenario()
        except Exception as exc:  # noqa: BLE001 - a crashing check is a failure
            record(scenario.__name__, False, f"crash: {type(exc).__name__}: {exc}")

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for item in results:
            status = "PASS" if item["ok"] else "FAIL"
            print(f"[{status}] {item['scenario']}: {item['detail']}")
        passed = sum(1 for item in results if item["ok"])
        print(f"\n{passed}/{len(results)} scenarios passed")

    return 0 if all(item["ok"] for item in results) else 1


if __name__ == "__main__":
    sys.exit(main())
