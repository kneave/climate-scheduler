"""Unit tests for the fail-closed set_temperature guard.

Loaded by file path so the climate_scheduler package (which imports
Home Assistant) does not have to be installed.
"""
import importlib.util
from pathlib import Path

import pytest

_MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "climate_scheduler"
    / "mode_guard.py"
)
_spec = importlib.util.spec_from_file_location("mode_guard", _MODULE_PATH)
mode_guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mode_guard)

build_temperature_payload = mode_guard.build_temperature_payload
decide_set_temperature = mode_guard.decide_set_temperature
is_range_node = mode_guard.is_range_node
is_single_temp_node = mode_guard.is_single_temp_node
node_has_setpoint = mode_guard.node_has_setpoint
resolve_apply_modes = mode_guard.resolve_apply_modes
should_record_applied_node = mode_guard.should_record_applied_node
supports_any_temperature = mode_guard.supports_any_temperature
supports_range_temperature = mode_guard.supports_range_temperature
supports_single_temperature = mode_guard.supports_single_temperature

ENTITY = "climate.main_level"
SINGLE_TEMP = {"time": "06:00", "temp": 68}


def decision(state, node=None, apply_modes=None, entity_id=ENTITY):
    if node is None:
        node = dict(SINGLE_TEMP)
    return decide_set_temperature(entity_id, state, node, apply_modes)


def test_default_apply_modes_cover_temperature_bearing_modes():
    node = dict(SINGLE_TEMP)
    assert "hvac_mode" not in node
    assert is_single_temp_node(node) is True
    assert resolve_apply_modes() == ["heat", "cool", "heat_cool", "auto"]
    assert resolve_apply_modes({}, {}) == ["heat", "cool", "heat_cool", "auto"]
    result = decision("heat", node)
    assert result.allow is True
    assert result.message == (
        "Applying set_temperature for climate.main_level: "
        "entity mode heat is in apply_modes ['heat', 'cool', 'heat_cool', 'auto']"
    )


def test_off_is_skipped_when_node_omits_hvac_mode():
    result = decision("off")
    assert result.allow is False
    assert result.message == (
        "Skipping set_temperature for climate.main_level: entity is off"
    )


def test_off_is_skipped_when_apply_modes_lists_off_but_node_omits_hvac_mode():
    result = decision("off", apply_modes=["off", "heat"])
    assert result.allow is False
    assert result.message.endswith("entity is off")


def test_cool_is_allowed_under_default_apply_modes():
    result = decision("cool")
    assert result.allow is True
    assert (
        "entity mode cool is in apply_modes "
        "['heat', 'cool', 'heat_cool', 'auto']" in result.message
    )


def test_heat_cool_and_auto_without_hvac_mode_are_allowed_by_default():
    node = {"time": "06:00", "temp": 68}
    assert is_single_temp_node(node) is True
    for state in ("heat_cool", "auto"):
        result = decision(state, node)
        assert result.allow is True, state


def test_non_temperature_modes_are_skipped_by_default():
    for state in ("dry", "fan_only"):
        result = decision(state)
        assert result.allow is False, state
        assert (
            "entity mode %s not in apply_modes "
            "['heat', 'cool', 'heat_cool', 'auto']" % state in result.message
        )


def test_unavailable_unknown_and_missing_are_fail_closed():
    unavailable = decision("unavailable")
    unknown = decision("unknown")
    missing = decision(None)
    blank = decision("  ")
    assert unavailable.allow is False
    assert unknown.allow is False
    assert missing.allow is False
    assert blank.allow is False
    assert unavailable.message.endswith("entity is unavailable")
    assert unknown.message.endswith("entity is unknown")
    assert missing.message.endswith("entity state is missing")
    assert blank.message.endswith("entity state is missing")


def test_unavailable_unknown_and_missing_are_skipped_even_when_node_names_a_mode():
    node = {"time": "06:00", "temp": 68, "hvac_mode": "heat"}
    for state, suffix in (
        ("unavailable", "entity is unavailable"),
        ("unknown", "entity is unknown"),
        (None, "entity state is missing"),
        ("  ", "entity state is missing"),
    ):
        result = decision(state, node)
        assert result.allow is False, state
        assert result.message.endswith(suffix), state


def test_apply_modes_cool_allows_cool():
    result = decision("cool", apply_modes=["cool"])
    assert result.allow is True
    assert result.message == (
        "Applying set_temperature for climate.main_level: "
        "entity mode cool is in apply_modes ['cool']"
    )


def test_schedule_apply_modes_override_group_and_group_is_used_when_schedule_omits_them():
    group = {"apply_modes": ["heat"]}
    schedule = {"nodes": [], "apply_modes": ["cool"]}
    assert resolve_apply_modes(group, schedule) == ["cool"]
    assert resolve_apply_modes(group, {"nodes": []}) == ["heat"]
    result = decide_set_temperature(
        ENTITY,
        "cool",
        dict(SINGLE_TEMP),
        resolve_apply_modes(group, schedule),
    )
    assert result.allow is True


def test_explicit_empty_apply_modes_allow_nothing():
    assert resolve_apply_modes({"apply_modes": []}, None) == []
    result = decision("heat", apply_modes=[])
    assert result.allow is False
    assert "not in apply_modes []" in result.message


def test_unavailable_wins_over_apply_modes_that_name_it():
    result = decision("unavailable", apply_modes=["unavailable", "heat"])
    assert result.allow is False
    assert result.message.endswith("entity is unavailable")


def test_node_hvac_mode_none_or_blank_is_not_a_named_mode():
    assert mode_guard.node_has_hvac_mode({"temp": 68, "hvac_mode": None}) is False
    assert mode_guard.node_has_hvac_mode({"temp": 68, "hvac_mode": "  "}) is False
    assert mode_guard.node_has_hvac_mode({"temp": 68}) is False
    # A blank hvac_mode falls back to the default apply modes; cool is allowed there.
    allowed = decision("cool", {"temp": 68, "hvac_mode": None})
    assert allowed.allow is True
    assert "entity mode cool is in apply_modes" in allowed.message


def test_named_hvac_mode_still_allows_a_different_current_mode():
    node = {"temp": 70, "hvac_mode": "heat"}
    result = decision("cool", node)
    assert result.allow is True
    assert result.message == (
        "Applying set_temperature for climate.main_level: "
        "node hvac_mode heat (entity mode cool)"
    )


def test_node_off_with_setpoint_is_allowed_when_entity_is_off_or_heat():
    node = {"time": "08:00", "temp": 16, "hvac_mode": "off"}
    for state in ("off", "heat"):
        result = decision(state, node)
        assert result.allow is True, state
        assert result.message == (
            "Applying set_temperature for climate.main_level: "
            "node hvac_mode off (entity mode %s)" % state
        )


def test_named_heat_node_allows_setpoint_when_entity_is_off():
    node = {"time": "06:00", "temp": 68, "hvac_mode": "heat"}
    result = decision("off", node)
    assert result.allow is True
    assert result.message == (
        "Applying set_temperature for climate.main_level: "
        "node hvac_mode heat (entity mode off)"
    )


def test_nochange_is_not_a_single_temp_node():
    node = {"temp": 68, "noChange": True}
    assert is_single_temp_node(node) is False
    assert is_single_temp_node({"noChange": False, "temp": 66}) is True
    assert is_single_temp_node({"time": "00:00"}) is False


def test_whitespace_state_is_normalized():
    result = decision(" heat ")
    assert result.allow is True
    assert (
        "entity mode heat is in apply_modes "
        "['heat', 'cool', 'heat_cool', 'auto']" in result.message
    )


def test_last_node_states_not_recorded_when_guard_skips():
    """Coordinator retry: a skipped temperature must not mark the node applied."""
    last_node_states = {}
    last_node_times = {}
    node = dict(SINGLE_TEMP)
    result = decision("off", node)
    assert result.allow is False
    intended = True
    if should_record_applied_node(
        intended_set_temperature=intended, decision=result
    ):
        last_node_states[ENTITY] = {"temp": 68}
        last_node_times[ENTITY] = "06:00"
    assert last_node_states == {}
    assert last_node_times == {}
    # Next cycle treats this as a first run and retries.
    assert last_node_states.get(ENTITY) is None


def test_last_node_states_recorded_when_guard_allows():
    last_node_states = {}
    result = decision("heat", dict(SINGLE_TEMP))
    assert result.allow is True
    if should_record_applied_node(
        intended_set_temperature=True, decision=result
    ):
        last_node_states[ENTITY] = {"temp": 68}
    assert last_node_states[ENTITY] == {"temp": 68}


def test_should_record_when_temperature_was_not_intended():
    assert (
        should_record_applied_node(
            intended_set_temperature=False, decision=None
        )
        is True
    )


def test_should_not_record_unavailable_even_when_node_names_a_mode():
    node = {"temp": 68, "hvac_mode": "heat"}
    result = decision("unavailable", node)
    assert result.allow is False
    assert (
        should_record_applied_node(
            intended_set_temperature=True, decision=result
        )
        is False
    )


def test_capability_bits_detect_single_range_and_dual():
    # Bit 1 = TARGET_TEMPERATURE, bit 2 = TARGET_TEMPERATURE_RANGE.
    assert supports_single_temperature(1) is True
    assert supports_range_temperature(1) is False
    assert supports_single_temperature(2) is False
    assert supports_range_temperature(2) is True
    assert supports_any_temperature(3) is True
    assert supports_single_temperature(3) is True
    assert supports_range_temperature(3) is True
    # Real entities: Bosch (386 = 256+128+2) is range-only; Nest (3 + flags) is dual.
    assert supports_any_temperature(386) is True
    assert supports_range_temperature(386) is True
    assert supports_single_temperature(386) is False
    # Preset-only (e.g. 16 + 256) advertises no temperature setpoint.
    assert supports_any_temperature(16) is False
    assert supports_any_temperature(None) is False


def test_range_node_helpers():
    range_node = {"time": "06:00", "target_temp_low": 18, "target_temp_high": 24}
    assert is_range_node(range_node) is True
    assert node_has_setpoint(range_node) is True
    assert is_range_node({"target_temp_low": 18}) is False
    assert is_range_node({**range_node, "noChange": True}) is False
    assert node_has_setpoint({"temp": 68}) is True
    assert node_has_setpoint({"time": "00:00"}) is False


def test_dual_capable_entity_uses_scalar_in_heat_and_range_in_heat_cool():
    node_scalar = {"temp": 20}
    heat = build_temperature_payload(
        scalar=node_scalar["temp"], supported_features=3, effective_mode="heat"
    )
    assert heat == {"temperature": 20.0}
    cool = build_temperature_payload(
        scalar=node_scalar["temp"], supported_features=3, effective_mode="cool"
    )
    assert cool == {"temperature": 20.0}
    range_payload = build_temperature_payload(
        scalar=20,
        low=18,
        high=24,
        supported_features=3,
        effective_mode="heat_cool",
    )
    assert range_payload == {"target_temp_low": 18.0, "target_temp_high": 24.0}
    auto = build_temperature_payload(
        scalar=20,
        low=18,
        high=24,
        supported_features=3,
        effective_mode="auto",
        current_low=20,
        current_high=22,
    )
    assert auto == {"target_temp_low": 18.0, "target_temp_high": 24.0}


def test_dual_capable_entity_derives_range_from_node_scalar():
    # A node that only has a scalar setpoint keeps the node's intent in heat_cool.
    payload = build_temperature_payload(
        scalar=21,
        supported_features=3,
        effective_mode="heat_cool",
        current_low=20,
        current_high=24,
    )
    assert payload == {"target_temp_low": 19.0, "target_temp_high": 23.0}
    # Without a reported band, both bounds become the scalar.
    assert build_temperature_payload(
        scalar=21, supported_features=3, effective_mode="heat_cool"
    ) == {"target_temp_low": 21.0, "target_temp_high": 21.0}
    # Single-range entity ignores the pair in heat/cool and uses the scalar.
    assert build_temperature_payload(
        scalar=21,
        low=18,
        high=24,
        supported_features=1,
        effective_mode="heat_cool",
    ) == {"temperature": 21.0}


def test_range_only_entity_always_gets_low_high_pair():
    # Bosch-style range-only (bit 2) entity in heat/cool still needs low/high.
    heat = build_temperature_payload(
        scalar=21,
        supported_features=386,
        effective_mode="heat",
        current_low=20,
        current_high=24,
    )
    assert heat == {"target_temp_low": 21.0, "target_temp_high": 24.0}
    cool = build_temperature_payload(
        scalar=22,
        supported_features=2,
        effective_mode="cool",
        current_low=19,
        current_high=24,
    )
    assert cool == {"target_temp_low": 19.0, "target_temp_high": 22.0}
    # A range node sent to a range-only entity passes the pair through.
    assert build_temperature_payload(
        low=19, high=23, supported_features=2, effective_mode="heat"
    ) == {"target_temp_low": 19.0, "target_temp_high": 23.0}


def test_range_values_are_clamped_and_ordered():
    payload = build_temperature_payload(
        scalar=None,
        low=24,
        high=18,
        supported_features=3,
        effective_mode="heat_cool",
        min_temp=10,
        max_temp=35,
    )
    assert payload == {"target_temp_low": 18.0, "target_temp_high": 24.0}
    clamped = build_temperature_payload(
        low=1, high=99, supported_features=3, effective_mode="heat_cool",
        min_temp=10, max_temp=35,
    )
    assert clamped == {"target_temp_low": 10.0, "target_temp_high": 35.0}


def test_no_temperature_support_returns_no_payload():
    # PRESET_MODE only, and PRESET_MODE + TURN_ON/TURN_OFF without a temperature bit.
    assert build_temperature_payload(
        scalar=21, supported_features=16, effective_mode="heat"
    ) is None
    assert build_temperature_payload(
        scalar=21, supported_features=400, effective_mode="heat"
    ) is None


def test_missing_supported_features_keeps_legacy_scalar_payload():
    assert build_temperature_payload(
        scalar=21, supported_features=None, effective_mode="heat"
    ) == {"temperature": 21.0}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
