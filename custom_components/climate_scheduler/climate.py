"""Climate platform for Climate Scheduler."""
import asyncio
import logging
from typing import Any, Dict, List, Optional
from datetime import timedelta

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
    HVACAction,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import DOMAIN
from .coordinator import HeatingSchedulerCoordinator
from .mode_guard import (
    ATTR_TARGET_TEMP_HIGH,
    ATTR_TARGET_TEMP_LOW,
    build_temperature_payload,
    describe_temperature_payload,
)
from .node_time import parse_node_time
from .storage import ScheduleStorage

_LOGGER = logging.getLogger(__name__)

# Setpoint range and fallback target of a group entity, in Celsius
GROUP_MIN_TEMP = 5.0
GROUP_MAX_TEMP = 35.0
GROUP_FALLBACK_TEMP = 20.0

__all__ = ["async_setup_entry", "ClimateSchedulerGroupEntity"]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Climate Scheduler climate entities from a config entry."""
    storage: ScheduleStorage = hass.data[DOMAIN]["storage"]
    coordinator: HeatingSchedulerCoordinator = hass.data[DOMAIN]["coordinator"]
    
    # Get all groups - create climate cards for all groups with entities
    groups = await storage.async_get_groups()
    entities = []
    groups_normalized = False
    
    for group_name, group_data in groups.items():
        # Normalize _is_single_entity_group flag based on actual entity count
        # This fixes inconsistency where groups with 1 entity might not have the flag set
        entity_count = len(group_data.get("entities", []))
        is_single_entity = entity_count == 1
        has_flag = group_data.get("_is_single_entity_group", False)
        
        # If flag doesn't match actual entity count, normalize it
        if is_single_entity != has_flag:
            group_data["_is_single_entity_group"] = is_single_entity
            groups_normalized = True
            _LOGGER.info(
                f"Normalized _is_single_entity_group flag for group '{group_name}': "
                f"entity_count={entity_count}, flag={is_single_entity}"
            )
        
        # Skip virtual groups (no entities) - but include all groups with at least one entity
        if entity_count == 0:
            continue
        
        # Create climate entity for this group (including single-entity groups)
        entities.append(
            ClimateSchedulerGroupEntity(
                coordinator,
                storage,
                group_name,
                group_data,
            )
        )
        _LOGGER.debug("Created climate entity for group '%s' with %s entities", group_name, entity_count)
    
    # Save normalized flags if any were updated
    if groups_normalized:
        await storage.async_save()
        _LOGGER.info("Saved normalized group flags to storage")
    
    if entities:
        async_add_entities(entities, True)
        _LOGGER.debug("Added %s climate scheduler group entities", len(entities))


class ClimateSchedulerGroupEntity(CoordinatorEntity, ClimateEntity):
    """Climate entity representing a schedule group."""

    _attr_has_entity_name = True

    # Older HA releases do not read the native-temperature attributes.
    if not hasattr(ClimateEntity, "native_temperature_unit"):
        @property
        def temperature_unit(self) -> str:
            return self._attr_native_temperature_unit

        @property
        def current_temperature(self) -> Optional[float]:
            return self._attr_native_current_temperature

        @property
        def target_temperature(self) -> Optional[float]:
            return self._attr_native_target_temperature

    def __init__(
        self,
        coordinator: HeatingSchedulerCoordinator,
        storage: ScheduleStorage,
        group_name: str,
        group_data: Dict[str, Any],
    ) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator)
        
        self._storage = storage
        self._group_name = group_name
        self._attr_has_entity_name = True
        self._attr_name = f"Climate Schedule {group_name}"
        self._attr_unique_id = f"climate_scheduler_group_{group_name.lower().replace(' ', '_')}"
        
        # Climate entity configuration - will be set when added to hass
        self._attr_native_temperature_unit = UnitOfTemperature.CELSIUS  # Default, updated in async_added_to_hass
        self._attr_supported_features = (
            ClimateEntityFeature.TARGET_TEMPERATURE |
            ClimateEntityFeature.TURN_ON |
            ClimateEntityFeature.TURN_OFF |
            ClimateEntityFeature.PRESET_MODE
        )
        
        # Temperature control settings
        self._attr_min_temp = GROUP_MIN_TEMP  # Converted in async_added_to_hass
        self._attr_max_temp = GROUP_MAX_TEMP
        self._attr_target_temp_step = 0.5
        
        # Simplified modes: Auto (Active - follows schedule) or Off (Idle)
        self._attr_hvac_modes = [
            HVACMode.AUTO,  # Active - follows schedule
            HVACMode.OFF,   # Idle - turns off members
        ]
        
        # Preset modes from global profiles
        self._attr_preset_modes, self._attr_preset_mode = storage.get_group_preset_state(group_data)
        
        # State tracking
        self._member_entities: List[str] = group_data.get("entities", [])
        self._enabled: bool = group_data.get("enabled", True)
        self._attr_native_current_temperature: Optional[float] = None
        self._attr_native_target_temperature: Optional[float] = None
        self._attr_hvac_mode: Optional[HVACMode] = HVACMode.AUTO if self._enabled else HVACMode.OFF
        self._attr_hvac_action: Optional[HVACAction] = None  # Will be set in _update_state
        
        # Cache for attributes
        self._active_node: Optional[Dict[str, Any]] = None
        self._next_node: Optional[Dict[str, Any]] = None
        self._member_temps: Dict[str, float] = {}
    
    async def async_added_to_hass(self) -> None:
        """When entity is added to hass, set temperature unit from system config."""
        await super().async_added_to_hass()
        # Use the same approach as storage.py - get temperature unit from system config
        self._attr_native_temperature_unit = self.hass.config.units.temperature_unit
        self._attr_min_temp = self._from_celsius(GROUP_MIN_TEMP)
        self._attr_max_temp = self._from_celsius(GROUP_MAX_TEMP)
        
        # Set temperature step from first member entity if available
        if self._member_entities:
            first_member = self.hass.states.get(self._member_entities[0])
            if first_member:
                member_step = first_member.attributes.get("target_temp_step", 0.5)
                self._attr_target_temp_step = member_step
        
        _LOGGER.debug(
            "Climate entity %s initialized with temperature unit: %s, step: %s",
            self.entity_id,
            self._attr_native_temperature_unit,
            self._attr_target_temp_step,
        )
        # Perform initial state update
        self._update_state()
    
    def _from_celsius(self, temperature: float) -> float:
        """Convert a built-in Celsius value to the unit this entity works in."""
        return TemperatureConverter.convert(
            temperature, UnitOfTemperature.CELSIUS, self._attr_native_temperature_unit
        )
        
    @property
    def unique_id(self) -> str:
        """Return unique ID."""
        return self._attr_unique_id
    
    @property
    def device_info(self):
        """Return device info to link this entity to the Climate Scheduler integration."""
        return {
            "identifiers": {(DOMAIN, "climate_scheduler")},
            "name": "Climate Scheduler",
            "manufacturer": "Climate Scheduler",
            "model": "Schedule Manager",
        }
    
    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        # Update enabled state and profiles from storage
        group_data = self._storage._data.get("groups", {}).get(self._group_name)
        if group_data:
            self._enabled = group_data.get("enabled", True)
            # Profiles are global; the per-group "profiles" dict is legacy data only
            self._attr_preset_modes, self._attr_preset_mode = self._storage.get_group_preset_state(group_data)
            # Update HVAC mode based on enabled state
            self._attr_hvac_mode = HVACMode.AUTO if self._enabled else HVACMode.OFF
        self._update_state()
        self.async_write_ha_state()

    def _update_state(self) -> None:
        """Update entity state from member entities and schedule."""
        # Member state temperatures are already in the HA system unit, our native unit.
        temps = []
        temp_map = {}
        
        for entity_id in self._member_entities:
            state = self.hass.states.get(entity_id)
            if state and state.attributes.get("current_temperature") is not None:
                try:
                    temp = float(state.attributes["current_temperature"])
                    # Store temperature in its native unit, no conversion
                    temps.append(temp)
                    temp_map[entity_id] = round(temp, 1)
                except (ValueError, TypeError):
                    pass
        
        if temps:
            self._attr_native_current_temperature = round(sum(temps) / len(temps), 1)
        else:
            self._attr_native_current_temperature = None
        
        self._member_temps = temp_map
        
        # 2. Check if any member is actively requesting heat/cool and determine overall action
        heating_count = 0
        cooling_count = 0
        for entity_id in self._member_entities:
            state = self.hass.states.get(entity_id)
            if state:
                hvac_action = state.attributes.get("hvac_action")
                if hvac_action == "heating":
                    heating_count += 1
                elif hvac_action == "cooling":
                    cooling_count += 1
        
        # Set hvac_action based on member states and enabled status
        if not self._enabled:
            self._attr_hvac_action = HVACAction.OFF
        elif heating_count > 0:
            self._attr_hvac_action = HVACAction.HEATING
        elif cooling_count > 0:
            self._attr_hvac_action = HVACAction.COOLING
        else:
            self._attr_hvac_action = HVACAction.IDLE
        
        # 3. Get active node from schedule to determine setpoint
        now = dt_util.now()
        current_time = now.time()
        current_day = now.strftime('%a').lower()
        
        # Get the schedule data from storage (synchronously accessible)
        group_data = self._storage._data.get("groups", {}).get(self._group_name, {})
        schedule_mode = group_data.get("schedule_mode", "all_days")
        schedules = group_data.get("schedules", {})
        
        # Get nodes for current day using the same logic as coordinator
        if schedule_mode == "all_days":
            nodes = schedules.get("all_days", [])
        elif schedule_mode == "5/2":
            if self._storage.is_workday_day(current_day):
                nodes = schedules.get("weekday", [])
            else:
                nodes = schedules.get("weekend", [])
        else:  # individual
            nodes = schedules.get(current_day, [])
        
        # In individual or 5/2 mode, if current time is before all nodes today,
        # use previous day's last node
        if schedule_mode in ["individual", "5/2"] and nodes:
            sorted_nodes = sorted(nodes, key=lambda n: self._storage._time_to_minutes(n["time"]))
            current_minutes = current_time.hour * 60 + current_time.minute
            if sorted_nodes and current_minutes < self._storage._time_to_minutes(sorted_nodes[0]["time"]):
                # We're before the first node of today, need previous day/period's last node
                days_of_week = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
                current_day_index = days_of_week.index(current_day)
                prev_day = days_of_week[(current_day_index - 1) % 7]
                
                # Get previous day's nodes based on schedule mode
                if schedule_mode == "5/2":
                    # In 5/2 mode, determine if previous day is weekday or weekend
                    if self._storage.is_workday_day(prev_day):
                        prev_day_nodes = schedules.get("weekday", [])
                    else:
                        prev_day_nodes = schedules.get("weekend", [])
                else:
                    # In individual mode, use specific day
                    prev_day_nodes = schedules.get(prev_day, [])
                
                if prev_day_nodes:
                    sorted_prev_nodes = sorted(prev_day_nodes, key=lambda n: self._storage._time_to_minutes(n["time"]))
                    last_prev_node = sorted_prev_nodes[-1]
                    # Prepend previous day's last node with time "00:00"
                    carryover_node = {**last_prev_node, "time": "00:00"}
                    nodes = [carryover_node] + nodes
        
        # Determine the active setpoint from schedule
        active_setpoint = None
        if nodes:
            active_node = self._storage.get_active_node(nodes, current_time)
            if active_node:
                active_setpoint = active_node.get("temp")
                _LOGGER.debug(f"Active node for {self._group_name}: temp={active_setpoint}")
            else:
                _LOGGER.debug(f"No active node for {self._group_name} at {current_time}")
        else:
            _LOGGER.debug(f"No schedule data for {self._group_name} on {current_day}")
        
        # Member targets include manual overrides and no-change node behavior.
        member_targets = []
        for entity_id in self._member_entities:
            state = self.hass.states.get(entity_id)
            if not state:
                continue
            attributes = state.attributes
            if attributes.get("temperature") is not None:
                try:
                    member_targets.append(float(attributes["temperature"]))
                except (ValueError, TypeError):
                    pass
            elif attributes.get("target_temp_low") is not None and attributes.get("target_temp_high") is not None:
                # Range-only thermostats report low/high but no single temperature.
                try:
                    low = float(attributes["target_temp_low"])
                    high = float(attributes["target_temp_high"])
                    member_targets.append(round((low + high) / 2.0, 1))
                except (ValueError, TypeError):
                    pass

        if member_targets:
            self._attr_native_target_temperature = round(sum(member_targets) / len(member_targets), 1)
        elif active_setpoint is not None:
            self._attr_native_target_temperature = active_setpoint
        else:
            self._attr_native_target_temperature = self._from_celsius(GROUP_FALLBACK_TEMP)
            
            _LOGGER.debug(f"No schedule setpoint for {self._group_name}, using fallback: {self._attr_native_target_temperature}")
        
        # HVAC mode reflects enabled state (not member states)
        # This is already set in _handle_coordinator_update
        
        self._active_node = None
        self._next_node = None
    
    def _map_hvac_mode(self, mode_str: str) -> HVACMode:
        """Map string hvac_mode to HVACMode enum."""
        mapping = {
            "off": HVACMode.OFF,
            "heat": HVACMode.HEAT,
            "cool": HVACMode.COOL,
            "heat_cool": HVACMode.HEAT_COOL,
            "auto": HVACMode.AUTO,
            "dry": HVACMode.DRY,
            "fan_only": HVACMode.FAN_ONLY,
        }
        return mapping.get(mode_str.lower() if mode_str else "heat", HVACMode.HEAT)
    
    @property
    def extra_state_attributes(self) -> Dict[str, Any]:
        """Return entity specific state attributes."""
        attrs = {
            "member_entities": self._member_entities,
            "member_count": len(self._member_entities),
            "group_name": self._group_name,
            "schedule_enabled": self._enabled,
        }
        
        # Add member temperatures if available
        if self._member_temps:
            attrs["member_temperatures"] = self._member_temps
        
        # Placeholder for future phases - active node info
        if self._active_node:
            attrs["active_node"] = {
                "time": self._active_node.get("time"),
                "temp": self._active_node.get("temp"),
                "hvac_mode": self._active_node.get("hvac_mode"),
            }
        
        if self._next_node:
            attrs["next_node"] = {
                "time": self._next_node.get("time"),
                "temp": self._next_node.get("temp"),
                "hvac_mode": self._next_node.get("hvac_mode"),
            }
        
        return attrs
    
    async def async_set_temperature(self, **kwargs) -> None:
        """Set new target temperature/range for all member entities."""
        temperature = kwargs.get("temperature")
        target_temp_low = kwargs.get(ATTR_TARGET_TEMP_LOW)
        target_temp_high = kwargs.get(ATTR_TARGET_TEMP_HIGH)
        has_range = target_temp_low is not None and target_temp_high is not None
        if temperature is None and not has_range:
            _LOGGER.warning("No temperature provided to async_set_temperature")
            return

        # Resolve the next real node, including empty days and weekly wrap-around.
        now = dt_util.now()
        for day_offset in range(8):
            day = now + timedelta(days=day_offset)
            schedule = await self._storage.async_get_group_schedule(
                self._group_name, day.strftime('%a').lower()
            )
            next_times = []
            for node in schedule.get("nodes", []) if schedule else []:
                try:
                    hours, minutes = parse_node_time(node["time"])
                except (AttributeError, KeyError, TypeError, ValueError):
                    _LOGGER.warning(
                        "Skipping node with invalid time %r when resolving the manual override",
                        node.get("time") if isinstance(node, dict) else node,
                    )
                    continue
                node_time = day.replace(hour=hours, minute=minutes, second=0, microsecond=0)
                if node_time > now:
                    next_times.append(node_time)
            if next_times:
                override_until = min(next_times)
                for entity_id in self._member_entities:
                    self.coordinator.override_until[entity_id] = override_until
                _LOGGER.info(
                    "Set manual override for group %s until %s",
                    self._group_name, override_until,
                )
                break
        
        # Apply temperature/range to all member entities using their capabilities.
        for entity_id in self._member_entities:
            state = self.hass.states.get(entity_id)
            attributes = getattr(state, "attributes", None) or {}
            payload = build_temperature_payload(
                scalar=temperature,
                low=target_temp_low,
                high=target_temp_high,
                current_low=attributes.get("target_temp_low"),
                current_high=attributes.get("target_temp_high"),
                supported_features=attributes.get("supported_features"),
                effective_mode=getattr(state, "state", None),
                min_temp=attributes.get("min_temp"),
                max_temp=attributes.get("max_temp"),
            )
            if payload is None:
                _LOGGER.debug(
                    "Skipping group temperature for %s (no temperature support)",
                    entity_id,
                )
                continue
            try:
                await self.hass.services.async_call(
                    "climate",
                    "set_temperature",
                    {
                        "entity_id": entity_id,
                        **payload,
                    },
                    blocking=True,
                )
                _LOGGER.info(
                    "Set %s for %s",
                    describe_temperature_payload(payload),
                    entity_id,
                )
            except Exception as e:
                _LOGGER.error(f"Failed to set temperature for {entity_id}: {e}")
        
        # Update target temperature immediately and trigger state refresh
        if temperature is not None:
            self._attr_native_target_temperature = temperature
        else:
            self._attr_native_target_temperature = round(
                (float(target_temp_low) + float(target_temp_high)) / 2.0, 1
            )
        
        # Schedule a state update after a short delay to allow member entities to react
        async def delayed_update():
            await asyncio.sleep(2)  # Wait for members to start heating
            self._update_state()
            self.async_write_ha_state()
        
        self.hass.async_create_task(delayed_update())
        self.async_write_ha_state()
    
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode - AUTO (active) or OFF (idle)."""
        if hvac_mode == HVACMode.OFF:
            # Turn off schedule (idle mode)
            await self.async_turn_off()
        elif hvac_mode == HVACMode.AUTO:
            # Turn on schedule (active mode)
            await self.async_turn_on()
        else:
            _LOGGER.warning(f"Unsupported HVAC mode {hvac_mode} for climate scheduler group")
    
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set the preset mode (profile) for this group."""
        try:
            await self._storage.async_set_active_profile(self._group_name, preset_mode)
        except ValueError as err:
            _LOGGER.error(f"Profile switch failed for group {self._group_name}: {err}")
            return
        
        # Explicit profile selection replaces manual/advance overrides and reapplies.
        await self.coordinator.async_cancel_advance(self._group_name)
        
        _LOGGER.info(f"Set profile {preset_mode} for group {self._group_name}")
    
    async def async_turn_on(self) -> None:
        """Enable the schedule."""
        # Enable schedule for all member entities
        for entity_id in self._member_entities:
            await self._storage.async_set_enabled(entity_id, True)
        self._enabled = True
        self.async_write_ha_state()
        _LOGGER.info("Enabled schedule for group %s", self._group_name)
    
    async def async_turn_off(self) -> None:
        """Disable the schedule."""
        # Disable schedule for all member entities
        for entity_id in self._member_entities:
            await self._storage.async_set_enabled(entity_id, False)
        self._enabled = False
        self.async_write_ha_state()
        _LOGGER.info("Disabled schedule for group %s", self._group_name)
