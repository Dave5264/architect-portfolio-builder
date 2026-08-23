---
description: Open the architect-portfolio onboarding wizard in your browser.
---

The user has invoked the `/portfolio-onboard` command. Follow the workflow in the `portfolio-onboard` skill (skills/portfolio-onboard/SKILL.md):

1. Ask the user where to save their portfolio answers (default: `./portfolio-answers/`).
2. Copy `${CLAUDE_PLUGIN_ROOT}/static/onboarding.html` to that folder.
3. Open the file in the user's browser using the OS-appropriate command (`start` on Windows, `open` on macOS, `xdg-open` on Linux).
4. Tell the user what to expect: ~30 minutes, auto-saves to localStorage, "Write to folder" or "Download as zip" at the end, then return with the answers folder.
5. Stop and wait for the user to return.
