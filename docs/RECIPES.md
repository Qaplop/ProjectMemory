# Recipes: how to add common things

Task-specific conventions, kept out of [AGENTS.md](../AGENTS.md). List each new trigger in its
"Before you add …" section; this file has the how. Name the ticket or plan a recipe came from.

## Everyday idioms

- {Common task} → `{helper}`
- Logging → `{logger}`, right level; no ad-hoc prints.

## Recipes (keep what applies)

- **New loop over per-entity config** → skip entities that no longer exist; keep their config for a retention period; "presence unknown" ≠ absent.
- **New per-entity store** → cover it in the retention purge.
- **New automation acting on someone's behalf** → declare needed permissions in one place; check at every enabling entry point, pinned by a test; warn, never block.
- **A failure that repeats and only an operator can fix** → throttle the log line (per interval per target); name entity, target, missing capability.
