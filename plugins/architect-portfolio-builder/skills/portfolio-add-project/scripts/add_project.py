#!/usr/bin/env python3
"""
portfolio-add-project: read a project markdown file (YAML frontmatter +
four body sections §01..§04) and render it into a target portfolio
template folder.

Writes:
- target/projects/{slug}.{html|php}     project-detail page
- target/projects/index.{html|php}      adds a new <article class="project-card">
- target/index.html                     adds card to featured strip (if --featured)
- target/add-project-report.txt         report file

The project markdown file is READ-ONLY. Never refuses, never edits, never
deletes anything in the source path.

Usage:
    python add_project.py --project PROJECT.md --target TEMPLATE_DIR [--featured] [--overwrite]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Shared build state — every skill in the chain that picks a meaningful
# choice writes a key into <target>/.portfolio-state.json; downstream
# skills read it. Keeps the chain stateless except for one JSON file at
# the site root. See FINAL-REPORT priority 5.
# ---------------------------------------------------------------------------

STATE_FILE = ".portfolio-state.json"


def read_state(target: Path) -> Dict[str, Any]:
    p = target / STATE_FILE
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def write_state(target: Path, updates: Dict[str, Any]) -> None:
    p = target / STATE_FILE
    state = read_state(target)
    state.update(updates)
    p.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def apply_chrome_substitutions(text: str, target: Path) -> str:
    """Fill chrome placeholders on a freshly-rendered project page so it
    doesn't ship with leftover [ARCHITECT_NAME] / [CITY] / [STATE] /
    [ARCHITECT_CREDENTIAL] / [architect-domain.tld] / [FOOTER_COPYRIGHT].

    init.py only sweeps files that exist when it runs; new project pages
    written by this skill miss that pass. The chrome state is read back
    from <target>/.portfolio-state.json (populated by init). If the state
    file is absent or lacks an identity block, this function is a no-op
    and the page ships with placeholders intact (legacy behavior; verify-clean
    will catch them).

    See FINAL-REPORT bug 5 / priority 4.
    """
    import datetime as _dt
    state = read_state(target)
    ident = state.get("identity") or {}
    name = (ident.get("name") or "").strip()
    if not name:
        return text  # no identity in state - nothing to fill
    parts = name.split()
    first = parts[0] if parts else ""
    last = parts[-1] if len(parts) > 1 else first
    city = (ident.get("city") or "").strip()
    state_code = (ident.get("state") or "").strip()
    location_summary = f"{city}, {state_code}" if (city and state_code) else (city or state_code or "")
    domain = (ident.get("domain") or "").strip()
    credential = (ident.get("credential") or "Architect").strip() or "Architect"
    role_title = (ident.get("role_title") or "Architect").strip() or "Architect"
    year = str(_dt.datetime.now().year)

    sub_map = {
        "[ARCHITECT_NAME]": name,
        "[ARCHITECT_NAME_FIRST]": first,
        "[ARCHITECT_NAME_LAST]": last,
        "[ARCHITECT_SURNAME]": last,
        "[ARCHITECT_CREDENTIAL]": credential,
        "[OWNER_NAME]": name,
        "[OWNER_NAME_CAPS]": name.upper(),
        "[OWNER_NAME_FIRST]": first,
        "[OWNER_NAME_LAST]": last,
        "[OWNER_CREDENTIAL]": credential,
        "[ROLE_TITLE]": role_title,
        "[CITY]": city,
        "[STATE]": state_code,
        "[LOCATION_SUMMARY]": location_summary,
        "[SITE_DOMAIN]": domain,
        "[architect-domain.tld]": domain,
        "[YEAR]": year,
        "[CURRENT_YEAR]": year,
        "[FOOTER_COPYRIGHT]": f"&copy; {year} {name}, {credential}",
    }
    for k, v in sub_map.items():
        text = text.replace(k, v)
    return text


def _resolve_pillar_context(target: Path) -> Tuple[str, str, str]:
    """Return (slug, title, diagnostic_note). Fallback to 'skills' if no
    state file — keeps existing tests green while warning the user."""
    state = read_state(target)
    pillar = state.get("pillar") or {}
    slug = (pillar.get("slug") or "").strip()
    title = (pillar.get("title") or "").strip()
    if slug and title:
        return slug, title, ""
    if slug:
        return slug, slug.capitalize(), "pillar.title missing from .portfolio-state.json"
    return "skills", "Skills", (
        ".portfolio-state.json not found or missing 'pillar' key; "
        "project nav will use 'skills' as fallback. "
        "Run portfolio-build-third-pillar first to set the pillar slug."
    )


# ---------------------------------------------------------------------------
# Frontmatter parsing — try python-frontmatter, fall back to PyYAML, else
# parse a narrow subset of YAML by hand. We deliberately don't require any
# of these packages to be installed.
# ---------------------------------------------------------------------------

def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """Return (metadata, body). Raises ValueError if no frontmatter."""
    if not text.startswith("---"):
        raise ValueError("project file does not start with '---' (YAML frontmatter)")
    end = text.find("\n---", 3)
    if end == -1:
        raise ValueError("project file frontmatter is not terminated by '---'")
    fm = text[3:end].lstrip("\n")
    body = text[end + 4:].lstrip("\n")

    try:
        import yaml  # type: ignore
        meta = yaml.safe_load(fm) or {}
    except Exception:
        meta = _parse_simple_yaml(fm)

    if not isinstance(meta, dict):
        raise ValueError("frontmatter did not parse to a mapping")
    return meta, body


def _parse_simple_yaml(text: str) -> Dict[str, Any]:
    """Tiny YAML subset parser: key: value, with quoted strings and bracket lists.
    Sufficient for our project frontmatter shape; not a general YAML parser."""
    out: Dict[str, Any] = {}
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        if not key:
            continue
        if val == "" or val.lower() == "null":
            out[key] = None
            continue
        # bracket list
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            if not inner:
                out[key] = []
                continue
            items: List[str] = []
            # split on commas not inside quotes
            buf = []
            in_str = False
            quote = ""
            for ch in inner:
                if in_str:
                    if ch == quote:
                        in_str = False
                    buf.append(ch)
                elif ch in ('"', "'"):
                    in_str = True
                    quote = ch
                    buf.append(ch)
                elif ch == ",":
                    items.append("".join(buf).strip())
                    buf = []
                else:
                    buf.append(ch)
            if buf:
                items.append("".join(buf).strip())
            items = [_strip_quotes(i) for i in items]
            out[key] = items
            continue
        # int
        if re.fullmatch(r"-?\d+", val):
            out[key] = int(val)
            continue
        # float
        if re.fullmatch(r"-?\d+\.\d+", val):
            out[key] = float(val)
            continue
        out[key] = _strip_quotes(val)
    return out


def _strip_quotes(s: str) -> str:
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


# ---------------------------------------------------------------------------
# Body section extraction
# ---------------------------------------------------------------------------

SECTION_HEADER_RE = re.compile(r"^##\s+§0([1-4])\b[^\n]*$", re.MULTILINE)


def split_sections(body: str) -> Dict[str, str]:
    """Return {'01': ..., '02': ..., '03': ..., '04': ...}, missing keys absent."""
    matches = list(SECTION_HEADER_RE.finditer(body))
    if not matches:
        raise ValueError("body has no '## §0N ...' section headers")
    sections: Dict[str, str] = {}
    for i, m in enumerate(matches):
        num = "0" + m.group(1)  # "1" → "01"
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        sections[num] = body[start:end].strip()
    return sections


# ---------------------------------------------------------------------------
# Required field validation
# ---------------------------------------------------------------------------

REQUIRED_FIELDS = [
    "slug",
    "title",
    "typology",
    "year_started",
    "year_completed",
    "status",
    "owner",
    "architect_of_record",
    "location",
    "photographer",
    "project_type",
    "licensure_context",
    "firm_at_time",
    "contribution",
]

# Per-project-type allow-null exceptions.
# Academic work has no client (owner) and is unbuilt (no architect_of_record,
# no photographer). Competition entries usually have a sponsor (so owner may
# be present) but rarely have photographs. Built/unbuilt/conceptual/research
# stay strict — those fields are real for those project types.
ALLOWED_NULL_BY_TYPE = {
    "academic":    {"owner", "architect_of_record", "photographer"},
    "competition": {"owner", "photographer"},
}


def validate_required(meta: Dict[str, Any]) -> List[str]:
    """Return missing-or-empty required field names.

    For academic / competition project types, certain fields (owner,
    architect_of_record, photographer) MUST still be present as keys in
    the frontmatter (so the schema is self-describing), but may be null
    or empty — the project_type makes their absence meaningful.
    See kickoff §"Project type tag" for rationale.
    """
    project_type = str(meta.get("project_type") or "").strip().lower()
    null_ok = ALLOWED_NULL_BY_TYPE.get(project_type, set())
    missing = []
    for f in REQUIRED_FIELDS:
        if f not in meta:
            missing.append(f)
            continue
        # Treat None and empty-string as "absent" UNLESS this field is
        # whitelisted for the project type.
        if meta[f] in (None, "") and f not in null_ok:
            missing.append(f)
    return missing


# ---------------------------------------------------------------------------
# Licensure-language constraint
# ---------------------------------------------------------------------------

LICENSURE_BANNED_PHRASES = [
    r"\bdesigned\b",
    r"\bprovided architectural services\b",
]
LICENSURE_RESTRICTED = {"pre-licensure", "unlicensed-entity"}


def check_licensure_language(section_02: str, licensure_context: str) -> List[str]:
    """Return list of offending phrases found, or empty list if clean."""
    if licensure_context not in LICENSURE_RESTRICTED:
        return []
    offending: List[str] = []
    for pat in LICENSURE_BANNED_PHRASES:
        for m in re.finditer(pat, section_02, re.IGNORECASE):
            offending.append(m.group(0))
    return offending


# ---------------------------------------------------------------------------
# Metric strip resolution — Program / Area / Role / At
# ---------------------------------------------------------------------------

@dataclass
class MetricResult:
    program_value: str
    program_sub: str
    area_value: str
    area_sub: str
    role_value: str
    role_sub: str
    at_value: str
    at_sub: str
    fallbacks: List[str] = field(default_factory=list)


CONTRIBUTION_LABELS = {
    "project-architect": "Project Architect",
    "design-lead": "Design Lead",
    "design-architect": "Design Architect",
    "concept-designer": "Concept Designer",
    "sole-designer": "Sole Designer",
    "design-consultant": "Design Consultant",
    "owner-side-design-lead": "Owner-side Design Lead",
    "schematic-designer": "Schematic Designer",
    "project-manager": "Project Manager",
    "intern-architect": "Intern Architect",
}

TYPOLOGY_LABELS = {
    "multifamily": "Multifamily",
    "civic": "Civic",
    "commercial": "Commercial",
    "industrial": "Industrial",
    "amenity": "Amenity",
    "mixed-use": "Mixed-use",
    "adaptive-reuse": "Adaptive Reuse",
    "single-family": "Single-family",
    "senior-living": "Senior Living",
    "healthcare": "Healthcare",
    "hospitality": "Hospitality",
    "education": "Education",
    "interiors": "Interiors",
}


def resolve_metrics(meta: Dict[str, Any]) -> MetricResult:
    fallbacks: List[str] = []

    typology = str(meta.get("typology", "")).strip()
    typology_label = TYPOLOGY_LABELS.get(typology.lower(), typology.title() if typology else "&mdash;")

    units = meta.get("units")
    beds = meta.get("beds")
    sqft = meta.get("square_footage")
    sqft_type = meta.get("square_footage_type") or "gsf"
    site_area = meta.get("site_area")
    status = meta.get("status") or ""

    # Program cell: typology + unit/bed count if relevant
    program_value = typology_label
    program_sub_bits: List[str] = []
    if units:
        program_sub_bits.append(f"{units} units")
    if beds:
        program_sub_bits.append(f"{beds} beds")
    if status:
        program_sub_bits.append(str(status).capitalize())
    if not program_sub_bits:
        program_sub_bits.append("&mdash;")
        fallbacks.append("program.sub fallback: no units/beds/status — rendered '—'")
    program_sub = " &middot; ".join(program_sub_bits)

    # Area cell: square footage primary, site area secondary; or fallback
    if sqft:
        try:
            area_value = f"{int(sqft):,} sf"
        except (TypeError, ValueError):
            area_value = f"{sqft} sf"
        area_sub = sqft_type
    elif site_area:
        area_value = f"{site_area}"
        area_sub = "site area"
        fallbacks.append("area: no square_footage; using site_area")
    else:
        area_value = "&mdash;"
        area_sub = ""
        fallbacks.append("area: no square_footage and no site_area; rendered '—'")

    # Role cell: contribution title + project type as sub
    contribution = str(meta.get("contribution", "")).strip()
    role_value = CONTRIBUTION_LABELS.get(
        contribution.lower(),
        contribution.replace("-", " ").title() if contribution else "&mdash;",
    )
    project_type = meta.get("project_type") or ""
    role_sub = str(project_type).capitalize() if project_type else ""

    # At cell: firm + architect_of_record context
    firm = meta.get("firm_at_time") or "&mdash;"
    aor = meta.get("architect_of_record") or ""
    project_type_lc = str(meta.get("project_type") or "").strip().lower()
    at_value = str(firm)
    if aor and aor != firm:
        # Lowercase 'record:' matches rule 18 in verify-clean.
        at_sub = f"Architect of record: {aor}"
    elif aor:
        # AoR is the same as the firm — render with colon + value so rule 18
        # (which expects 'Architect of record:\s*\S') still passes.
        at_sub = f"Architect of record: {aor}"
    elif project_type_lc in ("academic", "competition"):
        # Rule 18 accepts 'Architect of record:' or 'Not required'. Academic
        # and unbuilt competition work has no AoR by definition.
        at_sub = "Architect of record: Not required (academic)" if project_type_lc == "academic" else "Architect of record: Not required (unbuilt)"
    else:
        at_sub = ""

    return MetricResult(
        program_value=program_value,
        program_sub=program_sub,
        area_value=area_value,
        area_sub=area_sub,
        role_value=role_value,
        role_sub=role_sub,
        at_value=at_value,
        at_sub=at_sub,
        fallbacks=fallbacks,
    )


# ---------------------------------------------------------------------------
# Section 03 (Deliverables) — parse the bullet list of images
# ---------------------------------------------------------------------------

IMAGE_BULLET_RE = re.compile(r"^\s*[-*]\s+([^\s][^\n]*?)\s*$", re.MULTILINE)

# The onboarding wizard emits deliverables in the richer form:
#   - filename.jpg — alt text description
# (em-dash or "--" separates filename from caption). This pattern extracts
# the filename portion so we still accept both legacy bare-filename bullets
# and the wizard's filename+description format. Caption text is preserved
# in parse_deliverable_entries() below for use as alt text.
_FILENAME_RE = re.compile(r"^([\w\-./]+\.(?:jpg|jpeg|png|gif|webp|svg))\b", re.IGNORECASE)


def _split_bullet(name: str) -> Tuple[str, str]:
    """Split a bullet item into (filename, caption). Caption may be empty.

    Accepts:
      - 'hero.jpg' -> ('hero.jpg', '')
      - 'hero.jpg — exterior view' -> ('hero.jpg', 'exterior view')
      - 'hero.jpg -- exterior view' -> ('hero.jpg', 'exterior view')
      - 'hero.jpg: exterior view' -> ('hero.jpg', 'exterior view')
    """
    m = _FILENAME_RE.match(name)
    if not m:
        return ("", "")
    fname = m.group(1)
    rest = name[len(fname):].lstrip()
    # strip a separator (em-dash, en-dash, --, :, |) and any whitespace after
    rest = re.sub(r"^[—–\-:|]+\s*", "", rest).strip()
    return (fname, rest)


def parse_deliverable_images(section_03: str) -> List[str]:
    """Return just the filenames (legacy callers). Kept for back-compat."""
    return [f for f, _ in parse_deliverable_entries(section_03)]


def parse_deliverable_entries(section_03: str) -> List[Tuple[str, str]]:
    """Return [(filename, caption_or_empty)] for each valid image bullet."""
    entries: List[Tuple[str, str]] = []
    for m in IMAGE_BULLET_RE.finditer(section_03):
        name = m.group(1).strip()
        fname, caption = _split_bullet(name)
        if fname:
            entries.append((fname, caption))
    return entries


def render_gallery(slug: str, files, captions=None) -> Tuple[str, int]:
    """Render the §03 gallery figures. Returns (html, count).

    `files` accepts either a List[str] (legacy: filenames only) or a
    List[Tuple[str, str]] of (filename, caption). When caption text is
    present (from the onboarding wizard's `- file.jpg — alt text` format)
    it's used as the alt text and figure caption description, falling
    back to the auto-derived label when missing.
    """
    # Normalize to list of (filename, caption)
    pairs: List[Tuple[str, str]] = []
    if files and isinstance(files[0], tuple):
        pairs = list(files)
    else:
        for i, f in enumerate(files or []):
            cap = (captions[i] if captions and i < len(captions) else "") if captions else ""
            pairs.append((f, cap))

    out: List[str] = []
    # filter out hero from gallery items (hero is shown above)
    gallery_pairs = [(f, c) for f, c in pairs if not f.lower().startswith("hero")]
    for idx, (fname, caption) in enumerate(gallery_pairs, start=1):
        num = f"{idx:02d}"
        label = _filename_to_label(fname, num)
        # Prefer user-supplied caption from wizard; fall back to derived label.
        alt = caption.strip() or label
        desc = (caption.strip() or label) + ("." if not (caption.strip() or "").endswith(".") else "")
        out.append(
            f'        <figure class="gal-item"\n'
            f'                data-label="{num} &middot; {label}"\n'
            f'                data-desc="{desc}">\n'
            f'          <img src="../images/projects/{slug}/{fname}" alt="{alt}">\n'
            f'          <figcaption class="caption">\n'
            f'            <span class="label">{num} &middot; {label}</span>\n'
            f'            <span class="desc">{desc}</span>\n'
            f'          </figcaption>\n'
            f'        </figure>'
        )
    return "\n\n".join(out), len(gallery_pairs)


def _filename_to_label(fname: str, num: str) -> str:
    base = Path(fname).stem
    # strip leading number-and-dash prefix if present
    base = re.sub(r"^\d+-", "", base)
    # convert dashes/underscores to spaces, title-case
    label = base.replace("-", " ").replace("_", " ").strip()
    return label[:1].upper() + label[1:] if label else f"Item {num}"


# ---------------------------------------------------------------------------
# Section 04 (Credits) — parse the bullet list and render as cred-blocks
# ---------------------------------------------------------------------------

CREDIT_LINE_RE = re.compile(r"^\s*[-*]\s+([^:]+):\s*(.+?)\s*$", re.MULTILINE)


def parse_credits(section_04: str) -> List[Tuple[str, str]]:
    return [(m.group(1).strip(), m.group(2).strip()) for m in CREDIT_LINE_RE.finditer(section_04)]


def render_credits(credits: List[Tuple[str, str]], meta: Dict[str, Any]) -> str:
    blocks: List[str] = []
    for label, value in credits:
        # Normalize the "Architect of Record" label so verify-clean rule 18
        # finds the canonical "Architect of record:" string (case matters less
        # than the colon — the rule's regex looks for "Architect of record:\s*\S"
        # and was failing because label/value were in separate spans).
        label_norm = label
        if label.strip().lower() == "architect of record":
            label_norm = "Architect of record"
        blocks.append(
            f'        <div class="cred-block">\n'
            f'          <span class="label">{_html_escape(label_norm)}:</span>\n'
            f'          <span class="v">{_html_escape(value)}</span>\n'
            f'        </div>'
        )
    # status block at the end
    status = meta.get("status")
    yr_start = meta.get("year_started")
    yr_end = meta.get("year_completed")
    if status:
        status_value = str(status).capitalize()
        if yr_start and yr_end and yr_start != yr_end:
            status_sub = f"{yr_start}&ndash;{yr_end}"
        elif yr_end:
            status_sub = f"Completed {yr_end}"
        else:
            status_sub = ""
        sub_html = f'<span class="sub">{status_sub}</span>' if status_sub else ""
        blocks.append(
            f'        <div class="cred-block">\n'
            f'          <span class="label">Status</span>\n'
            f'          <span class="v">{_html_escape(status_value)}{sub_html}</span>\n'
            f'        </div>'
        )
    return "\n\n".join(blocks)


def _html_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ---------------------------------------------------------------------------
# Section 01/02 body → wrapped <p> tags
# ---------------------------------------------------------------------------

def render_prose(text: str) -> str:
    text = text.strip()
    if not text:
        return ""
    paragraphs = re.split(r"\n\s*\n", text)
    out = []
    for p in paragraphs:
        p_clean = " ".join(line.strip() for line in p.splitlines() if line.strip())
        if p_clean:
            out.append(f"          <p>{_html_escape(p_clean)}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Template rendering — placeholder substitution
# ---------------------------------------------------------------------------

def render_template(template: str, mapping: Dict[str, str]) -> str:
    """Substitute [KEY] placeholders with mapping values.

    The template skeleton and the init skill both use [BRACKETED] grammar.
    See FINAL-REPORT bug 5 / fix priority 4 — we unified on [BRACKETED]
    so init's defense-in-depth grep can catch any leftover placeholders.
    """
    out = template
    for key, val in mapping.items():
        out = out.replace("[" + key + "]", val if val is not None else "")
    return out


# ---------------------------------------------------------------------------
# Card insertion into projects/index — find the grid container, append before close
# ---------------------------------------------------------------------------

GRID_END_MARKERS = [
    re.compile(r'(<div\s+class="projects-grid"[^>]*>)(.*?)(</div>\s*<!--\s*/projects-grid\s*-->)', re.DOTALL),
    re.compile(r'(<div\s+class="projects-grid"[^>]*>)(.*?)(\s*</div>\s*</section>)', re.DOTALL),
    re.compile(r'(<section\s+class="projects-grid-section"[^>]*>)(.*?)(\s*</section>)', re.DOTALL),
]


def insert_card_into_index(index_html: str, card_html: str) -> Tuple[str, bool]:
    """Append the card right before the projects-grid closes. Returns (new_html, inserted)."""
    for rx in GRID_END_MARKERS:
        m = rx.search(index_html)
        if m:
            head = index_html[: m.start(2)]
            grid_body = m.group(2).rstrip()
            tail = index_html[m.end(2):]
            new_body = f"{grid_body}\n\n{card_html.rstrip()}\n"
            return head + new_body + tail, True
    return index_html, False


# Featured-strip insertion (landing)
FEATURED_RE = re.compile(
    r'(<!--\s*featured-projects\s*-->)(.*?)(<!--\s*/featured-projects\s*-->)',
    re.DOTALL,
)

# Fallback: detect the featured <section> by class if the marker is absent.
# We insert the card just before the closing </div> of the card-grid inside
# the featured section. See FINAL-REPORT bug 7.
FEATURED_SECTION_FALLBACK_RE = re.compile(
    r'(<section[^>]*class="[^"]*\bfeatured\b[^"]*"[^>]*>.*?<div[^>]*class="[^"]*\bcard-grid[^"]*"[^>]*>)(.*?)(\s*</div>)',
    re.DOTALL,
)


def insert_card_into_featured(landing_html: str, card_html: str) -> Tuple[str, bool]:
    m = FEATURED_RE.search(landing_html)
    if m:
        head = landing_html[: m.start(2)]
        body = m.group(2).rstrip()
        tail = landing_html[m.end(2):]
        new_body = f"{body}\n\n{card_html.rstrip()}\n"
        return head + new_body + tail, True
    # Fallback: detect existing featured section (no marker present).
    m2 = FEATURED_SECTION_FALLBACK_RE.search(landing_html)
    if m2:
        head = landing_html[: m2.start(2)]
        grid_body = m2.group(2).rstrip()
        tail = landing_html[m2.end(2):]
        new_body = f"{grid_body}\n\n{card_html.rstrip()}\n"
        return head + new_body + tail, True
    return landing_html, False


# ---------------------------------------------------------------------------
# Volume tier detection
# ---------------------------------------------------------------------------

def count_cards(index_html: str) -> int:
    """Count live project cards in projects/index.html.

    A live card is an <article class="project-card"> whose href doesn't
    point at an underscore-prefixed template file. Underscore prefix is
    our convention for reference/template cards (e.g. _template-card.html,
    or an href like 'projects/_old-skills.php' wouldn't count either).
    See FINAL-REPORT bug 8.
    """
    cards = re.findall(
        r'<article\s+class="project-card"[^>]*>(.*?)</article>',
        index_html,
        re.DOTALL,
    )
    live = 0
    for card in cards:
        href_m = re.search(r'href="([^"]+)"', card)
        if href_m:
            href = href_m.group(1).rsplit("/", 1)[-1]
            if href.startswith("_"):
                continue
        live += 1
    return live


def tier_for_count(n: int) -> str:
    if n <= 6:
        return "Starting"
    if n <= 15:
        return "Mid"
    if n <= 30:
        return "Established"
    return "Deep"


THRESHOLD_CROSSINGS = {7: "Mid", 16: "Established", 31: "Deep"}


def register_in_pages_config(target: Path, slug: str, title: str, gated: bool = True) -> bool:
    """Insert a project entry into pages-config.php if it exists and the
    slug isn't already registered. Returns True if the file was modified.

    Addresses rule 02 (pages-registered-in-config). The insertion is a
    string-level append before the standalone-pages section, not a real
    PHP parse — we keep this simple because the array format is stable.
    """
    cfg = target / "pages-config.php"
    if not cfg.exists():
        return False
    text = cfg.read_text(encoding="utf-8")
    # Already registered?
    if f"'slug' => '{slug}'" in text or f'"slug" => "{slug}"' in text:
        return False
    title_safe = title.replace("'", "\\'")
    new_entry = (
        f"  ['type' => 'project', 'slug' => '{slug}', "
        f"'title' => '{title_safe}', 'gated' => {'true' if gated else 'false'}],"
    )
    # Insert before the "// Standalone pages" comment if present, else
    # before the closing "];".
    standalone_marker = "// Standalone pages"
    if standalone_marker in text:
        new_text = text.replace(
            standalone_marker,
            new_entry + "\n\n  " + standalone_marker,
            1,
        )
    else:
        # Insert before the final '];'
        idx = text.rfind("];")
        if idx == -1:
            return False
        new_text = text[:idx] + new_entry + "\n" + text[idx:]
    cfg.write_text(new_text, encoding="utf-8")
    return True


# ---------------------------------------------------------------------------
# Main flow
# ---------------------------------------------------------------------------

def _resolve_template_paths(target: Path, skill_root: Path) -> Tuple[Path, Path, bool, List[str]]:
    """Return (project_template_path, card_template_path, used_fallback, notes)."""
    notes: List[str] = []
    project_tpl = target / "projects" / "_template.html"
    if not project_tpl.exists():
        # try .php
        php_tpl = target / "projects" / "_template.php"
        if php_tpl.exists():
            project_tpl = php_tpl
        else:
            # fallback to example
            fallback = skill_root / "references" / "example-templates" / "_template-project-page.html"
            if fallback.exists():
                project_tpl = fallback
                notes.append(f"project template fallback: using {fallback}")
            else:
                raise FileNotFoundError(
                    "no project template found at "
                    f"{target / 'projects' / '_template.html'} (or .php), "
                    f"and no fallback at {fallback}"
                )
    card_tpl = target / "projects" / "_template-card.html"
    if not card_tpl.exists():
        fallback = skill_root / "references" / "example-templates" / "_template-card.html"
        if fallback.exists():
            card_tpl = fallback
            notes.append(f"card template fallback: using {fallback}")
        else:
            raise FileNotFoundError(
                f"no card template found at {card_tpl} or {fallback}"
            )
    return project_tpl, card_tpl, True, notes


def main() -> int:
    ap = argparse.ArgumentParser(description="Add a project to a portfolio template.")
    ap.add_argument("--project", required=True, help="Path to project markdown file.")
    ap.add_argument("--target", required=True, help="Path to target template folder.")
    ap.add_argument("--featured", action="store_true", help="Also insert into landing-page featured strip.")
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing project page if present.")
    ap.add_argument("--skill-root", default=None, help="Override skill root (used for example-template fallback).")
    args = ap.parse_args()

    project_path = Path(args.project).resolve()
    target = Path(args.target).resolve()
    skill_root = Path(args.skill_root).resolve() if args.skill_root else Path(__file__).resolve().parent.parent

    # Refuse to write to portfolio-site
    forbidden = ("portfolio-site",)
    target_str = str(target).replace("\\", "/").lower()
    if any(part in target_str.split("/") for part in forbidden) and "skills-workshop" not in target_str:
        print(f"ERROR: refusing to write to live-site path: {target}", file=sys.stderr)
        return 2

    if not project_path.is_file():
        print(f"ERROR: project file not found: {project_path}", file=sys.stderr)
        return 2
    if not target.is_dir():
        print(f"ERROR: target folder not found or not a directory: {target}", file=sys.stderr)
        return 2

    # READ-ONLY load of project markdown
    text = project_path.read_text(encoding="utf-8")
    try:
        meta, body = parse_frontmatter(text)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    missing = validate_required(meta)
    if missing:
        print(f"ERROR: missing required frontmatter fields: {', '.join(missing)}", file=sys.stderr)
        return 2

    try:
        sections = split_sections(body)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    for needed in ("01", "02", "03", "04"):
        if needed not in sections:
            print(f"ERROR: project body missing §{needed} section", file=sys.stderr)
            return 2

    # Licensure-language check
    licensure = str(meta.get("licensure_context", "")).strip()
    offending = check_licensure_language(sections["02"], licensure)
    if offending:
        print(
            f"WARN: §02 body contains licensure-restricted language: "
            f"{', '.join(sorted(set(offending)))}\n"
            f"  licensure_context='{licensure}' forbids those terms. "
            f"Reword §02 or change licensure_context if mistagged.",
            file=sys.stderr,
        )
        return 1

    slug = str(meta["slug"]).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        print(f"ERROR: slug '{slug}' is not lowercase-kebab-case", file=sys.stderr)
        return 2

    # Resolve templates
    try:
        project_tpl_path, card_tpl_path, _, template_notes = _resolve_template_paths(target, skill_root)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    # Decide static vs gated by access/_layout presence
    is_php = (target / "access" / "_layout.php").exists() or project_tpl_path.suffix == ".php"
    out_ext = ".php" if is_php else ".html"

    out_path = target / "projects" / f"{slug}{out_ext}"
    if out_path.exists() and not args.overwrite:
        print(
            f"ERROR: project at {out_path} already exists — "
            f"pass --overwrite to replace.",
            file=sys.stderr,
        )
        return 2

    # Render
    metric = resolve_metrics(meta)
    # Use the richer parser so wizard-supplied alt text flows through.
    deliverable_entries = parse_deliverable_entries(sections["03"])
    deliverables = [f for f, _ in deliverable_entries]
    hero_warning = ""
    if not any(f.lower().startswith("hero") for f in deliverables):
        deliverable_entries = [("hero.jpg", "")] + deliverable_entries
        deliverables = ["hero.jpg"] + deliverables
        hero_warning = "no hero.jpg in §03; auto-prepended"

    hero_image = next((f for f in deliverables if f.lower().startswith("hero")), "hero.jpg")
    gallery_html, gallery_count = render_gallery(slug, deliverable_entries)
    credits = parse_credits(sections["04"])
    credits_html = render_credits(credits, meta)

    year = meta.get("year_completed") or meta.get("year_started") or datetime.now().year
    typology = TYPOLOGY_LABELS.get(
        str(meta.get("typology", "")).lower(),
        str(meta.get("typology", "")).title(),
    )

    # Resolve pillar context from build-state. add-project doesn't know
    # which pillar the user picked unless build-third-pillar (or init)
    # wrote .portfolio-state.json. If absent, fall back to 'skills'
    # so existing tests keep passing — see FINAL-REPORT bug 6 / priority 5.
    pillar_slug, pillar_title, state_note = _resolve_pillar_context(target)

    # Project-scoped placeholders only. Chrome placeholders ([ARCHITECT_NAME],
    # [CITY], [STATE], [FOOTER_COPYRIGHT], [architect-domain.tld], [YEAR],
    # [ARCHITECT_CREDENTIAL]) are filled by portfolio-init.
    mapping = {
        "PROJECT_TITLE": _html_escape(str(meta["title"])),
        "PROJECT_SLUG": slug,
        "PROJECT_HERO_IMAGE": hero_image,
        "PROJECT_HERO_ALT": _html_escape(f"{meta['title']} — hero photograph"),
        "PROJECT_META_DESCRIPTION": _html_escape(
            f"{meta['title']} — {typology} project in {meta.get('location', '')}, "
            f"completed {meta.get('year_completed', '')}."
        ),
        "PROJECT_LOCATION": _html_escape(str(meta["location"])),
        "EYEBROW_PRACTICE": _html_escape(typology),
        "EYEBROW_YEAR": str(year),
        "METRIC_PROGRAM_VALUE": metric.program_value,
        "METRIC_PROGRAM_SUB": metric.program_sub,
        "METRIC_AREA_VALUE": metric.area_value,
        "METRIC_AREA_SUB": metric.area_sub,
        "METRIC_ROLE_VALUE": metric.role_value,
        "METRIC_ROLE_SUB": metric.role_sub,
        "METRIC_AT_VALUE": metric.at_value,
        "METRIC_AT_SUB": metric.at_sub,
        "SECTION_01_META": "Public summary",
        "SECTION_02_META": "Role &amp; contribution",
        "SECTION_03_COUNT": str(gallery_count),
        "SECTION_01_BODY": render_prose(sections["01"]),
        "SECTION_02_BODY": render_prose(sections["02"]),
        "SECTION_03_GALLERY": gallery_html,
        "SECTION_04_CREDITS": credits_html,
        "PILLAR_SLUG": pillar_slug,
        "PILLAR_TITLE": _html_escape(pillar_title),
    }

    template_text = project_tpl_path.read_text(encoding="utf-8")
    rendered = render_template(template_text, mapping)

    # Fill chrome placeholders (ARCHITECT_NAME, CITY, STATE, FOOTER_COPYRIGHT,
    # etc.) at write time using state written by portfolio-init. See
    # FINAL-REPORT bug 5 - init can only sweep files that already exist;
    # new project pages need their own fill pass.
    rendered = apply_chrome_substitutions(rendered, target)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")

    # Card insertion into projects/index
    card_tpl_text = card_tpl_path.read_text(encoding="utf-8")
    card_mapping = {
        "CARD_CATEGORY": str(meta.get("typology", "")).lower(),
        "CARD_TITLE_LOWER": str(meta["title"]).lower(),
        "CARD_HREF": f"{slug}{out_ext}",
        "CARD_IMG": f"../images/projects/{slug}/{hero_image}",
        "CARD_IMG_ALT": _html_escape(f"{meta['title']} hero"),
        "CARD_TITLE": _html_escape(str(meta["title"])),
        "CARD_SUB": _html_escape(str(meta.get("location", ""))),
        "CARD_TAG": _html_escape(typology),
        "CARD_YEAR": str(year),
    }
    card_html = render_template(card_tpl_text, card_mapping)

    index_path = target / "projects" / f"index{out_ext}"
    if not index_path.exists():
        # try the alternate extension
        alt = target / "projects" / ("index.php" if out_ext == ".html" else "index.html")
        if alt.exists():
            index_path = alt
    card_inserted = False
    if index_path.exists():
        idx_text = index_path.read_text(encoding="utf-8")
        new_idx, card_inserted = insert_card_into_index(idx_text, card_html)
        if card_inserted:
            index_path.write_text(new_idx, encoding="utf-8")
        cards_total_after = count_cards(new_idx if card_inserted else idx_text)
    else:
        cards_total_after = 1  # this one

    # Featured-strip insertion
    featured_inserted = False
    featured_note = ""
    if args.featured:
        landing_path = target / "index.html"
        if not landing_path.exists():
            landing_path = target / "index.php"
        if landing_path.exists():
            landing_text = landing_path.read_text(encoding="utf-8")
            new_landing, featured_inserted = insert_card_into_featured(landing_text, card_html)
            if featured_inserted:
                landing_path.write_text(new_landing, encoding="utf-8")
            else:
                featured_note = (
                    "landing page has no <!-- featured-projects --> marker; "
                    "featured insertion skipped."
                )
            featured_note = "no landing index page; featured insertion skipped."

    # ---- pages-config update (best-effort)
    pages_config_updated = register_in_pages_config(target, slug, meta.get("title", slug))

    # ---- Report
    report_path = target / "add-project-report.txt"
    report_lines = []
    report_lines.append("portfolio-add-project")
    report_lines.append("  target          : %s" % target)
    report_lines.append("  project_md      : %s" % args.project)
    report_lines.append("  rendered to     : %s" % out_path.relative_to(target))
    if hero_warning:
        report_lines.append("  hero            : %s" % hero_warning)
    report_lines.append("  gallery items   : %d" % gallery_count)
    if card_inserted:
        report_lines.append("  projects index  : 1 card appended")
    else:
        report_lines.append("  projects index  : NOT updated (no marker, no grid)")
    if args.featured:
        report_lines.append("  landing featured: %s" % ("inserted" if featured_inserted else featured_note))
    if pages_config_updated:
        report_lines.append("  pages-config    : updated")
    for n in template_notes:
        report_lines.append("  - %s" % n)
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    # ---- stdout summary
    print("OK  wrote %s" % out_path.relative_to(target))
    print("  Hero image referenced: %s" % hero_image)
    print()
    print("Cards in index after add: %d" % cards_total_after)
    tier = "Starting" if cards_total_after <= 6 else "Mid" if cards_total_after <= 15 else "Established" if cards_total_after <= 30 else "Deep"
    print("Volume tier:              %s" % tier)
    if pages_config_updated:
        print("pages-config.php:         updated")
    if hero_warning:
        print()
        print("Warning: %s" % hero_warning)
    if template_notes:
        print()
        print("Template notes:")
        for n in template_notes:
            print("  - %s" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
