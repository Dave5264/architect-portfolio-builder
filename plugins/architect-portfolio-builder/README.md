# architect-portfolio-builder (plugin)

The plugin payload for `architect-portfolio-builder`. See the [top-level README](../../README.md) for install instructions and the end-user flow. This file is a power-user reference: what each skill does, its CLI surface, and the layout of `static/`.

## Skills

### portfolio-init

Writes identity, palette, and volume-tier layout into the template. Run **once**, immediately after the user has finished the onboarding wizard.

```
python skills/portfolio-init/scripts/init.py \
  --identity <path-to-identity.json> \
  --target   <path-to-template-folder> \
  [--bio <path-to-bio.md>]
```

Reads `identity.json` (produced by the wizard), backs up the original chrome pages, and overwrites landing / about / contact / projects-index / footer with the architect's values. Swaps `css/palette.css` for the chosen palette template. Adapts navigation and grid density to the declared volume tier. Idempotent — safe to re-run after edits.

### portfolio-build-third-pillar

Generates the architect's differentiator page. Pick an archetype (`technology`, `community`, `sustainability`, `preservation`, `research`, `craft`, `service`, `general`, or `custom`) and provide a `pillar.md` content file.

```
python skills/portfolio-build-third-pillar/scripts/build_pillar.py \
  --pillar   <path-to-pillar.md> \
  --archetype <one-of-the-nine> \
  --target   <path-to-template-folder> \
  [--identity <path-to-identity.json>]
```

Renders the matching archetype template from `_archetypes/`, wires it into the nav, and writes it to `<target>/<archetype>.html`.

### portfolio-add-project

Adds one project. Invoke once per project during initial build, and again any time a new project comes online.

```
python skills/portfolio-add-project/scripts/add_project.py \
  --project <path-to-project.md> \
  --target  <path-to-template-folder>
```

Creates the detail page under `projects/`, adds the card to `projects/index.html`, and (optionally) inserts the project into the landing-page featured strip. Parses the wizard's `filename — alt text` deliverable list. Honors licensure-language rules.

### portfolio-verify-clean

The safety net. Three passes: PII grep, 37-rule production lint, unreplaced-placeholder scan. Writes `<target>/verify-report.md`.

```
python skills/portfolio-verify-clean/scripts/verify.py \
  --target   <path-to-template-folder> \
  --patterns <path-to-sanitization-patterns.txt>
```

Exit code 0 means clean. Exit code 1 means at least one FAIL — fix before shipping.

## static/ layout

```
static/
├── onboarding.html         single-file wizard, ~3,074 lines, no external deps
└── template/               the site template
    ├── index.html          landing page
    ├── about.php           bio + credentials + firms timeline
    ├── contact.html        contact info / form
    ├── skills.php          DELETED by portfolio-init (replaced by archetype page)
    ├── projects/           project-detail pages + index grid + _template.html
    ├── _archetypes/        starter archetype shells (only one survives after build)
    ├── css/                palette.css + structural stylesheets
    ├── images/             placeholder image folders (one per page)
    ├── access/             optional gated-access scaffolding
    └── examples/           reference HTML for power users
```

## Skill state

The skills produce `_old-*.bak` files for any chrome page they overwrite and a `verify-report.md` after each verifier run. Both are gitignored by the top-level `.gitignore`.

## Protecting live folders

Set `PORTFOLIO_PROTECTED_PATHS` to a list of folders the skills must never write to. Colon-separated on Unix, semicolon-separated on Windows. The init, build-third-pillar, and verify-clean skills will abort if `--target` resolves into any of them. Useful for keeping the skills from ever touching your live production folder.

```bash
# macOS / Linux
export PORTFOLIO_PROTECTED_PATHS="$HOME/sites/live-portfolio:$HOME/sites/backup"

# Windows PowerShell
$env:PORTFOLIO_PROTECTED_PATHS = "C:\Users\me\sites\live-portfolio;C:\Users\me\sites\backup"
```
