# figma-app-builder

A Claude Code skill that turns a Figma design into a working, production-shaped
app in a chosen tech stack — data-driven (not hardcoded), with a swappable data
seam, real assets, runnable tests, and an honest scope report.

It auto-detects **form-factor** (mobile vs desktop) and adapts the shell:
a phone showcase frame for mobile designs, a full-width responsive layout with
a persistent nav/sidebar for desktop designs.

## Contents

- **`SKILL.md`** — entry point and the hard rules (enforcement list).
- **`INSTALL.md`** — setup / prerequisites.
- **`docs/PHASE-*.md`** — the detailed per-phase procedure.
- **`LEDGER.md`** — the failure-pattern ledger (why each rule exists, P1–P56).
- **`scripts/`** — bundled helpers (Figma asset fetch/classify, absolute-layout
  generation, repeat detection, project scaffold, pixel diff).

## Use

Install as a Claude Code skill, then point it at a Figma URL and a target stack
(e.g. Angular). The skill scaffolds the project, extracts tokens/components,
implements screens data-driven, wires a data service seam, runs the test suite
to green, and reports remaining production gaps honestly.

See `SKILL.md` for the full workflow and `INSTALL.md` to get started.
