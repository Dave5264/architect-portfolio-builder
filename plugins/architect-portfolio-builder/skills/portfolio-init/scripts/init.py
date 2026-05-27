#!/usr/bin/env python3
"""
portfolio-init: populate a sanitized portfolio template with identity data
and adapt the layout to the chosen volume tier and palette.

This is the first file-writing skill in Phase 2 of the portfolio build
pipeline. It runs once, immediately after Phase 1's Q&A. Re-running is safe
(idempotent for already-substituted placeholders; structured blocks
re-render the same output from the same inputs).

Hard rules:
- The identity JSON is READ-ONLY.
- The palette CSS templates in references/palette-templates/ are READ-ONLY.
- The target folder is the only thing being written to.
- The script refuses to run against the live portfolio-site/ folder.

Usage:
    python init.py --identity PATH --target PATH --palette NAME

Outputs a verbose log to stdout and an init-report.txt at the target root.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_PALETTES = [
    "monochrome-light",
    "monochrome-dark",
    "warm-light",
    "warm-dark",
    "cool-light",
    "cool-dark",
    "editorial",
    "high-contrast-dark",
]

VALID_VOLUME_TIERS = {"starting", "mid", "established", "deep"}

# Pages whose identity placeholders this skill touches.
# Project detail pages and the third-pillar page are explicitly NOT here.
IDENTITY_PAGES = [
    "index.html",
    "index.php",
    "about.html",
    "about.php",
    "contact.html",
    "contact.php",
    "projects/index.html",
    "projects/index.php",
]

# Practice-area display names (slug -> label).
PRACTICE_AREA_LABELS = {
    "multifamily": "Multifamily",
    "senior-living": "Senior Living",
    "civic": "Civic",
    "healthcare": "Healthcare",
    "mixed-use": "Mixed-Use",
    "adaptive-reuse": "Adaptive Reuse",
    "hospitality": "Hospitality",
    "education": "Education",
    "industrial": "Industrial",
    "single-family": "Single-Family",
    "interiors": "Interiors",
    "other": "Other",
}

# Short descriptions used in the landing-page practice-areas grid cells.
# Generic enough to fit any architect — meant to be visibly bland so users
# rewrite them in Phase 3 polish.
PRACTICE_AREA_DESCRIPTIONS = {
    "multifamily": "Apartment, student housing, and mixed-use residential.",
    "senior-living": "Independent, assisted, and memory-care residential.",
    "civic": "Libraries, community centers, and public buildings.",
    "healthcare": "Clinics, outpatient, and care facilities.",
    "mixed-use": "Mixed-use residential and commercial.",
    "adaptive-reuse": "Adaptive reuse, infill, and renovation.",
    "hospitality": "Hotels, restaurants, and visitor amenities.",
    "education": "Schools, libraries, and learning environments.",
    "industrial": "Industrial, warehouse, and distribution.",
    "single-family": "Custom and small-lot residential.",
    "interiors": "Tenant fit-out and interior architecture.",
    "other": "Specialized practice areas.",
}

# Folders the user marks as protected via the PORTFOLIO_PROTECTED_PATHS
# environment variable (colon-separated on Unix, semicolon-separated on
# Windows). init.py aborts if --target normalises to any of them. Useful
# for keeping the skill from writing into a live site by accident.
def _load_forbidden_targets():
    import os
    sep = ";" if os.name == "nt" else ":"
    raw = os.environ.get("PORTFOLIO_PROTECTED_PATHS", "")
    out = set()
    for p in raw.split(sep):
        p = p.strip()
        if not p:
            continue
        out.add(p.lower().replace("\\", "/").rstrip("/"))
    return out


FORBIDDEN_TARGETS = _load_forbidden_targets()

# ---------------------------------------------------------------------------
# Report data structure
# ---------------------------------------------------------------------------

@dataclass
class Report:
    identity_path: str = ""
    target: str = ""
    palette: str = ""
    volume_tier: str = ""
    files_touched: List[str] = field(default_factory=list)
    substitutions_per_file: List[Tuple[str, Dict[str, int]]] = field(default_factory=list)
    total_substitutions: int = 0
    palette_action: str = ""
    layout_adaptations: List[str] = field(default_factory=list)
    skipped_pages: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    unresolved_placeholders: List[Tuple[str, str]] = field(default_factory=list)

    def write(self, out_path: Path) -> None:
        lines: List[str] = []
        lines.append("=" * 78)
        lines.append("portfolio-init report")
        lines.append("=" * 78)
        lines.append(f"identity   : {self.identity_path}")
        lines.append(f"target     : {self.target}")
        lines.append(f"palette    : {self.palette}")
        lines.append(f"vol_tier   : {self.volume_tier}")
        lines.append("")
        lines.append(f"Files touched: {len(self.files_touched)}")
        for p in self.files_touched:
            lines.append(f"  - {p}")
        lines.append("")
        lines.append(f"Total substitutions: {self.total_substitutions}")
        for path, sub_map in self.substitutions_per_file:
            lines.append(f"  {path}")
            for k, v in sorted(sub_map.items()):
                lines.append(f"    {k} x{v}")
        lines.append("")
        lines.append(f"Palette action: {self.palette_action}")
        lines.append("")
        lines.append(f"Layout adaptations ({len(self.layout_adaptations)}):")
        for a in self.layout_adaptations:
            lines.append(f"  - {a}")
        lines.append("")
        if self.skipped_pages:
            lines.append(f"Pages not present in target (skipped):")
            for p in self.skipped_pages:
                lines.append(f"  - {p}")
            lines.append("")
        if self.warnings:
            lines.append(f"Warnings ({len(self.warnings)}):")
            for w in self.warnings:
                lines.append(f"  ! {w}")
            lines.append("")
        if self.unresolved_placeholders:
            lines.append(f"Unresolved placeholders ({len(self.unresolved_placeholders)}):")
            for path, ph in self.unresolved_placeholders:
                lines.append(f"  ? {path}: {ph}")
            lines.append("")
        if self.errors:
            lines.append(f"Errors ({len(self.errors)}):")
            for e in self.errors:
                lines.append(f"  X {e}")
            lines.append("")
        lines.append("=" * 78)
        out_path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Identity validation
# ---------------------------------------------------------------------------

REQUIRED_TOP_LEVEL = [
    "name", "location", "email", "domain",
    "pillar_archetype", "volume_tier", "practice_areas",
    "credentials", "firms_timeline", "positioning_line",
]

def load_identity(path: Path, report: Report) -> Dict:
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SystemExit(f"identity.json failed to parse: {e}")
    missing = [k for k in REQUIRED_TOP_LEVEL if k not in data]
    if missing:
        raise SystemExit(f"identity.json missing required keys: {missing}")
    loc = data.get("location", {})
    if not isinstance(loc, dict) or "city" not in loc or "state" not in loc:
        raise SystemExit("identity.location must be an object with 'city' and 'state'")
    vt = data.get("volume_tier")
    if vt not in VALID_VOLUME_TIERS:
        raise SystemExit(f"identity.volume_tier must be one of {sorted(VALID_VOLUME_TIERS)}, got {vt!r}")
    if vt == "deep":
        report.warnings.append(
            "volume_tier='deep' is out of scope for v1; treating as 'established'. "
            "Re-run portfolio-restructure once the archive layout ships."
        )
    return data


# ---------------------------------------------------------------------------
# Block renderers — structured -> HTML fragments
# ---------------------------------------------------------------------------

def render_practice_area_chips(practice_areas: List[str]) -> str:
    if not practice_areas:
        return ""
    parts = ['<div class="practice-areas-chip-row">']
    for slug in practice_areas:
        label = PRACTICE_AREA_LABELS.get(slug, slug.replace("-", " ").title())
        # data-practice-area mirrors the filter-bar contract on projects/index.html
        parts.append(f'  <span class="chip" data-practice-area="{slug}">{label}</span>')
    parts.append('</div>')
    return "\n".join(parts)


def is_degree_credential(c: Dict) -> bool:
    """Heuristic: a degree credential is anything where the abbreviation
    starts with B./M./Ph or whose issuer mentions 'University'/'College'/
    'Institute'/'School'."""
    abbr = (c.get("abbreviation") or "").strip()
    issuer = (c.get("issuing_body") or "").strip().lower()
    if re.match(r"^(B\.|M\.|Ph\.D|Ph\.|D\.Arch|MArch)", abbr):
        return True
    if any(k in issuer for k in ("university", "college", "institute", "school of")):
        return True
    return False


def render_education_block(credentials: List[Dict]) -> str:
    degrees = [c for c in credentials if is_degree_credential(c)]
    if not degrees:
        return '<p class="meta">No education entries recorded.</p>'
    parts = ['<div class="education-grid">']
    for c in degrees:
        school = (c.get("issuing_body") or "").strip()
        degree = (c.get("abbreviation") or "").strip()
        obtained = c.get("obtained") or ""
        parts.append('  <div class="edu-card">')
        parts.append(f'    <div class="school">{school}</div>')
        if obtained:
            parts.append(f'    <div class="years">{obtained}</div>')
        if degree:
            parts.append(f'    <div class="degree">{degree}</div>')
        parts.append('  </div>')
    parts.append('</div>')
    return "\n".join(parts)


def render_credentials_inline(credentials: List[Dict]) -> str:
    """Compact inline list used in the about-top identity row."""
    if not credentials:
        return ""
    abbrs = [str(c.get("abbreviation", "")).strip() for c in credentials if c.get("abbreviation")]
    # Skip degrees for the inline list — too long. Just licensure/cert codes.
    abbrs = [a for a in abbrs if not re.match(r"^(B\.|M\.|Ph\.|D\.Arch|MArch)", a)]
    return " &middot; ".join(abbrs)


def render_memberships_block(memberships: List[Dict]) -> str:
    if not memberships:
        return '<p class="meta">No memberships recorded.</p>'
    parts = ['<div class="act-list">']
    for m in memberships:
        org = (m.get("org") or "").strip()
        role = (m.get("role") or "").strip()
        years = (m.get("years") or "").strip()
        parts.append('  <div class="act-item">')
        if org:
            parts.append(f'    <div class="org">{org}</div>')
        if role:
            parts.append(f'    <div class="role">{role}</div>')
        if years:
            parts.append(f'    <div class="years">{years}</div>')
        parts.append('  </div>')
    parts.append('</div>')
    return "\n".join(parts)


def render_credentials_block(credentials: List[Dict]) -> str:
    if not credentials:
        return ""
    parts = ['<div class="credentials-grid">']
    for c in credentials:
        abbr = c.get("abbreviation", "").strip()
        issuer = c.get("issuing_body", "").strip()
        obtained = c.get("obtained", "")
        expires = c.get("expires")
        state = c.get("state")
        # Format label: RA-with-state gets the state appended; everything else
        # just shows the abbreviation.
        if abbr == "RA" and state:
            label = f"RA — {state}"
        else:
            label = abbr
        meta_bits = []
        if obtained:
            meta_bits.append(f"obtained {obtained}")
        if expires:
            meta_bits.append(f"renews {expires}")
        meta = " &middot; ".join(meta_bits) if meta_bits else ""
        parts.append('  <div class="cred-card">')
        parts.append(f'    <span class="label">{label}</span>')
        parts.append(f'    <span class="issuer">{issuer}</span>')
        if meta:
            parts.append(f'    <span class="meta">{meta}</span>')
        parts.append('  </div>')
    parts.append('</div>')
    return "\n".join(parts)


def render_practice_areas_grid(practice_areas: List[str]) -> str:
    """Render the landing-page practice-areas grid from identity.practice_areas.

    The grid cells link to the projects/index.html filter for that slug.
    The card count is intentionally omitted here — it should be derived from
    the actual project list (see kickoff rule about "cross-file derived
    counts cannot be hardcoded"); add-project / restructure can backfill.
    """
    if not practice_areas:
        return ""
    cells: List[str] = []
    for slug in practice_areas:
        label = PRACTICE_AREA_LABELS.get(slug, slug.replace("-", " ").title())
        desc = PRACTICE_AREA_DESCRIPTIONS.get(slug, "")
        cells.append(
            f'    <a href="projects/index.html?filter={slug}" class="practice-cell">\n'
            f'      <div class="practice-row">\n'
            f'        <h3 class="practice-name">{label}</h3>\n'
            f'      </div>\n'
            f'      <p class="practice-desc">{desc}</p>\n'
            f'    </a>'
        )
    return "\n".join(cells)


def render_practice_area_filter_chips(practice_areas: List[str]) -> str:
    """Render the All-Projects filter chips (the 'All' chip plus one per area)."""
    if not practice_areas:
        return ""
    parts = ['      <button class="filter-chip is-active" data-filter="all" role="tab">All</button>']
    for slug in practice_areas:
        label = PRACTICE_AREA_LABELS.get(slug, slug.replace("-", " ").title())
        parts.append(
            f'      <button class="filter-chip" data-filter="{slug}" role="tab">{label}</button>'
        )
    return "\n".join(parts)


def render_firms_timeline(firms_timeline: List[Dict]) -> str:
    if not firms_timeline:
        return ""
    # firms_timeline arrives reverse-chronological by convention; we render in
    # the same order (most recent first).
    parts = ['<div class="experience">']
    for f in firms_timeline:
        name = f.get("name", "").strip()
        role = f.get("role", "").strip()
        start = f.get("start", "")
        end = f.get("end", "")
        end_disp = "present" if str(end).lower() in ("current", "present", "") else end
        date_range = f"{start} &mdash; {end_disp}" if start else end_disp
        parts.append('  <div class="exp-row">')
        parts.append(f'    <div class="exp-years">{date_range}</div>')
        parts.append('    <div class="exp-firm">')
        parts.append(f'      <div class="firm-name">{name}</div>')
        if role:
            parts.append(f'      <div class="firm-role">{role}</div>')
        parts.append('    </div>')
        parts.append('  </div>')
    parts.append('</div>')
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# bio.md parsing
# ---------------------------------------------------------------------------

def parse_bio_to_html(bio_md: str) -> Tuple[str, List[str]]:
    """Convert a bio.md to two outputs:
    (a) a single 'about-bio body' HTML blob (all paragraphs joined), and
    (b) a list of per-paragraph HTML strings (for [BIO_PARAGRAPH_N] slots).

    The bio.md format is plain Markdown — H1 title (stripped), optional bold
    headline (kept as a paragraph), then narrative paragraphs separated by
    blank lines. We do minimal Markdown handling: bold/italic inline,
    paragraph-per-blank-line, and ignore H1 (the about page renders the name
    in its own header).
    """
    if not bio_md or not bio_md.strip():
        return "", []
    text = bio_md.strip()
    # Drop leading H1 (the about page already shows the architect's name)
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
        # Drop following blank lines
        while lines and not lines[0].strip():
            lines = lines[1:]
    text = "\n".join(lines).strip()
    if not text:
        return "", []
    blocks = re.split(r"\n\s*\n", text)
    paragraphs: List[str] = []
    for block in blocks:
        block_lines = [l.strip() for l in block.splitlines() if l.strip()]
        if not block_lines:
            continue
        # Skip markdown-table rows or pure list blocks (bio.md should not have
        # them, but be defensive).
        joined = " ".join(block_lines)
        # Minimal inline conversion
        joined = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", joined)
        joined = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", joined)
        paragraphs.append(f"<p>{joined}</p>")
    body = "\n".join(paragraphs)
    return body, paragraphs


def load_bio(bio_path: Optional[Path]) -> Tuple[str, List[str]]:
    """Read bio.md if present and return (about_bio_body_html, paragraph_list).
    Returns empty values if the path is missing or unreadable."""
    if not bio_path:
        return "", []
    try:
        text = bio_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return "", []
    return parse_bio_to_html(text)


# ---------------------------------------------------------------------------
# Placeholder substitution
# ---------------------------------------------------------------------------

def build_substitution_map(identity: Dict, bio_body_html: str = "", bio_paragraphs: Optional[List[str]] = None) -> Dict[str, str]:
    name = identity.get("name", "").strip()
    name_parts = name.split() if name else [""]
    first = name_parts[0] if name_parts else ""
    last = name_parts[-1] if len(name_parts) > 1 else (name_parts[0] if name_parts else "")
    year = str(datetime.datetime.now().year)
    domain = identity.get("domain", "").strip()
    email = identity.get("email", "").strip()
    phone = identity.get("phone", "").strip() if identity.get("phone") else ""
    city = identity.get("location", {}).get("city", "").strip()
    state = identity.get("location", {}).get("state", "").strip()
    positioning = identity.get("positioning_line", "").strip()
    role_title = identity.get("role_title", "").strip() or "Architect"
    credentials = identity.get("credentials", [])
    practice_areas = identity.get("practice_areas", [])
    firms = identity.get("firms_timeline", [])

    # Derive credential abbreviation for use in titles/wordmarks (e.g. "RA").
    # Falls back to "Architect" if no licensure-style credential is present.
    arch_credential = "Architect"
    for c in credentials:
        ab = (c.get("abbreviation") or "").strip()
        if ab in ("RA", "AIA", "RIBA", "OAA", "MAIBC"):
            arch_credential = ab
            break

    practice_chips = render_practice_area_chips(practice_areas)
    practice_grid_html = render_practice_areas_grid(practice_areas)
    practice_filter_chips_html = render_practice_area_filter_chips(practice_areas)
    credentials_block = render_credentials_block(credentials)
    credentials_inline = render_credentials_inline(credentials)
    education_block = render_education_block(credentials)
    firms_block = render_firms_timeline(firms)
    memberships_block = render_memberships_block(identity.get("memberships", []))
    footer_copyright = f"&copy; {year} {name}, {arch_credential}"

    # Derived about-page strings — generic so they don't impose identity.
    current_firm = firms[0]["name"] if firms and isinstance(firms[0], dict) and firms[0].get("name") else ""
    about_role_line = (
        f"Currently {role_title} at {current_firm} in {city}, {state}."
        if current_firm else
        f"Based in {city}, {state}."
    )
    experience_range = ""
    if firms:
        starts = [f.get("start") for f in firms if isinstance(f, dict) and f.get("start")]
        if starts:
            experience_range = f"{min(starts)} — Present"
    education_count_msg = (
        f"{len([c for c in credentials if is_degree_credential(c)])} institutions"
        if any(is_degree_credential(c) for c in credentials) else "—"
    )
    cert_count = sum(1 for c in credentials if not is_degree_credential(c))
    credentials_count_msg = f"{cert_count} active credentials" if cert_count else "—"

    location_summary = f"{city}, {state}" if (city and state) else (city or state or "")

    sub_map: Dict[str, str] = {
        # Identity
        "[ARCHITECT_NAME]": name,
        "[ARCHITECT_NAME_FIRST]": first,
        "[ARCHITECT_NAME_LAST]": last,
        "[ARCHITECT_SURNAME]": last,
        "[ARCHITECT_CREDENTIAL]": arch_credential,
        "[ROLE_TITLE]": role_title,
        "[architect-domain.tld]": domain,
        "[architect-email]": email,
        "[architect-phone]": phone,
        "[architect-linkedin]": identity.get("linkedin", "").strip() if identity.get("linkedin") else "",
        # Owner-* aliases used by the third-pillar archetype templates and any
        # chrome that calls the architect "owner" of the site. See FINAL-REPORT
        # bug 5 — we unify both grammars on [BRACKETED] and treat OWNER_*
        # as aliases for ARCHITECT_*.
        "[OWNER_NAME]": name,
        "[OWNER_NAME_CAPS]": name.upper() if name else "",
        "[OWNER_NAME_FIRST]": first,
        "[OWNER_NAME_LAST]": last,
        "[OWNER_CREDENTIAL]": arch_credential,
        "[SITE_DOMAIN]": domain,
        # Location
        "[CITY]": city,
        "[STATE]": state,
        "[LOCATION_SUMMARY]": location_summary,
        # Hero / landing copy
        "[POSITIONING_LINE]": positioning,
        "[HERO_SUBLINE]": identity.get("hero_subline", "").strip() if identity.get("hero_subline") else "",
        "[CTA_HEADLINE]": identity.get("cta_headline", "Open to professional conversations."),
        "[CTA_SUBLINE]": identity.get("cta_subline", ""),
        "[CONTACT_HEADLINE]": identity.get("contact_headline", "Open to <span class=\"accent\">professional conversations</span>."),
        "[CONTACT_LEDE]": identity.get("contact_lede", positioning),
        "[CONTACT_AVAILABLE_FOR]": identity.get("contact_available_for", role_title),
        "[ALL_PROJECTS_SUBLINE]": identity.get("all_projects_subline", "A complete index of project experience."),
        # About-page derived copy. If bio.md was provided, its HTML wins;
        # otherwise fall back to identity.about_bio_html or a polite stub.
        "[ABOUT_HEADLINE]": identity.get("about_headline", positioning),
        "[ABOUT_ROLE_LINE]": about_role_line,
        "[ABOUT_BIO_BODY]": bio_body_html or identity.get("about_bio_html", "<p>Bio coming soon.</p>"),
        "[EXPERIENCE_RANGE]": experience_range,
        "[EDUCATION_COUNT]": education_count_msg,
        "[CREDENTIALS_COUNT]": credentials_count_msg,
        # Footer
        "[YEAR]": year,
        "[CURRENT_YEAR]": year,
        "[FOOTER_COPYRIGHT]": footer_copyright,
        # Structured blocks
        "[PRACTICE_AREAS_CHIPS]": practice_chips,
        "[PRACTICE_AREAS_BLOCK]": practice_grid_html,
        "[PRACTICE_AREAS_GRID]": practice_grid_html,
        "[CREDENTIALS_BLOCK]": credentials_block,
        "[CREDENTIALS_INLINE]": credentials_inline,
        "[EDUCATION_BLOCK]": education_block,
        "[FIRMS_TIMELINE_BLOCK]": firms_block,
        "[MEMBERSHIPS_BLOCK]": memberships_block,
    }

    # City aliases — the sanitized template uses multiple variants (CITY_BASE,
    # CITY_PRIMARY, CITY_EMPLOYER, CITY_STUDIO) that all resolve to the same
    # city. Same for state. See FINAL-REPORT bug 2 priority 6.
    for alias in ("CITY_BASE", "CITY_PRIMARY", "CITY_EMPLOYER", "CITY_STUDIO",
                  "CITY_FIRM", "CITY_CURRENT", "REGION"):
        sub_map[f"[{alias}]"] = city
    for alias in ("STATE_BASE", "STATE_PRIMARY", "STATE_EMPLOYER", "STATE_STUDIO",
                  "STATE_NN", "STATE_FIRM", "STATE_CURRENT"):
        sub_map[f"[{alias}]"] = state

    # Firm aliases. firms_timeline is reverse-chronological; firm[0] is current.
    # [FIRM_CURRENT] always resolves to the most recent firm. [FIRM_1..4] map
    # to indices in order (1 = most recent). See FINAL-REPORT bug 2.
    firms_names = []
    for f in firms:
        if isinstance(f, dict) and f.get("name"):
            firms_names.append(str(f["name"]).strip())
    sub_map["[FIRM_CURRENT]"] = firms_names[0] if firms_names else ""
    for i in range(1, 5):
        sub_map[f"[FIRM_{i}]"] = firms_names[i - 1] if i - 1 < len(firms_names) else ""

    # META_VAL_* placeholders are populated by the pillar-page rendering step
    # (read from pillar.md frontmatter and merged in by build_pillar.py).
    # Init only emits empty defaults so they don't render literally if the
    # pillar step hasn't run yet. See FINAL-REPORT bug 5.
    for i in range(1, 6):
        sub_map.setdefault(f"[META_VAL_{i}]", "&mdash;")

    # Bio paragraphs — populated from bio.md if supplied. Unused slots resolve
    # to empty strings so a stale [BIO_PARAGRAPH_N] never renders literally.
    paragraphs = bio_paragraphs or []
    for i in range(1, 9):
        sub_map[f"[BIO_PARAGRAPH_{i}]"] = paragraphs[i - 1] if i - 1 < len(paragraphs) else ""

    return sub_map


# Any [SOMETHING] left over after substitution — used to flag unresolved
# placeholders so verify-clean isn't the first place we hear about them.
UNRESOLVED_RE = re.compile(r"\[[A-Z][A-Z0-9_]+\]|\[architect-[a-z\-]+(?:\.[a-z]+)?\]")

def substitute_in_file(file_path: Path, sub_map: Dict[str, str], report: Report) -> None:
    try:
        original = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        report.errors.append(f"could not read {file_path}: {e}")
        return

    counts: Dict[str, int] = {}
    text = original
    # Apply longest placeholders first so e.g. [ARCHITECT_NAME_FIRST] beats
    # [ARCHITECT_NAME] when both could match the same span.
    for placeholder in sorted(sub_map.keys(), key=len, reverse=True):
        value = sub_map[placeholder]
        if placeholder in text:
            n = text.count(placeholder)
            text = text.replace(placeholder, value)
            counts[placeholder] = n

    if text != original:
        file_path.write_text(text, encoding="utf-8")
        rel = str(file_path)
        report.files_touched.append(rel)
        report.substitutions_per_file.append((rel, counts))
        report.total_substitutions += sum(counts.values())

    # After substitution, scan for any leftover bracketed placeholders.
    # Verify-clean will catch these too, but flagging here saves a round trip.
    for m in UNRESOLVED_RE.findall(text):
        # Skip placeholders this script is not responsible for (project /
        # third-pillar content). Those will be handled by other skills.
        if m in sub_map:
            continue
        report.unresolved_placeholders.append((str(file_path), m))


# ---------------------------------------------------------------------------
# Marker-block fills (structured regions delimited by HTML comments)
# ---------------------------------------------------------------------------

# Generic single-line marker like <!-- practice-areas-grid -->
# We replace EVERYTHING between <!-- foo --> and <!-- /foo --> with the new
# content. If no closing marker is present, we treat the opening as a
# single-shot insertion point and inline-replace.

def fill_marker_block(text: str, marker: str, content: str) -> Tuple[str, int]:
    """Replace the region between <!-- marker --> and <!-- /marker --> with
    content. If no closing marker, insert content after the opening marker.
    Returns (new_text, replacement_count)."""
    open_re = re.compile(r"<!--\s*" + re.escape(marker) + r"\s*-->")
    close_re = re.compile(r"<!--\s*/" + re.escape(marker) + r"\s*-->")
    paired = re.compile(
        r"(<!--\s*" + re.escape(marker) + r"\s*-->)(.*?)(<!--\s*/" + re.escape(marker) + r"\s*-->)",
        re.DOTALL,
    )
    new, n = paired.subn(
        lambda m: f"{m.group(1)}\n{content}\n    {m.group(3)}",
        text,
    )
    if n == 0:
        # No paired marker — try inserting after the opening marker only.
        if open_re.search(text):
            new, n = open_re.subn(
                lambda m: m.group(0) + "\n" + content,
                text,
                count=1,
            )
    return new, n


def fill_markers_in_landing(target: Path, identity: Dict, sub_map: Dict[str, str], report: Report) -> None:
    landing = target / "index.html"
    if not landing.exists():
        landing = target / "index.php"
    if not landing.exists():
        return
    text = landing.read_text(encoding="utf-8")
    practice_areas = identity.get("practice_areas", [])

    # Practice areas grid
    grid_html = render_practice_areas_grid(practice_areas)
    text, n_grid = fill_marker_block(text, "practice-areas-grid", grid_html)
    if n_grid:
        report.layout_adaptations.append(
            f"filled <!-- practice-areas-grid --> with {len(practice_areas)} area(s) on index"
        )

    landing.write_text(text, encoding="utf-8")


def fill_markers_in_projects_index(target: Path, identity: Dict, report: Report) -> None:
    for rel in ("projects/index.html", "projects/index.php"):
        page = target / rel
        if not page.exists():
            continue
        text = page.read_text(encoding="utf-8")
        chips = render_practice_area_filter_chips(identity.get("practice_areas", []))
        text, n = fill_marker_block(text, "practice-area-filter-chips", chips)
        if n:
            report.layout_adaptations.append(
                f"filled <!-- practice-area-filter-chips --> on {rel}"
            )
        page.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Recursive simple-placeholder sweep — addresses Bug 3 (CSS comments, access/*
# pages, anywhere [ARCHITECT_NAME] / [ARCHITECT_NAME_LAST] / [CITY] / [STATE]
# might lurk that the hand-curated IDENTITY_PAGES list misses).
# ---------------------------------------------------------------------------

SIMPLE_SWEEP_KEYS = (
    "[ARCHITECT_NAME]",
    "[ARCHITECT_NAME_LAST]",
    "[ARCHITECT_NAME_FIRST]",
    "[ARCHITECT_CREDENTIAL]",
    "[ARCHITECT_SURNAME]",
    "[OWNER_NAME]",
    "[OWNER_NAME_CAPS]",
    "[OWNER_NAME_FIRST]",
    "[OWNER_NAME_LAST]",
    "[OWNER_CREDENTIAL]",
    "[CITY]",
    "[CITY_BASE]",
    "[CITY_PRIMARY]",
    "[CITY_EMPLOYER]",
    "[CITY_STUDIO]",
    "[CITY_FIRM]",
    "[CITY_CURRENT]",
    "[REGION]",
    "[STATE]",
    "[STATE_BASE]",
    "[STATE_PRIMARY]",
    "[STATE_EMPLOYER]",
    "[STATE_STUDIO]",
    "[STATE_NN]",
    "[STATE_FIRM]",
    "[STATE_CURRENT]",
    "[LOCATION_SUMMARY]",
    "[SITE_DOMAIN]",
    "[YEAR]",
    "[CURRENT_YEAR]",
    "[FIRM_CURRENT]",
    "[FIRM_1]",
    "[FIRM_2]",
    "[FIRM_3]",
    "[FIRM_4]",
    "[architect-domain.tld]",
    "[architect-email]",
    "[architect-linkedin]",
)
SWEEP_EXTENSIONS = {".html", ".htm", ".php", ".css", ".js", ".md", ".txt", ".xml", ".svg", ".json"}
SWEEP_SKIP_DIRS = {"node_modules", ".git", "_archetypes", "examples"}


def recursive_simple_sweep(target: Path, sub_map: Dict[str, str], report: Report) -> None:
    """Walk target/, find all text files, replace the SIMPLE_SWEEP_KEYS
    in any of them. Used for chrome that isn't on the IDENTITY_PAGES list."""
    swept_keys = {k: sub_map[k] for k in SIMPLE_SWEEP_KEYS if k in sub_map}
    if not swept_keys:
        return
    n_files = 0
    for path in target.rglob("*"):
        if path.is_dir():
            continue
        if any(part in SWEEP_SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in SWEEP_EXTENSIONS:
            continue
        # Skip the IDENTITY_PAGES (already handled with the full sub_map)
        try:
            rel = path.relative_to(target).as_posix()
        except ValueError:
            continue
        if rel in IDENTITY_PAGES:
            continue
        try:
            original = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        text = original
        for k, v in swept_keys.items():
            if k in text:
                text = text.replace(k, v)
        if text != original:
            path.write_text(text, encoding="utf-8")
            n_files += 1
    if n_files:
        report.layout_adaptations.append(
            f"recursive sweep updated simple placeholders in {n_files} additional file(s)"
        )


# ---------------------------------------------------------------------------
# Shared state file (read/written by every chain skill so they can pass
# context without CLI flag plumbing). See FINAL-REPORT priority 5.
# ---------------------------------------------------------------------------

STATE_FILE = ".portfolio-state.json"


def update_state(target: Path, key: str, value) -> None:
    import json as _json
    p = target / STATE_FILE
    state = {}
    if p.exists():
        try:
            state = _json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    state[key] = value
    p.write_text(_json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


# ---------------------------------------------------------------------------
# Palette swap
# ---------------------------------------------------------------------------

def install_palette(skill_dir: Path, target: Path, palette: str, report: Report) -> None:
    palette_src = skill_dir / "references" / "palette-templates" / f"{palette}.css"
    if not palette_src.exists():
        msg = f"palette template not found: {palette_src}"
        report.warnings.append(msg)
        report.palette_action = f"skipped (missing template)"
        return
    target_css_dir = target / "css"
    target_css_dir.mkdir(parents=True, exist_ok=True)
    theme_dst = target_css_dir / "theme.css"
    shutil.copyfile(palette_src, theme_dst)
    report.palette_action = f"copied {palette}.css -> css/theme.css"

    # If pages still link an explicit per-palette CSS (e.g. css/themes/X.css),
    # rewrite those to point at css/theme.css so future restyles only need to
    # touch one file.
    theme_link_re = re.compile(
        r'<link\s+rel="stylesheet"\s+href="(?:\.\./)?css/themes/[a-z\-]+\.css"\s*/?>'
    )
    rewritten = 0
    for page_rel in IDENTITY_PAGES:
        page = target / page_rel
        if not page.exists():
            continue
        text = page.read_text(encoding="utf-8")
        new_text, n = theme_link_re.subn(
            lambda m: m.group(0).replace(
                re.search(r"css/themes/[a-z\-]+\.css", m.group(0)).group(0),
                ("../" if "/" in page_rel else "") + "css/theme.css",
            ),
            text,
        )
        if n > 0:
            page.write_text(new_text, encoding="utf-8")
            rewritten += n
    if rewritten:
        report.palette_action += f"; rewrote {rewritten} theme link(s) to css/theme.css"


# ---------------------------------------------------------------------------
# Legacy templated content clearing (FINAL-REPORT priority 3 / bug 4)
# ---------------------------------------------------------------------------

# Sanitized templates from the live site land with placeholder project files
# named project-title-<N>(.php|.html) in projects/, plus matching card markup
# inside projects/index.html and any hardcoded featured cards on index.html.
# The starting-tier user has zero of these so they all need to go before
# add-project starts populating the index from scratch.
#
# The deletion is defensive: only filenames matching the project-title-*
# pattern get removed. User project pages (which always have a real slug like
# westwood-branch-library.php) are never touched.

PROJECT_TITLE_PATTERN = re.compile(r"^project-title-[a-z0-9\-]+\.(html|php)$", re.IGNORECASE)


def clear_legacy_project_content(target: Path, report: Report) -> None:
    """Remove sanitized-template scaffolding so add-project starts clean.

    Actions:
      1. Delete every projects/project-title-*.{html,php} file.
      2. Strip any leftover project-card <article> blocks whose href points
         at a project-title-*.{html,php} file (these live in projects/index.html
         and on index.html's featured strip).
      3. If projects/index.html now has zero cards, ensure the <!-- projects-grid -->
         marker comment is left behind so add-project can find the insertion point.

    Every deletion is logged to report.layout_adaptations.
    """
    projects_dir = target / "projects"
    if not projects_dir.is_dir():
        return

    deleted_files: List[str] = []
    for child in sorted(projects_dir.iterdir()):
        if not child.is_file():
            continue
        if PROJECT_TITLE_PATTERN.match(child.name):
            try:
                child.unlink()
                deleted_files.append(str(child))
            except OSError as e:
                report.warnings.append(f"could not delete {child}: {e}")

    if deleted_files:
        report.layout_adaptations.append(
            f"deleted {len(deleted_files)} legacy project-title-*.* file(s)"
        )
        for p in deleted_files:
            report.layout_adaptations.append(f"  removed: {p}")

    # Strip card <article> blocks that reference project-title-* files. The
    # template's projects/index.html and index.html are both candidates; do
    # both with the same pass.
    stripped_blocks = 0
    for page_rel in ("projects/index.html", "projects/index.php", "index.html", "index.php"):
        page = target / page_rel
        if not page.exists():
            continue
        try:
            text = page.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        new_text, n = _strip_legacy_card_blocks(text)
        if n > 0:
            page.write_text(new_text, encoding="utf-8")
            stripped_blocks += n
            report.layout_adaptations.append(
                f"removed {n} legacy project-card block(s) from {page_rel}"
            )

    if not deleted_files and stripped_blocks == 0:
        # Nothing to do; record it so the report is honest.
        report.layout_adaptations.append(
            "legacy-content sweep: no project-title-* files or stale cards found"
        )


# Match an <article class="project-card"> ... </article> block whose href
# points at a project-title-*.(html|php) file. We don't try to balance nested
# articles — the card markup is flat in the sanitized template.
LEGACY_CARD_BLOCK_RE = re.compile(
    r"<article[^>]*class=\"[^\"]*project-card[^\"]*\"[^>]*>"
    r"(?:(?!</article>).)*?"
    r"href=\"[^\"]*project-title-[a-z0-9\-]+\.(?:html|php)\""
    r"(?:(?!</article>).)*?</article>",
    re.IGNORECASE | re.DOTALL,
)

# Also match plain <a class="card"> blocks pointing at project-title-* files
# (some sanitized templates use this lighter pattern in the featured strip).
LEGACY_ANCHOR_CARD_RE = re.compile(
    r"<a[^>]*class=\"[^\"]*card[^\"]*\"[^>]*href=\"[^\"]*project-title-[a-z0-9\-]+\.(?:html|php)\"[^>]*>"
    r"(?:(?!</a>).)*?</a>",
    re.IGNORECASE | re.DOTALL,
)


def _strip_legacy_card_blocks(text: str) -> Tuple[str, int]:
    """Return (new_text, blocks_removed)."""
    new_text, n1 = LEGACY_CARD_BLOCK_RE.subn("", text)
    new_text, n2 = LEGACY_ANCHOR_CARD_RE.subn("", new_text)
    # Collapse any 3+ blank lines that result from the removal.
    new_text = re.sub(r"\n{3,}", "\n\n", new_text)
    return new_text, n1 + n2


# ---------------------------------------------------------------------------
# Skills-page retirement
# ---------------------------------------------------------------------------
#
# The sanitized template ships with a top-level skills.php (the legacy
# Skills pillar inherited from the live site). build-third-pillar runs after
# init and writes a new pillar page (e.g. community.html) whose slug comes
# from identity.pillar_archetype. If the user picked anything other than
# 'skills' as their pillar, skills.php is dead weight — it still contains
# placeholders, dangling nav links, and contributes a stale entry to verify
# Pass 3.
#
# This step backs skills.php up to _old-skills.php.bak (so a manual recovery
# is still possible) and then *deletes* the original. If the user explicitly
# chose 'skills' as their pillar archetype we leave it alone — build-third-
# pillar will overwrite it with the rendered content.

LEGACY_SKILLS_PAGES = ("skills.php", "skills.html")


def retire_legacy_skills_page(target: Path, identity: Dict, report: Report) -> None:
    """Back up + delete skills.php (or .html) unless the chosen pillar is 'skills'.

    The backup name is _old-<basename>.bak; if a backup already exists we
    don't overwrite it (idempotent re-runs)."""
    chosen = (identity.get("pillar_archetype") or "").strip().lower()
    if chosen == "skills":
        report.layout_adaptations.append(
            "kept skills.* (user chose 'skills' as pillar archetype)"
        )
        return
    for name in LEGACY_SKILLS_PAGES:
        page = target / name
        if not page.exists():
            continue
        bak = target / f"_old-{name}.bak"
        try:
            if not bak.exists():
                shutil.copy2(page, bak)
            page.unlink()
            report.layout_adaptations.append(
                f"retired {name} (backed up to {bak.name}, original deleted)"
            )
        except OSError as e:
            report.warnings.append(f"could not retire {name}: {e}")


# ---------------------------------------------------------------------------
# pages-config.php cleanup
# ---------------------------------------------------------------------------
#
# The sanitized template's pages-config.php ships with ~23 placeholder project
# entries (slug=project-title-NN, title=[PROJECT_TITLE_NN]) — these are
# leftovers from the live-site sanitize pass and the matching .php files were
# already deleted by clear_legacy_project_content above. The orphaned config
# entries still trip Pass 3 placeholder checks.
#
# We strip every entry whose 'slug' value matches project-title-* and leave
# the rest of the config untouched. The file remains valid PHP.

# Matches an array literal entry of the form
#   ['type' => 'project', 'slug' => 'project-title-NN', ... ],
# even when the inner formatting is split across multiple lines. The greedy
# match across [...] is anchored on the surrounding braces because pages-config
# uses one entry per line with a trailing comma in practice; if a future format
# spans lines we still pick up the slug.
_PROJECT_TITLE_ENTRY_RE = re.compile(
    r"\s*\[[^\[\]]*?'slug'\s*=>\s*'project-title-[a-z0-9\-]+'[^\[\]]*?\]\s*,?\s*\n?",
    re.IGNORECASE | re.DOTALL,
)

# Matches any sanitized-template project entry — any entry whose 'title'
# field still contains a [PROJECT_TITLE_*] placeholder. After init has wiped
# the matching project-title-*.php files, these entries are orphans and would
# otherwise contribute [PROJECT_TITLE_NN] tokens to verify Pass 3.
_PROJECT_TITLE_TOKEN_ENTRY_RE = re.compile(
    r"\s*\[[^\[\]]*?'type'\s*=>\s*'project'[^\[\]]*?'title'\s*=>\s*'[^']*\[PROJECT_TITLE_[^']*'[^\[\]]*?\]\s*,?\s*\n?",
    re.IGNORECASE | re.DOTALL,
)


def _count_project_entries(text: str) -> int:
    """Count entries with type=>project in pages-config text."""
    return len(re.findall(r"'type'\s*=>\s*'project'", text, re.IGNORECASE))


def clean_pages_config(target: Path, report: Report) -> None:
    """Strip stale project entries from pages-config.php.

    Two passes:
      (a) entries whose `slug` matches `project-title-*` (mirrors the
          project-title-*.{html,php} files clear_legacy_project_content
          already deleted from projects/).
      (b) entries with type=project whose `title` still contains an
          unreplaced `[PROJECT_TITLE_*]` placeholder (sanitized leftovers
          whose slug happens to be a real-looking one like
          'old-hawthorne-residences').

    The file is expected at <target>/pages-config.php. If it does not
    exist this step is a no-op. The result is logged as an entry-count
    delta (before -> after)."""
    cfg = target / "pages-config.php"
    if not cfg.exists():
        return
    try:
        text = cfg.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        report.warnings.append(f"could not read pages-config.php: {e}")
        return
    before = _count_project_entries(text)
    new_text, n_slug = _PROJECT_TITLE_ENTRY_RE.subn("", text)
    new_text, n_title = _PROJECT_TITLE_TOKEN_ENTRY_RE.subn("", new_text)
    n_stripped = n_slug + n_title
    # Collapse 3+ consecutive newlines that the deletions may leave behind.
    new_text = re.sub(r"\n{3,}", "\n\n", new_text)
    after = _count_project_entries(new_text)
    if n_stripped > 0:
        cfg.write_text(new_text, encoding="utf-8")
        report.layout_adaptations.append(
            f"pages-config.php: stripped {n_stripped} stale project entrie(s) "
            f"({before} -> {after} project entries)"
        )
    else:
        report.layout_adaptations.append(
            f"pages-config.php: no stale project entries to strip "
            f"({before} project entries)"
        )


# ---------------------------------------------------------------------------
# Volume-tier layout adaptation
# ---------------------------------------------------------------------------

# init-block markers — see SKILL.md "Volume tier adaptation"
def _block_re(name: str) -> re.Pattern:
    # Matches an HTML comment-bracketed block including the markers.
    # The (.*?) is non-greedy, DOTALL so it spans lines.
    return re.compile(
        r"<!--\s*init-block:" + re.escape(name) + r"\s*-->.*?<!--\s*/init-block:" + re.escape(name) + r"\s*-->",
        re.DOTALL,
    )


def remove_block(target: Path, page_rel: str, block_name: str, report: Report) -> bool:
    """Remove an init-block from a target page. Returns True if removed."""
    page = target / page_rel
    if not page.exists():
        return False
    text = page.read_text(encoding="utf-8")
    new_text, n = _block_re(block_name).subn("", text)
    if n > 0:
        page.write_text(new_text, encoding="utf-8")
        report.layout_adaptations.append(f"removed init-block:{block_name} from {page_rel} ({n}x)")
        return True
    return False


def adapt_layout(target: Path, identity: Dict, report: Report) -> None:
    tier = identity["volume_tier"]
    effective = "established" if tier == "deep" else tier
    n_practice = len(identity.get("practice_areas", []))

    if effective == "starting":
        # Remove "All Projects" nav from every identity-bearing page.
        for page_rel in IDENTITY_PAGES:
            removed = remove_block(target, page_rel, "nav-all-projects", report)
            if not removed and (target / page_rel).exists():
                # only warn once per page where the marker was expected
                pass
        # Remove featured carousel from landing.
        if not remove_block(target, "index.html", "featured-carousel", report):
            if (target / "index.html").exists():
                report.warnings.append(
                    "index.html has no init-block:featured-carousel marker; "
                    "could not remove carousel for starting tier"
                )
        # Remove filter chips wherever they appear.
        for page_rel in ("projects/index.html", "projects/index.php"):
            remove_block(target, page_rel, "filter-chips", report)
        # Optionally: remove the projects-index page entirely. We keep the
        # file (some users still want it as a stub) but mark it as superseded.
        report.layout_adaptations.append(
            "starting tier: landing IS the projects view; "
            "projects/index.* retained as stub if present"
        )

    elif effective == "mid":
        # Keep featured carousel.
        # Remove filtering chips if fewer than 2 practice areas (filter would
        # be uselessly empty).
        if n_practice < 2:
            for page_rel in ("projects/index.html", "projects/index.php"):
                if remove_block(target, page_rel, "filter-chips", report):
                    report.layout_adaptations.append(
                        f"mid tier with only {n_practice} practice area(s): "
                        "removed filter chips"
                    )
        else:
            report.layout_adaptations.append(
                f"mid tier with {n_practice} practice areas: kept filter chips"
            )

    elif effective == "established":
        report.layout_adaptations.append(
            "established tier: kept featured carousel, projects index, filter chips, search"
        )
        if tier == "deep":
            report.layout_adaptations.append(
                "(deep tier requested; treated as established for v1)"
            )

    else:
        report.warnings.append(f"unknown volume_tier {tier!r}; no layout adaptation applied")


# ---------------------------------------------------------------------------
# Main driver
# ---------------------------------------------------------------------------

def normalize_path(p: str) -> str:
    return os.path.normpath(os.path.abspath(p)).lower().replace("\\", "/")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="portfolio-init: populate template with identity")
    ap.add_argument("--identity", required=True, help="absolute path to identity.json")
    ap.add_argument("--target", required=True, help="absolute path to template folder")
    ap.add_argument("--palette", required=True, choices=VALID_PALETTES, help="palette name")
    ap.add_argument("--bio", default=None,
                    help="optional path to bio.md; fills [ABOUT_BIO_BODY] and "
                         "[BIO_PARAGRAPH_N] placeholders on about.{html,php}. "
                         "If omitted, the identity.about_bio_html field is used "
                         "(or a stub).")
    ap.add_argument("--keep-legacy-projects", action="store_true",
                    help="Skip the legacy-project cleanup step. By default init "
                         "deletes projects/project-title-*.{html,php} and clears "
                         "templated project cards from index pages.")
    args = ap.parse_args(argv)

    identity_path = Path(args.identity).resolve()
    target = Path(args.target).resolve()

    # Refuse to write to the live site.
    norm_target = normalize_path(str(target))
    for forbidden in FORBIDDEN_TARGETS:
        if norm_target == normalize_path(forbidden) or norm_target.endswith("/portfolio-site"):
            raise SystemExit(
                f"refusing to run against the live portfolio-site folder: {target}. "
                "Snapshot to test-bundle/ or another working copy first."
            )

    if not identity_path.is_file():
        raise SystemExit(f"identity file not found: {identity_path}")
    if not target.is_dir():
        raise SystemExit(f"target folder not found or not a directory: {target}")

    skill_dir = Path(__file__).resolve().parent.parent

    report = Report(
        identity_path=str(identity_path),
        target=str(target),
        palette=args.palette,
    )

    identity = load_identity(identity_path, report)
    report.volume_tier = identity["volume_tier"]

    # 0. Clear legacy templated project content from the sanitized skeleton.
    # See FINAL-REPORT priority 3 / bug 4.
    if not args.keep_legacy_projects:
        clear_legacy_project_content(target, report)
        # Strip stale project-title-* entries from pages-config.php.
        clean_pages_config(target, report)

    # 0a. Retire skills.php (or .html) unless the user explicitly chose 'skills'
    # as their third pillar. build-third-pillar will write the new pillar page
    # at <pillar>.html / .php; the legacy skills page is dead weight in every
    # other case and contributes [PLACEHOLDER] tokens to verify Pass 3.
    retire_legacy_skills_page(target, identity, report)

    # 0b. Load bio.md if supplied (default: look for bio.md next to identity.json).
    bio_path: Optional[Path] = None
    if args.bio:
        bio_path = Path(args.bio).resolve()
        if not bio_path.is_file():
            report.warnings.append(f"--bio path not found: {bio_path}; ignoring")
            bio_path = None
    else:
        candidate = identity_path.parent / "bio.md"
        if candidate.is_file():
            bio_path = candidate
            report.layout_adaptations.append(f"auto-loaded bio from {candidate}")
    bio_body_html, bio_paragraphs = load_bio(bio_path)

    # 1. Substitute placeholders on the IDENTITY_PAGES chrome.
    sub_map = build_substitution_map(identity, bio_body_html=bio_body_html, bio_paragraphs=bio_paragraphs)
    for page_rel in IDENTITY_PAGES:
        page = target / page_rel
        if not page.exists():
            report.skipped_pages.append(page_rel)
            continue
        substitute_in_file(page, sub_map, report)

    # 1b. Structured marker fills (landing practice-areas grid, filter chips).
    fill_markers_in_landing(target, identity, sub_map, report)
    fill_markers_in_projects_index(target, identity, report)

    # 1c. Recursive sweep for simple placeholders (CSS comments, access/*, etc.)
    recursive_simple_sweep(target, sub_map, report)

    # 2. Install palette CSS.
    install_palette(skill_dir, target, args.palette, report)

    # 3. Adapt layout for the volume tier.
    adapt_layout(target, identity, report)

    # 3b. Write to shared state file so downstream skills can read identity
    # and chosen palette/tier without re-parsing identity.json.
    _state_credential = "Architect"
    for _c in identity.get("credentials", []) or []:
        if isinstance(_c, dict):
            _ab = (_c.get("abbreviation") or "").strip()
            if _ab in ("RA", "AIA", "RIBA", "OAA", "MAIBC"):
                _state_credential = _ab
                break
    update_state(target, "identity", {
        "name": identity.get("name", ""),
        "domain": identity.get("domain", ""),
        "city": identity.get("location", {}).get("city", ""),
        "state": identity.get("location", {}).get("state", ""),
        "credential": _state_credential,
        "role_title": identity.get("role_title", "").strip() or "Architect",
    })
    update_state(target, "palette", args.palette)
    update_state(target, "volume_tier", identity.get("volume_tier", ""))

    # 4. Write report.
    report.write(target / "init-report.txt")

    # 5. Stdout summary for the human running this.
    print(f"portfolio-init complete.")
    print(f"  target          : {target}")
    print(f"  palette         : {args.palette}")
    print(f"  volume_tier     : {identity['volume_tier']}")
    print(f"  files touched   : {len(report.files_touched)}")
    print(f"  substitutions   : {report.total_substitutions}")
    print(f"  adaptations     : {len(report.layout_adaptations)}")
    if report.warnings:
        print(f"  WARNINGS        : {len(report.warnings)}")
        for w in report.warnings:
            print(f"    ! {w}")
    if report.unresolved_placeholders:
        print(f"  UNRESOLVED      : {len(report.unresolved_placeholders)} placeholder(s) still present")
    print(f"  report          : {target / 'init-report.txt'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
