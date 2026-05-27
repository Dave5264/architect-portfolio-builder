# How to publish this plugin to GitHub

The plugin repo is built and ready at `C:\Users\daveo\dev\architect-portfolio-builder\`. Two steps to publish: create the empty repo on GitHub, then push.

## 1. Create the empty repo on GitHub (web UI, 30 seconds)

Open https://github.com/new in your browser and use these values:

| Field | Value |
|-------|-------|
| Owner | `dave5264` |
| Repository name | `architect-portfolio-builder` |
| Description | `A Claude Code plugin that builds a static portfolio website for licensed architects — driven by a local HTML onboarding wizard.` |
| Visibility | **Public** |
| Initialize this repository with | **leave all three checkboxes unchecked** (no README, no .gitignore, no LICENSE — we already have them locally) |

Click **Create repository**. You'll land on the empty-repo page with instructions for pushing an existing repository.

## 2. Push the local repo (PowerShell, ~30 seconds)

Open PowerShell or Windows Terminal and run:

```powershell
cd C:\Users\daveo\dev\architect-portfolio-builder

git init
git config user.email "doblack@gmail.com"
git config user.name "Dave O'Black"
git add .
git status

# Review what's about to be committed (should be ~360 files, ~3.5 MB).
# If anything looks wrong, fix and re-run `git add . && git status`.

git commit -m "Initial release v1.0.0"
git branch -M main
git remote add origin https://github.com/dave5264/architect-portfolio-builder.git
git push -u origin main
```

If git prompts for credentials, use your GitHub username and a personal access token (https://github.com/settings/tokens) — GitHub no longer accepts passwords for HTTPS pushes. If you've used `gh auth login` before, you can replace the manual prompt with `gh auth setup-git` ahead of time.

## 3. Verify it landed

Open https://github.com/dave5264/architect-portfolio-builder — you should see the README rendered. Confirm the file count matches local (`git ls-files | wc -l` should match what you see on GitHub).

## 4. Test the install from a fresh Claude Code

In a NEW Claude Code session (any folder):

```
/plugin marketplace add https://github.com/dave5264/architect-portfolio-builder
/plugin install architect-portfolio-builder@architect-portfolio-builder
/plugin list
```

You should see `architect-portfolio-builder` listed. Then try `/skill list` — the four `portfolio-*` skills should appear.

## 5. Optional: tag the release

```powershell
git tag -a v1.0.0 -m "Initial release"
git push origin v1.0.0
```

GitHub will surface the tag under the "Releases" sidebar and let you write release notes. Paste in `CHANGELOG.md`'s `[1.0.0]` section.

## Troubleshooting

- **`git push` rejected with "remote contains work"** — you initialized the GitHub repo with a README. Delete the repo, re-create it with all three checkboxes UNCHECKED.
- **`git remote add origin` fails with "remote origin already exists"** — `git remote set-url origin https://github.com/dave5264/architect-portfolio-builder.git` instead.
- **`/plugin marketplace add` fails** — make sure the repo is public, and that `https://raw.githubusercontent.com/dave5264/architect-portfolio-builder/main/.claude-plugin/marketplace.json` resolves in your browser.
- **`/plugin install` says "skill not found"** — wait a minute and run `/plugin marketplace update` first; GitHub raw content caches for a short window.

## After the push

The repo is live and installable. To ship a fix later: edit, bump the version in `marketplace.json` and `plugin.json` and `CHANGELOG.md`, commit, push, tag. Users run `/plugin marketplace update` then `/plugin upgrade architect-portfolio-builder` to get the new version.
