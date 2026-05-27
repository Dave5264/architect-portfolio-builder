"""
portfolio-verify-clean — three-pass verifier.

Pass 1: PII grep against the sanitization patterns file.       Severity: FAIL on match.
Pass 2: Rule lint against the 37 production rules.             Severity: per-rule (fail/warn/info).
Pass 3: Unreplaced [ALL_CAPS] placeholder check.               Severity: FAIL on match.

Usage:
    python verify.py --target <PATH> [--patterns <FILE>]

Writes <PATH>/verify-report.md and exits 0 (no fails) or 1 (one or more fails).
Warnings and info-only items never affect the exit code but are surfaced in the report.

EXCLUSION POLICY
-----------------
The verifier intentionally skips several classes of files for all three passes
because matches in them are noise, not real defects:

  * Skill-chain reports (init-report.txt, pillar-report.txt, add-project-report.txt,
    verify-report.md and any other *-report.{txt,md}). These echo placeholders by
    design (the report lists which substitutions ran).
  * Backup files (*.bak) and OLD copies (*.OLD*). Init backs up legacy files and
    they should not be re-scanned as live content.
  * Template files prefixed with `_template-` (e.g. _template-card.html) - these
    are reference templates by convention and ship with intentional [PLACEHOLDER]
    tokens that downstream skills (add-project) fill in per-card.
  * Anything under `_archetypes/` - the third-pillar archetype templates that
    build-third-pillar substitutes from.

Pass 2 rules whose semantic checks are nonsensical against _template-* files
(rule 18 architect_of_record_stated, rule 22 page_slug_matches_image_folder,
rule 29 html_closes_cleanly, rule 37 unique_title_and_description) skip those
files explicitly inside their check functions.

Pass 3 also strips HTML comments (<!-- ... -->) and PHP comments (// ..., /* ... */,
# ...) before searching for [PLACEHOLDER] tokens so that documentation-only
comments don't trigger spurious matches.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

# Make the sibling 'references' dir importable regardless of where verify.py is run from.
_HERE = Path(__file__).resolve().parent
_SKILL_ROOT = _HERE.parent
sys.path.insert(0, str(_SKILL_ROOT / "references"))

import rules as rules_module  # noqa: E402


# --------------------------------------------------------------------------
# File-type helpers
# --------------------------------------------------------------------------

BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".tiff",
    ".pdf", ".zip", ".gz", ".tar", ".7z", ".rar",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".ogg",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".sqlite", ".db", ".so", ".dll", ".exe",
    ".pyc",
}

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".idea", ".vscode",
             "_archetypes"}

# Files that should be skipped during PII grep (Pass 1) and placeholder check
# (Pass 3). See module docstring for the rationale.
#
# - Reports (these list placeholders by design).
# - Backups and OLDs (init writes _old-*.bak files; not live content).
# - Reference templates prefixed `_template-` (intentional placeholders, used as
#   the source for add-project rendering).
_REPORT_NAME_PAT = re.compile(r".*-report\.(?:txt|md)$", re.IGNORECASE)
_BAK_NAME_PAT = re.compile(r".*\.bak$", re.IGNORECASE)
_OLD_NAME_PAT = re.compile(r".*\.OLD.*", re.IGNORECASE)
_UNDERSCORE_TEMPLATE_PAT = re.compile(r"^_template-.*\.(?:html|php|htm)$", re.IGNORECASE)


def _is_excluded_file(path: Path) -> bool:
    """Return True when the file should be skipped by every pass."""
    name = path.name
    if _REPORT_NAME_PAT.match(name):
        return True
    if _BAK_NAME_PAT.match(name):
        return True
    if _OLD_NAME_PAT.match(name):
        return True
    if _UNDERSCORE_TEMPLATE_PAT.match(name):
        return True
    if name == "verify-report.md":
        return True
    if name == "_sanitization-patterns.txt":
        return True
    # _archetypes/ is excluded via SKIP_DIRS.
    return False


def _is_text_file(path: Path) -> bool:
    if path.suffix.lower() in BINARY_EXTS:
        return False
    try:
        with path.open("rb") as fh:
            chunk = fh.read(2048)
    except OSError:
        return False
    # NUL byte usually means binary.
    return b"\x00" not in chunk


def _walk_text_files(root: Path):
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if _is_text_file(p):
            yield p


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------
# Pass 1 - PII grep
# --------------------------------------------------------------------------

def load_patterns(patterns_file: Path) -> list[str]:
    pats: list[str] = []
    for raw in patterns_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            continue
        pats.append(line)
    return pats


def run_pii_grep(target: Path, patterns_file: Path) -> list[dict]:
    """
    Returns a list of findings, each:
        {"file": <rel-path>, "line": <int>, "pattern": <str>, "matched": <str>}
    """
    findings: list[dict] = []
    patterns = load_patterns(patterns_file)
    if not patterns:
        return findings

    # Compile patterns case-insensitively. For patterns that begin and end
    # with an alphanumeric character, anchor with a strict boundary that also
    # treats '-' as a separator - this matches the sanitizer's behaviour and
    # avoids common-word false positives (e.g. 'Aria' being flagged inside
    # 'aria-label' or a short surname inside a compound).
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for pat in patterns:
        try:
            body = re.escape(pat)
            if pat and pat[0].isalnum() and pat[-1].isalnum():
                body = r"(?<![\w-])" + body + r"(?![\w-])"
            compiled.append((pat, re.compile(body, re.IGNORECASE)))
        except re.error:
            continue

    # The patterns file itself, if it lives in the target tree, must be skipped.
    patterns_file_resolved = patterns_file.resolve()

    for path in _walk_text_files(target):
        if path.resolve() == patterns_file_resolved:
            continue
        if _is_excluded_file(path):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for pat, rx in compiled:
                m = rx.search(line)
                if m:
                    findings.append({
                        "file": _rel(path, target),
                        "line": lineno,
                        "pattern": pat,
                        "matched": m.group(0),
                    })
    return findings


# --------------------------------------------------------------------------
# Pass 2 - Rule lint
# --------------------------------------------------------------------------

def run_rule_lint(target: Path) -> list[dict]:
    """
    Returns a list of per-rule results:
        {"id", "name", "category", "severity", "passed", "locations", "manual": bool, "manual_reason"}
    """
    results: list[dict] = []
    for rule in rules_module.RULES:
        entry = {
            "id": rule["id"],
            "name": rule["name"],
            "category": rule["category"],
            "severity": rule["severity"],
            "passed": True,
            "locations": [],
            "manual": rule.get("fn") is None,
            "manual_reason": rule.get("manual_reason", ""),
        }
        fn = rule.get("fn")
        if fn is None:
            results.append(entry)
            continue
        try:
            passed, locations = fn(target)
        except Exception as exc:  # noqa: BLE001
            entry["passed"] = False
            entry["locations"] = [f"<rule raised {type(exc).__name__}: {exc}>"]
            results.append(entry)
            continue
        entry["passed"] = passed
        entry["locations"] = locations
        results.append(entry)
    return results


# --------------------------------------------------------------------------
# Pass 3 - Unreplaced placeholder check
# --------------------------------------------------------------------------

PLACEHOLDER_RX = re.compile(r"\[[A-Z][A-Z0-9_]{2,}\]")

# A few literal tokens that may legitimately appear in code/markdown and
# should not be reported as placeholders. Keep this list small and obvious.
PLACEHOLDER_ALLOWLIST = {
    "[TODO]", "[FIXME]", "[NOTE]", "[WARNING]", "[INFO]", "[ERROR]",
    "[OK]", "[FAIL]", "[PASS]", "[YES]", "[NO]", "[X]", "[ ]",
}


# Multiline-aware comment patterns. HTML and CSS block comments can span
# multiple lines, so the DOTALL flag is required.
_HTML_COMMENT_RX = re.compile(r"<!--.*?-->", re.DOTALL)
_PHP_BLOCK_COMMENT_RX = re.compile(r"/\*.*?\*/", re.DOTALL)
_PHP_LINE_COMMENT_RX = re.compile(r"//[^\n]*")
_HASH_LINE_COMMENT_RX = re.compile(r"(?m)^\s*#[^\n]*")


def _strip_comments(text: str, suffix: str) -> str:
    """Return *text* with comment regions blanked out (replaced with newlines
    so line numbers are preserved). HTML/PHP/CSS comments are stripped; for
    pure code files (.php, .js, .css) we also strip // and /* */; only for
    shell-like files (no real suffix table to consult here) we strip leading
    '# ...'. The hash-comment rule is deliberately limited to lines that
    *start* with whitespace + '#' so we don't eat the '#' from '#ABCDEF'
    hex colors in CSS.

    Stripped regions are replaced with a same-length blob of spaces and
    newlines so that line numbers stay aligned with the original file.
    """
    def _blank(match: re.Match) -> str:
        # Preserve newlines inside the comment so line numbers don't shift.
        return re.sub(r"[^\n]", " ", match.group(0))

    suffix = suffix.lower()
    # HTML comments apply to .html/.htm/.php/.md (Markdown allows HTML
    # comments) and .svg.
    if suffix in (".html", ".htm", ".php", ".md", ".svg", ".xml"):
        text = _HTML_COMMENT_RX.sub(_blank, text)
    # PHP/JS/CSS-style block + line comments apply to .php, .js, .css.
    if suffix in (".php", ".js", ".css"):
        text = _PHP_BLOCK_COMMENT_RX.sub(_blank, text)
        text = _PHP_LINE_COMMENT_RX.sub(_blank, text)
    # Shell/python-style line comments apply to .php (PHP supports both
    # // and #) and .sh/.py, but not to plain .md or .txt (where '#' is a
    # heading marker, not a comment).
    if suffix in (".php", ".sh", ".py", ".yml", ".yaml"):
        text = _HASH_LINE_COMMENT_RX.sub(_blank, text)
    return text


def run_placeholder_check(target: Path) -> list[dict]:
    findings: list[dict] = []
    for path in _walk_text_files(target):
        if _is_excluded_file(path):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # Strip comments before searching so a documentation comment like
        # `<!-- Placeholders use [BRACKETED] grammar -->` does not falsely
        # trigger a placeholder finding. _strip_comments preserves line
        # numbers by replacing comment text with whitespace.
        text = _strip_comments(text, path.suffix)
        for lineno, line in enumerate(text.splitlines(), start=1):
            for m in PLACEHOLDER_RX.finditer(line):
                token = m.group(0)
                if token in PLACEHOLDER_ALLOWLIST:
                    continue
                findings.append({
                    "file": _rel(path, target),
                    "line": lineno,
                    "token": token,
                })
    return findings


# --------------------------------------------------------------------------
# Report rendering
# --------------------------------------------------------------------------

def render_report(
    target: Path,
    patterns_file: Path,
    pii: list[dict],
    rule_results: list[dict],
    placeholders: list[dict],
) -> str:
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    # Pass 2 buckets
    fail_rules = [r for r in rule_results if not r["passed"] and r["severity"] == "fail" and not r["manual"]]
    warn_rules = [r for r in rule_results if not r["passed"] and r["severity"] == "warn" and not r["manual"]]
    info_rules = [r for r in rule_results if not r["passed"] and r["severity"] == "info" and not r["manual"]]
    manual_rules = [r for r in rule_results if r["manual"]]

    total_fails = len(pii) + sum(1 for _ in fail_rules) + len(placeholders)
    overall = "CLEAN" if total_fails == 0 else "FAIL"

    lines: list[str] = []
    lines.append(f"# Verify report")
    lines.append("")
    lines.append(f"- **Target:** `{target}`")
    lines.append(f"- **Patterns file:** `{patterns_file}`")
    lines.append(f"- **Generated:** {now}")
    lines.append(f"- **Overall status:** **{overall}**")
    lines.append("")
    lines.append("## Top-line counts")
    lines.append("")
    lines.append(f"| Pass | What it checks | Severity | Count |")
    lines.append(f"|------|----------------|----------|-------|")
    lines.append(f"| 1 | PII grep matches | FAIL | {len(pii)} |")
    lines.append(f"| 2 | Rule lint failures | FAIL | {len(fail_rules)} |")
    lines.append(f"| 2 | Rule lint warnings | WARN | {len(warn_rules)} |")
    lines.append(f"| 2 | Rule lint info-only | INFO | {len(info_rules)} |")
    lines.append(f"| 2 | Rules needing manual review | INFO | {len(manual_rules)} |")
    lines.append(f"| 3 | Unreplaced [PLACEHOLDER] tokens | FAIL | {len(placeholders)} |")
    lines.append("")

    # ------------- Pass 1 -------------
    lines.append("## Pass 1 - PII grep")
    lines.append("")
    if not pii:
        lines.append("**No PII matches.**")
    else:
        lines.append(f"**{len(pii)} match(es) found. Every match is a FAIL.**")
        lines.append("")
        lines.append("| File | Line | Pattern | Matched text |")
        lines.append("|------|-----:|---------|--------------|")
        for hit in pii:
            file_ = hit["file"]
            ln = hit["line"]
            pat = hit["pattern"].replace("|", "\\|")
            mt = hit["matched"].replace("|", "\\|")
            lines.append(f"| `{file_}` | {ln} | `{pat}` | `{mt}` |")
    lines.append("")

    # ------------- Pass 2 -------------
    lines.append("## Pass 2 - Rule lint")
    lines.append("")
    lines.append(f"- Rules registered: {len(rule_results)}")
    lines.append(f"- Mechanically checked: {sum(1 for r in rule_results if not r['manual'])}")
    lines.append(f"- Manual-review only: {len(manual_rules)}")
    lines.append("")

    if fail_rules:
        lines.append("### Failures (severity: FAIL)")
        lines.append("")
        for r in fail_rules:
            lines.append(f"- **Rule {r['id']} - {r['name']}** ({r['category']})")
            for loc in r["locations"][:50]:
                lines.append(f"  - {loc}")
            if len(r["locations"]) > 50:
                lines.append(f"  - ... and {len(r['locations']) - 50} more")
        lines.append("")
    else:
        lines.append("### Failures (severity: FAIL)")
        lines.append("")
        lines.append("None.")
        lines.append("")

    if warn_rules:
        lines.append("### Warnings (severity: WARN)")
        lines.append("")
        for r in warn_rules:
            lines.append(f"- **Rule {r['id']} - {r['name']}** ({r['category']})")
            for loc in r["locations"][:25]:
                lines.append(f"  - {loc}")
            if len(r["locations"]) > 25:
                lines.append(f"  - ... and {len(r['locations']) - 25} more")
        lines.append("")
    else:
        lines.append("### Warnings (severity: WARN)")
        lines.append("")
        lines.append("None.")
        lines.append("")

    if info_rules:
        lines.append("### Info-only findings")
        lines.append("")
        for r in info_rules:
            lines.append(f"- **Rule {r['id']} - {r['name']}** ({r['category']})")
            for loc in r["locations"][:10]:
                lines.append(f"  - {loc}")
        lines.append("")

    if manual_rules:
        lines.append("### Manual review needed")
        lines.append("")
        lines.append("These rules are not mechanically checkable. A human must verify them.")
        lines.append("")
        for r in manual_rules:
            lines.append(
                f"- **Rule {r['id']} - {r['name']}** "
                f"(category: {r['category']}, severity: {r['severity']}) - "
                f"{r['manual_reason']}"
            )
        lines.append("")

    # ------------- Pass 3 -------------
    lines.append("## Pass 3 - Unreplaced [PLACEHOLDER] tokens")
    lines.append("")
    if not placeholders:
        lines.append("**No unreplaced placeholders.**")
    else:
        lines.append(f"**{len(placeholders)} token(s) found. Every token is a FAIL.**")
        lines.append("")
        lines.append("| File | Line | Token |")
        lines.append("|------|-----:|-------|")
        for hit in placeholders:
            lines.append(f"| `{hit['file']}` | {hit['line']} | `{hit['token']}` |")
    lines.append("")

    return "\n".join(lines)


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="portfolio-verify-clean")
    parser.add_argument("--target", required=True, type=Path,
                        help="folder to verify (absolute path)")
    parser.add_argument(
        "--patterns",
        type=Path,
        default=None,
        help="path to _sanitization-patterns.txt (defaults to workshop's copy if findable)",
    )
    parser.add_argument(
        "--report-name",
        default="verify-report.md",
        help="filename (relative to target) for the written report",
    )
    args = parser.parse_args(argv)

    target: Path = args.target.resolve()
    if not target.exists() or not target.is_dir():
        print(f"ERROR: target '{target}' is not a directory", file=sys.stderr)
        return 2

    # Refuse to run against any folder the user marks as protected via
    # the PORTFOLIO_PROTECTED_PATHS environment variable (colon-separated
    # on Unix, semicolon-separated on Windows). Useful if you want to keep
    # the verifier from ever scanning a live production site by accident.
    sep = ";" if os.name == "nt" else ":"
    raw = os.environ.get("PORTFOLIO_PROTECTED_PATHS", "")
    forbidden = []
    for p in raw.split(sep):
        p = p.strip()
        if not p:
            continue
        try:
            forbidden.append(Path(p).resolve())
        except (OSError, ValueError):
            continue
    for f in forbidden:
        try:
            if target == f or f in target.parents:
                print(f"ERROR: refusing to run against PORTFOLIO_PROTECTED_PATHS entry '{target}'",
                      file=sys.stderr)
                return 2
        except OSError:
            pass

    patterns_file: Path
    if args.patterns is not None:
        patterns_file = args.patterns.resolve()
    else:
        # Search a few likely locations: skill references folder, plugin root,
        # the target itself. First match wins. End-users will normally pass
        # --patterns or have the file in the target; the references/ fallback
        # exists so the skill can bundle its own default catalog.
        candidates = [
            _SKILL_ROOT / "references" / "_sanitization-patterns.txt",
            _SKILL_ROOT.parent.parent / "_sanitization-patterns.txt",
            target / "_sanitization-patterns.txt",
        ]
        patterns_file = next((c for c in candidates if c.exists()), candidates[0])
    if not patterns_file.exists():
        print(f"ERROR: patterns file '{patterns_file}' not found", file=sys.stderr)
        return 2

    print(f"verify: target = {target}")
    print(f"verify: patterns = {patterns_file}")

    pii = run_pii_grep(target, patterns_file)
    print(f"verify: pass 1 (PII grep) - {len(pii)} match(es)")

    rule_results = run_rule_lint(target)
    fail_count = sum(1 for r in rule_results if not r["passed"]
                     and r["severity"] == "fail" and not r["manual"])
    warn_count = sum(1 for r in rule_results if not r["passed"]
                     and r["severity"] == "warn" and not r["manual"])
    print(f"verify: pass 2 (rule lint) - {fail_count} fail(s), {warn_count} warn(s)")

    placeholders = run_placeholder_check(target)
    print(f"verify: pass 3 (placeholders) - {len(placeholders)} unreplaced")

    report = render_report(target, patterns_file, pii, rule_results, placeholders)
    report_path = target / args.report_name
    report_path.write_text(report, encoding="utf-8")
    print(f"verify: report written to {report_path}")

    total_fails = len(pii) + fail_count + len(placeholders)
    return 0 if total_fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
