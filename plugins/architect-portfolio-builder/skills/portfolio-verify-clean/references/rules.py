"""
Rule check functions for portfolio-verify-clean.

Each rule corresponds to one of the 37 production rules cataloged in
research/REUSABLE-RULES.md. The rules are grouped by the same 10 categories
used in that document.

Contract for a check function:

    def rule_XX_name(target_dir: Path) -> tuple[bool, list[str]]:
        '''One-line summary of what the rule enforces.'''
        failures: list[str] = []
        # ... inspect files under target_dir ...
        return (len(failures) == 0, failures)

Each location string in the returned list should be of the form
'<relative_path>:<line>: <detail>' when possible, so the report can point
the user directly at the offense.

The RULES list at the bottom registers every rule with its id, name,
category, severity, and check function (or None for manual-review rules).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Optional


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

# File-type buckets
HTML_GLOBS = ("*.html", "*.htm", "*.php")
TEXT_LIKE_GLOBS = (
    "*.html", "*.htm", "*.php", "*.md", "*.txt", "*.css", "*.js",
    "*.json", "*.yml", "*.yaml", "*.xml", "*.svg",
)


def _iter_files(target: Path, patterns: tuple[str, ...]) -> list[Path]:
    """Yield files under target matching any of the given glob patterns.

    Files in the verify exclusion list (reports, *.bak, *.OLD*, _archetypes/)
    are dropped. Reference templates (_template-*) are kept here because some
    rules want to inspect them; individual rules skip them via
    _is_template_reference()."""
    out: list[Path] = []
    for pat in patterns:
        out.extend(target.rglob(pat))
    return [p for p in out if p.is_file() and not _is_excluded_for_rules(p)]


def _rel(path: Path, target: Path) -> str:
    try:
        return str(path.relative_to(target)).replace("\\", "/")
    except ValueError:
        return str(path)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# Reference templates (filenames prefixed `_template-`) ship with intentional
# placeholders and unfinished metadata. Rules whose semantics don't make sense
# against them (rule 18 architect_of_record, rule 22 page-slug image-folder
# pairing, rule 29 html_closes_cleanly, rule 37 unique_title_and_description)
# skip these files explicitly.
def _is_template_reference(path: Path) -> bool:
    return path.name.lower().startswith("_template-")


# Files that every rule should skip to mirror the Pass 1/Pass 3 exclusion list
# in verify.py. Reports, backups, OLD copies, and reference templates are all
# considered noise for rule-lint purposes too.
_RULES_REPORT_RX = re.compile(r".*-report\.(?:txt|md)$", re.IGNORECASE)
_RULES_BAK_RX = re.compile(r".*\.bak$", re.IGNORECASE)
_RULES_OLD_RX = re.compile(r".*\.OLD.*", re.IGNORECASE)


def _is_excluded_for_rules(path: Path) -> bool:
    """Skip files that the verifier intentionally excludes from all passes.

    Matches the exclusion policy documented in verify.py. Reference templates
    are NOT excluded here because individual rules opt in via
    _is_template_reference() on a per-rule basis."""
    name = path.name
    if _RULES_REPORT_RX.match(name):
        return True
    if _RULES_BAK_RX.match(name):
        return True
    if _RULES_OLD_RX.match(name):
        return True
    if name == "verify-report.md":
        return True
    # _archetypes/ is skipped at the iterator level.
    for part in path.parts:
        if part == "_archetypes":
            return True
    return False


# --------------------------------------------------------------------------
# Category: Project Metadata & Slug Management (rules 1-2)
# --------------------------------------------------------------------------

def rule_01_canonical_slug(target_dir: Path) -> tuple[bool, list[str]]:
    """Slugs in image folders and page files should be consistent (no variants like 525_elm vs 525-elm)."""
    failures: list[str] = []
    # Collect candidate slugs from project page filenames and image folder names.
    project_pages: set[str] = set()
    for ext in ("*.html", "*.php"):
        for p in (target_dir / "projects").rglob(ext) if (target_dir / "projects").exists() else []:
            slug = p.stem
            project_pages.add(slug)

    image_dirs: set[str] = set()
    images_root = target_dir / "images" / "projects"
    if images_root.exists():
        for d in images_root.iterdir():
            if d.is_dir():
                image_dirs.add(d.name)

    # Each project page should have a matching image folder of the same name.
    for slug in sorted(project_pages):
        if slug in ("index", "all", "all-projects"):
            continue
        if image_dirs and slug not in image_dirs:
            # Look for underscore/hyphen drift.
            candidates = [d for d in image_dirs if d.replace("_", "-") == slug.replace("_", "-")]
            if candidates:
                failures.append(
                    f"projects/{slug}: image folder name drift (found {candidates}, expected {slug})"
                )
    return (len(failures) == 0, failures)


def rule_02_pages_registered_in_config(target_dir: Path) -> tuple[bool, list[str]]:
    """Every project page should be listed in pages-config.php (when access control is enabled)."""
    failures: list[str] = []
    config = next(iter(target_dir.rglob("pages-config.php")), None)
    if config is None:
        # If there is no pages-config.php, this rule is N/A (gating not in use).
        return (True, [])
    config_text = _read_text(config)
    proj_dir = target_dir / "projects"
    if not proj_dir.exists():
        return (True, [])
    for p in proj_dir.rglob("*.php"):
        slug = p.stem
        if slug in ("index", "all"):
            continue
        if slug not in config_text:
            failures.append(f"{_rel(p, target_dir)}: slug '{slug}' not registered in pages-config.php")
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Metric Block (4-cell strip) (rules 3-7)
# --------------------------------------------------------------------------

def rule_03_no_repeated_metric_number(target_dir: Path) -> tuple[bool, list[str]]:
    """Within a single metric block, the same numeric value should not appear in two cells."""
    # Mechanically fragile (depends on knowing the metric block boundary).
    # Implement a conservative heuristic: in any file, look for a metric block
    # marker and check for duplicate large numbers within it.
    failures: list[str] = []
    big_num = re.compile(r"\b\d{1,3}(?:,\d{3})+\b")
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        # Heuristic: find each metric-block region by class="proj-metric"
        # and inspect a small window of HTML around it.
        for m in re.finditer(r'class="[^"]*proj-metric[^"]*"', text):
            window = text[m.start(): m.start() + 1500]
            nums = big_num.findall(window)
            seen: dict[str, int] = {}
            for n in nums:
                seen[n] = seen.get(n, 0) + 1
            for n, c in seen.items():
                if c >= 2:
                    line_no = text.count("\n", 0, m.start()) + 1
                    failures.append(
                        f"{_rel(f, target_dir)}:{line_no}: metric block repeats number '{n}' {c} times"
                    )
    return (len(failures) == 0, failures)


def rule_04_role_not_bim_manager(target_dir: Path) -> tuple[bool, list[str]]:
    """The Role cell of any metric block must not contain 'BIM Manager'."""
    failures: list[str] = []
    pat = re.compile(r"'Role'\s*=>.*?'.*?BIM Manager.*?'", re.IGNORECASE | re.DOTALL)
    alt_pat = re.compile(r">\s*Role\s*<.*?>\s*BIM Manager\s*<", re.IGNORECASE | re.DOTALL)
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            failures.append(f"{_rel(f, target_dir)}:{line_no}: 'BIM Manager' used as Role label")
        for m in alt_pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            failures.append(f"{_rel(f, target_dir)}:{line_no}: 'BIM Manager' used as Role label")
    return (len(failures) == 0, failures)


def rule_05_role_singular(target_dir: Path) -> tuple[bool, list[str]]:
    """Role cell labels one role per project; no commas or 'and' conjunctions."""
    failures: list[str] = []
    # Look for Role-cell label patterns containing commas or ' and '.
    pat = re.compile(
        r"(?:'Role'\s*=>\s*'([^']{0,200})'|>\s*Role\s*<[^>]*>\s*([^<]{0,200})<)",
        re.IGNORECASE,
    )
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        for m in pat.finditer(text):
            role_val = (m.group(1) or m.group(2) or "").strip()
            if "," in role_val or re.search(r"\band\b", role_val, re.IGNORECASE):
                line_no = text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"{_rel(f, target_dir)}:{line_no}: Role cell lists multiple titles: '{role_val}'"
                )
    return (len(failures) == 0, failures)


def rule_06_architect_of_record_naming(target_dir: Path) -> tuple[bool, list[str]]:
    """Use 'Architect of record:' or 'Architects:' — never bare 'Architect:'."""
    failures: list[str] = []
    pat = re.compile(r"(?<![A-Za-z])Architect:\s", re.IGNORECASE)
    for f in _iter_files(target_dir, HTML_GLOBS + ("*.md",)):
        text = _read_text(f)
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            failures.append(
                f"{_rel(f, target_dir)}:{line_no}: ambiguous 'Architect:' label "
                "(use 'Architect of record:' or plural 'Architects:')"
            )
    return (len(failures) == 0, failures)


def rule_07_sf_units(target_dir: Path) -> tuple[bool, list[str]]:
    """Square-foot values include the 'sf' suffix."""
    failures: list[str] = []
    # Look inside metric blocks for big numbers not followed by a unit.
    big_num = re.compile(r"\b(\d{1,3}(?:,\d{3})+)\b(?!\s*(?:sf|gsf|nsf|units|beds|sq|acres))",
                         re.IGNORECASE)
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        for m in re.finditer(r'class="[^"]*proj-metric[^"]*"', text):
            window = text[m.start(): m.start() + 1500]
            for nm in big_num.finditer(window):
                line_no = text.count("\n", 0, m.start() + nm.start()) + 1
                failures.append(
                    f"{_rel(f, target_dir)}:{line_no}: bare number '{nm.group(1)}' in metric block "
                    "(missing 'sf' or other unit)"
                )
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Project Page Structure (rules 8-10)
# --------------------------------------------------------------------------

def rule_08_section01_public(target_dir: Path) -> tuple[bool, list[str]]:
    """Section 01 (public narrative) must not be inside a $has_access conditional."""
    failures: list[str] = []
    proj_dir = target_dir / "projects"
    if not proj_dir.exists():
        return (True, [])
    for f in proj_dir.rglob("*.php"):
        text = _read_text(f)
        # Find each opening of section 01 and verify it is NOT inside a $has_access if-block.
        for m in re.finditer(r'(?:section[\s_-]?01|class="[^"]*\bs01\b)', text, re.IGNORECASE):
            # Walk backwards to find the nearest if(...) or endif.
            before = text[: m.start()]
            # Count open if($has_access) vs endif before this point.
            opens = len(re.findall(r"if\s*\(\s*\$has_access\b", before))
            closes = len(re.findall(r"endif;", before))
            if opens > closes:
                line_no = before.count("\n") + 1
                failures.append(
                    f"{_rel(f, target_dir)}:{line_no}: section 01 appears inside $has_access conditional"
                )
                break
    return (len(failures) == 0, failures)


def rule_09_details_summary_for_collapse(target_dir: Path) -> tuple[bool, list[str]]:
    """Use native <details>/<summary> for collapsed sections, not custom JS toggle classes."""
    failures: list[str] = []
    pat = re.compile(r'class="[^"]*(?:toggle|collapsible|js-collapse)[^"]*"', re.IGNORECASE)
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            failures.append(
                f"{_rel(f, target_dir)}:{line_no}: custom collapse class found — prefer native <details>/<summary>"
            )
    return (len(failures) == 0, failures)


def rule_10_credits_section_public(target_dir: Path) -> tuple[bool, list[str]]:
    """Credits section (section 04) must always be public, never inside $has_access."""
    failures: list[str] = []
    proj_dir = target_dir / "projects"
    if not proj_dir.exists():
        return (True, [])
    for f in proj_dir.rglob("*.php"):
        text = _read_text(f)
        for m in re.finditer(r'(?:section[\s_-]?04|credits|class="[^"]*\bs04\b)', text, re.IGNORECASE):
            before = text[: m.start()]
            opens = len(re.findall(r"if\s*\(\s*\$has_access\b", before))
            closes = len(re.findall(r"endif;", before))
            if opens > closes:
                line_no = before.count("\n") + 1
                failures.append(
                    f"{_rel(f, target_dir)}:{line_no}: credits section appears inside $has_access conditional"
                )
                break
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Gallery & Image Handling (rules 11-13)
# --------------------------------------------------------------------------

# rule_11 (image dimensions/quality) requires PIL — leave as manual.
# rule_12 (hero image variant + .htaccess) — partially checkable; we check hero presence.
def rule_12_hero_image_present(target_dir: Path) -> tuple[bool, list[str]]:
    """Each project image folder should contain a hero image."""
    failures: list[str] = []
    images_root = target_dir / "images" / "projects"
    if not images_root.exists():
        return (True, [])
    for d in images_root.iterdir():
        if not d.is_dir():
            continue
        heroes = list(d.glob("hero.*")) + list(d.glob("hero-*.*"))
        if not heroes:
            failures.append(f"images/projects/{d.name}/: no hero image found")
    return (len(failures) == 0, failures)


def rule_13_no_names_in_alt_or_filenames(target_dir: Path) -> tuple[bool, list[str]]:
    """Alt-text and image filenames should describe content, not name people/firms."""
    # Mechanically fragile (we don't know the names at lint-time once sanitized).
    # We can check the literal placeholder leakage instead — that runs in Pass 3.
    # For Pass 2 we just flag obviously verbose alts that mention a proper noun pattern.
    return (True, [])


# --------------------------------------------------------------------------
# Category: Access Control & Gating (rules 14-16)
# --------------------------------------------------------------------------

def rule_14_dynamic_email_domain(target_dir: Path) -> tuple[bool, list[str]]:
    """Approval-email templates must not hardcode a production domain."""
    failures: list[str] = []
    candidates = list(target_dir.rglob("admin.php")) + list(target_dir.rglob("*email*.php"))
    domain_pat = re.compile(r'https?://[a-z0-9.-]+\.[a-z]{2,}', re.IGNORECASE)
    server_pat = re.compile(r"\$_SERVER\s*\[\s*['\"]HTTP_HOST['\"]")
    for f in candidates:
        text = _read_text(f)
        if not text:
            continue
        # Only flag files that look like they construct an email/link URL.
        if "mail" not in text.lower() and "approve" not in text.lower() and "verify" not in text.lower():
            continue
        for m in domain_pat.finditer(text):
            url = m.group(0)
            # If the same file uses $_SERVER['HTTP_HOST'] somewhere, presume it's parameterized.
            if server_pat.search(text):
                continue
            line_no = text.count("\n", 0, m.start()) + 1
            failures.append(
                f"{_rel(f, target_dir)}:{line_no}: hardcoded domain '{url}' in email-template file "
                "(use $_SERVER['HTTP_HOST'])"
            )
    return (len(failures) == 0, failures)


def rule_15_image_htaccess_present(target_dir: Path) -> tuple[bool, list[str]]:
    """Every project image folder has an .htaccess that gates numbered gallery images."""
    failures: list[str] = []
    images_root = target_dir / "images" / "projects"
    if not images_root.exists():
        return (True, [])
    for d in images_root.iterdir():
        if not d.is_dir():
            continue
        ht = d / ".htaccess"
        if not ht.exists():
            failures.append(f"images/projects/{d.name}/: missing .htaccess")
            continue
        body = _read_text(ht)
        if "hero" not in body.lower():
            failures.append(
                f"images/projects/{d.name}/.htaccess: does not appear to whitelist hero images"
            )
    return (len(failures) == 0, failures)


def rule_16_admin_basic_auth(target_dir: Path) -> tuple[bool, list[str]]:
    """Admin dashboard requires HTTP Basic Auth at the server level."""
    failures: list[str] = []
    admin = next(iter(target_dir.rglob("admin.php")), None)
    if admin is None:
        return (True, [])
    # Look for .htaccess in same dir or a parent.
    found = False
    for parent in [admin.parent, *admin.parents]:
        ht = parent / ".htaccess"
        if ht.exists():
            body = _read_text(ht)
            if "AuthType" in body and "Basic" in body:
                found = True
                break
        if parent == target_dir:
            break
    if not found:
        failures.append(
            f"{_rel(admin, target_dir)}: no Basic Auth block found in any ancestor .htaccess"
        )
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Architect-Specific Language & Licensure (rules 17-18)
# --------------------------------------------------------------------------

def rule_17_unlicensed_language(target_dir: Path) -> tuple[bool, list[str]]:
    """Pre-licensure project pages must not use loaded verbs like 'designed' or 'provided architectural services'."""
    # We can only flag candidate language; classifying which project is pre-licensure
    # requires metadata we don't have inside a generic template. We surface candidate
    # phrases for human review.
    failures: list[str] = []
    pat = re.compile(
        r"\b(?:designed|provided architectural services|conceived the design|architectural design)\b",
        re.IGNORECASE,
    )
    proj_dir = target_dir / "projects"
    if not proj_dir.exists():
        return (True, [])
    for f in _iter_files(proj_dir, HTML_GLOBS):
        text = _read_text(f)
        # Only flag pages explicitly tagged pre-licensure or unlicensed entity.
        if not re.search(r"pre[-_ ]?licensure|unlicensed[-_ ]entity", text, re.IGNORECASE):
            continue
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            failures.append(
                f"{_rel(f, target_dir)}:{line_no}: pre-licensure page uses '{m.group(0)}'"
            )
    return (len(failures) == 0, failures)


def rule_18_architect_of_record_stated(target_dir: Path) -> tuple[bool, list[str]]:
    """Each project page must credit an architect of record or explicitly state 'Not required'."""
    failures: list[str] = []
    proj_dir = target_dir / "projects"
    if not proj_dir.exists():
        return (True, [])
    for f in _iter_files(proj_dir, HTML_GLOBS):
        if f.stem in ("index", "all"):
            continue
        if _is_template_reference(f):
            continue
        text = _read_text(f)
        if re.search(r"Architect of record:\s*\S", text, re.IGNORECASE):
            continue
        if re.search(r"Not required", text, re.IGNORECASE):
            continue
        failures.append(
            f"{_rel(f, target_dir)}: no 'Architect of record:' or 'Not required' statement found"
        )
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Cross-File Consistency (rules 19-21)
# --------------------------------------------------------------------------

def rule_19_practice_area_counts_match(target_dir: Path) -> tuple[bool, list[str]]:
    """Hardcoded practice-area counts on landing must match counts on All Projects."""
    failures: list[str] = []
    landing = None
    for cand in (target_dir / "index.html", target_dir / "index.php"):
        if cand.exists():
            landing = cand
            break
    all_proj = None
    for cand in (target_dir / "projects" / "index.html", target_dir / "projects" / "index.php"):
        if cand.exists():
            all_proj = cand
            break
    if landing is None or all_proj is None:
        return (True, [])
    landing_text = _read_text(landing)
    all_text = _read_text(all_proj)
    # Extract pairs like <p class="practice-count">11 Projects</p> near a sibling header.
    landing_pairs = re.findall(
        r'>([A-Za-z][A-Za-z &/\-]+)<[^>]*>.{0,200}?practice-count[^>]*>(\d+)\s*Projects?',
        landing_text,
        re.IGNORECASE | re.DOTALL,
    )
    if not landing_pairs:
        return (True, [])
    for category, count_str in landing_pairs:
        count = int(count_str)
        category_norm = category.strip()
        # Count occurrences in the All Projects file matching data-category.
        actual = len(re.findall(
            rf'data-category="[^"]*{re.escape(category_norm)}[^"]*"',
            all_text,
            re.IGNORECASE,
        ))
        if actual != count:
            failures.append(
                f"index: practice-count for '{category_norm}' says {count} but All Projects has {actual}"
            )
    return (len(failures) == 0, failures)


def rule_20_all_card_hrefs_resolve(target_dir: Path) -> tuple[bool, list[str]]:
    """Every card href on All Projects must resolve to an existing project file."""
    failures: list[str] = []
    for cand in (target_dir / "projects" / "index.html", target_dir / "projects" / "index.php"):
        if not cand.exists():
            continue
        text = _read_text(cand)
        hrefs = re.findall(r'href="([^"]+\.(?:html|php))"', text)
        for href in hrefs:
            if href.startswith("http"):
                continue
            # Resolve relative to the index file.
            target_file = (cand.parent / href).resolve()
            if not target_file.exists():
                failures.append(f"projects/index: href '{href}' does not resolve")
    return (len(failures) == 0, failures)


def rule_21_featured_card_categories_match(target_dir: Path) -> tuple[bool, list[str]]:
    """Featured cards on the landing page must have the same category as the corresponding All Projects card."""
    # Requires structured parsing of two pages; we surface a placeholder check
    # that flags any featured card with category text that has no match.
    failures: list[str] = []
    landing = None
    for cand in (target_dir / "index.html", target_dir / "index.php"):
        if cand.exists():
            landing = cand
            break
    all_proj = None
    for cand in (target_dir / "projects" / "index.html", target_dir / "projects" / "index.php"):
        if cand.exists():
            all_proj = cand
            break
    if landing is None or all_proj is None:
        return (True, [])
    landing_text = _read_text(landing)
    all_text = _read_text(all_proj)
    # Featured cards: anchor with class containing 'featured' and a pill text.
    featured = re.findall(
        r'<a[^>]*class="[^"]*featured[^"]*"[^>]*href="([^"]+)"[^>]*>.*?>([A-Za-z][A-Za-z &/\-]+)<',
        landing_text,
        re.DOTALL,
    )
    for href, pill in featured:
        slug = re.sub(r"^.*/", "", href).rsplit(".", 1)[0]
        m = re.search(
            rf'href="[^"]*{re.escape(slug)}\.(?:html|php)"[^>]*data-category="([^"]+)"',
            all_text,
        )
        if m and pill.strip().lower() not in m.group(1).lower():
            failures.append(
                f"landing featured card '{slug}' shows '{pill.strip()}' but All Projects category is '{m.group(1)}'"
            )
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: File Organization & Naming (rules 22-24)
# --------------------------------------------------------------------------

def rule_22_page_slug_matches_image_folder(target_dir: Path) -> tuple[bool, list[str]]:
    """A project page at projects/<slug>.* should have a matching images/projects/<slug>/ folder.

    Severity is WARN, not FAIL: a brand-new starting-tier site that has just
    finished add-project will legitimately not have any images yet. The message
    explicitly points the user at portfolio-add-image to resolve."""
    failures: list[str] = []
    proj_dir = target_dir / "projects"
    images_root = target_dir / "images" / "projects"
    if not proj_dir.exists() or not images_root.exists():
        return (True, [])
    have_dirs = {d.name for d in images_root.iterdir() if d.is_dir()}
    for f in _iter_files(proj_dir, HTML_GLOBS):
        slug = f.stem
        if slug in ("index", "all"):
            continue
        if _is_template_reference(f):
            continue
        if slug not in have_dirs:
            failures.append(
                f"{_rel(f, target_dir)}: no image folder images/projects/{slug}/ yet; "
                "add images via portfolio-add-image"
            )
    return (len(failures) == 0, failures)


def rule_23_gallery_filename_convention(target_dir: Path) -> tuple[bool, list[str]]:
    """Numbered gallery images use NN-descriptive-suffix.jpg with sequential numbering."""
    failures: list[str] = []
    images_root = target_dir / "images" / "projects"
    if not images_root.exists():
        return (True, [])
    name_pat = re.compile(r"^(\d{2})-[a-z0-9-]+\.(?:jpg|jpeg|png|webp)$", re.IGNORECASE)
    for d in images_root.iterdir():
        if not d.is_dir():
            continue
        numbered: list[tuple[int, str]] = []
        for f in d.iterdir():
            if not f.is_file():
                continue
            if f.name.startswith("hero"):
                continue
            if f.name.startswith("."):
                continue
            if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            m = name_pat.match(f.name)
            if not m:
                failures.append(
                    f"images/projects/{d.name}/{f.name}: filename does not match NN-descriptive.jpg"
                )
                continue
            numbered.append((int(m.group(1)), f.name))
        numbered.sort()
        for i, (n, _name) in enumerate(numbered, start=1):
            if n != i:
                failures.append(
                    f"images/projects/{d.name}/: gallery numbering gap at position {i} (file is {n:02d})"
                )
                break
    return (len(failures) == 0, failures)


def rule_24_htaccess_sample_present(target_dir: Path) -> tuple[bool, list[str]]:
    """images/projects/.htaccess.sample must exist as the canonical template."""
    failures: list[str] = []
    images_root = target_dir / "images" / "projects"
    if not images_root.exists():
        return (True, [])
    sample = images_root / ".htaccess.sample"
    if not sample.exists():
        failures.append("images/projects/.htaccess.sample is missing")
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Tooling & Deployment (rules 25-28)
# --------------------------------------------------------------------------

# rule_25 (local PHP dev server testing) — workflow assertion; not file-checkable.
# rule_26 (PHP syntax linting) — needs `php -l`; check if any PHP file has obvious unclosed braces.
def rule_26_php_basic_syntax(target_dir: Path) -> tuple[bool, list[str]]:
    """Detect obvious PHP syntax errors (very rough heuristic — full lint needs `php -l`)."""
    failures: list[str] = []
    for f in target_dir.rglob("*.php"):
        if _is_excluded_for_rules(f):
            continue
        text = _read_text(f)
        # Strip strings/comments very crudely.
        stripped = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
        stripped = re.sub(r"//[^\n]*", "", stripped)
        stripped = re.sub(r"#[^\n]*", "", stripped)
        # Count braces outside of strings — extremely rough.
        opens = stripped.count("{")
        closes = stripped.count("}")
        if opens != closes:
            failures.append(
                f"{_rel(f, target_dir)}: unbalanced braces (open={opens}, close={closes}) — run `php -l`"
            )
    return (len(failures) == 0, failures)


# rule_27 (file permissions on data/) — server-side, not checkable in a template folder.
# rule_28 (.gitignore excludes runtime files) — partially checkable.
def rule_28_gitignore_excludes_runtime(target_dir: Path) -> tuple[bool, list[str]]:
    """.gitignore should exclude data/*.sqlite and similar runtime artifacts."""
    failures: list[str] = []
    gi = target_dir / ".gitignore"
    if not gi.exists():
        # If there's no PHP/SQLite in the bundle this rule is N/A.
        if not list(target_dir.rglob("*.php")):
            return (True, [])
        failures.append(".gitignore is missing")
        return (False, failures)
    body = _read_text(gi)
    must_have = ["data/", "*.sqlite"]
    for pat in must_have:
        if pat not in body:
            failures.append(f".gitignore: missing pattern '{pat}'")
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: HTML Validity & Structure (rules 29-30)
# --------------------------------------------------------------------------

def rule_29_html_closes_cleanly(target_dir: Path) -> tuple[bool, list[str]]:
    """Every HTML file must end with </html> and have a doctype near the top."""
    failures: list[str] = []
    for f in _iter_files(target_dir, ("*.html", "*.htm")):
        if _is_template_reference(f):
            continue
        text = _read_text(f)
        if not text.strip():
            failures.append(f"{_rel(f, target_dir)}: empty file")
            continue
        if "<!doctype" not in text.lower() and "<!DOCTYPE" not in text:
            failures.append(f"{_rel(f, target_dir)}: missing <!DOCTYPE html>")
        # Allow trailing whitespace/newlines.
        if not text.rstrip().lower().endswith("</html>"):
            failures.append(f"{_rel(f, target_dir)}: does not end with </html>")
        # Roughly balanced tag counts for body/html/head.
        for tag in ("html", "head", "body"):
            opens = len(re.findall(rf"<{tag}\b", text, re.IGNORECASE))
            closes = len(re.findall(rf"</{tag}\s*>", text, re.IGNORECASE))
            if opens != closes:
                failures.append(
                    f"{_rel(f, target_dir)}: unbalanced <{tag}> tags (open={opens}, close={closes})"
                )
    return (len(failures) == 0, failures)


def rule_30_no_inline_emphasis_in_prose(target_dir: Path) -> tuple[bool, list[str]]:
    """No <strong>/<em>/<span class='accent'> inside .prose blocks of section 01 or 02."""
    failures: list[str] = []
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        # Find every .prose region (best-effort, non-nested).
        for m in re.finditer(
            r'class="[^"]*\bprose\b[^"]*"[^>]*>(.*?)</(?:div|section|article|p)>',
            text,
            re.DOTALL,
        ):
            chunk = m.group(1)
            if re.search(r"<(?:strong|em)\b", chunk, re.IGNORECASE):
                line_no = text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"{_rel(f, target_dir)}:{line_no}: <strong>/<em> inside .prose block"
                )
            if re.search(r'class="[^"]*\baccent\b[^"]*"', chunk):
                line_no = text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"{_rel(f, target_dir)}:{line_no}: <span class='accent'> inside .prose block"
                )
    return (len(failures) == 0, failures)


def rule_30b_images_have_alt(target_dir: Path) -> tuple[bool, list[str]]:
    """Every <img> tag must have an alt attribute (accessibility baseline)."""
    failures: list[str] = []
    img_pat = re.compile(r"<img\b([^>]*)>", re.IGNORECASE)
    alt_pat = re.compile(r"\balt\s*=", re.IGNORECASE)
    for f in _iter_files(target_dir, HTML_GLOBS):
        text = _read_text(f)
        for m in img_pat.finditer(text):
            if not alt_pat.search(m.group(1)):
                line_no = text.count("\n", 0, m.start()) + 1
                failures.append(f"{_rel(f, target_dir)}:{line_no}: <img> missing alt attribute")
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Image Sourcing & Asset Management (rules 31-32)
# --------------------------------------------------------------------------

# rule_31 (IDML story verification) — workflow rule, not file-checkable.
# rule_32 (multi-project spread splitting) — workflow rule, not file-checkable.


# --------------------------------------------------------------------------
# Category: Project Brief Workflow (rules 33-34)
# --------------------------------------------------------------------------

# rule_33 (asset checklist before building) — workflow, not file-checkable.
# rule_34 (briefs use template structure) — partially checkable if briefs exist.
def rule_34_briefs_follow_template(target_dir: Path) -> tuple[bool, list[str]]:
    """Project briefs should be filled-in copies of NEW-PROJECT-BRIEF.template.md with all sections present."""
    failures: list[str] = []
    briefs_dir = target_dir / "briefs"
    if not briefs_dir.exists():
        return (True, [])
    expected_sections = [
        "Section 0", "Section 1", "Section 2", "Section 3", "Section 4",
        "Section 5", "Section 6", "Section 7", "Section 8", "Section 9", "Section 10",
    ]
    for f in briefs_dir.rglob("*.md"):
        text = _read_text(f)
        missing = [s for s in expected_sections if s not in text]
        if missing:
            failures.append(
                f"{_rel(f, target_dir)}: brief missing sections: {', '.join(missing)}"
            )
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Category: Design & Aesthetic Standards (rule 35)
# --------------------------------------------------------------------------

# rule_35 (hero aspect ratio) — needs PIL to check image dimensions; manual-review.


# --------------------------------------------------------------------------
# Category: Performance & Optimization (rule 36)
# --------------------------------------------------------------------------

# rule_36 (lightbox lazy-loading) — needs runtime/behavioral inspection; manual.


# --------------------------------------------------------------------------
# Category: Metadata & SEO (rule 37)
# --------------------------------------------------------------------------

def rule_37_unique_title_and_description(target_dir: Path) -> tuple[bool, list[str]]:
    """Every project page must have a unique <title> and <meta name='description'>."""
    failures: list[str] = []
    proj_dir = target_dir / "projects"
    if not proj_dir.exists():
        return (True, [])
    titles: dict[str, list[str]] = {}
    descs: dict[str, list[str]] = {}
    for f in _iter_files(proj_dir, HTML_GLOBS):
        if f.stem in ("index", "all"):
            continue
        if _is_template_reference(f):
            continue
        text = _read_text(f)
        tm = re.search(r"<title>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
        dm = re.search(
            r'<meta\s+name="description"\s+content="([^"]*)"',
            text,
            re.IGNORECASE,
        )
        if not tm:
            failures.append(f"{_rel(f, target_dir)}: missing <title> tag")
        else:
            titles.setdefault(tm.group(1).strip(), []).append(_rel(f, target_dir))
        if not dm:
            failures.append(f"{_rel(f, target_dir)}: missing <meta name='description'>")
        else:
            descs.setdefault(dm.group(1).strip(), []).append(_rel(f, target_dir))
    for title, files in titles.items():
        if len(files) > 1:
            failures.append(f"duplicate <title> '{title}' in: {', '.join(files)}")
    for desc, files in descs.items():
        if len(files) > 1:
            failures.append(f"duplicate <meta description> in: {', '.join(files)}")
    return (len(failures) == 0, failures)


# --------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------

RuleFn = Optional[Callable[[Path], tuple[bool, list[str]]]]

RULES: list[dict] = [
    # --- Project Metadata & Slug Management
    {"id": "01", "name": "canonical_slug",
     "severity": "fail", "category": "project_metadata_and_slugs",
     "fn": rule_01_canonical_slug},
    {"id": "02", "name": "pages_registered_in_config",
     "severity": "fail", "category": "project_metadata_and_slugs",
     "fn": rule_02_pages_registered_in_config},

    # --- Metric Block
    {"id": "03", "name": "no_repeated_metric_number",
     "severity": "warn", "category": "metric_block",
     "fn": rule_03_no_repeated_metric_number},
    {"id": "04", "name": "role_not_bim_manager",
     "severity": "fail", "category": "metric_block",
     "fn": rule_04_role_not_bim_manager},
    {"id": "05", "name": "role_singular",
     "severity": "warn", "category": "metric_block",
     "fn": rule_05_role_singular},
    {"id": "06", "name": "architect_of_record_naming",
     "severity": "warn", "category": "metric_block",
     "fn": rule_06_architect_of_record_naming},
    {"id": "07", "name": "sf_units",
     "severity": "warn", "category": "metric_block",
     "fn": rule_07_sf_units},

    # --- Project Page Structure
    {"id": "08", "name": "section01_public",
     "severity": "fail", "category": "project_page_structure",
     "fn": rule_08_section01_public},
    {"id": "09", "name": "details_summary_for_collapse",
     "severity": "info", "category": "project_page_structure",
     "fn": rule_09_details_summary_for_collapse},
    {"id": "10", "name": "credits_section_public",
     "severity": "fail", "category": "project_page_structure",
     "fn": rule_10_credits_section_public},

    # --- Gallery & Image Handling
    {"id": "11", "name": "image_dimensions_and_quality",
     "severity": "warn", "category": "gallery_and_images",
     "fn": None,  # needs PIL — manual review
     "manual_reason": "image dimensions/quality require PIL; spot-check or run a dedicated image-audit script"},
    {"id": "12", "name": "hero_image_present",
     "severity": "warn", "category": "gallery_and_images",
     "fn": rule_12_hero_image_present},
    {"id": "13", "name": "no_names_in_alt_or_filenames",
     "severity": "info", "category": "gallery_and_images",
     "fn": None,
     "manual_reason": "name-detection in alt text overlaps with Pass 1 PII grep; the grep catches real leaks. Subjective phrasing is a human eyeball check."},

    # --- Access Control & Gating
    {"id": "14", "name": "dynamic_email_domain",
     "severity": "fail", "category": "access_control",
     "fn": rule_14_dynamic_email_domain},
    {"id": "15", "name": "image_htaccess_present",
     "severity": "fail", "category": "access_control",
     "fn": rule_15_image_htaccess_present},
    {"id": "16", "name": "admin_basic_auth",
     "severity": "fail", "category": "access_control",
     "fn": rule_16_admin_basic_auth},

    # --- Architect-Specific Language & Licensure
    {"id": "17", "name": "unlicensed_language",
     "severity": "warn", "category": "language_and_licensure",
     "fn": rule_17_unlicensed_language},
    {"id": "18", "name": "architect_of_record_stated",
     "severity": "fail", "category": "language_and_licensure",
     "fn": rule_18_architect_of_record_stated},

    # --- Cross-File Consistency
    {"id": "19", "name": "practice_area_counts_match",
     "severity": "fail", "category": "cross_file_consistency",
     "fn": rule_19_practice_area_counts_match},
    {"id": "20", "name": "all_card_hrefs_resolve",
     "severity": "fail", "category": "cross_file_consistency",
     "fn": rule_20_all_card_hrefs_resolve},
    {"id": "21", "name": "featured_card_categories_match",
     "severity": "warn", "category": "cross_file_consistency",
     "fn": rule_21_featured_card_categories_match},

    # --- File Organization & Naming
    {"id": "22", "name": "page_slug_matches_image_folder",
     "severity": "warn", "category": "file_org_and_naming",
     "fn": rule_22_page_slug_matches_image_folder},
    {"id": "23", "name": "gallery_filename_convention",
     "severity": "warn", "category": "file_org_and_naming",
     "fn": rule_23_gallery_filename_convention},
    {"id": "24", "name": "htaccess_sample_present",
     "severity": "fail", "category": "file_org_and_naming",
     "fn": rule_24_htaccess_sample_present},

    # --- Tooling & Deployment
    {"id": "25", "name": "local_php_dev_server_used",
     "severity": "warn", "category": "tooling_and_deploy",
     "fn": None,
     "manual_reason": "workflow assertion (was the site tested locally before deploy?); not file-checkable"},
    {"id": "26", "name": "php_syntax_clean",
     "severity": "fail", "category": "tooling_and_deploy",
     "fn": rule_26_php_basic_syntax},
    {"id": "27", "name": "data_dir_writable_on_server",
     "severity": "fail", "category": "tooling_and_deploy",
     "fn": None,
     "manual_reason": "server-side permission check; run `ls -ld data/` on production after deploy"},
    {"id": "28", "name": "gitignore_excludes_runtime",
     "severity": "fail", "category": "tooling_and_deploy",
     "fn": rule_28_gitignore_excludes_runtime},

    # --- HTML Validity & Structure
    {"id": "29", "name": "html_closes_cleanly",
     "severity": "fail", "category": "html_validity",
     "fn": rule_29_html_closes_cleanly},
    {"id": "30", "name": "no_inline_emphasis_in_prose",
     "severity": "warn", "category": "html_validity",
     "fn": rule_30_no_inline_emphasis_in_prose},
    {"id": "30b", "name": "images_have_alt",
     "severity": "warn", "category": "html_validity",
     "fn": rule_30b_images_have_alt},

    # --- Image Sourcing & Asset Management
    {"id": "31", "name": "idml_story_verification",
     "severity": "fail", "category": "image_sourcing",
     "fn": None,
     "manual_reason": "IDML story verification is a workflow gate during sourcing; not checkable on the deployed bundle"},
    {"id": "32", "name": "multi_project_spread_split",
     "severity": "fail", "category": "image_sourcing",
     "fn": None,
     "manual_reason": "spatial-proximity image split is a sourcing-time decision; not checkable on the deployed bundle"},

    # --- Project Brief Workflow
    {"id": "33", "name": "brief_asset_checklist_complete",
     "severity": "warn", "category": "brief_workflow",
     "fn": None,
     "manual_reason": "checklist completion is a pre-build human review step"},
    {"id": "34", "name": "briefs_follow_template",
     "severity": "warn", "category": "brief_workflow",
     "fn": rule_34_briefs_follow_template},

    # --- Design & Aesthetic Standards
    {"id": "35", "name": "hero_aspect_ratio_landscape",
     "severity": "info", "category": "design_aesthetic",
     "fn": None,
     "manual_reason": "hero aspect-ratio requires PIL plus visual judgment; eyeball the rendered page"},

    # --- Performance & Optimization
    {"id": "36", "name": "lightbox_lazy_loads",
     "severity": "warn", "category": "performance",
     "fn": None,
     "manual_reason": "lazy-load behavior is runtime/JS - inspect the lightbox source manually"},

    # --- Metadata & SEO
    {"id": "37", "name": "unique_title_and_description",
     "severity": "warn", "category": "metadata_and_seo",
     "fn": rule_37_unique_title_and_description},
]


def mechanically_checkable() -> list[dict]:
    return [r for r in RULES if r["fn"] is not None]


def manual_review_only() -> list[dict]:
    return [r for r in RULES if r["fn"] is None]
