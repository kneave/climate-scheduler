# AGENTS.md

Guidance for AI coding agents working in this repository.

The project's engineering rules live in `.github/copilot-instructions.md`, and the design docs live in `documents/`. Before changing code, read `documents/CONTEXT_SNAPSHOT.md`, `documents/ARCHITECTURE_MAP.md`, `documents/CONTRACTS.md`, the relevant `documents/HOTSPOTS_*.md` guide, and `documents/adr/`.

## Agent skills

### Issue tracker

Issues live in GitHub Issues on `kneave/climate-scheduler` (use the `gh` CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical triage-role labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context; context docs and ADRs live in `documents/` (`documents/adr/`). See `docs/agents/domain.md`.
