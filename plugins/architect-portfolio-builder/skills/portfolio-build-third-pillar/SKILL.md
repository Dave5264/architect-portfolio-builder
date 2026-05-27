---
name: portfolio-build-third-pillar
description: Use after portfolio-init, before portfolio-add-project. Generates the architect's "third pillar" page (their differentiator page — e.g., Skills, Community, Sustainability, Preservation, Research, Craft, Service, or General Practice). Takes a pillar.md content file and the chosen archetype name; selects the matching archetype template; renders the populated page into the target template folder.
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# portfolio-build-third-pillar

The "third pillar" is the page where the architect *differentiates* — the equivalent of the Skills page on the original site, but specialized to whichever practice axis the architect leads with. This skill picks one of nine archetype shells, fills it with the architect's own section content from a `pillar.md` file, and writes the rendered page into the target template folder.

End users of the finished template invoke this skill **once** during Phase 2 of build, after `portfolio-init` has wired identity/theme/nav, and typically before (or alongside) `portfolio-add-project`. It is also re-invokable later via `portfolio-restyle`-equivalent flows if the architect changes pillar.

---

## Supported archetypes

| Archetype name | Page slug | Starter section vocabulary |
|---|---|---|
| `technology` | `technology.html` | Modeling & BIM, Automation & Scripting, AI-Assisted Delivery, Visualization, Credentials |
| `community` | `community.html` | Engagement Approach, Partner Organizations, Pro Bono Practice, Civic Projects, Impact |
| `sustainability` | `sustainability.html` | Climate Framework, Frameworks & Standards, Embodied Carbon Practice, Biophilic Strategies, Certifications |
| `preservation` | `preservation.html` | Preservation Approach, Historic Tax Credit Projects, Documentation Standards, Affiliations, Building Stock Stewardship |
| `research` | `research.html` | Teaching, Writing & Publications, Research Projects, Peer Review & Editorial, Lectures |
| `craft` | `craft.html` | Material Studies, Fabrication, Model Work, Detailing, Process |
| `service` | `service.html` | Professional Service, Leadership Roles, Mentorship, Committee Work, Awards |
| `general` | `general.html` | Approach, Specializations, Process, Selected Work |
| `custom` | (synthesized) | Open-ended — Claude builds the section list from the architect's own description |

The eight non-custom archetypes ship as static templates in `_archetypes/`. The `custom` archetype has no static template; the workflow below describes the synthesis pass.

---

## Workflow when invoked

### 1. Ask for the `pillar.md` content file path

Phrase: "What's the absolute path to your pillar.md content file?"

Validate:
- File must exist
- File must be readable
- File must have at least one `## ` section heading (warn if not — a pillar page with no sections is unlikely to be what the architect wants)

If the architect doesn't have a pillar.md yet, offer to walk them through writing one section by section. The expected format is:

```markdown
# Page Title (becomes the H1 of the rendered page)

Optional one-line lede paragraph immediately after the H1.

## §01 Section Name
Section body paragraphs in Markdown.
List items also fine.

## §02 Another Section
...
```

Section heading numbering (`§01`, `01`, `1.`, or none) is stripped — the script normalizes. Architects can use whatever headings make sense to them; those headings will override the template's defaults.

### 2. Ask for the archetype name

Phrase: "Which archetype best describes your pillar? Pick one of:

1. **technology** — BIM, computational design, AI workflows, automation
2. **community** — engagement, civic, public design, equity
3. **sustainability** — climate-responsive, embodied carbon, Passive House
4. **preservation** — restoration, adaptive reuse, historic tax credits
5. **research** — teaching, writing, peer review
6. **craft** — joinery, fabrication, materiality, model-making
7. **service** — AIA / NCARB leadership, mentorship, committee work
8. **general** — safe default for architects without a single leaning
9. **custom** — describe your practice in your own words and I'll synthesize"

Validate the answer maps to one of those names (case-insensitive, trim whitespace).

### 3. Ask for the target template folder path

Phrase: "Where should the rendered page go? (Typically your portfolio template's site root — the folder that already contains `index.html`, `about.php`, etc.)"

Validate:
- Folder must exist
- Folder must be a directory
- Folder must contain at least one of `index.html`, `about.html`, `about.php`, `contact.html`, or `projects/index.html` (sanity check that this is a template folder, not a random directory)
- Warn loudly and ABORT if the path is a folder the user has flagged as their published live site. Always target a working copy.

### 4. (Optional) Ask for a custom page title

Default: the H1 from `pillar.md`.

Phrase: "Want to override the page title that shows in the browser tab and nav? (Default: `{archetype}` — e.g., the nav link will read 'Community' if archetype=community.)"

### 5. For the `custom` archetype only: synthesize a page

If archetype is `custom`, prompt the architect:

> "Tell me about your practice in your own words. What's the single thing that distinguishes you from other architects? Cover: what you focus on, the vocabulary you use about your work, three to six things you do that an outsider would recognize as a recurring practice, and any credentials or affiliations that ground it."

Take their answer and write it out as a `pillar.md`-shaped synthesis with:
- An H1 that captures their positioning
- A short lede paragraph
- 4–6 `##` sections with headings drawn from *their vocabulary*, not the template defaults
- Body paragraphs that pull their actual language through

Save the synthesized file to `<target>/pillar-custom-synthesized.md` so the architect can edit and re-run. Then proceed to step 6 using `general.html` as the structural starting point and that synthesized file as the content source.

### 6. Run the build script

```bash
python scripts/build_pillar.py \
  --pillar "<pillar-md-path>" \
  --archetype "<archetype-name>" \
  --target "<target-folder>" \
  [--page-title "<override>"] \
  [--slug "<override>"] \
  [--identity "<absolute path to identity.json>"]
```

The script:
- Loads `_archetypes/{archetype}.html` (or `general.html` for custom)
- Parses the pillar.md (H1 + lede + `##` sections + body)
- Substitutes the architect's H1, lede, section titles, and section bodies into the template's `{{PLACEHOLDER}}` markers
- If the architect's pillar.md has fewer sections than the template provides slots for, unused section slots are removed from the output (not left as empty stubs)
- If the architect's pillar.md has MORE sections than the template provides slots for, extra sections are appended using the section-frame pattern with auto-incremented numbers
- Writes the rendered page to `<target>/{slug}.html` (slug defaults to the archetype name)
- Writes `<target>/pillar-report.txt` summarizing what was generated

### 7. Update navigation in sibling pages

After the page is written, sweep the target folder's primary chrome pages (`index.html`, `about.php`, `about.html`, `contact.html`, `projects/index.html`) and update the nav link that previously pointed at the generic "Skills" page so it now points at the new pillar page and uses the right link text.

The build script handles this automatically — it greps for `href="skills.php"` and `href="skills.html"` in any HTML/PHP file directly under the target folder (and one level down for `projects/`) and rewrites both the href and the visible link text to match the new pillar slug + page title. The previous skills page file, if any, is moved to `<target>/_old-skills.html.bak` rather than deleted, so a manual recovery is possible.

### 8. Present the report

Read `<target>/pillar-report.txt` and summarize for the architect:
- Which template was used
- Which page file was written, and its size
- Which section headings came from their pillar.md vs. template defaults
- Which sibling pages had their nav links rewritten
- Whether an `_old-skills.*.bak` was preserved
- Any warnings (missing H1, no sections, sections that were appended past the template's slot count)

### 9. Suggest next steps

- "If this doesn't read the way you wanted, edit your `pillar.md` and re-run — this skill is idempotent against the same target folder."
- "Next up: `portfolio-add-project` (run once per project)."
- "When you're done adding projects, run `portfolio-verify-clean` for a sanitization sweep before deploy."

---

## Placeholder grammar (unified: `[BRACKETED]`)

This skill renders archetype templates using the same `[BRACKETED]` placeholder grammar as `portfolio-init` (FINAL-REPORT bug 5 fix). The previously documented `{{DOUBLE_BRACE}}` grammar is no longer used. Templates and rendered output both speak `[OWNER_NAME]` / `[CITY]` / `[SITE_DOMAIN]` etc., so `portfolio-verify-clean`'s placeholder-grep pass can catch any leftovers in one pass.

## Chrome substitution at write time

The eight archetype templates carry chrome placeholders (`[OWNER_NAME]`, `[OWNER_NAME_CAPS]`, `[OWNER_CREDENTIAL]`, `[CITY]`, `[STATE]`, `[LOCATION_SUMMARY]`, `[SITE_DOMAIN]`, `[CURRENT_YEAR]`, `[FOOTER_COPYRIGHT]`) in the header wordmark and footer. The script resolves these at write time so the rendered pillar page is self-contained — no second pass through `init.py` required.

Source order (first hit wins):

1. `--identity <path>` flag if passed
2. `<target>/.portfolio-state.json` `identity` block written by `portfolio-init`
3. No-op fallback — the rendered page ships with `[OWNER_*]` etc. still in place (legacy behavior; warns in the report)

## META_VAL_N placeholders

Each archetype template's meta panel exposes 5 metadata slots (`[META_VAL_1]`..`[META_VAL_5]`) for archetype-specific stats. The architect's `pillar.md` does NOT currently supply values for these; the script renders an em-dash so the slot is visually neutral. A future revision may read `meta:` frontmatter from `pillar.md` to fill them.


## Hard rules

- **Templates in `_archetypes/` are static reference files.** Substitution happens via the script. Never modify the templates to add content for a specific architect; that defeats the point of re-runnable templates.
- **Never run against a folder the user has flagged as their published live site.** Always target a working copy of the template.
- **The skill is idempotent.** Running twice with the same args produces the same target. The previous rendered page is overwritten; the `.bak` of the old skills page is only created the first time (subsequent runs don't double-backup).
- **The architect's pillar.md headings always win over template defaults.** This skill is about giving the architect a sensible *starting point*, not boxing them in.
- **The Custom flow synthesizes a `pillar.md`-shaped file from the architect's free-text answers, then uses `general.html` as the structural shell.** No separate `custom.html` template.

---

## Related skills

- `portfolio-init` — must run first; wires identity, theme, base chrome, nav structure.
- `portfolio-add-project` — typically runs after this one, once per project.
- `portfolio-verify-clean` — runs near the end of Phase 2 to catch any leftover placeholders or leaked content.
- `portfolio-restyle` — re-invokes the palette/theme picker; can be paired with re-running this skill if the architect's pillar changes later.
