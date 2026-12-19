# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root (not created yet).
- **ADRs**: this repo keeps them under `docs/architecture/`, not `docs/adr/`. Start with `docs/architecture/ADR-summary.md` (V1–V7), then read the per-version ADRs in `docs/architecture/v*/` that touch the area you're about to work in.
- Version design notes live in `docs/design/` and deployment runbooks in `docs/deployment/`.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## Layout

Single-context repo: one `GLOSSARY.md` at the root and ADRs in `docs/architecture/`.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-04 (CloudFormation only for a separate trial), but worth reopening because…_
