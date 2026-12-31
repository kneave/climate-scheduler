# Context Snapshot

Purpose: compact handoff for future Copilot sessions.

## Architecture Reality

- Runtime orchestrator: custom_components/climate_scheduler/frontend/app.js
- Compiled TS components in src/*.ts (Rollup)
- Backend engine/storage/services:
  - custom_components/climate_scheduler/coordinator.py
  - custom_components/climate_scheduler/storage.py
  - custom_components/climate_scheduler/services.py

## Source-of-Truth Rules

- Edit TS source for compiled components.
- Avoid direct edits to compiled JS when TS exists.
- app.js is direct runtime source and is edited directly.

## Active Conventions

- Shared node settings panel works for active + profile timelines.
- Node actions are timeline-context aware.
- Delete uses trash icon; close uses X.
- Save pipeline is debounced and guarded by in-progress flags.
- While schedule loading is active, save requests are queued and flushed after load completes.
- Node-selection context switches in main timeline must not overwrite in-memory `currentSchedule` edits.
- Climate dialog dual-range sliders rely on `pointer-events: none` at input level and must explicitly enable thumb interaction for both WebKit and Firefox (`::-webkit-slider-thumb` and `::-moz-range-thumb`).
- Climate dialog slider steps are settings-driven: temperature uses `temperature_step` (default `0.5`) and humidity uses `humidity_step` (default `1`).
- New timeline nodes default non-temperature settings to no-change (mode fields omitted until user sets them).
- Profiles are global and shared across schedules; groups/selectors choose `active_profile` only.
- Thermostat preset options use global profiles and resolve selection via `active_profile_global`, not retained legacy per-group profiles.
- Thermostat target temperature reflects average reported member targets (including manual overrides), falling back to the schedule only when member targets are unavailable.
- Thermostat manual overrides use HA-local aware timestamps and expire at the next actual node across day/period boundaries.
- Explicit profile selection via thermostat or service cancels group manual/advance overrides and immediately reapplies the selected profile.
- Coordinator caches applied member node state/time after application, so a failed non-off temperature command retries on the next cycle without resetting successful members.
- Native group thermostat cards can replace their HVAC-mode feature with `custom:climate-scheduler-controls` for native Auto/Off plus Advance on one row; bundled through `src/climate-scheduler-card.ts`.
- Legacy per-schedule profiles are migrated to global names using `<schedule name> - <profile name>`.
- Original per-schedule profiles are retained per group with `legacy: true` metadata for downgrade safety.
- Profile editor is rendered in its own section above Unmonitored (not inside schedule settings panels).
- Global profile editor auto-targets the currently open group (fallback to first monitored group).
- Editing a global profile that is active for the open group updates the main timeline in realtime.
- Enabling monitoring on entities/groups with empty schedules seeds a single `all_days` schedule from configured default schedule.
- Mode switches to `all_days` preserve non-empty schedule data by seeding from existing populated periods when the currently visible period is empty.
- Mode switches choose destination day/period from current editing context (not wall-clock day) when mapping between `individual` and `5/2`.
- Range thermostats are detected from `supported_features` (bit 1 `TARGET_TEMPERATURE`, bit 2 `TARGET_TEMPERATURE_RANGE`). Dual-capable entities get scalar temperature in heat/cool/off and low/high in heat_cool/auto; range-only entities always get low/high; scalar-only entities get a single temperature.
- Node range fields (`target_temp_low`/`target_temp_high`) are clamped/ordered, included in the coordinator signature, synced with the scalar temp in the dialog, converted on unit changes, and mirrored in `node_activated` events.
- Node times are parsed through `node_time` (`24:00` -> 23:59). Schedule lookups use the tolerant `try_time_str_to_minutes` so a malformed stored time degrades to 00:00 instead of failing the whole coordinator cycle.
- A load-time migration rewrites stored `24:00` node times to `23:59` and drops duplicate-time nodes with a warning, so neither the switch attribute path nor the coordinator can see hour 24 (issues #150, #186).
- Timeline time conversions clamp to 23:59.

## High-Risk Areas

- app.js event wiring and shared state.
- coordinator.py time-boundary and override lifecycle logic.
- storage.py migration + schedule/profile normalization logic.
- services.py large service/schema surface.

## Open Risks

- Large-file regression risk in orchestration modules.
- Frontend/backend contract drift risk.
- Limited first-party automated tests for critical workflows.
- Search/review noise from local .venv-test unless scope is constrained.

## Minimal Regression Checklist

- Node select/move/delete on active timeline.
- Node select/move/delete on profile timeline.
- Profile save path does not mutate active profile unintentionally.
- all_days / 5/2 / individual transitions resolve correctly.
- advance/cancel and test event payloads behave as expected.
- Timeline drag and node-settings/climate-dialog temperature slider edits stay step-normalized (no float tails like `18.40000000002`).
- Climate dialog undo restores non-temperature node settings (HVAC/fan/swing/preset/range/humidity), not temperature only.

## Related Docs

- documents/ARCHITECTURE_MAP.md
- documents/CONTRACTS.md
- documents/HOTSPOTS_APP_JS.md
- documents/HOTSPOTS_COORDINATOR.md
- documents/adr/README.md

## Last Updated

- Date: 2026-12-30
- Updated by: Copilot (GPT-5.3-Codex)
