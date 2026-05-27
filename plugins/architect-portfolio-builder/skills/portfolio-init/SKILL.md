---
name: portfolio-init
description: Use after the user has answered Phase 1 questions (name, location, archetype, volume tier, palette choice, practice areas, licensure status, contact form yes/no, gating yes/no, CV yes/no, map yes/no). Reads identity data and writes it into the template's landing/about/contact/projects-index pages, swaps in the chosen palette CSS, and adapts the layout to the volume tier. Does not touch project pages or the third-pillar page.
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# portfolio-init

This skill performs the **first file-writing step** of Phase 2 in the portfolio build pipeline. It takes the architect's identity answers from Phase 1 and writes them into the template's identity-bearing pages (landing, about, contact, projects-index, footer). It swaps in the chosen color palette. It adapts the layout to the volume tier (3-6, 7-15, 16-30, 30+ projects).

It does **NOT** touch project detail pages — that is `portfolio-add-project`'s job. It does **NOT** touch the third-pillar page (skills equivalent) — that is `portfolio-build-third-pillar`'s job.

End users invoke this skill once, immediately after the Phase 1 question-and-answer phase completes. It can be re-run later (e.g., after a name change or relocation), but `portfolio-restyle` is usually the right tool for palette-only updates.

---

## Workflow when invoked

Follow these steps in order. Confirm each input with the user before running the script.

### 1. Locate the identity data

Ask: "Where's your identity.json (or have you not written one yet)?"

Two paths:

- **If the user has an `identity.json` file** — accept the absolute path, validate it parses as JSON, and confirm it has the required top-level keys: `name`, `location` (with `city` and `state`), `email`, `domain`, `pillar_archetype`, `volume_tier`, `practice_areas`, `credentials`, `firms_timeline`, `positioning_line`. Warn (don't fail) if optional keys are missing.
- **If the user hasn't written one** — offer to build it from inline answers in conversation. Ask the questions, then write a fresh `identity.json` to a folder of the user's choice (suggest `<target>/_data/identity.json`). Validate the same shape before continuing.

A reference fixture lives at `fixtures/maya-chen/identity.json` in the workshop — useful as a shape example to point at if the user is confused about the structure.

### 2. Locate the target template folder

Ask: "What folder am I writing into?"

Validate:

- Path must exist and be a directory.
- It should look like a sanitized portfolio template — at minimum it must contain `index.html` and a `css/` folder. If those are missing, warn that the target doesn't look right.
- **Refuse** to run against any path the user has flagged as their published live site. portfolio-init is a write-heavy operation; always target a fresh working copy of the template.

### 3. Pick the palette

Show the user the 8 palette names with one-line descriptions and ask which one to apply:

1. `monochrome-light` — high-contrast white background, ink-black text, single accent
2. `monochrome-dark` — near-black background, soft-white text, single accent
3. `warm-light` — cream / paper background, warm grayscale, brass accent
4. `warm-dark` — warm dark surface, muted highlights, amber accent
5. `cool-light` — bluish white, cool grays, slate-blue accent
6. `cool-dark` — slate-dark surface, cool grays, ice-blue accent
7. `editorial` — off-white background with a single muted color accent (magazine-like)
8. `high-contrast-dark` — maximal contrast for accessibility / dense data display

If the user has already chosen during Phase 1, just confirm. Don't re-prompt.

### 4. Run the script

```bash
python scripts/init.py \
  --identity "<absolute path to identity.json>" \
  --target "<absolute path to template folder>" \
  --palette <one of the 8 names above> \
  [--bio "<absolute path to bio.md>"] \
  [--keep-legacy-projects]
```

The script:

- Reads the identity JSON (read-only).
- Walks the target folder's identity-containing pages (`index.html`, `about.php`, `about.html`, `contact.html`, `contact.php`, `projects/index.html`, `projects/index.php`) and the footer block wherever it appears.
- Replaces template placeholders with values from identity (see "Placeholder map" below).
- Swaps in the palette by copying `references/palette-templates/<palette>.css` to `<target>/css/theme.css`. Any existing `<link rel="stylesheet" href="css/theme.css">` keeps working; any page still pointing at an explicit palette path gets rewritten to use `theme.css`.
- Adapts layout for the volume tier (see "Volume tier adaptation" below).
- Writes `init-report.txt` to the target folder summarizing every change.

### 5. Surface the report

Read `<target>/init-report.txt` and tell the user:

- How many files were touched
- How many placeholder substitutions happened (and the unique placeholder set)
- Which palette is now active
- What layout adaptations applied for the chosen volume tier
- Any warnings (e.g., a palette CSS missing, a page that didn't contain expected placeholders, an unmapped placeholder still present)

### 6. Hand off

Suggest the next skills in order:

1. `portfolio-build-third-pillar` — builds the chosen archetype page (uses `pillar_archetype` from identity)
2. `portfolio-add-project` — run once per project the user wants to publish

---

## Placeholder map

| Placeholder | Source field |
|---|---|
| `[ARCHITECT_NAME]`, `[OWNER_NAME]` | `identity.name` |
| `[ARCHITECT_NAME_FIRST]`, `[OWNER_NAME_FIRST]` | first word of `identity.name` |
| `[ARCHITECT_NAME_LAST]`, `[OWNER_NAME_LAST]`, `[ARCHITECT_SURNAME]` | last word of `identity.name` |
| `[OWNER_NAME_CAPS]` | `identity.name.upper()` (wordmark variant) |
| `[ARCHITECT_CREDENTIAL]`, `[OWNER_CREDENTIAL]` | licensure abbreviation (RA / AIA / RIBA / OAA / MAIBC) or `"Architect"` |
| `[architect-domain.tld]`, `[SITE_DOMAIN]` | `identity.domain` |
| `[architect-email]` | `identity.email` |
| `[architect-phone]` | `identity.phone` (if present) |
| `[CITY]`, `[CITY_BASE]`, `[CITY_PRIMARY]`, `[CITY_EMPLOYER]`, `[CITY_STUDIO]`, `[CITY_FIRM]`, `[CITY_CURRENT]`, `[REGION]` | `identity.location.city` |
| `[STATE]`, `[STATE_BASE]`, `[STATE_PRIMARY]`, `[STATE_EMPLOYER]`, `[STATE_STUDIO]`, `[STATE_NN]`, `[STATE_FIRM]`, `[STATE_CURRENT]` | `identity.location.state` |
| `[LOCATION_SUMMARY]` | `"{city}, {state}"` |
| `[FIRM_CURRENT]` | name of most recent entry in `identity.firms_timeline` |
| `[FIRM_1]`..`[FIRM_4]` | first..fourth firm name in `identity.firms_timeline` (1 = most recent) |
| `[POSITIONING_LINE]` | `identity.positioning_line` |
| `[YEAR]`, `[CURRENT_YEAR]` | current year (computed) |
| `[PRACTICE_AREAS_CHIPS]` | rendered HTML chip list from `identity.practice_areas` |
| `[PRACTICE_AREAS_GRID]`, `[PRACTICE_AREAS_BLOCK]` | rendered HTML landing-page grid from `identity.practice_areas` |
| `[CREDENTIALS_BLOCK]` | rendered HTML block from `identity.credentials` |
| `[FIRMS_TIMELINE_BLOCK]` | rendered HTML reverse-chronological list from `identity.firms_timeline` |
| `[FOOTER_COPYRIGHT]` | `"(c) {YEAR} {ARCHITECT_NAME}, {ARCHITECT_CREDENTIAL}"` |
| `[ABOUT_BIO_BODY]` | full HTML rendered from `bio.md` (or `identity.about_bio_html` fallback) |
| `[BIO_PARAGRAPH_1]`..`[BIO_PARAGRAPH_8]` | per-paragraph HTML rendered from `bio.md`; unused slots resolve to empty |
| `[META_VAL_1]`..`[META_VAL_5]` | em-dash by default; `build_pillar.py` overrides them on the pillar page |

The simple text placeholders are replaced verbatim wherever they appear. The structured `[*_BLOCK]` and `[*_CHIPS]` placeholders are replaced with rendered HTML fragments — the markup follows the patterns documented in `research/SITE-INVENTORY.md` sections 3.3 (about) and 3.6 (projects index filter chips).

---

## bio.md and the about page

If a `bio.md` file lives next to `identity.json` (or the user passes `--bio PATH`), the script parses it and uses its paragraphs to fill `[ABOUT_BIO_BODY]` and `[BIO_PARAGRAPH_1..8]` on `about.{html,php}`. The first H1 (the architect's name) is stripped; remaining paragraphs are converted with minimal Markdown (`**bold**`, `*italic*`). Falls back to `identity.about_bio_html` if neither is present.

## Legacy templated content clearing

The sanitized template skeleton may carry leftover demo project files (`projects/project-title-*.{html,php}`) and stale `<article class="project-card">` cards in `projects/index.html` and the landing page's featured strip. On every run, this skill deletes those files and strips those cards so the starting-tier user lands on an empty `projects/` and `add-project` populates from zero.

Defensive scope: only filenames matching the `project-title-*` pattern are deleted. User project pages (e.g. `westwood-branch-library.php`) are never touched. Every deletion is logged to `init-report.txt`.

Pass `--keep-legacy-projects` to suppress this step (useful when running against an already-populated site).

## Shared state file (.portfolio-state.json)

This skill writes `<target>/.portfolio-state.json` with the architect's name, city, state, domain, credential, and role_title; the chosen palette; and the chosen volume_tier. Downstream skills (`portfolio-build-third-pillar`, `portfolio-add-project`) read this file so they can render chrome and nav links consistently without re-parsing `identity.json` or re-asking the user. See FINAL-REPORT priority 5.


## Volume tier adaptation

| Tier | Range | Adaptations applied |
|---|---|---|
| `starting` | 3–6 projects | Remove "All Projects" link from primary nav. Remove the featured-carousel block from `index.html`. Remove or simplify `projects/index.html` (landing becomes the projects view). Remove filtering UI. |
| `mid` | 7–15 projects | Keep featured carousel. Keep projects-index page. Remove filtering chips if `practice_areas` count < 2. |
| `established` | 16–30 projects | Keep everything: featured carousel, projects index, filtering chips, search. |
| `deep` | 30+ | Treated as `established` for v1. A dedicated archive layout is out of scope. The script logs a warning if `deep` is encountered, recommending the user re-run `portfolio-restructure` once the archive layout ships. |

The script identifies the relevant blocks by HTML comment markers in the template:

```html
<!-- init-block:featured-carousel -->
... block to be removed for starting tier ...
<!-- /init-block:featured-carousel -->

<!-- init-block:filter-chips -->
... block ...
<!-- /init-block:filter-chips -->

<!-- init-block:nav-all-projects -->
<a href="projects/index.html">All Projects</a>
<!-- /init-block:nav-all-projects -->
```

If the markers aren't present (older or hand-edited templates), the script logs a warning and skips that adaptation rather than guessing.

---

## Hard rules

- **Identity JSON is read-only.** The script opens it in `'r'` mode and never writes back. If the user wants a change, they edit `identity.json` and re-run.
- **Palette template files in this skill are read-only.** They are reference data; modifying them would corrupt re-runs.
- **The target folder is the only thing being written to.** Always target a fresh working copy of the template, never a deployed live site.
- **Never test against the bundled `static/template/`.** Copy it out to a working folder first, then point `--target` at the copy.
- **Re-running is safe.** Placeholders that have already been substituted just won't match next time; structured blocks are re-rendered idempotently.

---

## Related skills

- Phase 1 (no skill) — the question-and-answer conversation that produces the `identity.json` this skill consumes
- `portfolio-sanitize` — produces the white-labeled template skeleton this skill writes into (one-shot, workshop-time)
- `portfolio-build-third-pillar` — runs after this skill; uses `pillar_archetype` to pick the right archetype template
- `portfolio-add-project` — runs after this skill, once per project
- `portfolio-restyle` — re-runs just the palette swap (lighter than re-running this whole skill)
- `portfolio-verify-clean` — should be run after this skill completes, to confirm no `[PLACEHOLDER]` strings leaked through
