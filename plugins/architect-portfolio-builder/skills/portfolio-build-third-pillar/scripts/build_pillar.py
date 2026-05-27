#!/usr/bin/env python3
"""
build_pillar.py — render an architect's third-pillar page from a pillar.md
content file and a chosen archetype template.

Usage:
    python build_pillar.py \
        --pillar PATH \
        --archetype NAME \
        --target PATH \
        [--page-title TITLE] \
        [--slug SLUG]

Behavior is described in detail in the parent skill's SKILL.md.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


# --------------------------------------------------------------------------- #
# Shared state file (mirrors portfolio-add-project). Records the chosen      #
# pillar so add-project knows what to put in the project-page nav.            #
# See FINAL-REPORT priority 5.                                                #
# --------------------------------------------------------------------------- #

STATE_FILE = ".portfolio-state.json"


def update_state(target: Path, key: str, value) -> None:
    p = target / STATE_FILE
    state = {}
    if p.exists():
        try:
            state = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            state = {}
    state[key] = value
    p.write_text(
        json.dumps(state, indent=2, sort_keys=True),
        encoding="utf-8",
    )

# --------------------------------------------------------------------------- #
# Constants                                                                    #
# --------------------------------------------------------------------------- #

SUPPORTED_ARCHETYPES = {
    "technology",
    "community",
    "sustainability",
    "preservation",
    "research",
    "craft",
    "service",
    "general",
    "custom",
}

# Template slots per archetype shell. Each shell ships with this many
# {{SECTION_NN_TITLE}} / {{SECTION_NN_BODY}} placeholder pairs. Sections
# beyond this count are appended; unused slots are removed cleanly.
TEMPLATE_SLOT_COUNT = 5

# Archetype-specific defaults that show up in the rendered page when the
# architect's pillar.md doesn't supply an H1 or lede.
ARCHETYPE_DEFAULT_TITLES = {
    "technology": "Technology & Digital Practice",
    "community": "Community Practice",
    "sustainability": "Climate-Responsive Practice",
    "preservation": "Preservation Practice",
    "research": "Research & Teaching",
    "craft": "Craft & Materiality",
    "service": "Professional Service & Leadership",
    "general": "Practice",
    "custom": "Practice",
}

# Mapping for nav-link rewrites. Anything pointing at the original "skills"
# page gets retargeted at the new pillar slug, with link text updated to
# match the page title.
SKILLS_HREF_PATTERNS = [
    re.compile(r'href="([^"]*?)skills\.php"'),
    re.compile(r'href="([^"]*?)skills\.html"'),
    re.compile(r"href='([^']*?)skills\.php'"),
    re.compile(r"href='([^']*?)skills\.html'"),
]

# Anchor inner-text for the canonical Skills link, to be rewritten.
SKILLS_ANCHOR_TEXT = re.compile(r">Skills<")

# Folders the user marks as protected via the PORTFOLIO_PROTECTED_PATHS
# environment variable (colon-separated on Unix, semicolon-separated on
# Windows). build-third-pillar aborts if --target resolves anywhere inside
# any of them. Useful for keeping the skill from writing into a live site
# by accident. Empty by default.
def _load_forbidden_paths() -> tuple:
    import os
    sep = ";" if os.name == "nt" else ":"
    raw = os.environ.get("PORTFOLIO_PROTECTED_PATHS", "")
    out = []
    for p in raw.split(sep):
        p = p.strip()
        if not p:
            continue
        try:
            out.append(Path(p))
        except (OSError, ValueError):
            continue
    return tuple(out)


LIVE_SITE_FORBIDDEN = _load_forbidden_paths()


# --------------------------------------------------------------------------- #
# pillar.md parsing                                                            #
# --------------------------------------------------------------------------- #

@dataclass
class PillarSection:
    raw_heading: str
    normalized_title: str  # heading minus §NN / NN. / numeric prefix
    body_md: str  # everything below the heading until the next ## or EOF


@dataclass
class PillarDoc:
    h1: Optional[str]
    lede: Optional[str]
    sections: List[PillarSection] = field(default_factory=list)


SECTION_PREFIX_RE = re.compile(
    r"^\s*(?:§\s*)?(?:\d{1,3})\s*[.:\-]?\s+"  # §01 / 01. / 1: / 01 / 01-
)


def _normalize_section_title(raw: str) -> str:
    """Strip leading §NN, 01., 1:, etc. so 'Maya's ## §01 Engagement Approach'
    becomes 'Engagement Approach' and stays the same when there's no prefix."""
    stripped = SECTION_PREFIX_RE.sub("", raw.strip(), count=1)
    return stripped.strip() if stripped else raw.strip()


def parse_pillar_md(path: Path) -> PillarDoc:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    h1: Optional[str] = None
    lede_lines: List[str] = []
    sections: List[PillarSection] = []

    i = 0
    n = len(lines)

    # 1) optional leading H1
    while i < n and lines[i].strip() == "":
        i += 1
    if i < n and lines[i].startswith("# ") and not lines[i].startswith("## "):
        h1 = lines[i][2:].strip()
        i += 1

    # 2) optional lede paragraph(s) up to first ##
    while i < n and not lines[i].startswith("## "):
        lede_lines.append(lines[i])
        i += 1

    lede_raw = "\n".join(lede_lines).strip()
    lede = lede_raw if lede_raw else None

    # 3) ## sections
    current_heading: Optional[str] = None
    current_body: List[str] = []

    def flush():
        nonlocal current_heading, current_body
        if current_heading is None:
            return
        body_text = "\n".join(current_body).strip()
        sections.append(
            PillarSection(
                raw_heading=current_heading,
                normalized_title=_normalize_section_title(current_heading),
                body_md=body_text,
            )
        )
        current_heading = None
        current_body = []

    while i < n:
        line = lines[i]
        if line.startswith("## "):
            flush()
            current_heading = line[3:].strip()
        elif current_heading is not None:
            current_body.append(line)
        # text before any ## that isn't lede gets ignored
        i += 1
    flush()

    return PillarDoc(h1=h1, lede=lede, sections=sections)


# --------------------------------------------------------------------------- #
# Markdown -> minimal HTML                                                     #
# --------------------------------------------------------------------------- #

def md_to_html(md: str) -> str:
    """Tiny inline-only Markdown converter. Handles:
      - paragraphs (blank-line separated)
      - unordered lists (lines starting with - or *)
      - ordered lists (lines starting with 1. 2. etc.)
      - inline **bold** and *italic*
      - inline `code`

    Intentionally minimal — pillar content is mostly prose + flat lists.
    Not a full Markdown engine; will not handle nested lists or tables.
    """
    if not md.strip():
        return ""

    blocks = re.split(r"\n\s*\n", md.strip())
    out_blocks: List[str] = []

    for block in blocks:
        lines = [l for l in block.splitlines() if l.strip() != ""]
        if not lines:
            continue

        # Ordered list?
        if all(re.match(r"^\s*\d+\.\s+", l) for l in lines):
            items = [re.sub(r"^\s*\d+\.\s+", "", l) for l in lines]
            out_blocks.append(
                "<ol>\n"
                + "\n".join(f"  <li>{_inline(it)}</li>" for it in items)
                + "\n</ol>"
            )
            continue

        # Unordered list?
        if all(re.match(r"^\s*[-*]\s+", l) for l in lines):
            items = [re.sub(r"^\s*[-*]\s+", "", l) for l in lines]
            out_blocks.append(
                "<ul>\n"
                + "\n".join(f"  <li>{_inline(it)}</li>" for it in items)
                + "\n</ul>"
            )
            continue

        # Plain paragraph (join wrapped lines with a space)
        para = " ".join(l.strip() for l in lines)
        out_blocks.append(f"<p>{_inline(para)}</p>")

    return "\n".join(out_blocks)


def _inline(text: str) -> str:
    # NB: do not HTML-escape — pillar content can legitimately contain & and <>
    # for things like "<1500 SF" but most architects write plain text. We escape
    # bare & < > but skip those already inside an entity (very minimal).
    text = re.sub(r"&(?![a-zA-Z]+;|#\d+;)", "&amp;", text)
    # bold then italic (order matters)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return text


# --------------------------------------------------------------------------- #
# Template loading + slot fill                                                 #
# --------------------------------------------------------------------------- #

def template_path(archetype: str) -> Path:
    base = Path(__file__).resolve().parent.parent / "_archetypes"
    fname = f"{archetype}.html"
    p = base / fname
    if not p.exists():
        # Custom falls back to general for structural shape.
        if archetype == "custom":
            return base / "general.html"
        raise FileNotFoundError(f"No archetype template: {p}")
    return p


def apply_chrome_substitutions(text: str, identity: dict) -> str:
    """Apply identity-driven chrome placeholder substitutions to the rendered
    pillar page so it doesn't ship with leftover [OWNER_NAME] / [CITY] /
    [SITE_DOMAIN] etc. when init already ran. The archetype templates use
    [OWNER_*] aliases for the architect; these are filled here so the page
    is self-contained at write time.

    See FINAL-REPORT bug 5 / priority 4. The full canonical substitution
    map lives in init.py; this is a minimal mirror covering the keys that
    appear in the eight archetype templates.
    """
    import datetime as _dt
    name = (identity.get("name") or "").strip()
    if not name:
        return text  # nothing to do — pillar will go out with placeholders
    parts = name.split()
    first = parts[0] if parts else ""
    last = parts[-1] if len(parts) > 1 else first
    loc = identity.get("location") or {}
    city = (loc.get("city") or "").strip()
    state = (loc.get("state") or "").strip()
    location_summary = f"{city}, {state}" if (city and state) else (city or state or "")
    domain = (identity.get("domain") or "").strip()
    creds = identity.get("credentials") or []
    arch_credential = "Architect"
    for c in creds:
        if isinstance(c, dict):
            ab = (c.get("abbreviation") or "").strip()
            if ab in ("RA", "AIA", "RIBA", "OAA", "MAIBC"):
                arch_credential = ab
                break
    year = str(_dt.datetime.now().year)

    sub_map = {
        "[OWNER_NAME]": name,
        "[OWNER_NAME_CAPS]": name.upper(),
        "[OWNER_NAME_FIRST]": first,
        "[OWNER_NAME_LAST]": last,
        "[OWNER_CREDENTIAL]": arch_credential,
        "[ARCHITECT_NAME]": name,
        "[ARCHITECT_NAME_FIRST]": first,
        "[ARCHITECT_NAME_LAST]": last,
        "[ARCHITECT_CREDENTIAL]": arch_credential,
        "[ROLE_TITLE]": (identity.get("role_title") or "Architect").strip() or "Architect",
        "[CITY]": city,
        "[STATE]": state,
        "[LOCATION_SUMMARY]": location_summary,
        "[SITE_DOMAIN]": domain,
        "[architect-domain.tld]": domain,
        "[YEAR]": year,
        "[CURRENT_YEAR]": year,
        "[FOOTER_COPYRIGHT]": f"&copy; {year} {name}, {arch_credential}",
    }
    for k, v in sub_map.items():
        text = text.replace(k, v)
    return text


def _load_identity_for_chrome(target: Path, explicit: Optional[Path] = None) -> dict:
    """Resolve identity for chrome substitution. Order:
    1. explicit --identity path (if supplied), or
    2. identity entry in target/.portfolio-state.json (written by init),
    3. nothing — return {} and chrome substitution will no-op.
    """
    if explicit:
        try:
            return json.loads(explicit.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    state_path = target / STATE_FILE
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            state = {}
        ident = state.get("identity") or {}
        # state's "identity" only stores name/city/state/domain. Promote them
        # to top-level location keys so apply_chrome_substitutions can see them.
        if ident:
            # Reconstitute a partial identity from state. Init writes name,
            # city, state, domain, credential, role_title to state; we
            # promote credential into a one-entry credentials list so
            # apply_chrome_substitutions's credential-picker logic still works.
            credential = (ident.get("credential") or "").strip()
            return {
                "name": ident.get("name", ""),
                "location": {
                    "city": ident.get("city", ""),
                    "state": ident.get("state", ""),
                },
                "domain": ident.get("domain", ""),
                "role_title": ident.get("role_title", ""),
                "credentials": (
                    [{"abbreviation": credential, "issuing_body": ""}]
                    if credential and credential != "Architect"
                    else []
                ),
            }
    return {}


def fill_template(
    template_html: str,
    doc: PillarDoc,
    archetype: str,
    page_title: str,
) -> str:
    """Substitute pillar content into a template's [PLACEHOLDER] markers.

    Grammar is [BRACKETED] to stay consistent with init.py and verify-clean's
    grep pass — see FINAL-REPORT bug 5 / priority 4.

    Placeholders used in every archetype template:
      - [PAGE_TITLE]              browser tab + nav label
      - [ARCHETYPE_SLUG]          slug used in nav active-class
      - [PAGE_H1]                 hero H1 (architect's H1 or archetype default)
      - [PAGE_LEDE]               hero lede (architect's lede or empty)
      - [SECTION_NN_TITLE]        title for section NN (01..05)
      - [SECTION_NN_BODY]         body HTML for section NN
      - [SECTION_NN_NUM]          zero-padded number string '01'..'05'
      - [EXTRA_SECTIONS]          appended sections HTML (one block per section beyond slot count)

    Chrome placeholders ([ARCHITECT_NAME], [CITY], [STATE], [FOOTER_COPYRIGHT],
    [architect-domain.tld]) are intentionally NOT touched here — portfolio-init
    fills them when the user runs that skill (so the pillar page picks up the
    same identity substitution as the chrome pages).
    """
    out = template_html

    out = out.replace("[PAGE_TITLE]", html.escape(page_title))
    out = out.replace("[ARCHETYPE_SLUG]", archetype)

    h1_value = doc.h1 or ARCHETYPE_DEFAULT_TITLES.get(archetype, "Practice")
    out = out.replace("[PAGE_H1]", _inline(h1_value))

    lede_html = ""
    if doc.lede:
        lede_html = f'<p class="lede">{_inline(doc.lede)}</p>'
    out = out.replace("[PAGE_LEDE]", lede_html)

    # Section slot fill
    for slot_idx in range(1, TEMPLATE_SLOT_COUNT + 1):
        num_token = f"{slot_idx:02d}"
        title_marker = f"[SECTION_{num_token}_TITLE]"
        body_marker = f"[SECTION_{num_token}_BODY]"
        num_marker = f"[SECTION_{num_token}_NUM]"

        if slot_idx <= len(doc.sections):
            sec = doc.sections[slot_idx - 1]
            out = out.replace(title_marker, _inline(sec.normalized_title))
            out = out.replace(body_marker, md_to_html(sec.body_md))
            out = out.replace(num_marker, num_token)
        else:
            # Remove the entire section block for this empty slot.
            out = _strip_section_block(out, slot_idx)

    # Extra sections beyond slot count
    extras: List[str] = []
    if len(doc.sections) > TEMPLATE_SLOT_COUNT:
        for idx, sec in enumerate(doc.sections[TEMPLATE_SLOT_COUNT:], start=TEMPLATE_SLOT_COUNT + 1):
            num_token = f"{idx:02d}"
            extras.append(
                f'  <section class="skills-section">\n'
                f'    <div class="skills-section-head">\n'
                f'      <span class="num">{num_token}</span>\n'
                f'      <h2>{_inline(sec.normalized_title)}</h2>\n'
                f'      <span class="meta">Additional</span>\n'
                f'    </div>\n'
                f'    <div class="skill-group">\n'
                f'      <div class="prose">\n'
                f'        {md_to_html(sec.body_md)}\n'
                f'      </div>\n'
                f'    </div>\n'
                f'  </section>'
            )
    out = out.replace("[EXTRA_SECTIONS]", "\n".join(extras))

    # Drop any META_VAL_N placeholders that the architect's pillar.md didn't
    # supply values for. Without this they'd render literally — Maya saw
    # "{{META_VAL_1..5}}" on her community page. We render empty strings;
    # init.py's META_* logic (if added later) can fill them.
    out = re.sub(r"\[META_VAL_\d+\]", "&mdash;", out)

    return out


def _strip_section_block(html_text: str, slot_idx: int) -> str:
    """Remove the <section>...</section> block whose head carries the given
    slot index marker. Templates wrap every section in a comment marker:
        <!-- SECTION_SLOT_NN_START -->...<!-- SECTION_SLOT_NN_END -->
    so this strip is unambiguous.
    """
    num_token = f"{slot_idx:02d}"
    start_marker = f"<!-- SECTION_SLOT_{num_token}_START -->"
    end_marker = f"<!-- SECTION_SLOT_{num_token}_END -->"
    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        re.DOTALL,
    )
    return pattern.sub("", html_text)


# --------------------------------------------------------------------------- #
# Nav rewrite                                                                  #
# --------------------------------------------------------------------------- #

def rewrite_nav_in_siblings(target_dir: Path, slug: str, page_title: str) -> List[str]:
    """Sweep target's chrome pages and update any nav link pointing at the
    old Skills page so it targets the new pillar page with the right label.
    Returns a list of files that were modified."""
    modified: List[str] = []
    candidates = [
        target_dir / "index.html",
        target_dir / "about.php",
        target_dir / "about.html",
        target_dir / "contact.html",
        target_dir / "contact.php",
        target_dir / "projects" / "index.html",
    ]
    for f in candidates:
        if not f.exists():
            continue
        original = f.read_text(encoding="utf-8")
        new = original
        # Rewrite href targets first
        for pat in SKILLS_HREF_PATTERNS:
            new = pat.sub(lambda m: f'href="{m.group(1)}{slug}.html"', new)
        # Rewrite the visible link text only inside the primary-nav block
        # (avoid clobbering body copy that legitimately says "Skills").
        new = re.sub(
            r'(<nav class="primary-nav">.*?</nav>)',
            lambda m: _rewrite_nav_anchor_text(m.group(1), slug, page_title),
            new,
            flags=re.DOTALL,
        )
        if new != original:
            f.write_text(new, encoding="utf-8")
            modified.append(str(f))
    return modified


def _rewrite_nav_anchor_text(nav_block: str, slug: str, page_title: str) -> str:
    # Replace the anchor whose href now points at our new pillar page.
    pattern = re.compile(
        r'(<a[^>]*href="[^"]*' + re.escape(slug + ".html") + r'"[^>]*>)([^<]+)(</a>)'
    )
    return pattern.sub(lambda m: f"{m.group(1)}{html.escape(page_title)}{m.group(3)}", nav_block)


# --------------------------------------------------------------------------- #
# Backup of an existing skills page                                            #
# --------------------------------------------------------------------------- #

def back_up_old_skills(target_dir: Path) -> Optional[str]:
    for name in ("skills.html", "skills.php"):
        old = target_dir / name
        if old.exists():
            bak = target_dir / f"_old-{name}.bak"
            if not bak.exists():  # idempotent — don't double-backup
                shutil.copy2(old, bak)
                return str(bak)
    return None


# --------------------------------------------------------------------------- #
# Safety check on --target                                                     #
# --------------------------------------------------------------------------- #

def assert_target_safe(target: Path) -> None:
    resolved = target.resolve()
    for forbidden in LIVE_SITE_FORBIDDEN:
        try:
            resolved.relative_to(forbidden.resolve() if forbidden.exists() else forbidden)
            raise SystemExit(
                f"ABORT: --target {target} resolves inside the live site path "
                f"({forbidden}). The live site is read-only forever. "
                f"Snapshot to test-bundle/ first."
            )
        except ValueError:
            continue
        except FileNotFoundError:
            continue


# --------------------------------------------------------------------------- #
# Main                                                                         #
# --------------------------------------------------------------------------- #

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Render an architect's third-pillar page.")
    ap.add_argument("--pillar", required=True, help="Path to pillar.md content file")
    ap.add_argument("--archetype", required=True, help="Archetype name (see SKILL.md)")
    ap.add_argument("--target", required=True, help="Target template folder path")
    ap.add_argument("--page-title", default=None,
                    help="Override page title (default: archetype name title-cased)")
    ap.add_argument("--slug", default=None,
                    help="Override page slug (default: archetype name)")
    ap.add_argument("--identity", default=None,
                    help="Optional path to identity.json. If omitted, the script "
                         "reads .portfolio-state.json at the target root (populated "
                         "by portfolio-init). Either source resolves the chrome "
                         "[OWNER_*]/[CITY]/[STATE] placeholders that the archetype "
                         "templates carry so the rendered pillar page is self-contained.")
    args = ap.parse_args(argv)

    archetype = args.archetype.strip().lower()
    if archetype not in SUPPORTED_ARCHETYPES:
        print(f"ERROR: unsupported archetype '{archetype}'. "
              f"Supported: {sorted(SUPPORTED_ARCHETYPES)}", file=sys.stderr)
        return 2

    pillar_path = Path(args.pillar)
    if not pillar_path.exists():
        print(f"ERROR: pillar.md not found: {pillar_path}", file=sys.stderr)
        return 2

    target = Path(args.target)
    if not target.exists() or not target.is_dir():
        print(f"ERROR: --target must be an existing directory: {target}", file=sys.stderr)
        return 2

    assert_target_safe(target)

    doc = parse_pillar_md(pillar_path)
    if not doc.sections:
        print(f"WARNING: pillar.md has no '## ' sections — rendered page will be sparse.",
              file=sys.stderr)

    slug = (args.slug or archetype).strip().lower()
    page_title = args.page_title or slug.capitalize()

    template_html = template_path(archetype).read_text(encoding="utf-8")
    rendered = fill_template(template_html, doc, archetype, page_title)

    # Resolve chrome ([OWNER_NAME], [CITY], [SITE_DOMAIN], ...) at write time
    # so the pillar page doesn't ship with leftover placeholders. Falls back
    # to a no-op if neither --identity nor a populated .portfolio-state.json
    # is available; the previous behavior is preserved in that case.
    explicit_identity = Path(args.identity).resolve() if args.identity else None
    identity_for_chrome = _load_identity_for_chrome(target, explicit_identity)
    if identity_for_chrome:
        rendered = apply_chrome_substitutions(rendered, identity_for_chrome)

    out_path = target / f"{slug}.html"
    out_path.write_text(rendered, encoding="utf-8")

    # Backup any existing skills page
    bak_path = back_up_old_skills(target)

    # Rewrite nav in sibling chrome pages
    modified_nav_files = rewrite_nav_in_siblings(target, slug, page_title)

    # Record the pillar choice so add-project can write the right nav link.
    update_state(target, "pillar", {
        "slug": slug,
        "title": page_title,
        "archetype": archetype,
    })

    # Build report
    report_lines = [
        "portfolio-build-third-pillar report",
        "=" * 60,
        f"Pillar source:        {pillar_path}",
        f"Archetype:            {archetype}",
        f"Template:             {template_path(archetype).name}",
        f"Output page:          {out_path}",
        f"Output size:          {out_path.stat().st_size} bytes",
        f"Page title:           {page_title}",
        f"Page slug:            {slug}",
        f"Architect H1:         {doc.h1 or '(none — used archetype default)'}",
        f"Architect lede:       {'present' if doc.lede else '(none)'}",
        f"Sections rendered:    {len(doc.sections)}",
        "",
        "Section headings used (overrides template defaults):",
    ]
    if doc.sections:
        for i, s in enumerate(doc.sections, start=1):
            tag = "(from pillar.md)"
            report_lines.append(f"  {i:02d}. {s.normalized_title}  {tag}")
    else:
        report_lines.append("  (none — template defaults remained)")

    report_lines += [
        "",
        f"Nav rewritten in:     {len(modified_nav_files)} file(s)",
    ]
    for f in modified_nav_files:
        report_lines.append(f"  - {f}")

    if bak_path:
        report_lines += ["", f"Old skills page backed up to: {bak_path}"]

    if len(doc.sections) > TEMPLATE_SLOT_COUNT:
        report_lines += [
            "",
            f"NOTE: {len(doc.sections) - TEMPLATE_SLOT_COUNT} section(s) beyond "
            f"the template's {TEMPLATE_SLOT_COUNT} slots were appended.",
        ]
    if not doc.sections:
        report_lines += [
            "",
            "WARNING: pillar.md had no sections; rendered page is structural only.",
        ]

    report_path = target / "pillar-report.txt"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    print(f"OK  wrote {out_path}")
    print(f"OK  report at {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
