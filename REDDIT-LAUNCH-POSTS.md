# Reddit launch playbook — architect-portfolio-builder

## TL;DR — where to post, in what order

| # | Subreddit | Subscribers | Why post here | When to post |
|---|-----------|-------------|----------------|--------------|
| 1 | [r/ClaudeAI](https://reddit.com/r/ClaudeAI) | ~250k | Engaged Claude user base, plugins are a hot topic, "I built X with Claude" posts do well. Friendly to demos. | Tue/Wed/Thu, 9–11am ET |
| 2 | [r/ClaudeCode](https://reddit.com/r/ClaudeCode) | ~25k | Smaller but laser-targeted — plugin authors, slash-command tinkerers, MCP builders. Best place to surface technical patterns. | Tue/Wed/Thu, 9–11am ET |
| 3 | [r/ArchitectureStudent](https://reddit.com/r/ArchitectureStudent) | ~85k | The "first portfolio" pain point is acute. Students share resources liberally. | Sun evening or Mon morning |
| 4 | [r/Architects](https://reddit.com/r/Architects) | ~45k | Practicing architects — your primary buyer. Tighter community, lower volume but high signal. | Weekday morning |
| 5 | [r/SideProject](https://reddit.com/r/SideProject) | ~190k | Self-promo is the *purpose* of the sub. Builders love seeing what other builders shipped. | Any weekday |
| 6 | [r/selfhosted](https://reddit.com/r/selfhosted) | ~470k | "Runs entirely locally, no SaaS, no telemetry" is a self-hosted ethos win. | Sun/Mon |

**Skip:**
- **r/architecture** — strict no-self-promotion rule. Mods will remove and may shadowban.
- **r/webdev** — saturated with "I built a thing" posts; would get buried unless you have a hook.
- **r/LocalLLaMA** — wrong vibe (local LLMs, not local *tools that use a remote LLM*).
- **r/SaaS** — your plugin isn't SaaS; you'll get derisive comments.

## Posting etiquette (read before you post anywhere)

1. **Don't crosspost the same post to multiple subs in a 24-hour window.** Reddit's anti-spam systems and individual subs' mods flag this. Space out at least a day between posts, and rewrite each one substantively.
2. **Read each sub's pinned rules first.** Some require flair, some have "showcase" megathreads, some require you to wait until your account has karma in that sub.
3. **Reply to every comment in the first 6 hours.** This is where the algorithm rewards you. Even a "thanks!" beats silence.
4. **Don't link the GitHub URL in the title.** Most subs allow it in the body; titles are for the hook. The post body should have the URL near the top so readers don't hunt.
5. **No "Show HN" / "Show Reddit" style titles.** They read as lazy. Lead with the value proposition or a clear noun phrase.
6. **One screenshot of the rendered output goes a long way.** Reddit posts with an image get 2-3× more engagement than text-only. If you can post a screenshot of the wizard + a rendered portfolio side by side, do it. Imgur is the standard image host.
7. **Don't drop and run.** Reddit punishes posters who don't engage. Plan to spend ~30 minutes in the comments after posting.

---

## Post 1 — r/ClaudeAI

**Suggested title:**
> I built a Claude Code plugin that turns 20 questions in a browser into a working portfolio website (for architects)

**Body:**

```
I'm an architect who's spent the last few months building a Claude Code plugin
that handles the whole "I need a portfolio site but I don't want to learn HTML
or pay for Squarespace" problem for my profession.

The flow:

1. Open a single-file HTML wizard locally. Answer 20-ish questions about your
   credentials, firms, projects, and which "third pillar" your practice
   emphasizes (community, sustainability, preservation, tech, craft, etc).
2. The wizard writes a folder of structured files — identity.json, bio.md,
   pillar.md, one .md per project — plus an IMAGES.md reference card.
3. Hand the folder to Claude. Four skills (portfolio-init,
   portfolio-build-third-pillar, portfolio-add-project, portfolio-verify-clean)
   run in sequence and produce a static HTML/PHP site. The verifier checks
   for PII leaks, 37 production rules, and unfilled placeholders.

A few things I learned along the way:

- Two-grammar placeholders (`[BRACKETED]` vs `{{DOUBLE_BRACE}}`) created an
  integration nightmare during the first end-to-end test. Unifying on one
  grammar was the single biggest cleanup.
- The verifier had to grow a "skip its own report files" pass before it stopped
  triggering on the literal `[BRACKETED]` strings inside `verify-report.md`.
- Architect-specific lint rules turned out to be non-negotiable: the chain
  refuses to render "designed by" on pre-licensure projects (legal hazard),
  and metric strips can't repeat numbers (visually broken).
- Claude Design generated the entire onboarding wizard from a written brief,
  in one shot. The 3 bugs I found on testing were all schema-edge cases, not
  structural — feedback loop was minutes.

Source + install instructions:
https://github.com/dave5264/architect-portfolio-builder

```
/plugin marketplace add https://github.com/dave5264/architect-portfolio-builder
/plugin install architect-portfolio-builder@architect-portfolio-builder
```

Happy to talk about the build, the architecture decisions, the skill API,
or the failures (there were many). What I'd most want feedback on: whether
the wizard's question order makes sense to non-architects.
```

**Why this works:** technical audience, leads with the architecture, surfaces the lessons (which is what r/ClaudeAI rewards), explicit ask for feedback. Code blocks render well there.

---

## Post 2 — r/ClaudeCode

**Suggested title:**
> Shipped a 4-skill Claude Code plugin (with a static template + a generated HTML wizard) — happy to share what worked and what didn't

**Body:**

```
Just published my first real Claude Code plugin and wanted to share the
architecture decisions for anyone else building multi-skill plugins.

It's a portfolio-site builder for licensed architects. End user opens a
local HTML wizard, answers questions, then asks Claude to build a static
site from the answers. The plugin bundles 4 skills + a sanitized HTML
template (~326 files) + the wizard, all under one marketplace entry.

Repo: github.com/dave5264/architect-portfolio-builder

The structure that ended up working:

```
architect-portfolio-builder/
├── .claude-plugin/
│   └── marketplace.json
├── plugins/
│   └── architect-portfolio-builder/
│       ├── .claude-plugin/
│       │   └── plugin.json
│       ├── skills/
│       │   ├── portfolio-init/         (SKILL.md + scripts/init.py + references/)
│       │   ├── portfolio-build-third-pillar/
│       │   ├── portfolio-add-project/
│       │   └── portfolio-verify-clean/
│       └── static/
│           ├── template/               (the ~326-file site template)
│           └── onboarding.html         (the 3,074-line wizard)
├── README.md
├── LICENSE
├── CHANGELOG.md
└── .gitignore
```

A few patterns worth stealing:

**1. Skills communicate via a JSON file at the project root.**
The chain has four skills that run in sequence (init -> pillar -> add-project
-> verify), and each one needs context from the ones before it. Rather than
passing state via CLI args (brittle) or env vars (invisible), every skill
writes/reads a `.portfolio-state.json` at the target root. init writes
identity + palette, build-third-pillar adds the chosen pillar slug,
add-project consumes those when rewriting nav. The chain stays stateless
except for that one file.

**2. Static assets live in `static/` and skills locate them via `${CLAUDE_PLUGIN_ROOT}`.**
The plugin ships 326 template files and a 3,074-line wizard. Both live
in `plugins/<name>/static/`. Skills don't reference them directly with
hardcoded paths — they resolve at runtime via `${CLAUDE_PLUGIN_ROOT}` so
the install location doesn't matter.

**3. The verifier had to learn to skip its own outputs.**
My third pass (unreplaced-placeholder check) kept flagging `[BRACKETED]`
strings inside `verify-report.md` — its own previous output. Fix was a
file-exclusion list that skips `*-report.{txt,md}`, `*.bak`, `*.OLD*`, and
`_template-*` files. Plus a pre-scan that strips HTML/PHP comments so the
template docstring "use [BRACKETED] grammar" comment doesn't trigger.

**4. Hardcoded dev paths are death.**
My first cut had `Path("C:/Users/daveo/dev/portfolio-site")` in three
skills as a "don't write here" safety check. Replaced all of them with
`PORTFOLIO_PROTECTED_PATHS` env var so the safety stays opt-in for users
without leaking my username into the artifact.

**5. The onboarding wizard was generated by Claude Design from a written brief.**
That was the wild part. I wrote a markdown spec describing the 20 wizard
steps, the JSON output schema, and the visual style. Claude Design produced
a 3,074-line single-file HTML wizard in one shot. Three small bugs on
first end-to-end test (YAML array comma-splitting, empty credits block
for academic projects, photographer-license fallback). Fixed via a
revisions doc back to Claude Design. Feedback loop was minutes.

Things that bit me:

- **Two placeholder grammars are one too many.** I started with `[BRACKETED]`
  for chrome and `{{DOUBLE_BRACE}}` for body content. They never collided
  until they did — at integration time. Unifying on `[BRACKETED]` was the
  single biggest cleanup of the project.
- **The skill template should ship inside the plugin, not just inside the
  skill.** My initial plan had add-project's project-page template at
  `plugins/.../skills/portfolio-add-project/references/example-templates/_template-project-page.html`
  as a fallback, and the same template inside `static/template/projects/`
  as the primary. Drift between the two caused a one-day bug hunt. Now
  the skill always reads from `static/template/` and the references
  fallback is for test fixtures only.
- **Test the chain end-to-end before declaring victory on individual skills.**
  Each skill passed its unit tests. The first end-to-end run surfaced 9
  integration bugs (grammar mismatch, missing chrome substitution, broken
  pillar nav, null-field validation too strict, etc). Cheap and good
  signal but you have to actually do it.

What I'd love feedback on:

1. The marketplace.json schema is still research-preview. I followed
   the spec at code.claude.com but the schema URL is aspirational —
   has anyone actually validated against the published JSON schema?
2. `${CLAUDE_PLUGIN_ROOT}` is documented but not heavily exemplified.
   Anyone else bundling large static assets? How are you handling
   versioning of bundled files vs the plugin itself?
3. The plugin produces a fully self-contained static site as its
   output. Should that output itself be a plugin (so the user can
   re-invoke skills to modify it later)? Or is it cleaner to keep it
   as plain files and document the modification workflow?

MIT, free, runs locally. Install:

```
/plugin marketplace add https://github.com/dave5264/architect-portfolio-builder
/plugin install architect-portfolio-builder@architect-portfolio-builder
```

Happy to talk about any of the above.
```

**Why this works:** r/ClaudeCode is small but the audience is precisely "people who would learn from your plugin architecture." Lead with the directory layout, share the patterns that generalize, end with technical asks that invite peers to weigh in. Don't try to sell architects — sell *to plugin builders*.

---

## Post 3 — r/ArchitectureStudent

**Suggested title:**
> Made a free open-source portfolio website builder specifically for architects (no Squarespace, no Wix, runs locally)

**Body:**

```
I made this because I was tired of the architect-portfolio problem:

- Squarespace and Wix templates make you look like a wedding planner.
- A custom site costs $3-8k and takes weeks.
- Hand-coding it means you stop applying to jobs while you learn CSS.
- And nothing on the market handles licensure-aware language, photographer
  credits, or the "I have 4 unbuilt thesis projects and 1 firm project"
  problem that starting architects all have.

So I made a free, open-source tool that handles all of it.

How it works:
1. Open the wizard (one HTML file) in your browser. Answer questions about
   your work — license status, firms timeline, project list, archetype
   (community? sustainability? preservation? craft?). No account required;
   nothing leaves your computer.
2. The wizard writes your answers to a folder.
3. Hand the folder to Claude (free if you've used Claude.ai before; install
   the Claude Code CLI or the Claude desktop app). Claude runs four small
   scripts that generate a complete static portfolio site.
4. Drop your project photos in. Host it on GitHub Pages (free) or any
   shared host that supports PHP for ~$5/month.

What's tailored for architects specifically:
- Handles the academic-vs-built-vs-competition project distinction
- Refuses to render "I designed" on pre-licensure projects (legal hazard)
- Photographer-credit + image-license tracking per image
- Volume-aware layout (3 projects vs 30 vs 100 each get a different page
  structure — your work doesn't get padded with whitespace if you don't
  have 30 projects yet)
- Architect-specific lint rules (37 of them) check the result before you
  publish

GitHub: https://github.com/dave5264/architect-portfolio-builder

Everything runs locally. No accounts, no SaaS, no telemetry, MIT licensed.

If you're about to put a portfolio together for grad school applications
or for an internship hunt, this might save you a week. Happy to help debug
if you try it — drop questions in the comments.
```

**Why this works:** plain language, leads with the pain (Squarespace = wedding planner — they'll laugh, then nod), uses "free + open source" as the lede (students care), explicit price comparison, gives them a reason to act (grad school / internship hunt).

---

## Post 3 — r/Architects

**Suggested title:**
> Built a portfolio-site builder for licensed architects — open-source, runs locally, handles licensure-aware language

**Body:**

```
Quick share for anyone here who's been putting off rebuilding their portfolio
site or who has a partner asking for one.

I'm an architect. Got frustrated with the "Squarespace template won't make
a portfolio look like architecture, but a custom site is $5k and 6 weeks of
your time" gap. Spent some time building a Claude Code plugin that closes it.

The result: github.com/dave5264/architect-portfolio-builder

Workflow:
1. Open one HTML file locally. Walk through ~20 questions about your
   credentials, firms timeline, practice areas, projects, and which
   archetype best fits your practice (one of 9: technology, community,
   sustainability, preservation, research, craft, service, general
   practice, or custom).
2. The wizard saves your answers as structured files (JSON + Markdown).
3. Hand the folder to Claude. Four skills generate the site:
   portfolio-init, portfolio-build-third-pillar, portfolio-add-project,
   portfolio-verify-clean. Each one is small, focused, and idempotent.
4. Drop in your photos. Deploy.

What I cared about that you might too:
- Pre-licensure / firm-license / own-license language is enforced
  automatically. The verifier flags "designed" on a pre-license project.
- Project frontmatter has full architect-specific metadata: typology,
  square footage (gsf/nsf/total), units, beds, project_type (built /
  unbuilt / academic / competition / research), licensure_context,
  contribution role, certifications, awards, publications.
- Volume-aware layout — Starting (3-6 projects) gets a flat grid;
  Mid (7-15) gets a featured carousel; Established (16-30) gets a
  selected-work strip; Deep (30+) gets curated strips.
- Photographer credit + license tracking per image (portfolio-only,
  public-release, unrestricted, varies-by-project).
- The verifier runs 37 production rules drawn from running my own
  portfolio site for years. Things like "metric strip can't repeat
  numbers", "no inline emphasis in .prose blocks", "every image needs
  a credit", "page slug must match its image folder."

Free, open-source (MIT), runs entirely on your machine. Requires Claude
Code or the Claude desktop app — both have free tiers usable for this.

Will reply to questions in the comments. If you try it on your own
practice and something breaks for an archetype I missed, file an issue
on the repo and I'll add it.
```

**Why this works:** speaks to practicing architects in their language (sqft units beds, licensure contexts, contribution roles). Acknowledges the partner-asking-for-one situation (which is real and common). Shows you understand the domain.

---

## Post 4 — r/SideProject

**Suggested title:**
> I built a portfolio website builder for a profession I'm part of (architects) — 5 month build, just published

**Body:**

```
Just shipped this after about five months of evenings and weekends:

architect-portfolio-builder — a Claude Code plugin that builds a static
portfolio website for licensed architects, driven by a local HTML
onboarding wizard. Open source, MIT, no telemetry, runs locally.

https://github.com/dave5264/architect-portfolio-builder

Stack:
- Single-file HTML wizard (vanilla JS, no build, no framework) for the
  user-facing onboarding. 20 steps. Saves progress to localStorage. Writes
  output via either File System Access API (Chromium) or ZIP download
  (Firefox/Safari).
- Four Python scripts wrapped as Claude Code "skills" do the actual site
  generation. They communicate via a tiny `.portfolio-state.json` file
  at the project root so they stay stateless.
- A sanitized static HTML/PHP template (~326 files, no JS framework, no
  bundler, no transpiler). Eight palette CSS files, nine archetype
  templates.
- A verifier that runs three passes (PII grep, 37 production rules,
  unreplaced placeholder check) before you ship.

The unusual bits:
- The onboarding wizard itself was *generated by Claude Design* from a
  written brief. About 3,000 lines of HTML+JS. One shot, three small bugs
  on first test. That feedback loop is wild.
- The four skills are intentionally small and idempotent. Each one does
  one thing. They compose because they share state via a JSON file.
- The verifier refused to ship until I added an "exclude its own reports"
  pass — it kept flagging `[BRACKETED]` strings inside the verify report
  it had just written.

Build lessons (most useful if you're building Claude Code plugins):
- Two placeholder grammars are one too many. Pick one.
- Skill outputs are someone else's inputs. Test the chain end-to-end
  before declaring victory on any individual skill.
- The "research preview" frame is your friend — it sets expectations
  honestly.

Curious for feedback on: marketplace.json layout (I followed the official
spec but it's still research preview), and whether the wizard's question
order makes sense to people outside the profession.
```

**Why this works:** r/SideProject loves the build story. Showing the stack, the unusual decisions, the lessons, and a specific ask for feedback hits the format.

---

## Post 5 — r/selfhosted

**Suggested title:**
> Architect portfolio-site builder that runs entirely locally — no SaaS, no telemetry, no accounts (open source)

**Body:**

```
I made an open-source portfolio-site builder targeted at architects (the
building kind, not the software kind) that runs entirely on your machine.

Posting here because the "everything runs locally" stance is rare in this
category — most portfolio builders are SaaS-only or hosted-only, and the
ones that aren't usually want telemetry.

What's local:
- The 20-question onboarding wizard is a single HTML file. Opens with
  file:// or python -m http.server. Saves to localStorage between
  sessions. Writes output files via the File System Access API (no
  upload).
- The four site-generation scripts (Python) run on your machine. The
  only LLM call happens through Claude Code, which you also run locally
  (it calls Anthropic's API for the model but nothing else leaves your
  box).
- The site itself is static HTML/PHP. Host it on GitHub Pages, Cloudflare
  Pages, Netlify, or any shared host with PHP support (~$5/mo) if you
  want the optional recruiter-gating layer.
- No accounts. No sign-up. No subscriptions.

Repo: github.com/dave5264/architect-portfolio-builder

Install (assuming you have Claude Code):
```
/plugin marketplace add https://github.com/dave5264/architect-portfolio-builder
/plugin install architect-portfolio-builder@architect-portfolio-builder
```

MIT license. Built for architects but the underlying scaffolding (sanitized
HTML/PHP template + Python skills + verifier) generalizes — happy to point
to specific files if anyone wants to fork it for a different profession.
```

**Why this works:** r/selfhosted's audience cares about the locality story. Lead with it. The "no accounts no sign-up no subscriptions" line and the explicit "what's local" enumeration are the post's whole reason to exist there.

---

## Crossover/optional plays

- **Twitter/X:** if you have a small following, the launch tweet is "I just shipped X — link" with a screenshot of the wizard + the rendered site side by side. Reply with the install snippet in a follow-up tweet.
- **Hacker News:** would do well in Show HN. Title format: `Show HN: architect-portfolio-builder – Local-first portfolio builder for architects`. Body should mirror the r/SideProject post but more terse. Tuesday morning ET is the sweet spot.
- **LinkedIn:** if you have architects in your network, a single post with the same content as the r/Architects post will probably outperform Reddit because of network effects within your profession.

## After the launch

Set a calendar reminder to:
- Check the GitHub issues tab once a day for the first week
- Reply to every comment within 24 hours for the first 72 hours
- Note which subreddit drove the most traffic (compare star counts before / 6h / 24h / 72h)
- Write down which question got asked most often — that's your next FAQ entry, your next README addition, or your next feature

If a post does unexpectedly well, save the title format and post that hook to one of the subs you haven't hit yet a week later.
