# Climate Scheduler for Home Assistant

![Integration Usage](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=integration%20usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.climate_scheduler.total)
[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/kneave)


A custom Home Assistant integration that provides intelligent 24-hour, weekday/weekend, and 7-day scheduling for climate entities (thermostats, HVAC systems, and heaters) with an intuitive touch-friendly graph interface.


![Graph Editor](screenshots/graph-editor.png)


## Features

- 📱 **User Friendly Interface** - Touch-friendly graph editor works seamlessly on tablets and desktop browsers. 
- ⏰ **15-Minute Precision** - Schedule temperature changes at 15-minute intervals throughout the day
- 📊 **Visual Graph Editor** - Interactive SVG graph with draggable nodes, segment dragging, and copy/paste controls for fast schedule reuse
- 📈 **Temperature History Overlay** - Actual room temperature for the current day is drawn as a secondary line so you can compare target vs. measured
- 🏠 **Multi-Entity & Group Support** - Manage and sync schedules for individual climate entities and pre-defined groups
- 🔄 **Immediate Apply** - Saving a schedule forces the coordinator to rerun so the active period changes without waiting for the next cycle
- 💾 **Persistent Storage** - Schedules are stored in `.storage/climate_scheduler_data` and survive Home Assistant restarts
- ⚙️ **Advanced Climate Controls** - Set HVAC mode, fan mode, swing mode, preset, and enabled state per schedule node
- 🌡️ **Unit Awareness** - Automatically uses your Home Assistant temperature unit (°C or °F)
- 🎯 **Fine-Grained Control** - Toggle schedules on/off without losing configuration and clear them when you want a fresh start
- 🧩 **UI-Based Setup (Config Flow)** - Add via Settings → Devices & Services → Add Integration; YAML is optional and auto-imported if present
- 📝 **Multiple Schedule Profiles** - Create multiple schedule profiles (e.g., Winter, Summer, Vacation) and switch between them using automations
- 🔕 **"No Change" Temperature** - Set nodes to not change temperature while still modifying HVAC modes, fan settings, or other controls
- 🚀 **Automation Events** - Fire events when nodes activate, enabling custom automations based on schedule changes

## Documentation

- **[Actions Reference](documents/ACTIONS.md)** - Complete list of all services/actions for use in automations and scripts
- **[Automation Events](documents/AUTOMATION_EVENTS.md)** - Fire events when nodes activate for custom automations
- **[Development Guide](documents/DEVELOPMENT.md)** - Information for developers and contributors
- **[AI Workflow](documents/DEVELOPMENT.md#ai-workflow-copilot)** - Fast startup context order and source-of-truth edit rules for Copilot sessions

## Known Issues
- Editing the graph on the mobile app doesn't seem to work, as a workaround you can tap on a node and edit using the UI below the graph.
- Sometimes auto-save doesn't function consistently, you may need to refresh the page to see the new values in the graph or to try updating the schedule again.

## Frontend Card

**Note:** The frontend UI is now integrated with this component and no longer as a separate card. This makes it considerably easier to install and much easier to develop.

## Usage

### Adding to a Dashboard

**Recommended Method (UI):**

1. Go to any dashboard
2. Click "Edit Dashboard" (three dots → Edit Dashboard)
3. Click "Add Card"
4. Search for "Climate Scheduler" or use "Custom: Climate Scheduler Card"
5. Click to add it
6. Optionally set the view to "Panel" mode for a full-page experience

> **Note:** If you encounter issues with the card not appearing, see the [Card Troubleshooting Guide](documents/CARD_TROUBLESHOOTING.md).

**Quick Setup**: For a dedicated dashboard, create a new dashboard and add the Climate Scheduler card with panel mode enabled for the best experience.

**Alternative (YAML):**

Add the card manually with YAML (Manual card):

```yaml
type: custom:climate-scheduler-card
```

Scope one card to a thermostat, or to a list. `entity` and `entities` are unioned, de-duplicated, and kept in that order. Empty values are ignored. Without either option the card stays the house-wide editor.

```yaml
type: custom:climate-scheduler-card
entity: climate.living_room
```

```yaml
type: custom:climate-scheduler-card
entities:
  - climate.living_room
  - climate.bedroom
```

A filtered card is a UI scope, not a security boundary. The backend still applies schedules for every assigned entity. The option only limits what this card instance displays and can assign. Groups that include any entity outside the filter are hidden, because editing a mixed group would change the other thermostat.

For panel mode in a view:
```yaml
views:
  - title: Scheduler
    panel: true
    cards:
      - type: custom:climate-scheduler-card
```

### Group Thermostat with Advance

The bundled `custom:climate-scheduler-controls` feature puts an Advance button
alongside the native Auto/Off controls on a group thermostat card:

```yaml
type: thermostat
name: Downstairs
entity: climate.climate_scheduler_climate_schedule_downstairs
features:
  - type: custom:climate-scheduler-controls
  - type: climate-preset-modes
    style: dropdown
```

Replace the existing `climate-hvac-modes` feature with this feature; keep the
profile dropdown as shown. It uses the group's `group_name` attribute to call
the same `climate_scheduler.advance_group` action as the main scheduler UI.
The clock-forward icon (`mdi:clock-fast`) has the tooltip **Advance schedule**.
Advance is disabled while a request is pending, when the schedule is off or
unavailable, or when the group has no members. Service errors appear below the
controls. This button advances only; it does not toggle cancellation.

The feature is included in the existing auto-registered
`/climate_scheduler/static/climate-scheduler-card.js` resource; no additional
frontend resource or third-party card is required. For an existing installation,
deploy the rebuilt `frontend/climate-scheduler-card.js`, fully refresh the
browser, and update the dashboard YAML. This frontend-only addition does not
require an HA restart. If the browser still shows a configuration error because
the feature is not registered, edit the existing dashboard resource URL to use
a fresh version query (for example, `?v=1.15.1-advance-1`), then reload. Edit the
existing resource rather than adding a duplicate.

The native-control integration is verified against
Home Assistant 2026.12.2's frontend API.

### Using the Scheduler

1. Check the climate entities you want to schedule (they move to "Active")
2. Click on an entity or group to open the inline schedule editor
3. **Tap or double-tap** lines on the graph to add nodes at desired times
4. **Drag nodes** horizontally/vertically for time and temperature adjustments
5. **Drag the horizontal segment** between two nodes to slide that entire heating/cooling period while keeping the duration fixed
6. Use the **Copy** button to copy the currently visible day's pattern, then **Paste** it onto another day or entity
7. **Tap a node** to open its settings panel for HVAC/fan/swing/preset options
   - Set temperature to **null/empty** for "no change" - this allows changing modes without modifying the temperature setpoint
8. Changes auto-save and immediately trigger the coordinator so active periods update right away
9. Use the **three-dot menu** to refresh entities, enable/disable schedules, or sync groups
10. Toggle **Enabled** to activate/deactivate a schedule without losing configuration
11. Use **Clear Schedule** to remove a schedule entirely (confirmation required)

### "No Change" Temperature Feature

Check the **"No Change"** checkbox below the temperature input to modify HVAC settings without changing the current temperature setpoint:

**How to Use:**
1. Tap a node to open its settings panel
2. Check the **"No Change"** checkbox below the temperature field
3. The temperature input will become disabled (visible but grayed out)
4. Only HVAC mode, fan mode, swing mode, and preset mode changes will be applied when this node activates

**Use Cases:**
- **Turn off at night**: Create a 23:00 node, check "No Change", and set `hvac_mode: off` to turn off heating without changing the setpoint
- **Mode switching**: Change from heat to cool mode during seasonal transitions without adjusting temperature
- **Fan adjustments**: Increase fan speed at certain times while maintaining the current temperature
- **Preset changes**: Switch to eco/away presets during work hours without temperature modifications

When checked, the node will skip temperature changes entirely and only apply the selected mode settings.

### Apply modes (`apply_modes`)

When a schedule node sets a temperature but does **not** name an HVAC mode, Climate Scheduler only calls `climate.set_temperature` if the thermostat is already in a temperature-bearing mode. By default that is `heat`, `cool`, `heat_cool` or `auto`; `off`, `dry`, `fan_only`, `unavailable` and `unknown` are skipped.

`apply_modes` is a storage option on the schedule, or on the group if the schedule omits it. There is no UI for it yet. An explicit empty list allows no mode, so you can narrow the default (for example to `[heat]` on a heating-only setup) or extend it. The option is ignored when the node itself names an HVAC mode: a `heat` node can still turn a unit on and set the setpoint, and an `off` node still writes its target temperature.

Example in the stored group or schedule data:

```yaml
apply_modes:
  - heat
  - cool
```

The guard never turns a thermostat on or changes its mode by itself. Missing, unavailable, or unknown entities are skipped and retried on the next coordinator cycle.

### Range thermostats (low/high setpoints)

Schedules can carry a temperature range (`target_temp_low` / `target_temp_high`) alongside the single temperature. Climate Scheduler inspects the entity's `supported_features` bitmask (exposed as state attributes in Home Assistant): bit 1 is `TARGET_TEMPERATURE` and bit 2 is `TARGET_TEMPERATURE_RANGE`.

- **Dual-capable thermostats** (both bits): receive a single `temperature` in `heat`/`cool`/`off` and the `target_temp_low`/`target_temp_high` pair in `heat_cool`/`auto`. When a node only has a single temperature, the pair is derived from it.
- **Range-only thermostats** (bit 2 without bit 1, such as some Bosch units): always receive the low/high pair; a node that only sets a single temperature is converted to a pair.
- **Single-temperature thermostats** (bit 1 only): continue to receive a single `temperature`, falling back to the low bound (heat), high bound (cool), or midpoint (heat_cool/auto) when a node carries range values.
- Editing either slider in the climate dialog keeps the scalar and range fields on the node in sync, and range edits trigger the same scheduled re-apply as temperature edits.

## Screenshots

![Daily Scheduler](screenshots/daily-scheduler.png)
_Daily scheduler (all days) with draggable nodes and segments._

![5/2 Editor](screenshots/5-2-editor.png)
_5/2 mode editor showing separate Weekday and Weekend schedules._

![7-Day Scheduler](screenshots/7-day-scheduler.png)
_Seven-day individual schedules with per-day editing._

![Grouped Entities](screenshots/grouped-entities.png)
_Grouped entities for managing multiple thermostats together._

![Schedule Editor](screenshots/schedule_editor.png)
_Schedule editor with copy/paste controls and segment dragging._


## Installation

This integration supports UI-based setup (config entry). No YAML is required.

### HACS (Recommended)

1. Install the component via HACS
2. Reboot Home Assistant
3. Open Settings -> Devices & Services -> Integrations, and then click "Add Integration" in the bottom right. Find the listing for "Climate Scheduler" and follow the steps to set up.
4. Clear the frontend cache (doing this any earlier will do nothing)
5. Finally, add the card to one of your dashboards


### Manual Installation

1. Download the latest release from [GitHub](https://github.com/kneave/climate-scheduler/releases)
2. Copy the `custom_components/climate_scheduler` folder to your `config/custom_components/` directory
3. Restart Home Assistant
4. Go to Settings → Devices & Services → Add Integration → search for "Climate Scheduler" and add it
	- Optional (legacy): Add `climate_scheduler:` to your `configuration.yaml`; it will be auto-imported into a config entry
5. Restart Home Assistant again (only if you used YAML)


## Default Schedule

When you first enable a climate entity, it starts with a simple default:
- **00:00** - 18°C (constant temperature)

You can customize this by:
- Tapping the graph to add nodes at different times
- Dragging nodes to change time or temperature
- Tapping nodes to set HVAC/fan/swing/preset modes
- Removing nodes by tapping them and clicking "Delete Node"

## Graph Features

- **Blue line**: Actual room temperature history for the current day
- **Orange line**: Your scheduled target temperature
- **Green dashed line**: Current time indicator
- **Circles**: Schedule nodes (tap to edit, drag to move)
- **Horizontal segments**: Drag the line between two nodes to shift that time block without changing its duration
- **Copy/Paste controls**: Copy a day's configuration and paste it onto another day or thermostat for instant duplication

## Requirements

- Home Assistant Core 2024.1.0 or later
- At least one climate entity configured in Home Assistant

## Support

For issues, feature requests, or questions:
- [GitHub Issues](https://github.com/kneave/climate-scheduler/issues)
- [Discussions](https://github.com/kneave/climate-scheduler/discussions)

## License

MIT License - see [LICENSE](LICENSE) file for details

## Development & AI Attribution

This project was developed with the assistance of AI language models, specifically Claude (Anthropic) through the GitHub Copilot Chat interface in Visual Studio Code. The AI assisted with:

- Architecture design and implementation
- Code generation for both backend (Python) and frontend (JavaScript/HTML/CSS)
- Integration with Home Assistant APIs and WebSocket communication
- SVG graph interaction and touch-friendly interface design
- Documentation and development workflows

### Key References & Resources

The following resources were consulted during development:

**Home Assistant Development:**
- [Home Assistant Developer Documentation](https://developers.home-assistant.io/)
- [Home Assistant Architecture](https://developers.home-assistant.io/docs/architecture_index)
- [Creating a Custom Integration](https://developers.home-assistant.io/docs/creating_integration_manifest)
- [Frontend Development](https://developers.home-assistant.io/docs/frontend/)

**Home Assistant APIs:**
- [WebSocket API](https://developers.home-assistant.io/docs/api/websocket)
- [REST API](https://developers.home-assistant.io/docs/api/rest)
- [Climate Entity Documentation](https://www.home-assistant.io/integrations/climate/)
- [DataUpdateCoordinator](https://developers.home-assistant.io/docs/integration_fetching_data)

**Web Technologies:**
- [MDN Web Docs - SVG](https://developer.mozilla.org/en-US/docs/Web/SVG)
- [MDN Web Docs - Touch Events](https://developer.mozilla.org/en-US/docs/Web/API/Touch_events)
- [MDN Web Docs - Pointer Events](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events)

**Python Libraries:**
- Home Assistant Core framework and utilities
- aiohttp for async HTTP operations
- JSON storage via Home Assistant Store

### Disclaimer

While AI models provided significant assistance in code generation and problem-solving, this project is provided "as-is" without warranty of any kind. The code has been developed and tested on a best-effort basis. Users should review the code and test thoroughly in their own environments before relying on it for critical heating/cooling control. Use at your own risk.


