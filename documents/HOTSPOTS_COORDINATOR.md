# Hotspot Guide: coordinator.py

Target: custom_components/climate_scheduler/coordinator.py

## Why It’s Risky

- Time-based logic and day boundaries are error-prone.
- Override lifecycle (advance/cancel/expiry) affects correctness.
- Event emission must match transition semantics.

## Key Methods

- advance_to_next_node
- advance_group_to_next_node
- cancel_advance
- async_get_advance_status
- is_workday_enabled / get_workdays / is_workday
- periodic update path (_async_update_data)

## Invariants

- Node application must be deterministic for current time/day.
- Manual advance must resolve next node across day boundaries (today-first, otherwise next valid day) and report target-node day.
- Overrides expire exactly at intended target time.
- On override expiry, invalidate the last-applied state so identical recurring nodes still restore scheduled settings.
- Thermostat manual targets share `override_until` with advance; timestamps must be HA-local and timezone-aware.
- Explicit profile selections use group cancellation to clear overrides, close advance history, invalidate applied state and refresh; clearing node state alone does not bypass an active override.
- Re-application loops avoided via last-state signatures.
- Node signatures include clamped scalar temperature and clamped `target_temp_low`/`target_temp_high`, so a range-only edit retriggers apply.
- Temperature payloads follow entity capabilities (`supported_features` bit 1 = single, bit 2 = range): dual-capable entities use scalar in heat/cool/off and low/high in heat_cool/auto; range-only entities always get low/high; entities with neither bit are preset-only.
- Commit member node signatures/times only after application; failed non-off temperature commands retry on the next cycle while successful members remain deduplicated.
- Scheduled events fire on node-time transitions, not every value write.
- Climate apply sequencing is mode-first then temperature.

## Common Regressions

- Off-by-one around period boundaries/midnight.
- Manual advance selects wrong next node when only earlier times remain today.
- Override not clearing or clearing early.
- Group and single-entity behavior divergence.
- Event payload drift across manual/scheduled/test triggers.
- Mode/temperature apply order drift (temperature before mode).

## Minimal Verification

- all_days, 5/2, individual mode transitions.
- Advance → cancel flow.
- Thermostat manual target persists across refreshes, expires at the next actual node, and restores even an identical recurring node.
- Selecting a profile after manual override or advance cancels the override and applies the profile; invalid selections preserve the override.
- Inject a transient member temperature-service failure during a profile switch or scheduled transition; verify only the failed member retries and the transition event is retained.
- Manual advance near day boundary where next node is on the following day.
- Scheduled transition event payload.
- Virtual/no-entity group event-only behavior (if used).
- Verify mode-off and non-off nodes apply mode first, then temperature.
- Verify a range-only entity (bit 2, e.g. 386) receives low/high, a dual-capable entity (bits 1|2) receives scalar in heat/cool and low/high in heat_cool, and a range edit re-applies via the signature.

## Last Updated

- Date: 2026-02-18
- Updated by: Copilot (GPT-5.3-Codex)
