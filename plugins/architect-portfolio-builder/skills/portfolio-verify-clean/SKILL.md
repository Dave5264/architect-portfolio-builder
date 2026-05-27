---
name: portfolio-verify-clean
description: Use to verify a built portfolio folder is free of personal information leaks and conforms to production rules. Runs three passes (PII grep, 37-rule lint, unreplaced-placeholder check) and produces a verify-report.md. Run after portfolio-init, portfolio-build-third-pillar, and all portfolio-add-project calls have finished, before publishing the site.
allowed-tools: Bash, Read, Write, Glob, Grep
---

# portfolio-verify-clean

This skill is the safety net for the architect portfolio template system. It does NOT fix problems — it identifies them and produces a report. Fixing is the human's job (or a separate skill).

It runs at THREE checkpoints in the build pipeline:

1. **After `portfolio-sanitize`** — verifies sanitization was complete.
2. **Every time a new skill is promoted** from `skills-in-progress/` to `portfolio-template/.claude/skills/` — verifies no PII leaked.
3. **Before zipping for distribution** — final guard before the public artifact ships.

## What it checks

The skill runs three independent passes over the target folder:

1. **PII grep** — every line of every text file in the target is checked against a patterns file of strings that must never leak (real names, firm names, project names, license numbers, etc.). Any match is a **FAIL**.
2. **Rule lint** — runs the 37 production rules from `research/REUSABLE-RULES.md` against the target. Each rule is classified `fail` / `warn` / `info`. Mechanically-checkable rules run automatically; subjective rules are listed for manual review.
3. **Placeholder leak check** — greps for any unreplaced `[ALL_CAPS]` placeholder text (e.g., `[ARCHITECT_NAME]`, `[FIRM_2]`, `[PROJECT_TITLE]`) that would indicate the sanitization or fill step was incomplete. Any match is a **FAIL**.

## Workflow

When this skill is invoked:

1. **Ask the user for the target folder to verify.** This must be an absolute path. Do not run against the architect's live, published site folder — verify is a read-and-report tool, but the user should always point it at a working copy, never a live tree.
2. **Ask for the patterns file** — an absolute path to a `_sanitization-patterns.txt`-style file listing PII strings (one per line). If the user doesn't have one, prompt them to generate one (typically a list of real names, firm names, project names, license numbers, and email addresses that must never leak).
3. **Run `scripts/verify.py`:**
   ```
   python scripts/verify.py --target <target> --patterns <patterns-file>
   ```
4. **Read `<target>/verify-report.md`** and surface a concise summary to the user:
   - Pass 1: number of PII matches (and a few examples if any)
   - Pass 2: number of rule failures / warnings / info-only items
   - Pass 3: number of unreplaced placeholders
5. **Exit behavior:**
   - If zero FAILs across all three passes: report "Verification clean — safe to proceed."
   - If any FAILs: alert prominently, list the failing files/lines, and instruct the user that fixes are required before the target can advance to the next pipeline stage.
   - Warnings do NOT block, but should be surfaced so the user can decide.

## Exit codes

- `0` — no FAIL findings (warnings and info-only items are allowed)
- `1` — one or more FAIL findings; downstream automation should halt

## Files

- `scripts/verify.py` — the three-pass verifier
- `scripts/test_verify.py` — smoke test (constructs a clean folder and a polluted folder in temp; asserts each catches what it should)
- `references/rules.py` — Python module with check functions for each of the 37 production rules
