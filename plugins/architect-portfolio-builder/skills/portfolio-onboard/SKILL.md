---
name: portfolio-onboard
description: Use when an architect wants to set up or scaffold their portfolio website and hasn't filled out the questionnaire yet. Triggers on phrases like "set up my portfolio," "start a portfolio site," "fill out portfolio answers," "run the portfolio wizard," or any request that implies gathering the architect's identity, firms, credentials, projects, and pillar/differentiator content. Produces identity.json, bio.md, pillar.md, and one Markdown file per project — exactly the inputs the downstream portfolio-init / portfolio-add-project / portfolio-build-third-pillar skills consume.
allowed-tools: Bash, Read, Write, Edit, Glob, Grep
---

# portfolio-onboard

This skill runs **Phase 1** of the portfolio build pipeline: gathering the architect's answers. It's the alternative to a chat-based question-and-answer — the user instead fills out a self-contained HTML wizard in their browser, which auto-saves to localStorage and writes a folder of clean Markdown + JSON when they're done.

It does **NOT** scaffold a site. That's `portfolio-init`'s job (downstream).

---

## Workflow when invoked

### 1. Pick the answers folder

Ask: "Where should I save your portfolio answers? I'll create a folder there called `portfolio-answers` (or use a folder you point me at)."

Acceptable answers:

- An absolute folder path. Create `<that path>/portfolio-answers/` if it doesn't already exist.
- "Here" or no answer → default to a `portfolio-answers/` folder in the user's current working directory.
- A path to an *existing* folder of in-progress answers (e.g., the user is resuming). Use it directly; don't overwrite anything.

Validate the path is writable. Refuse to write into any folder that already contains a `portfolio-site/` next to it without explicit user confirmation — that pattern means it's the live site folder.

### 2. Copy the wizard into that folder

Copy `static/onboarding.html` (in the plugin root) to `<answers folder>/onboarding.html`. The wizard is fully self-contained — no build, no CDN dependency (except an optional JSZip download if the user picks the zip-fallback path).

The plugin runtime path to the asset is `${CLAUDE_PLUGIN_ROOT}/static/onboarding.html`.

If a copy already exists in the answers folder, ask before overwriting — the on-disk copy might have been hand-edited.

### 3. Open the wizard in the user's browser

Try in this order:

- **Windows**: `cmd /c start "" "<absolute path to onboarding.html>"`
- **macOS**: `open "<absolute path to onboarding.html>"`
- **Linux**: `xdg-open "<absolute path to onboarding.html>"`

If the OS-specific command fails (or you can't tell which OS), print the absolute path and tell the user to open it manually.

If the user's browser blocks `file://` JavaScript (Safari in some versions, locked-down Chrome policies), tell them to run a quick local server from the answers folder:

```
python -m http.server 8000
```

Then visit http://localhost:8000/onboarding.html.

### 4. Explain what happens next

Once the wizard is open in the browser, tell the user:

> The wizard takes ~30 minutes for a starting-tier portfolio (3-6 projects), longer if you have more projects. Your answers auto-save to your browser's localStorage as you go — you can close the tab and come back to it. When you reach the final step, pick **"Write to a folder"** (Chrome/Edge) or **"Download as zip"** (Firefox/Safari) and save the output into this same answers folder. Open the README.md it generates — it explains where to drop in your project photos and portrait. Come back to me when you're done and say "build my portfolio from this folder" (or whatever feels natural) and I'll pass it to portfolio-init.

Then stop. Don't keep polling — the user might take an hour, a day, or longer.

### 5. When the user returns

When the user comes back with the answers folder filled in:

- Verify `identity.json`, `bio.md`, `pillar.md`, and `projects/*.md` exist.
- If they're missing, gently suggest re-opening `onboarding.html` and using the Resume banner.
- Hand off to `portfolio-init` (downstream skill).

---

## Output files the wizard produces

| File | Purpose |
|---|---|
| `README.md` | Folder map + image placement instructions. Read this first. |
| `identity.json` | Architect's identity, firms timeline, credentials, palette choice, options, licensure, practice areas. Consumed by `portfolio-init`. |
| `bio.md` | About-page bio prose (3–6 paragraphs with a bold lead-in tagline). Consumed by `portfolio-init`. |
| `pillar.md` | The "third pillar" / differentiator page — picks one of 9 archetypes (technology, community, sustainability, preservation, research, craft, service, general, custom). Consumed by `portfolio-build-third-pillar`. |
| `projects/NN-slug.md` | One Markdown file per project. YAML frontmatter + four sections (§01 The project, §02 Technical, §03 Deliverables image list, §04 Credits). Consumed by `portfolio-add-project`, one project per run. |

---

## Image files (not produced by the wizard)

The wizard only collects **filenames and descriptions** — the actual JPGs are added by the user after the wizard finishes. The generated `README.md` documents the exact folder structure:

```
<answers folder>/
├── README.md, identity.json, bio.md, pillar.md
├── projects/01-*.md, 02-*.md, ...
└── images/
    ├── portrait.jpg          (square, ~800×800)
    ├── projects/<slug>/hero.jpg, 01-*.jpg, ...
    └── pillar/ (optional images used in pillar.md)
```

If the user hands you the answers folder before they've added images, that's fine — downstream skills will scaffold the site with placeholders, and the user drops photos in any time. Don't block on missing images.

---

## Re-running the wizard

The wizard saves state in `localStorage` under the key `arch-portfolio-onboarding:v1`. If the user re-opens `onboarding.html` they'll see a **Resume** banner on the welcome step. The "Start over" button wipes localStorage after a confirm dialog.

If the user wants to start completely fresh in a different folder, just copy `onboarding.html` to the new folder. The localStorage state is per-browser, so a new browser profile gives a clean slate.

---

## Hard rules

- **Don't try to fill in the wizard yourself.** It's interactive. Your job is to set it up, open it, and explain the workflow — not to autocomplete answers.
- **Don't overwrite an existing `onboarding.html`** in the answers folder without asking.
- **Don't run against the live `portfolio-site/` folder.** The wizard writes into the answers folder, not the deployed site.
- **The HTML asset is read-only.** It's reference data — don't edit it in place inside the plugin folder; if the user needs changes, take a copy to a different location.

---

## Related skills

- `portfolio-init` — runs after this skill; writes identity into the template's landing/about/contact/projects-index pages and swaps in the chosen palette.
- `portfolio-build-third-pillar` — runs after `portfolio-init`; builds the differentiator page from `pillar.md` and the chosen archetype.
- `portfolio-add-project` — runs after `portfolio-init`, once per project, consuming `projects/NN-slug.md`.
- `portfolio-sanitize` — workshop-time only; produces the white-labeled template skeleton `portfolio-init` writes into.
- `portfolio-verify-clean` — runs after the above to confirm no `[PLACEHOLDER]` strings leaked through.

These downstream skills currently live in `dev/portfolio-skills-workshop/skills-in-progress/` and aren't yet bundled into this plugin. Once they stabilize, add them as siblings under `plugins/portfolio-onboard/skills/` (or split into a separate `portfolio-build` plugin).
