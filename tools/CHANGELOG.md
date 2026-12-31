# Changelog



## [1.15.2-develop.2] - 2026-12-31

### Fixed
- **Timeline drag could merge two nodes or push nodes past midnight**: a dragged segment or keyframe that hit the end-of-day boundary was clamped *before* the 15-minute snap, so `23:59` rounded up to `24:00`. Segment drags then clamped both handles independently and left two nodes on the same time; single-keyframe drags applied the neighbour constraint after the clamp and could push a node outside the day entirely (seen at `29.25`, and `-5.25` when dragging the first segment left). Clamping now happens last, and a segment is moved as a unit so its one-slot gap is preserved (#232).
- **Profile editor timeline never appeared until a group schedule had been opened** ([#233](https://github.com/kneave/climate-scheduler/issues/233)): the profile dropdown built its timeline without first loading the lazily-loaded `keyframe-timeline` module, so it created an unupgraded custom element that renders nothing. Opening a group first loaded the module as a side effect, which is why the profile editor then worked. The module is now loaded before the editor is built.
- **Switch entity showed stale state after toggling** ([#175](https://github.com/kneave/climate-scheduler/issues/175)): the switch re-wrote its state from the group snapshot taken at platform setup, so it kept reporting the previous state until the next 60-second cycle — breaking automations that check the switch. It now reads the group live, so toggling is reflected immediately.
- **Duplicate Lovelace resources were never cleaned up** ([#214](https://github.com/kneave/climate-scheduler/issues/214)): registration kept only the last entry matching the card's URL, deleted that one and created a replacement, so N duplicate entries stayed N and the card could be downloaded several times per dashboard load. Registration now keeps exactly one entry, updates its `?v=` in place and removes the rest, including pre-bundle `/hacsfiles/` and `/local/community/` layouts. Existing duplicates are repaired on the next load.
- **"Invalid time format: 24:00" in the log** ([#186](https://github.com/kneave/climate-scheduler/issues/186)): a legacy `24:00` node time was passed to `datetime.replace(hour=24)` and raised every cycle. It is now read as 23:59 everywhere, stored `24:00` nodes are migrated on load, and a `24:00` that collides with an existing `23:59` node is dropped with a warning. This also fixes a silent bug where such a node was never applied during the final minute of the day.
- **One malformed node time could stop the whole schedule**: schedule lookups sorted with a parser that raised, so a single bad stored time failed the entire coordinator cycle for every group. Unparsable times now degrade to 00:00 and are reported instead.
ted instead.

## [1.15.2-develop.1] - 2026-12-29

Pre-release for beta testers (develop branch).

### Added
- **Entity filter for the Lovelace card**: scope a card to one thermostat or a list with `entity:` / `entities:` in the card YAML — the card only shows and assigns those thermostats and hides groups containing out-of-scope members. Without either option the card stays house-wide.
- **Advance control on group thermostat cards**: `custom:climate-scheduler-controls` replaces the native HVAC-mode feature with native Auto/Off plus an Advance button on one row; bundled in the existing `climate-scheduler-card.js` bundle (no extra Lovelace resource).
- **Workday integration and configured workdays for 5/2 schedules**: 5/2 mode can use the Workday binary sensor and configured workdays instead of hardcoded Mon-Fri, across the coordinator, climate entity, switch, storage and remaining 5/2 lookups.
- **Range (min/max) thermostat support**: thermostat temperature capabilities are now detected from `supported_features` (`TARGET_TEMPERATURE` bit 1, `TARGET_TEMPERATURE_RANGE` bit 2). Dual-capable thermostats receive a single setpoint in `heat`/`cool`/`off` and a `target_temp_low`/`target_temp_high` pair in `heat_cool`/`auto`; range-only thermostats always receive the pair; scalar-only thermostats fall back to the low bound (heat), high bound (cool), or midpoint (heat_cool/auto) when a node carries range values. Node range edits retrigger apply, are clamped/ordered, survive unit conversion and node drags, and appear in `node_activated` event payloads. The group thermostat entity now accepts and forwards range commands too.

### Changed
- **Quieter logging**: per-cycle and startup logs moved from INFO to DEBUG; INFO is now reserved for actual changes (setpoint applied, mode set, turn off, advance expiry, migrations). Touched log calls use lazy `%s` formatting so schedules are not formatted every minute.
- **Single coordinator timer**: the coordinator is refreshed only by the explicit interval timer (the duplicate built-in `update_interval` was removed).

### Fixed
- **Group thermostat profiles and target state**: preset modes list global profiles instead of legacy per-group snapshots and resolve the active global profile; target temperature reflects the average reported member target (including manual overrides), falling back to the scheduled setpoint and then 20 °C / 68 °F; manual overrides use HA-local timezone-aware expiry at the next actual node across day/period boundaries; explicit profile selection cancels manual/advance overrides and reapplies the selected profile; failed member schedule updates retry without resetting successful members.
- **Fahrenheit systems** ([#193](https://github.com/kneave/climate-scheduler/issues/193), [#194](https://github.com/kneave/climate-scheduler/issues/194)): group entities now use the system temperature unit for their range (41-95 °F on °F systems instead of 5-35 °C) and fallback target (68 °F instead of 20 °F); the coldest/warmest sensors use the system unit instead of converting twice; rate sensors report °F/h on °F systems (HA may prompt to fix their long-term statistics).
- **Off / unexpected thermostat handling**: `set_temperature` is skipped when the thermostat is off, missing, unavailable, or in a non temperature-bearing mode, and the node is not recorded as applied so the next cycle retries. A node that names an HVAC mode (including off) can still set the setpoint. Nodes without an HVAC mode apply to thermostats already in `heat`, `cool`, `heat_cool` or `auto` by default; narrow this with the storage-only `apply_modes` option (e.g. `[heat]`) if needed.
- **Thermostat unavailable at startup** ([#226](https://github.com/kneave/climate-scheduler/issues/226)): the node is no longer recorded as applied while the entity is unavailable/unknown; the setpoint is applied on the next cycle once it is available.
- **Reload leak** ([#225](https://github.com/kneave/climate-scheduler/issues/225)): the update timer unsubscribe handle is stored and cancelled, and the coordinator is shut down when the last entry unloads — no leftover coordinator running on stale storage after a reload.
- **Rate sensor devices** ([#165](https://github.com/kneave/climate-scheduler/issues/165), [#130](https://github.com/kneave/climate-scheduler/issues/130)): rate sensors attach to the climate entity's existing device instead of creating a separate Climate Scheduler-owned device, working for connection-only devices (e.g. ESPHome). Adds `async_remove_config_entry_device` so orphaned devices can be deleted from the UI.
- **Two update cycles ~1 s apart** ([#227](https://github.com/kneave/climate-scheduler/issues/227)): eliminated the duplicate cycle caused by the coordinator's jittered built-in interval landing next to the explicit timer.
- **HA 2027.11 climate deprecations** ([#212](https://github.com/kneave/climate-scheduler/issues/212)): group entities use the `native_*` temperature attributes (`_attr_native_temperature_unit`, `_attr_native_current_temperature`, `_attr_native_target_temperature`), with a guarded legacy-property shim for HA versions before 2026.11.
- **HA 2027.9 / 2027.10 device registry deprecations** ([#217](https://github.com/kneave/climate-scheduler/issues/217)): diagnostics no longer iterates `device_reg.devices` as a mapping; uses `dr.async_entries_for_config_entry` and `device.config_entry_id` with a compatibility fallback.
- **5/2 workday follow-up**: remaining hardcoded Mon-Fri checks (previous-day lookup, storage) now use the configured workdays helper.

## [1.15.1-develop.1] - 2026-10-25

Pre-release for beta testers (develop branch).

### Fixed
- Climate Scheduler card now appears in the Lovelace "Add Card" picker even when no instance of the card exists yet; registration now runs at module load instead of element construction (#174, #204).
- Non-admin users no longer get "Connection Failed: Unauthorized" when opening a dashboard with the card; the denied profile-change notification subscription is now optional during initialization (#173, #199).
- Thermostats misdetected as preset-only now receive target temperature changes; preset-only detection uses the `TARGET_TEMPERATURE` feature flag instead of the presence of a current temperature reading (#198).

## [1.15.1] - 2026-03-01

### Fixed
- Profile mode switching no longer clears or effectively "deletes" profile schedules when transitioning between `all_days`, `5/2`, and `individual`.
- Mode transitions now seed schedules from destination mode/day first, with safe fallback to populated periods when the current period is empty.
- Mode transitions now map destination day/period from current editing context (not wall-clock day), improving `individual` ↔ `5/2` consistency.

### Changed
- Legacy per-group profile snapshots now use `legacy: true` metadata instead of name suffix tagging (`[legacy]`).
- Added one-time storage normalization to convert existing `<profile> [legacy]` keys to metadata format while preserving compatibility.

## [1.15.0] - 2026-02-20

Pre-release (`develop`) entries for this release are archived in `tools/CHANGELOG-DEV.md`.

### Breaking Change for Profile Automations!
- Profiles have moved from Schedule level to global, existing profiles will be migrated and renamed.
- If your "Upstairs" schedule had Home and Away profiles they will be "Upstairs - Home" and "Upstairs - Away" for example
- If you have automations that use profile names you will need to update them!

### Highlights
- New Timeline system provides support for mobile devices, more work needs doing to improve the experience however, feedback and bug reports welcome
- Profiles have moved from Schedule level to global

### Added
- **Timeline-Based Editor**: Introduced a new timeline UI system across main schedule, default schedule, and profile editing flows
  - Keyframe timeline component with drag/edit interactions
  - Climate settings dialog for richer node configuration
  - Previous/Next navigation controls, copy/paste support, and timeline legend

- **Profile Editing Improvements**:
  - Dedicated Profile Editor workflow with inline profile timeline editing
  - Node settings support in profile editor
  - Global profile architecture with per-group `active_profile` selection

- **TypeScript Frontend Source**:
  - Added `src/*.ts` source pipeline with Rollup/TypeScript build configuration
  - Added new frontend components: timeline, panel, card, and climate dialog TS sources

- **Developer/Project Documentation**:
  - Added architecture map, contracts, hotspots, ADR index, and AI review/context guides

### Changed
- **UI/UX Overhaul**: Major modernization of scheduling UI for desktop and mobile
  - Improved spacing/responsive layouts and light mode presentation
  - Updated icons, tooltip styling, and node settings panel structure
  - Moved test event actions into node settings workflow

- **Scheduling/Profile Behavior**:
  - Reimplemented frontend no-change behavior for mode settings
  - New nodes now default non-temperature settings to no-change
  - Save pipeline hardened with debounce/serialization and improved state handling

- **Coordinator Behavior**:
  - Settings application made more selective (time transitions, current-node edits, first run)
  - HVAC mode/temperature application sequencing refined for better reliability

### Removed
- **Legacy Graph System**: Removed deprecated `graph.js` and fully transitioned to timeline-based frontend
- **Per-Schedule Profile Model**: Replaced by global profile model (legacy compatibility data retained)
- **Redundant UI Elements**: Removed duplicated local instructions and outdated/duplicate controls

### Fixed
- **Timeline Interaction Reliability**:
  - Fixed mobile touch selection/tap behavior and horizontal scroll click detection
  - Fixed copy/paste button state and profile editor initialization issues
  - Fixed midnight `24:00` normalization issues and wraparound visualization edge cases

- **Node/Save Correctness**:
  - Fixed node settings persistence across HVAC/fan/swing/preset/custom values
  - Fixed no-save regression and improved undo coverage for climate dialog edits
  - Fixed rounding/precision artifacts in timeline/slider edits

- **Scheduling/Backend Fixes**:
  - Fixed advance mode regressions and no-change resync behavior
  - Fixed default profile selection when monitoring new entities
  - Included targeted fixes for [#118](https://github.com/kneave/climate-scheduler/issues/118), [#126](https://github.com/kneave/climate-scheduler/issues/126), [#137](https://github.com/kneave/climate-scheduler/issues/137), [#149](https://github.com/kneave/climate-scheduler/issues/149), [#150](https://github.com/kneave/climate-scheduler/issues/150), [#154](https://github.com/kneave/climate-scheduler/issues/154), and [#156](https://github.com/kneave/climate-scheduler/issues/156)

## [1.14.12] - 2026-01-21

### Fixed
- **Timezone Handling**: Graph and UI now correctly use Home Assistant server timezone instead of browser local timezone
  - Current time indicator now shows correct server time for users traveling in different timezones
  - Historical data timestamps are displayed in server timezone
  - Advance activation/cancellation times use server timezone
  - Added timezone conversion utilities using Intl.DateTimeFormat API

### Changed
- **Code Refactoring**: Consolidated duplicate utility functions into shared utils.js file
  - Moved timezone conversion utilities to shared file
  - Moved temperature conversion functions to shared file
  - Moved time manipulation utilities to shared file
  - Eliminated ~170 lines of duplicate code across app.js and graph.js
  - Added new helper functions: formatTimeString() and adjustTime()
- **Graph Visualization**: Removed redundant dashed wraparound line from schedule graph (issue 123)


## [1.14.11] - 2026-01-17

### Added
- **Workday Integration Support**: Optional integration with Home Assistant's Workday integration for 5/2 scheduling
  - Backend detection of Workday integration (checks for `binary_sensor.workday_sensor`)
  - User-configurable option to enable/disable Workday integration usage
  - Manual workday selection with 7 day checkboxes when Workday integration is disabled or unavailable
  - Settings stored persistently: `use_workday_integration` (boolean) and `workdays` (array)
  - UI automatically shows/hides day selector based on Workday availability and user preference
  - Frontend detection with connection wait logic to handle timing issues
  - New constants: `SETTING_USE_WORKDAY`, `SETTING_WORKDAYS`, `DEFAULT_WORKDAYS`
  
- **Orphaned Entity Cleanup**: New service and UI button to cleanup orphaned entities
  - Service `cleanup_orphaned_climate_entities` scans and removes orphaned entities
  - Checks climate entities, sensor entities, and switch entities
  - Dry-run mode by default (delete=false) to preview orphaned entities
  - UI button in settings with scan-first workflow and confirmation dialog
  - Lists all orphaned entities before deletion
  - Identifies entities without matching groups or climate entities in storage

### Changed
- **UI Layout Improvements**: Settings text labels and descriptions can now use full width
  - Increased min-width from 220px to 280px on Graph Options and Temperature Precision sections
  - Added flex-wrap to allow responsive layout on smaller screens
  - Added max-width: 100% to Derivative Sensors and Workday Integration sections
  - Settings descriptions no longer constrained by fixed-width parent containers

- **Entity Filtering**: Climate Scheduler's own entities are now filtered from unmonitored entity list
  - Entities starting with `climate.climate_scheduler_` are excluded from the list
  - Prevents confusion from seeing integration's own proxy entities

- **Release Script Enhancement**: `.version` file is now updated during release process
  - Added to git commits automatically
  - Included in dry-run output for verification

### Fixed
- Workday integration detection timing issue resolved with connection wait logic
- Removed redundant status icon from Workday integration setting
- Filtering Climate Scheduler entities from the Unmonitored list

## [1.14.10] - 2026-01-14

### Fixed
- **YAML Mode Compatibility**: Fixed AttributeError when Lovelace resources are configured via YAML
  - Service `reregister_card` no longer crashes with `AttributeError: 'ResourceYAMLCollection' object has no attribute 'async_create_item'`
  - Added detection for YAML vs UI mode before attempting resource modifications
  - Service now returns helpful error message with manual configuration instructions for YAML mode users
  - All resource operations (create, update, delete) now check if methods exist before calling

### Added
- **YAML Mode Notification**: Persistent notification for YAML mode users who need manual card registration
  - Automatically detects when Lovelace is in YAML mode during initialization
  - Only shows notification if card is not already registered in YAML configuration
  - Provides clear instructions with exact YAML configuration needed
  - Notification automatically dismisses when card is detected in configuration
  - Includes integration version in notification for proper cache busting

### Changed
- Card registration now checks for YAML mode before attempting auto-registration
- Improved logging for YAML mode detection and card registration status
- Updated CARD_TROUBLESHOOTING.md with comprehensive YAML mode instructions including three configuration methods
### Fixed
- **YAML Mode Compatibility**: Fixed AttributeError when Lovelace resources are configured via YAML
  - Service `reregister_card` no longer crashes with `AttributeError: 'ResourceYAMLCollection' object has no attribute 'async_create_item'`
  - Added detection for YAML vs UI mode before attempting resource modifications
  - Service now returns helpful error message with manual configuration instructions for YAML mode users
  - All resource operations (create, update, delete) now check if methods exist before calling

### Added
- **YAML Mode Notification**: Persistent notification for YAML mode users who need manual card registration
  - Automatically detects when Lovelace is in YAML mode during initialization
  - Only shows notification if card is not already registered in YAML configuration
  - Provides clear instructions with exact YAML configuration needed
  - Notification automatically dismisses when card is detected in configuration
  - Includes integration version in notification for proper cache busting

### Changed
- Card registration now checks for YAML mode before attempting auto-registration
- Improved logging for YAML mode detection and card registration status
- Updated CARD_TROUBLESHOOTING.md with comprehensive YAML mode instructions including three configuration methods

## [1.14.9] - 2026-01-13
### Added
- Diagnostics action to help with missing cards

## [1.14.8] - 2026-01-13
### Fixed
- Issue 109: Unable to add directly to a group
- improving UI flow to remove redresh requirement
- fix the reload integration issue

## [1.14.7] - 2026-01-10

### Added
- **Scheduler Component Compatibility**: Switch entities now expose schedule data in scheduler-component format
  - Each schedule creates a `switch.schedule_<name>_<token>` entity
  - Attributes include `next_trigger`, `next_slot`, `actions`, and `next_entries`
  - Compatible with integrations like Intelligent-Heating-Pilot that consume scheduler data
  - Supports both single-entity and multi-entity group schedules
- Documentation: Added SCHEDULER_COMPATIBILITY.md with integration examples
- Documentation: Added TESTING_SCHEDULER_FORMAT.md with validation methods
- Validation script: validate_scheduler_format.py for verifying data format compliance

### Updated
- **Frontend Card Registration**: Improved card registration following HACS best practices
  - Card now registers in picker immediately when JavaScript loads, before class definition
  - Registration wrapped in IIFE with error handling to prevent cascade failures
  - Better logging for debugging registration issues
- **Automatic Browser Refresh Detection**: Frontend now detects when cached version is stale
  - Version checking in both `climate-scheduler-card.js` and `panel.js`
  - Shows toast notification when browser cache doesn't match server version
  - Uses sessionStorage to avoid showing notification repeatedly
  - Works for both dashboard cards and panel views
- **Automatic Reload on Install/Upgrade**: Integration automatically reloads after first install or version upgrade
  - Detects first install and upgrades by tracking version in config entry
  - Triggers automatic reload 2 seconds after setup completes
  - Ensures all entities and UI components are properly initialized
  - Eliminates need for manual reload after installation or updates

### Changed
- Removed "(Dev)" suffix from "Reload Integration" service and button
  - Service name: `climate_scheduler.reload_integration` (unchanged)
  - Display name now: "Reload integration" (was "Reload integration (Dev)")
  - Description updated to remove "development only" text
- Frontend version checking moved from backend to JavaScript
  - More accurate detection of stale browser cache
  - Backend cannot know what's cached in user's browser
  - Switch entities now use token-based unique IDs for better uniqueness (format: `switch.schedule_<name>_<token>`)
- Actions array now properly populates with all schedule nodes and entities
- Enhanced `_compute_schedule_attributes()` to derive entity from group name when missing


### Fixed
- **Node Activated Events**: Events now only fire on scheduled time transitions, not when editing current node
  - `climate_scheduler_node_activated` events now only trigger when node time changes (scheduled transition)
  - Editing the current active node's settings no longer fires spurious events
  - Climate entities still update immediately when current node is edited, but events are suppressed
  - Prevents unwanted automation triggers when adjusting schedules in the UI
- **Issue 101 Graph Rendering**: Enhanced fix for graph line drawing at the start of the day in 7-day and weekday/weekend modes
  - Graph now correctly uses previous day's last temperature node when drawing the line at the start of the current day
  - Added `setPreviousDayLastTemp()` method to graph.js for cross-day continuity
  - Helper function in app.js determines correct previous day based on schedule mode (all_days, 5/2, individual)
  - Fixes visual issue where graph would incorrectly draw from current day's last node at midnight
- **Timezone Handling**: Fixed coordinator to use Home Assistant's configured timezone instead of system timezone
  - Replaced all `datetime.now()` calls with `dt_util.now()` in coordinator.py (11 instances)
  - Ensures schedule activation respects HA's timezone configuration, not the host system's timezone
  - Critical for users where Home Assistant timezone differs from system timezone
  - Properly handles daylight saving time (DST) transitions
  - Storage format unchanged - times remain as "HH:MM" strings
- Card registration now more resilient to loading errors
- Version mismatch detection works correctly in both panel and dashboard contexts
- Issue 102: `climate_scheduler_node_activated` events fired by coordinator and the test events button didn't match. `entity_id` is used if there's a single entity but `entities` is used where there are multiple. In the future I will remove `entity_id` and have single 
- Issue 101: In 7 day or weekday/weekend modes tha coordinator wasn't checking the last node from the previous session and incorrectly using the last from the new session.
- Issue 102: `climate_scheduler_node_activated` events fired by coordinator and the test events button didn't match. `entity_id` is used if there's a single entity but `entities` is used where there are multiple. In the future I will remove `entity_id` and have single 
- Fixed AttributeError: 'entity_id' property no longer blocks Home Assistant from setting the entity ID
- Automatic cleanup of old switch entities without token suffixes (removes duplicates on reload)
- Empty entities list now handled gracefully - derives entity from single-entity group name
- Actions and next_entries now properly populated even when entities list is temporarily empty


## [1.14.6] - 2026-01-03

### Added
- Configurable temperature precision settings (graph snap step and input field step)
- Settings panel now allows choosing between 0.1°, 0.5°, or 1.0° temperature steps
- test_fire_event service now accepts node and day parameters for testing specific scenarios

### Changed
- test_fire_event now includes all group entities in event data instead of single entity_id
- node_activated events now only fire on actual node transitions, preventing event spam on every coordinator update

### Fixed
- Duplicate variable declaration causing syntax error in frontend
- Fixed constant stream of events being generated every 60 seconds even when no node transition occurred

## [1.14.5] - 2026-01-03
### Changed
- Temperature steps changed from 0.5c to 0.1c

## [1.14.4] - 2026-01-02
### Fixed
- Issue [#78](https://github.com/kneave/climate-scheduler/issues/78): Schedules now reapply on node time transitions even if settings are the same, ensuring manual changes are reset to the schedule at each node time

## [1.14.3] - 2026-01-02
### Fixed
- Intermittent issues saving nodes
- More robust card registration

## [1.14.2] - 2026-01-01
### Fixed
- Issue [#75](https://github.com/kneave/climate-scheduler/issues/75): Fixing loads of inconsistencies with schedule advance
- Issue [#74](https://github.com/kneave/climate-scheduler/issues/74): Settings not saving
- Extra checks for null temperature entities
- Issue [#57](https://github.com/kneave/climate-scheduler/issues/57): is_group errors
- Issue [#62](https://github.com/kneave/climate-scheduler/issues/62): En/disabling schedules
- Autosave bugs
- Services for malformed sensors
- Duplicate sensor creation issues

### Added
- Enable/disable slider to the schedule header
- Reregister_card service
- Detection and handling for climate entities with no temperature target
- Actions to cleanup sensors
- Test fire button
- User configurable variables
- Event firing for automation handling
- Better error handling to prevent needless logging

### Changed
- Frontend resource registration improvements
- Service definitions moved from services.yaml to services.py
- Changed field names away from numbers
- Updated UI tweaks

## [1.14.1] - 2025-12-31
### Fixed
- Extra checking for NULL temperature entities (Issue [#73](https://github.com/kneave/climate-scheduler/issues/73))

## [1.14.0] - 2025-12-31
### Added
- Version checking on init to update resource URL for cache busting
- Sensors for warmest and coolest rooms

### Fixed
- Fixed the issue with the sync all thermostats button
- Sensors now created against grouped entities

### Changed
- Massive overhaul of how everything is handled as groups
- Updated README.md with better HACS instructions
- Removed reference to separate card

## [1.12.0] - 2025-12-21
### Added
- Reintegrated the frontend into the same repo
- Card registration functionality

### Fixed
- Fixed version number generation for main
- Dealing with the saving bug
- Fixed the beta release menu

### Changed
- Updated the versioning
- Updated registration and build number

## [1.10.0] - 2025-12-21
### Added
- "Factory reset" option to test fresh install behaviour

### Fixed
- Entity monitoring when starting from a new install

## [1.9.1] - 2025-12-20
### Fixed
- Adding extra checks for entity existing

## [1.9.0] - 2025-12-19
### Added
- Enabling schedules on newly monitored entities
- Making single entities groups by default

## [1.8.2] - 2025-12-18
### Added
- Handling for min/max for Fahrenheit

### Removed
- Default schedule

## [1.8.1] - 2025-12-15
### Added
- Versioning for the UI

### Fixed
- Reduced controller spam

## [1.8.0] - 2025-12-15
### Added
- Derivative sensors for all active thermostats
- Updated sensor assignment for device/area

## [1.7.1] - 2025-12-15
### Fixed
- Version loading for the backend to display the state in the frontend

## [1.7.0] - 2025-12-14
### Added
- Schedule profiles
- Actions documentation

### Changed
- Tweaking the version handling

## [1.6.0] - 2025-12-13
### Added
- Advance function to skip to the next node early

### Fixed
- Persisting advance status to storage properly

## [1.5.7] - 2025-12-12
### Fixed
- Trying to fix the "ignore entity" bug
- Scheduler not respecting enabled status

### Added
- Notification to let users know the frontend is now in a separate repo

### Removed
- Frontend from the component repo

## [1.5.6] - 2025-12-11
### Fixed
- Updated the "clear schedule" function to work with groups
- Making the new entity schedule creation more robust

### Added
- Manual conversion between temperature units

## [1.5.5] - 2025-12-11
### Fixed
- A few critical issues: duplicated code and a potential infinite loop

### Added
- Min/max temperature settings

### Removed
- Redundant index.html

## [1.5.4] - 2025-12-10
### Fixed
- Fixing the mess of CSS

### Changed
- Updated README with updated instructions

## [1.5.3] - 2025-12-09
### Added
- Manual save button

### Fixed
- Auto-save function

## [1.5.2] - 2025-12-09
### Fixed
- Issues with loading the integration and the custom card

## [1.5.1] - 2025-12-08
### Fixed
- Duplicate import
- Removed the manifest load for performance reasons

### Changed
- Following best practice for security purposes

## [1.5.0] - 2025-12-06
### Added
- Custom card so the UI can be included in dashboards easier

## [1.4.1] - 2025-12-06
### Added
- Known issues documentation

### Changed
- Hiding the active list if no individual entities are active

## [1.4.0] - 2025-12-05
### Added
- Dragging of time periods

### Fixed
- Updating active schedules

### Changed
- Enhanced README with additional scheduling details
- Updated documentation and installation flow

## [1.3.0] - 2025-12-04
### Added
- Day-based scheduling feature
- Clipboard functionality

### Fixed
- 5/2 mode

### Changed
- Switched away from legacy iframes

## [1.2.1] - 2025-12-02
### Fixed
- Logging function left in place

## [1.2.0] - 2025-12-02
### Added
- HVAC modes support
- Tooltip mode option
- Autosave for settings
- Editing for default schedule

### Fixed
- HVAC/other settings issues

### Changed
- Improved handling of mode switches
- Updated group handling for modes
- Better handling for enabled schedules
- Tidied up the UI for modes
- Added extra debugging

## [1.1.0] - 2025-12-01
### Added
- Remote release creation
- Release script
- More data to the graphs

### Fixed
- Issue with the schedule not saving

### Changed
- Updated changelog generation
- Consolidated version number to manifest
- Updated the menu to include quit

## [1.0.3] - 2025-11-29
### Fixed
- Mobile app compatibility (works in landscape mode)






