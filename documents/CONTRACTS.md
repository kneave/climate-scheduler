# Contracts

Purpose: concise contract reference for payloads/events likely to drift.

## Node Contract

Canonical runtime shape:

{
  "time": "HH:MM",
  "temp": 20.5,
  "noChange": false,
  "hvac_mode": "heat",
  "fan_mode": "auto",
  "swing_mode": "off",
  "preset_mode": "none",
  "A": null,
  "B": null,
  "C": null
}

Required:
- time (HH:MM)
- temp (numeric in validation path)

Invariants:
- storage validate_node enforces time format and numeric temp.
- 24:00 means 23:59: storage validation accepts it, a load-time migration rewrites stored "24:00" node times to "23:59", and all node-time parsing goes through `node_time.parse_node_time` (issues #150, #186).
- That migration never leaves two nodes with the same time: a "24:00" that collides with an existing "23:59" is dropped with a warning (first occurrence wins). Unparsable times are kept and warned about.
- Schedule lookups (sorting, active/next node, interpolation, advance) use the tolerant `node_time.try_time_str_to_minutes`, which treats a malformed stored time as 00:00 instead of raising, so one bad node cannot fail a whole coordinator cycle.
- Frontend time formatting clamps to 23:59.
- UI keeps at least one node (delete guard in node settings).
- noChange means skip temperature apply but allow mode application.
- Frontend no-temperature-change toggle locks node temperature to previous-node value with wrap-around; single-node schedules retain their own value.
- Optional range fields (`target_temp_low`, `target_temp_high`) may accompany `temp`; they are clamped to min/max, ordered low <= high, included in the coordinator apply signature, and preserved through frontend graph/dialog edits, unit conversion, and node_activated events.
- `temperature` set_temperature payloads are chosen from `supported_features`: bit 1 (`TARGET_TEMPERATURE`) for a single target, bit 2 (`TARGET_TEMPERATURE_RANGE`) for a low/high pair. Dual-capable entities get the scalar in heat/cool/off and the pair in heat_cool/auto; range-only entities always get the pair. Entities with neither bit are treated as preset-only.
- Frontend mode selectors expose `-- No Change --` as empty string; save path removes mode field when empty.
- Mode no-change is represented by omitted node fields (`hvac_mode`, `fan_mode`, `swing_mode`, `preset_mode`) rather than a sentinel string.
- Newly added timeline nodes default non-temperature settings to no-change by omitting mode fields until explicitly set.

Frontend dialog-state contract (runtime → climate dialog):
- `stateObj.attributes.temperature_step` (optional number; defaults to `0.5` in dialog)
- `stateObj.attributes.humidity_step` (optional number; defaults to `1` in dialog)
- These are UI precision controls only and do not alter backend node schema.
- Frontend timeline and slider edit paths must be step-normalized before persistence (no float tails like `18.40000000002`).

## Schedule Contract

- schedule_mode: all_days | 5/2 | individual
- schedules keys:
  - all_days mode: all_days
  - 5/2 mode: weekday/weekend
  - individual mode: mon..sun
- global profiles: { profile_name: { schedule_mode, schedules } }
- active_profile: string

Invariants:
- non-active profile save must not switch active_profile.
- group-level current schedule mirrors the selected global active profile.
- profiles are shared globally across all schedules; each group stores only `active_profile` selection.
- creating a new profile seeds from the selected schedule's current mode/schedules.
- enabling monitoring for an entity/group with empty schedules seeds a single `all_days` schedule from configured settings default schedule.

## Thermostat Temperature API Contract

- Temperature state uses HA's `native_*` climate attributes. The native unit is the HA system unit because member state attributes and schedules already use that unit; do not convert them again.
- On older HA versions without `ClimateEntity.native_temperature_unit`, legacy temperature properties expose the same native fields. Modern HA must not read or write deprecated climate attributes.

## Thermostat Entity Contract

- `preset_modes` lists global profile names; `preset_mode` uses storage's global active-profile resolver, including compatibility fallbacks.
- Retained legacy per-group profiles must not replace thermostat preset options on coordinator refresh.
- Target temperature is the average reported member target, including manual/advance overrides; scheduled setpoint and then the existing default are fallbacks when member targets are unavailable.
- Setting a thermostat target registers member overrides until the next actual node using HA-local timezone-aware timestamps. All schedule modes, empty intervening days, and weekly wrap-around are supported.
- Expiry invalidates the last-applied state so the scheduled target is restored even if the next node has identical settings/time.
- Explicit profile selection (thermostat preset or `set_active_profile` service) cancels the group's manual/advance overrides and reapplies the selected profile's current node. Invalid profile selections leave overrides unchanged.
- Backend checks: `python -m unittest discover -s tests -p "test_*.py" -v` (HA boundaries mocked; no running HA instance required).

## Thermostat Dashboard Feature Contract

- `custom:climate-scheduler-controls` replaces the native `climate-hvac-modes` feature, not the thermostat card; the separate preset dropdown is unchanged.
- Loaded by the existing `climate-scheduler-card.js` bundle. Composes HA's native HVAC feature with `hvac_modes: [auto, off]`.
- Supported entities are climate entities with `group_name` and `member_entities` attributes.
- Advance calls `climate_scheduler.advance_group` with `{ schedule_id: state.attributes.group_name }`; never derive the group name from the climate entity ID.
- Icon: `mdi:clock-fast`; tooltip and accessible label: `Advance schedule`. Advance-only, not an advance/cancel toggle.
- Disable while pending, off/unknown/unavailable, schedule disabled, or group empty. Failures are logged and shown inline; a failed request releases the button for retry.
- Build and serve the repository root, then open `dev/climate-scheduler-controls-test.html` for the focused browser checks. HA boundaries are mocked, not a live-device test.

## Group Contract

Core fields:
- entities
- enabled
- ignored
- schedule_mode
- schedules
- active_profile
- active_profile_global (runtime/global-profile pointer)
- _is_single_entity_group (internal)

Global storage field:
- profiles

Legacy preservation fields (migration compatibility):
- group `profiles` remains in-place under original profile names and sets `legacy: true`
- active_profile_legacy

Naming:
- single-entity groups: __entity_<entity_id>

## Service Contract (high-use)

- `diagnostics` enumerates integration devices via `device_registry.async_entries_for_config_entry`, not the registry's mapping interface. Its `devices.devices[].config_entries` response remains a list: derived from `config_entry_id` on modern HA, or the legacy owners on older HA. Devices shared between older config entries appear once.
- set_group_schedule:
  - schedule_id, nodes, optional day/schedule_mode/profile_name
  - validated in services.py, persisted in storage.py
- set_schedule:
  - schedule_id, nodes, optional day/schedule_mode
- test_fire_event:
  - schedule_id, node, optional day
  - emits event only; does not apply climate changes

`schedule_id` target type matrix (selected high-use services):
- entity-only: set_schedule, get_schedule, clear_schedule, set_ignored, cancel_advance, get_advance_status, clear_advance_history
- group-only: set_group_schedule, enable_group, disable_group, create_profile, delete_profile, rename_profile, set_active_profile, get_profiles
- entity-or-group: enable_schedule, disable_schedule, advance_schedule, test_fire_event

Note:
- Runtime storage is group-backed (including single-entity groups), but service input compatibility is intentionally mixed.

## Event Contracts

HA bus event:
- climate_scheduler_node_activated
- Producers:
  - coordinator manual advance (trigger_type=manual_advance)
  - coordinator scheduled transition (trigger_type=scheduled)
  - services test_fire_event (trigger_type=test)
- Current payload includes entities, group_name, node, day, trigger_type
- For manual advance wrap-around (next node occurs on next day), `day` reflects the target node day.
- Deprecated compatibility field still present in some paths: entity_id

## Coordinator Apply Order

- Coordinator applies HVAC/off mode before temperature.
- For `hvac_mode: off`, coordinator turns off first, then attempts temperature apply.
- For non-`off` HVAC modes, coordinator sets HVAC mode first, then temperature.
- Fan/swing/preset are still applied only when specified and supported.
- Member last-applied node signatures/times are committed after application, not before service calls. A failed non-off temperature command remains eligible for retry on the next coordinator update; successful members retain normal deduplication.
- Retried scheduled transitions retain the original node-activation event payload and emit only after application succeeds. Service success is not a physical-device acknowledgement.

## Save Pipeline Contract (frontend runtime)

- `keyframe-timeline` is a lazily-loaded custom element: every `createTimelineEditor()` call site must `await loadKeyframeTimeline()` first. Creating the element before the module loads yields an unupgraded element (no shadow root) that never renders (#233). `createTimelineEditor()` logs an error if called too early.

- Save requests are debounced and serialized via `isSaveInProgress`.
- If save is requested while schedule is loading, frontend sets `pendingSaveNeeded` and re-runs save after loading completes.
- Missing schedule-enabled UI element must not block schedule persistence.

Frontend timeline events:
- keyframe-selected: { index, keyframe }
- keyframe-moved: { index, keyframe }
- keyframe-deleted: { index, keyframe } or explicit dispatch

## Frontend Resource Contract

The bundled card is a Lovelace resource at
`/climate_scheduler/static/climate-scheduler-card.js?v=<version>`.

- Exactly one entry must exist, at every point in time and after any number of
  registrations (restart, install, upgrade, `reload_integration`,
  `reregister_card`).
- Both registration call sites — `_register_frontend_resources` (config-entry
  setup) and the `reregister_card` service — go through
  `lovelace_resources.async_reconcile_card_resource`; do not reintroduce
  per-site loops.
- Reconciliation keeps the first base-URL match, updates its `?v=` in place and
  deletes every other match, plus pre-bundle layouts (`/hacsfiles/...`,
  `/local/community/...`). Deleting the survivor and creating a replacement
  makes the operation additive rather than idempotent (#214).
- A failed delete is logged and skipped; registration still completes.

## Switch Entity Contract

- `switch.schedule_<group>` must report its new state as soon as `async_turn_on`
  / `async_turn_off` completes; it must never wait for a coordinator cycle.
- `is_on` and `extra_state_attributes` read the group from
  `ScheduleStorage.get_group()` (synchronous, in-memory) rather than a snapshot
  cached at platform setup. The cached `_group_data` is a fallback only.
- Toggling writes state before requesting a coordinator refresh.

## Migration Notes

storage async_load migrations:
- day schedule migration
- profiles migration
- per-group profiles to global profiles migration (`<schedule name> - <profile name>`)
- per-group originals preserved as legacy copies using `legacy: true` metadata
- one-time normalization of legacy profile names from `<profile> [legacy]` to `<profile>` + `legacy: true`
- entity-to-single-group migration

## Last Updated

- Date: 2026-12-31
- Updated by: Copilot (GPT-5.3-Codex)

## Deploy Tooling

`tools/deploy-to-production.ps1` identifies builds by git identity, keeping
`manifest.json` release-shaped:

- A build is a **release** only when `manifest.json`'s version is tagged *and* that tag points at the commit being deployed. Those bump the build number in `manifest.json` (`1.15.2-develop.1` -> `1.15.2-develop.2`) and write the plain version to `frontend/.version`.
- Anything else is a **non-release** build (branches that moved past their release tag, untagged versions, ordinary `develop` work). `manifest.json` is left **unchanged**; the git hash is written only to `frontend/.version`, e.g. `1.15.2-develop.1+13b8c09,1798729932`.
- `frontend/.version` uses the established dev format **`<tag>,<unix-timestamp>` — version first**. The frontend splits on the comma: `parts[0]` is shown in the footer as `v<tag> (dev)` and `parts[1]` is the cache-busting value from `getVersion()`. Writing `<timestamp>,<tag>` displays the raw timestamp in the UI and puts the timestamp in the `?v=` param, so keep the version first.
- `manifest.json` must never carry a `+hash` suffix: `release.ps1` parses that version and only accepts `major.minor.patch[-develop.N]`.
- Any existing `+hash` suffix is stripped before the tag lookup, so repeated deploys replace the hash instead of stacking it.
- The decision lives in `tools/deploy-version.ps1` (`Resolve-DeployVersion`) and is covered by `tests/test_deploy_version.py`.

