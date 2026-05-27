# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-05-26

Initial public release.

### Added
- **portfolio-init** skill — writes identity, palette, and volume-tier layout into a fresh template folder.
- **portfolio-build-third-pillar** skill — generates the architect's differentiator page from one of nine archetypes (technology, community, sustainability, preservation, research, craft, service, general, custom).
- **portfolio-add-project** skill — adds a single project (detail page + index card) from a markdown brief; archetype-aware.
- **portfolio-verify-clean** skill — three-pass safety net (PII grep, 37-rule lint, unreplaced placeholder check) producing a `verify-report.md`.
- **Onboarding wizard** (`static/onboarding.html`) — single-file local HTML wizard that produces `identity.json`, `pillar.md`, and per-project `*.md` briefs ready for the skill chain.
- **Site template** (`static/template/`) — fully sanitized ~326-file static portfolio template with palette tokens, archetype-ready chrome, and project scaffolding.
- Eight palette stylesheets (cool/warm/mono/editorial/high-contrast in light + dark variants).
- Nine archetype templates for the third-pillar page.
- Reusable rule catalog (37 production rules) embedded in the verifier.
