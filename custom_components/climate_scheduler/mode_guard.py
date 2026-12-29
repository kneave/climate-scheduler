"""Fail-closed guard and capability helpers for climate.set_temperature.

A node that does not name an HVAC mode may set a temperature only when the
thermostat is already in a temperature-bearing mode. By default that is heat,
cool, heat_cool or auto. This module does not turn a thermostat on or change
its mode.

It also owns the climate capability bit handling (``supported_features`` bit 1
= single setpoint, bit 2 = low/high range) and builds the set_temperature
payload that matches the entity's capabilities and current/effective mode.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

DEFAULT_APPLY_MODES = ("heat", "cool", "heat_cool", "auto")
_UNAVAILABLE_STATES = frozenset({"unavailable", "unknown"})

# ClimateEntityFeature values the coordinator cares about.
CAP_TARGET_TEMPERATURE = 1
CAP_TARGET_TEMPERATURE_RANGE = 2
_CAP_TEMPERATURE_ANY = CAP_TARGET_TEMPERATURE | CAP_TARGET_TEMPERATURE_RANGE

ATTR_TEMPERATURE = "temperature"
ATTR_TARGET_TEMP_LOW = "target_temp_low"
ATTR_TARGET_TEMP_HIGH = "target_temp_high"


class SetTemperatureDecision:
    """Whether set_temperature may run, plus the info log line."""

    def __init__(self, allow: bool, message: str) -> None:
        self.allow = allow
        self.message = message

    def __repr__(self) -> str:
        return "SetTemperatureDecision(allow=%s, message=%r)" % (self.allow, self.message)


def _mode_list(value: Any) -> Optional[list]:
    """Return a mode list, or None when the value is not a mode list."""
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, (list, tuple)):
        modes = []
        for item in value:
            if isinstance(item, str) and item.strip():
                modes.append(item.strip())
            elif item is not None and not isinstance(item, str):
                return None
        return modes
    return None


def resolve_apply_modes(
    group_data: Optional[Mapping[str, Any]] = None,
    schedule_data: Optional[Mapping[str, Any]] = None,
) -> list:
    """Return apply_modes from the schedule, else the group, else the default.

    An explicit empty list is honored and allows no mode. A missing option uses
    the temperature-bearing defaults (heat, cool, heat_cool, auto).
    """
    for source in (schedule_data, group_data):
        if not isinstance(source, Mapping) or "apply_modes" not in source:
            continue
        modes = _mode_list(source.get("apply_modes"))
        if modes is not None:
            return modes
    return list(DEFAULT_APPLY_MODES)


def node_has_hvac_mode(node: Optional[Mapping[str, Any]]) -> bool:
    """True when the node names an HVAC mode."""
    if not isinstance(node, Mapping) or "hvac_mode" not in node:
        return False
    mode = node.get("hvac_mode")
    return isinstance(mode, str) and bool(mode.strip())


def is_single_temp_node(node: Optional[Mapping[str, Any]]) -> bool:
    """True when the node sets one temperature and is not marked noChange."""
    if not isinstance(node, Mapping):
        return False
    if node.get("noChange"):
        return False
    return node.get("temp") is not None


def is_range_node(node: Optional[Mapping[str, Any]]) -> bool:
    """True when the node sets both range bounds and is not marked noChange."""
    if not isinstance(node, Mapping):
        return False
    if node.get("noChange"):
        return False
    return node.get("target_temp_low") is not None and node.get("target_temp_high") is not None


def node_has_setpoint(node: Optional[Mapping[str, Any]]) -> bool:
    """True when the node sets a scalar temperature or a range."""
    return is_single_temp_node(node) or is_range_node(node)


def feature_bits(value: Any) -> int:
    """Return an integer feature bitmask, falling back to 0."""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def supports_single_temperature(supported_features: Any) -> bool:
    """True when the entity advertises one target temperature (bit 1)."""
    return bool(feature_bits(supported_features) & CAP_TARGET_TEMPERATURE)


def supports_range_temperature(supported_features: Any) -> bool:
    """True when the entity advertises a low/high target range (bit 2)."""
    return bool(feature_bits(supported_features) & CAP_TARGET_TEMPERATURE_RANGE)


def supports_any_temperature(supported_features: Any) -> bool:
    """True when the entity can accept a temperature setpoint at all."""
    return bool(feature_bits(supported_features) & _CAP_TEMPERATURE_ANY)


def clamp_temperature(
    value: Any,
    min_temp: Optional[float] = None,
    max_temp: Optional[float] = None,
) -> Optional[float]:
    """Return a numeric temperature clamped to min/max, or None when not numeric."""
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if min_temp is not None and numeric < float(min_temp):
        numeric = float(min_temp)
    if max_temp is not None and numeric > float(max_temp):
        numeric = float(max_temp)
    return numeric


def normalize_temperature_range(
    low: Any,
    high: Any,
    min_temp: Optional[float] = None,
    max_temp: Optional[float] = None,
) -> Optional[tuple]:
    """Return (low, high) clamped and ordered, or None unless both are numeric."""
    clamped_low = clamp_temperature(low, min_temp, max_temp)
    clamped_high = clamp_temperature(high, min_temp, max_temp)
    if clamped_low is None or clamped_high is None:
        return None
    if clamped_low > clamped_high:
        clamped_low, clamped_high = clamped_high, clamped_low
    return clamped_low, clamped_high


def scalar_from_range(mode: Optional[str], low: float, high: float) -> float:
    """Pick a scalar setpoint from a range for an entity/mode without range."""
    if mode == "heat":
        return low
    if mode == "cool":
        return high
    return round((low + high) / 2.0, 1)


def range_from_scalar(
    mode: Optional[str],
    scalar: float,
    current_low: Any = None,
    current_high: Any = None,
    min_temp: Optional[float] = None,
    max_temp: Optional[float] = None,
) -> tuple:
    """Derive a low/high pair from a scalar setpoint for a range entity.

    In ``heat_cool``/``auto`` the existing band width is kept and shifted so its
    midpoint matches the scalar. In ``heat`` only the low bound moves and in
    ``cool`` only the high bound moves, preserving the untouched bound when the
    entity reports one. Otherwise both bounds become the scalar.
    """
    existing = normalize_temperature_range(current_low, current_high)
    if mode in ("heat_cool", "auto"):
        if existing is not None:
            half_width = (existing[1] - existing[0]) / 2.0
            return normalize_temperature_range(
                scalar - half_width, scalar + half_width, min_temp, max_temp
            ) or (scalar, scalar)
        return normalize_temperature_range(scalar, scalar, min_temp, max_temp) or (
            scalar,
            scalar,
        )
    if mode == "heat":
        high = existing[1] if existing is not None else scalar
        return normalize_temperature_range(scalar, high, min_temp, max_temp) or (
            scalar,
            scalar,
        )
    if mode == "cool":
        low = existing[0] if existing is not None else scalar
        return normalize_temperature_range(low, scalar, min_temp, max_temp) or (
            scalar,
            scalar,
        )
    return normalize_temperature_range(scalar, scalar, min_temp, max_temp) or (
        scalar,
        scalar,
    )


def build_temperature_payload(
    *,
    scalar: Any = None,
    low: Any = None,
    high: Any = None,
    current_low: Any = None,
    current_high: Any = None,
    supported_features: Any = None,
    effective_mode: Optional[str] = None,
    min_temp: Optional[float] = None,
    max_temp: Optional[float] = None,
) -> Optional[dict]:
    """Return a climate.set_temperature payload for the entity's capabilities.

    Dual-capable entities (bits 1 and 2) send the low/high pair in
    ``heat_cool``/``auto`` and a scalar temperature in heat/cool/off. Range-only
    entities always receive the low/high pair. A node scalar is converted to a
    pair when a range is required, using ``current_low``/``current_high`` to
    preserve the untouched bound. A missing capability attribute (None) keeps
    the legacy scalar payload. Returns None when the entity has no setpoint.
    """
    if supported_features is None:
        supports_single = True
        supports_range = False
    else:
        supports_single = supports_single_temperature(supported_features)
        supports_range = supports_range_temperature(supported_features)
        if not supports_single and not supports_range:
            return None

    clamped_scalar = clamp_temperature(scalar, min_temp, max_temp)
    pair = normalize_temperature_range(low, high, min_temp, max_temp)
    mode = (effective_mode or "").strip().lower()
    range_mode = mode in ("heat_cool", "auto")
    range_payload = supports_range and (range_mode or not supports_single)

    if range_payload:
        if pair is not None:
            return {
                ATTR_TARGET_TEMP_LOW: pair[0],
                ATTR_TARGET_TEMP_HIGH: pair[1],
            }
        if clamped_scalar is not None:
            derived = range_from_scalar(
                mode,
                clamped_scalar,
                current_low,
                current_high,
                min_temp,
                max_temp,
            )
            return {
                ATTR_TARGET_TEMP_LOW: derived[0],
                ATTR_TARGET_TEMP_HIGH: derived[1],
            }
        return None

    if supports_single and clamped_scalar is not None:
        return {ATTR_TEMPERATURE: clamped_scalar}
    if supports_single and pair is not None:
        return {ATTR_TEMPERATURE: scalar_from_range(mode, pair[0], pair[1])}
    return None


def describe_temperature_payload(payload: Optional[Mapping[str, Any]]) -> str:
    """Return a short log label for a set_temperature payload."""
    if not isinstance(payload, Mapping):
        return "no temperature change"
    if ATTR_TEMPERATURE in payload:
        return "temp=%s" % payload[ATTR_TEMPERATURE]
    if ATTR_TARGET_TEMP_LOW in payload and ATTR_TARGET_TEMP_HIGH in payload:
        return "range %s-%s" % (
            payload[ATTR_TARGET_TEMP_LOW],
            payload[ATTR_TARGET_TEMP_HIGH],
        )
    return "no temperature change"


def should_record_applied_node(
    *,
    intended_set_temperature: bool,
    decision: Optional[SetTemperatureDecision],
) -> bool:
    """Return False when a temperature apply was intended but the guard skipped it.

    Callers must not write last_node_states in that case, so the next cycle
    can retry once the thermostat is available or in an allowed mode.
    """
    if intended_set_temperature and decision is not None and not decision.allow:
        return False
    return True


def decide_set_temperature(
    entity_id: str,
    entity_state: Optional[str],
    node: Optional[Mapping[str, Any]] = None,
    apply_modes: Optional[Sequence[str]] = None,
) -> SetTemperatureDecision:
    """Decide whether climate.set_temperature is allowed.

    Missing, unavailable, or unknown entity states always skip, even if the
    node names an HVAC mode. If the node names an HVAC mode (including off),
    the call is allowed so a scheduled turn-on can set the new setpoint and
    an off node can still write its target temperature. If the node does not
    name an HVAC mode, allow the call only when the current entity mode is in
    apply_modes (default heat, cool, heat_cool, auto); off is never an apply
    mode. Callers should pass resolve_apply_modes(); None uses the default.
    """
    state = entity_state.strip() if isinstance(entity_state, str) else ""
    if not state:
        return SetTemperatureDecision(
            False,
            "Skipping set_temperature for %s: entity state is missing" % entity_id,
        )
    if state in _UNAVAILABLE_STATES:
        return SetTemperatureDecision(
            False,
            "Skipping set_temperature for %s: entity is %s" % (entity_id, state),
        )

    if apply_modes is None:
        modes = list(DEFAULT_APPLY_MODES)
    else:
        parsed = _mode_list(list(apply_modes))
        modes = parsed if parsed is not None else list(DEFAULT_APPLY_MODES)

    if isinstance(node, Mapping) and node_has_hvac_mode(node):
        return SetTemperatureDecision(
            True,
            "Applying set_temperature for %s: node hvac_mode %s (entity mode %s)"
            % (entity_id, node.get("hvac_mode"), state),
        )

    if state == "off":
        return SetTemperatureDecision(
            False,
            "Skipping set_temperature for %s: entity is off" % entity_id,
        )

    if state not in modes:
        return SetTemperatureDecision(
            False,
            "Skipping set_temperature for %s: entity mode %s not in apply_modes %s"
            % (entity_id, state, modes),
        )
    return SetTemperatureDecision(
        True,
        "Applying set_temperature for %s: entity mode %s is in apply_modes %s"
        % (entity_id, state, modes),
    )
