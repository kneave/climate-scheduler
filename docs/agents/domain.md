# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

This is a **single-context** repo: one Home Assistant integration (`custom_components/climate_scheduler/`) with a TypeScript frontend (`src/`) compiled into it.

## Before exploring, read these

- **`documents/CONTEXT_SNAPSHOT.md`** - what the integration does today
- **`documents/ARCHITECTURE_MAP.md`** - module map
- **`documents/CONTRACTS.md`** - event and service payload contracts
- the relevant hotspot guide: **`documents/HOTSPOTS_COORDINATOR.md`** or **`documents/HOTSPOTS_APP_JS.md`**
- **`documents/adr/`** - read the index (`documents/adr/README.md`) and any ADR that touches the area you're about to work in (currently ADR-001, source-of-truth frontend editing)
- **`.github/copilot-instructions.md`** - the repo's change-safety, verification and documentation-update rules
- **`GLOSSARY.md`** at the repo root (not written yet; `/domain-modeling` creates it lazily when terms get resolved)

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates the glossary lazily when terms or decisions actually get resolved.

## File structure

Single-context repo:

```
/
├── GLOSSARY.md                        (lazily created)
├── documents/
│   ├── CONTEXT_SNAPSHOT.md
│   ├── ARCHITECTURE_MAP.md
│   ├── CONTRACTS.md
│   ├── HOTSPOTS_COORDINATOR.md
│   ├── HOTSPOTS_APP_JS.md
│   └── adr/
│       ├── README.md
│       └── 001-source-of-truth-frontend-edits.md
├── custom_components/climate_scheduler/   (backend)
└── src/                                   (TypeScript frontend sources)
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-001 (source-of-truth frontend editing), but worth reopening because…_
