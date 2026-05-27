---
name: portfolio-add-project
description: Use to add a project to the portfolio (during initial build or later). Takes a project markdown file (frontmatter + §01/02/03/04 body) and writes a new project-detail HTML page. Updates projects-index card grid. Honors architect-specific rules (licensure-language constraints, photographer credits, balanced metric strip).
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# portfolio-add-project

Adds one project to a portfolio template folder: writes the project-detail page, adds a card to the projects-index grid, and (optionally) inserts the project into the landing-page featured strip. Honors architect-specific language constraints derived from each project's licensure context.

Used **once per project** during initial build (Phase 2 of the kickoff flow), then again later any time a new project is added. The same skill that builds the site maintains it.

---

## Workflow when invoked

Follow these steps in order. Confirm path choices with the user before running.

### 1. Ask for the project markdown file

Phrase: "Where's the project markdown file? (Frontmatter + §01/§02/§03/§04 body — the fixture format.)"

Accept either:
- An absolute path to a `.md` file
- A short inline content blob (write it to a temp file and pass that path to the script)

Validate before continuing:
- Path must exist and be readable
- File must start with `---` (YAML frontmatter)
- Refuse if the path resolves into a folder the user has flagged as their published live site. Project markdowns to add should live alongside other briefs, in fixtures, or in the target template's own content area — never under a deployed tree.

### 2. Ask for the target template folder

Phrase: "What's the absolute path to the portfolio template I should write into?"

Validate:
- Must exist and be a directory
- Must contain a `projects/` subfolder
- Must contain either `projects/_template.html` (static site) or `projects/_template.php` (gated site). Detect by file presence.
- Refuse if the path is a folder the user has flagged as their published live site. Always target a working copy of the template.

### 3. Validate required frontmatter

The script does this, but confirm with the user up front. Required fields:

```
slug, title, typology, year_started, year_completed, status,
owner, architect_of_record, location, photographer,
project_type, licensure_context, firm_at_time, contribution
```

Universal-core optional: `square_footage`, `square_footage_type`, `units`, `beds`, `site_area`, `construction_cost`, `certifications`, `awards`, `publications`, `photographer_license`.

Pillar-specific optional (sustainability, community, preservation, research): treated as pass-through metadata and surfaced in §04 credits if present.

**Null tolerance for academic / competition project types** (FINAL-REPORT bug 1 fix):

| `project_type` | Fields that may be `null` (key still required) |
|---|---|
| `academic` | `owner`, `architect_of_record`, `photographer` |
| `competition` | `owner`, `photographer` |
| everything else (`built`, `unbuilt`, `conceptual`, `research`, ...) | none — full required-field check applies |

These fields must still appear in the frontmatter as keys (so the schema stays self-describing), but may carry `null` or empty values when the project's nature makes them meaningless. A graduate thesis has no client; a competition entry has no photographs of a never-built thing. The script renders `Architect of record: Not required (academic|unbuilt)` in the metric strip for these cases so verify-clean's rule 18 still passes.

If a required field is missing for the project type, the script aborts with a clear message naming the field.

### 4. Apply licensure-language constraints

Before writing anything, the script greps §02 prose against the constraint matrix:

| `licensure_context` value | §02 may use "designed" / "provided architectural services"? |
|---|---|
| `pre-licensure` | NO — exit with WARN |
| `unlicensed-entity` | NO — exit with WARN |
| `firm-license` | YES (services performed under firm's license) |
| `own-license` | YES |

If the rule fires, the script prints the offending lines and exits non-zero. The user must either reword §02 in the source markdown or change `licensure_context` if it was mis-tagged.

### 5. Ask whether to feature on the landing page

Phrase: "Should this project also appear in the landing-page featured strip? (Only available if the template has one — i.e. volume tier ≥ Mid.)"

The script detects featured-strip presence by looking for a `<!-- featured-projects -->` marker in `target/index.html`. If absent, the `--featured` flag is silently ignored and a note appears in the report.

### 6. Run the add-project script

```bash
python scripts/add_project.py \
  --project "<project-md>" \
  --target  "<target>"   \
  [--featured]
```

The script:
- Parses the markdown (frontmatter + four section bodies, identified by `## §01`/`## §02`/`## §03`/`## §04` headers)
- Loads `target/projects/_template.html` (or `.php`)
- Substitutes `{{PROJECT_TITLE}}`, `{{PROJECT_SLUG}}`, `{{PROJECT_HERO_IMAGE}}`, `{{METRIC_PROGRAM}}`, ..., `{{SECTION_01_BODY}}`, `{{SECTION_02_BODY}}`, `{{SECTION_03_GALLERY}}`, `{{SECTION_04_CREDITS}}`, etc.
- Writes the new file to `target/projects/{slug}.html` (or `.php` if `access/_layout.php` exists)
- Inserts a new `<article class="project-card">` block into `target/projects/index.html` (or `.php`) at the correct position in the grid
- If `--featured` and the landing page has a featured slot, inserts the same card into `target/index.html`
- For images referenced in §03, **does not** copy or generate images — just writes filenames into the HTML; the user (or `portfolio-add-image`) puts files into `images/projects/{slug}/` separately

### 7. Read the report and notify

`add-project-report.txt` is written to the target root. Surface:
- File written (path)
- Card added to projects index (yes/no)
- Featured-strip insertion (yes / no / N/A — no strip)
- Image folder expected at: `target/images/projects/{slug}/` — note that images are not yet present
- Warnings (e.g. missing optional fields used by the metric strip)

### 8. Notify on volume-tier threshold

After the write, count `.project-card` occurrences in `target/projects/index.html`. Map to volume tier:

| Project count after add | Tier | Notify? |
|---|---|---|
| 3..6 | Starting | no |
| 7..15 | Mid | yes when count first hits 7 |
| 16..30 | Established | yes when count first hits 16 |
| 31+ | Deep | yes when count first hits 31 |

If a threshold was crossed, append to the report and tell the user verbatim:

> "You now have N projects. This crosses into the {Tier} tier. Consider running `portfolio-restructure` to enable the featured carousel and re-evaluate the landing layout."

---

## Placeholder grammar (unified: `[BRACKETED]`)

This skill now renders projects using `[BRACKETED]` placeholders to match `portfolio-init` and `portfolio-build-third-pillar` (FINAL-REPORT bug 5 fix). The previously documented `{{DOUBLE_BRACE}}` grammar for project-scoped placeholders is no longer used. Chrome placeholders (`[ARCHITECT_NAME]`, `[CITY]`, `[STATE]`, `[FOOTER_COPYRIGHT]`, `[architect-domain.tld]`) on the project page are filled by `portfolio-init`'s recursive sweep.

## Pillar nav link (`[PILLAR_SLUG]` / `[PILLAR_TITLE]`)

The project-page template hardcodes a nav link to the architect's chosen third pillar (was the hardcoded `skills.php` link in the original site — FINAL-REPORT bug 6). This skill resolves `[PILLAR_SLUG]` and `[PILLAR_TITLE]` from the shared state file `<target>/.portfolio-state.json` (written by `portfolio-build-third-pillar`). If the state file is absent or has no `pillar` block, the script falls back to `slug = "skills"`, `title = "Skills"` and notes the fallback in the report.

To set pillar explicitly without running `portfolio-build-third-pillar` first, write `.portfolio-state.json` by hand:

```json
{ "pillar": { "slug": "community", "title": "Community", "archetype": "community" } }
```

## Featured-strip insertion

The landing page's featured strip is identified by either:

1. `<!-- featured-projects -->` / `<!-- /featured-projects -->` marker pair (preferred — the sanitized template now ships with this), or
2. fallback: `<section class="featured"> ... <div class="card-grid"> ...` block-class match.

If `--featured` is set and neither pattern is present, the script logs a no-op note in the report and leaves the landing page untouched.

## Architect-of-record casing (rule 18 compliance)

The §04 credits renderer normalizes `Architect of record:` (lowercase `r`) to match `portfolio-verify-clean`'s rule 18 regex. The frontmatter and credit bullet may use either casing in the source markdown; the rendered output is always lowercase-`r`.


## Hard rules

- **Source project markdown is READ-ONLY.** The script opens it in `'r'` mode only.
- **Target folder is written to.** This is the only place the skill writes (plus `add-project-report.txt` at the target root).
- **Never run against a folder flagged as the architect's published live site.** Always target a working copy of the template.
- **Slug is the joint.** The frontmatter `slug` becomes the page filename, the image folder name, and the `pages-config.php` entry (if gated). Mismatch is a fail.
- **Idempotent on re-run with the same slug:** the script refuses to overwrite an existing project page unless the user passes `--overwrite`. Without the flag, it exits with a clear "project already exists" message naming the path.
- **Photographer credit must be present** in frontmatter (`photographer:` field). Missing photographer is a fail per rule 13 / kickoff licensure-of-images guidance.

---

## Edge cases the script handles

- **Slug already exists** → exit non-zero with `"project at {path} already exists — pass --overwrite to replace"`. No write happens.
- **Missing optional metric fields** (e.g. no `square_footage` for a masterplan, no `units` for non-multifamily) → the metric cell falls back to a sensible value derived from typology (e.g. `site_area` for masterplans, `beds` for senior living) or, as a last resort, renders the cell with `&mdash;` so the strip stays four-cell. A warning lists which fallbacks fired.
- **No `_template.html` in target** → if `references/example-templates/_template-project-page.html` exists alongside the skill, the script falls back to it and notes the fallback in the report. If neither is present, it exits with a clear error.
- **`§03 Deliverables` list has no `hero.jpg`** → script auto-prepends `hero.jpg` and warns (every project page expects a hero).
- **Featured flag set but no featured slot in landing** → flag is ignored, report notes the no-op, the project still goes into the regular projects index.

---

## Related skills

- `portfolio-init` — runs once before any project is added; sets up the template structure (including `projects/_template.html`).
- `portfolio-add-image` — copies an image into a project folder and prompts for photographer credit; runs after this skill once the image files are ready.
- `portfolio-edit-project` — modifies §01/§02/§03/§04 of an existing project page later.
- `portfolio-restructure` — re-evaluates volume tier and rebuilds the landing layout when projects accumulate.
- `portfolio-verify-clean` — run after a batch of projects to catch any licensure-language or photographer-credit leaks.
