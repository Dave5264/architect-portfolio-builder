# architect-portfolio-builder

> A Claude Code plugin that builds a static portfolio website for licensed architects — driven by a local HTML onboarding wizard.

## Who it's for

Licensed architects (or pre-licensure designers) who want a serious portfolio site without learning a CMS, paying for a SaaS, hiring a developer, or hand-editing HTML. If you can answer 21 questions in a browser, the plugin does the rest.

## What it is

A complete portfolio-website pipeline packaged as a Claude Code plugin. Open the bundled HTML wizard in your browser, answer a guided set of questions about your practice, then let Claude run a chain of four skills to populate, differentiate, and verify a production-ready static site. No accounts, no SaaS, no design decisions — just answer questions and review the result.

## How it works

1. **Open the wizard** (`static/onboarding.html`) in any modern browser. Answer the 21 questions and write the resulting files (`identity.json`, `bio.md`, `pillar.md`, one `*.md` per project, plus a `README.md` + `IMAGES.md` reference) to a folder of your choice.
2. **Hand the folder to Claude** — in Cowork mode, drag the folder in and say "build my portfolio." In Claude Code CLI, run `claude "build my portfolio from <folder>"`. Either way, Claude invokes the four skills in order: `portfolio-init` → `portfolio-build-third-pillar` → `portfolio-add-project` (once per project) → `portfolio-verify-clean`.
3. **Add images, review, deploy** — drop project photos into `images/projects/<slug>/` using the filenames you typed in the wizard. The verifier flags PII leaks, broken placeholders, and 37 production-rule violations. Once clean, host on GitHub Pages, Netlify, Cloudflare Pages, or any PHP-capable host (for optional recruiter gating).

## Install

```
/plugin marketplace add https://github.com/dave5264/architect-portfolio-builder
/plugin install architect-portfolio-builder@architect-portfolio-builder
```

## Quick start

1. **Find the bundled template.** After install, it lives at `${CLAUDE_PLUGIN_ROOT}/static/template/` (Claude resolves this for you). You can also grab it directly from this repo under `plugins/architect-portfolio-builder/static/template/`. Copy it to a working folder, e.g. `~/my-portfolio/`.
2. **Open the wizard.** `plugins/architect-portfolio-builder/static/onboarding.html` — double-click it in your file manager. Work through every step. The wizard saves your progress in browser localStorage, so you can close the tab and come back later.
3. **Save your answers.** At the end, the wizard either writes the files directly into a folder you pick (Chrome / Edge) or downloads a zip you unpack (Firefox / Safari). Put the answer files alongside the template, or in a sibling folder — Claude reads them either way.
4. **Ask Claude to build it.** In Cowork: drag the folder into the conversation, then type "build my portfolio." In CLI: `cd ~/my-portfolio && claude "build my portfolio from this folder"`. Claude invokes the four skills end-to-end.
5. **Add your images.** The wizard's `IMAGES.md` reference card explains the folder shape and naming conventions. Drop in your photos any time; the site renders placeholders where photos are missing.
6. **Verify and ship.** Run `portfolio-verify-clean` against your folder. Fix any FAILs it reports (most architects see two warnings about the map and gating that are intentional). Then host the folder anywhere.

## What's in the box

- **portfolio-init** — writes identity, palette, and volume-tier layout into a fresh template.
- **portfolio-build-third-pillar** — generates the differentiator page from one of nine archetypes.
- **portfolio-add-project** — adds a single project (detail page + index card) from a markdown brief.
- **portfolio-verify-clean** — three-pass safety net: PII grep, 37-rule lint, placeholder check.
- **static/template/** — sanitized ~326-file static portfolio template with eight palette options.
- **static/onboarding.html** — single-file local HTML wizard that produces all the inputs the skills consume.

## Requirements

- Claude Code (or Cowork) — to invoke the skills.
- Python 3.8+ — the skills shell out to small Python scripts for safe file edits.
- A modern browser — for the onboarding wizard.

## Customizing after build

The template is plain HTML/CSS/JS. Every architect-specific value lives in clearly-named blocks; every palette token lives in `css/palette.css`. Edit by hand, re-run `portfolio-add-project` for new work, or invoke `portfolio-verify-clean` any time you want a sanity check before publishing.

For visual fine-tuning (typography, spacing, color refinement), the rendered site is ready to hand to Claude Design — open the built folder there and iterate via voice / sliders / inline comments. Requires a Claude Pro, Max, Team, or Enterprise subscription.

## Privacy & data

Everything runs locally. The wizard is one HTML file with no telemetry, no network calls except an optional CDN fetch for the zip-download fallback (Firefox / Safari only — Chromium browsers use the local file-system API). The skills run on your machine. No portfolio data leaves your computer unless you push it to GitHub yourself.

## Troubleshooting

- **Wizard's "Choose folder and write" button is grayed out** — your browser is Firefox or Safari, which don't support the in-place folder picker. Use the "Download answers.zip" path instead.
- **`portfolio-init` warns about missing `init-block:featured-carousel`** — cosmetic; the starting-tier layout doesn't need the carousel anyway.
- **`portfolio-verify-clean` flags `skills.php` as unfilled** — known limitation when running inside a sandboxed shell that can't delete the legacy skills page. Delete `skills.php` by hand and re-run; it'll go quiet.
- **`portfolio-verify-clean` flags 2 placeholders in `images/graphics/us-map.svg`** — the project-locations map skill isn't built yet; the SVG stays generic. Ignore these warnings or delete the file.

## Status

Research preview. Built and tested end-to-end against four synthetic architects spanning all four volume tiers and seven of the nine archetypes, plus one real-world portfolio. Contributions, bug reports, and archetype suggestions welcome via GitHub issues.

## Roadmap

- `portfolio-add-image` — drop in a photo, get EXIF stripped + alt text suggested.
- `portfolio-generate-map` — fill the bundled US/world SVG with project pins from a city list.
- `portfolio-generate-cv` — produce a one-page PDF resume from `identity.json`.
- `portfolio-add-gating` — wire the optional PHP recruiter-access layer.
- `portfolio-restyle` — re-pick the palette without rebuilding.
- `portfolio-restructure` — re-evaluate volume tier when your project count crosses a threshold.

## License

MIT — see [LICENSE](./LICENSE).
