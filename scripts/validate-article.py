#!/usr/bin/env python3
"""CoutureBlush article validator — permanent content-quality gate.

Every new article must pass this before it is committed/pushed by the daily
14:00 build job. CRITICAL findings block publishing (exit 1); WARNINGs do not
but must be reported. Rules and limits live in validation-config.json next to
this script — change the JSON, not the code.

Usage:
    python3 scripts/validate-article.py <article.md> [<article.md> ...]
    python3 scripts/validate-article.py --all            # every article in src/content/articles/
    python3 scripts/validate-article.py --all --report validation-report.txt
    python3 scripts/validate-article.py --all --json validation-report.json
    python3 scripts/validate-article.py --all --check-external   # also HEAD-check external links

Checks (see validation-config.json for limits/severities):
  frontmatter fields, title/description length, unique title/description,
  primary-keyword relevance, proper H1 (layout renders it from the title, so
  the body must contain no '# ' heading), logical H2/H3 hierarchy, US English
  spelling (prose, alt text, pin descriptions, figcaptions AND URL-encoded
  share-link descriptions — the Dec 4 audit fixed the visible copies but the
  encoded href copies were missed), spelling/grammar heuristics, duplicate
  content, internal links (+anchors, github-slugger rules), image alt text
  and file existence, broken links, unsupported factual/cost claims
  (no-figures policy: $ amounts, % figures, currency words and
  'studies show' claims are critical unless allowlisted in the config),
  FAQ quality, and the AI-photo disclosure / image-licensing line.

Exit codes: 0 = no critical findings, 1 = one or more critical findings,
2 = usage error.
"""
import json
import os
import re
import sys
import unicodedata
from urllib.parse import unquote, urlparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SITE_ROOT = os.path.dirname(SCRIPT_DIR)
ARTICLES_DIR = os.path.join(SITE_ROOT, "src", "content", "articles")
PUBLIC_DIR = os.path.join(SITE_ROOT, "public")
CONFIG_PATH = os.path.join(SCRIPT_DIR, "validation-config.json")


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return json.load(fh)


CFG = load_config()


# ---------------------------------------------------------------- findings
class Finding:
    def __init__(self, rule, severity, message, location=""):
        self.rule = rule
        self.severity = severity  # 'critical' | 'warning'
        self.message = message
        self.location = location

    def text(self):
        loc = f" [{self.location}]" if self.location else ""
        return f"  [{self.severity.upper():8}] {self.rule}: {self.message}{loc}"


# ---------------------------------------------------------------- helpers
def slugify_github(text):
    """Replicate github-slugger, which Astro uses for heading ids.

    Lowercase, strip punctuation (incl. &), spaces -> '-', WITHOUT collapsing
    repeated dashes: 'Ombre & Gradient Almond Nails' -> 'ombre--gradient-almond-nails'.
    """
    text = unicodedata.normalize("NFKD", text).lower()
    text = re.sub(r"[\u2000-\u206f\u2e00-\u2e7f\\'!\"#$%&()*+,./:;<=>?@\[\]^`{|}~]", "", text)
    return text.replace(" ", "-")


def parse_frontmatter(text, path):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    raw = m.group(1)
    fm = {}
    for line in raw.split("\n"):
        mm = re.match(r"^([A-Za-z]+):\s*(.*)$", line)
        if not mm:
            continue
        key, val = mm.group(1), mm.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            val = [v.strip().strip("\"'") for v in inner.split(",")] if inner else []
        fm[key] = val
    return fm, text[m.end():]


def strip_html(text):
    return re.sub(r"<[^>]+>", " ", text)


def prose_of(body):
    """Body text as a reader sees it: no HTML, no URLs, no markdown link targets."""
    t = strip_html(body)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
    return t


def word_count(body):
    return len(re.findall(r"[A-Za-z']+", prose_of(body)))


def headings(body):
    """Yield (level, text, line_no) for markdown headings in the body."""
    out = []
    for i, line in enumerate(body.split("\n"), 1):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m:
            out.append((len(m.group(1)), m.group(2).strip(), i))
    return out


def heading_ids(body):
    """github-slugger ids in document order (with -1/-2 dedup suffixes)."""
    seen = {}
    ids = []
    for _, text, _ in headings(body):
        base = slugify_github(text)
        n = seen.get(base, 0)
        seen[base] = n + 1
        ids.append(base if n == 0 else f"{base}-{n}")
    return ids


def faq_section(body):
    m = re.search(r"## Frequently Asked Questions\n(.*?)(?=\n## |\Z)", body, re.S)
    if not m:
        return None
    faqs = []
    for q in re.finditer(r"### (.+?)\n\n(.*?)(?=\n### |\Z)", m.group(1), re.S):
        faqs.append((q.group(1).strip(), q.group(2).strip()))
    return faqs


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


def strip_allowed_claims(text):
    """Remove allowlisted standard facts (e.g. sterling silver is 92.5%
    pure) so the no-figures check only fires on genuinely unsupported
    numbers. The allowlist lives in validation-config.json."""
    out = text
    for allow in CFG["allowed_numeric_claims"]:
        out = out.replace(allow, "")
        out = out.replace(allow.replace(" percent", "%"), "")
    return out


# ---------------------------------------------------------------- per-article
def validate_article(path, all_articles):
    """all_articles: {slug: (fm, body)} for cross-article checks."""
    findings = []
    slug = os.path.splitext(os.path.basename(path))[0]
    rel = os.path.relpath(path, SITE_ROOT)
    text = open(path, encoding="utf-8").read()
    fm, body = parse_frontmatter(text, path)
    if fm is None:
        return [Finding("frontmatter", "critical", "no YAML frontmatter block", rel)]
    title = fm.get("title", "")
    desc = fm.get("description", "")

    def add(rule, severity_key, message, location=""):
        # severity_key is either a literal 'critical'/'warning' or a key
        # into validation-config.json (e.g. 'title_length_severity').
        sev = (severity_key if severity_key in ("critical", "warning")
               else CFG.get(severity_key, "warning"))
        findings.append(Finding(rule, sev, message, location or rel))

    # ---- frontmatter ----
    for field in CFG["required_frontmatter"]:
        if field not in fm or fm[field] in ("", [], None):
            add("frontmatter", "critical",
                f"missing required frontmatter field: {field}")
    if fm.get("category") and fm["category"] not in CFG["valid_categories"]:
        add("frontmatter", "critical",
            f"unknown category '{fm['category']}' (valid: {', '.join(CFG['valid_categories'])})")
    for field in ("pubDate", "updatedDate"):
        if field in fm and not re.match(r"^\d{4}-\d{2}-\d{2}", str(fm[field])):
            add("frontmatter", "critical", f"{field} is not a YYYY-MM-DD date: {fm[field]!r}")

    # ---- title / description length ----
    if title and len(title) > CFG["title_max_chars"]:
        add("title-length", "title_length_severity",
            f"title is {len(title)} chars (max {CFG['title_max_chars']}): {title!r}")
    if desc and len(desc) > CFG["description_max_chars"]:
        add("description-length", "description_length_severity",
            f"description is {len(desc)} chars (max {CFG['description_max_chars']})")
    if title and not re.search(r"\d", title):
        add("title-count", "warning",
            "title shows no design count (house style: titles show the design count)")

    # ---- uniqueness vs all other articles ----
    for other_slug, (ofm, _obody) in all_articles.items():
        if other_slug == slug:
            continue
        if title and norm(title) == norm(ofm.get("title", "")):
            add("unique-title", "duplicate_title_severity",
                f"title duplicates article '{other_slug}'")
        if desc and norm(desc) == norm(ofm.get("description", "")):
            add("unique-description", "duplicate_description_severity",
                f"meta description duplicates article '{other_slug}'")

    # ---- primary keyword relevance (tags[0] is the primary keyword) ----
    tags = fm.get("tags") or []
    if tags:
        kw = str(tags[0]).lower()
        hay = f"{title} {desc}".lower()
        if kw not in hay:
            add("keyword-relevance", "keyword_relevance_severity",
                f"primary keyword {kw!r} appears in neither title nor description")

    # ---- H1: layout renders it from frontmatter title; body must have none ----
    for level, htext, line_no in headings(body):
        if level == 1:
            add("h1", "h1_severity",
                f"body contains an H1 ({htext!r}); the layout renders the H1 from the title",
                f"{rel}:{line_no}")

    # ---- heading hierarchy ----
    prev_level = 0
    seen_h2 = {}
    for level, htext, line_no in headings(body):
        if level == 1:
            continue
        if prev_level and level > prev_level + 1:
            add("heading-hierarchy", "heading_hierarchy_severity",
                f"heading level jumps H{prev_level} -> H{level} ({htext!r})",
                f"{rel}:{line_no}")
        if level == 2:
            if prev_level == 0:
                pass  # first content heading is H2: correct
            if norm(htext) in seen_h2:
                add("heading-hierarchy", "warning",
                    f"duplicate H2 heading {htext!r}", f"{rel}:{line_no}")
            seen_h2[norm(htext)] = line_no
        if level == 3 and prev_level < 2:
            add("heading-hierarchy", "heading_hierarchy_severity",
                f"H3 ({htext!r}) appears before any H2", f"{rel}:{line_no}")
        prev_level = level if level > 1 else prev_level

    # ---- US English spelling ----
    # Scan raw lines AND URL-decoded lines: share-link descriptions are
    # percent-encoded, so '%20colour%20' defeats a plain \b word-boundary
    # match (the '0' in %20 is a word char). Letter-boundary matching fixes it.
    brit = CFG["british_to_us"]
    exceptions = set(CFG.get("british_exceptions", []))
    brit_pat = re.compile(
        r"(?<![A-Za-z])(" + "|".join(sorted(brit, key=len, reverse=True)) + r")(?![A-Za-z])",
        re.I,
    )
    # The raw and decoded scans can hit the same word twice (once encoded,
    # once decoded); report each (line, word) only once.
    seen_spelling = set()
    for label, scan_text in (("raw", text), ("decoded", unquote(text))):
        for i, line in enumerate(scan_text.split("\n"), 1):
            # Spans of /images/... path tokens on THIS line: a hit inside one
            # is a filename hit (warning, reported below), not visible copy.
            # The token stops at & and ? so a share-link's description
            # parameter is never mistaken for part of the filename.
            image_path_spans = [(m2.start(), m2.end())
                                for m2 in re.finditer(r"/images/[^\"'\s)&?]+", line)]
            for m in brit_pat.finditer(line):
                w = m.group(1).lower()
                if w in exceptions:
                    continue
                if any(s <= m.start() < e for s, e in image_path_spans):
                    continue
                if (i, w) in seen_spelling:
                    continue
                seen_spelling.add((i, w))
                add("us-spelling", "us_spelling_severity",
                    f"British spelling {m.group(1)!r} -> {brit[w]!r} ({label} text)",
                    f"{rel}:{i}")
    # filename stems (not reader-visible copy, but part of the URL)
    # NOTE: the path token stops at & and ? so a share-link's description
    # parameter is never mistaken for part of the filename.
    for m in re.finditer(r"/images/[^\"'\s)&?]+", text):
        stem = m.group(0)
        for w, us in brit.items():
            if re.search(rf"(?<![A-Za-z]){re.escape(w)}(?![A-Za-z])", stem, re.I):
                add("us-spelling-filename", "us_spelling_filename_severity",
                    f"British spelling {w!r} in image filename {stem!r} (rename the file)")
                break

    # ---- spelling / grammar heuristics ----
    miss = CFG["common_misspellings"]
    miss_pat = re.compile(
        r"(?<![A-Za-z])(" + "|".join(sorted(miss, key=len, reverse=True)) + r")(?![A-Za-z])",
        re.I,
    )
    prose = prose_of(body)
    for m in miss_pat.finditer(prose):
        add("spelling", "misspelling_severity",
            f"probable misspelling {m.group(1)!r} -> {miss[m.group(1).lower()]!r}")
    # Repeated words: checked line by line, so a word ending one line and
    # starting the next (e.g. a TOC entry followed by its heading) is not
    # flagged. A genuine 'the the' typo sits on one line.
    for line in prose.split("\n"):
        for m in re.finditer(r"\b([A-Za-z]{3,})\s+\1\b", line, re.I):
            if m.group(1).lower() not in ("ha",):
                add("grammar", "warning", f"repeated word {m.group(1)!r} {m.group(1)!r}")
    if re.search(r"\b(TODO|FIXME|XXX|lorem ipsum)\b", text):
        add("grammar", "critical", "placeholder text (TODO/FIXME/lorem) present")
    for i, line in enumerate(prose.split("\n"), 1):
        if "  " in line.strip() and not line.strip().startswith("-"):
            add("grammar", "warning", "double space in prose", f"{rel}:{i}")
            break

    # ---- duplicate content within the article ----
    paras = [norm(p) for p in re.split(r"\n\s*\n", prose) if len(norm(p)) > 40]
    seen_p = {}
    for p in paras:
        if p in seen_p:
            add("duplicate-content", "duplicate_content_severity",
                f"paragraph repeated verbatim: {p[:80]!r}...")
        seen_p[p] = True

    # ---- internal links / anchors / broken links ----
    valid_slugs = set(all_articles)
    valid_cats = set(CFG["valid_categories"])
    ids = set(heading_ids(body))
    internal_count = 0
    external_links = []
    for m in re.finditer(r"\]\(([^)\s]+)\)", body):
        link = m.group(1)
        check_link(link, findings, add, rel, valid_slugs, valid_cats, ids,
                   external_links)
        if link.startswith("/") or link.startswith("#"):
            internal_count += 1
    for m in re.finditer(r'href="([^"]+)"', body):
        link = m.group(1)
        if "pinterest.com/pin/create/button" in link:
            continue  # share endpoint, not a content link
        check_link(link, findings, add, rel, valid_slugs, valid_cats, ids,
                   external_links)
        if link.startswith("/") or link.startswith("#"):
            internal_count += 1
    if internal_count < CFG["min_internal_links"]:
        add("internal-links", "missing_internal_links_severity",
            f"only {internal_count} internal link(s) (minimum {CFG['min_internal_links']})")

    # ---- images: alt text + files exist ----
    hero = fm.get("image", "")
    if hero:
        if hero.startswith("/"):
            if not os.path.exists(os.path.join(PUBLIC_DIR, hero.lstrip("/"))):
                add("image-file", "image_file_severity",
                    f"frontmatter hero image missing on disk: {hero}")
        if not fm.get("heroAlt"):
            add("image-alt", "image_alt_severity",
                "frontmatter image has no heroAlt")
    elif not hero:
        add("image-file", "image_file_severity", "frontmatter has no hero image")
    for m in re.finditer(r"<img ([^>]+)>", body):
        attrs = m.group(1)
        src = re.search(r'src="([^"]+)"', attrs)
        alt = re.search(r'alt="([^"]*)"', attrs)
        srcset = re.search(r'srcset="([^"]+)"', attrs)
        src_val = src.group(1) if src else "?"
        if not alt or not alt.group(1).strip():
            add("image-alt", "image_alt_severity",
                f"<img> without alt text: {src_val}")
        elif alt.group(1).strip().lower() in CFG["generic_alt"]:
            add("image-alt", "warning", f"generic alt text {alt.group(1)!r}: {src_val}")
        if src_val.startswith("/images/"):
            if not os.path.exists(os.path.join(PUBLIC_DIR, src_val.lstrip("/"))):
                add("image-file", "image_file_severity",
                    f"image file missing on disk: {src_val}")
            elif src_val.endswith(".webp") and "-520.webp" not in src_val:
                variant = src_val[:-5] + "-520.webp"
                if not os.path.exists(os.path.join(PUBLIC_DIR, variant.lstrip("/"))):
                    add("image-file", "warning",
                        f"no -520.webp variant for {src_val}")
            if srcset:
                for part in srcset.group(1).split(","):
                    u = part.strip().split(" ")[0]
                    if u.startswith("/images/") and not os.path.exists(
                        os.path.join(PUBLIC_DIR, u.lstrip("/"))
                    ):
                        add("image-file", "image_file_severity",
                            f"srcset image missing on disk: {u}")
        elif src_val.startswith("http"):
            host = urlparse(src_val).netloc
            if host not in CFG["allowed_image_hosts"] and not host.endswith(".coutureblush.com"):
                add("image-licensing", "critical",
                    f"externally hosted image (licensing unvetted): {src_val}")
        pin_media = re.search(r'data-pin-media="([^"]+)"', attrs)
        if pin_media and "coutureblush.com" not in pin_media.group(1):
            add("image-licensing", "warning",
                f"data-pin-media is not a coutureblush.com URL: {pin_media.group(1)[:80]}")

    # ---- unsupported factual / cost claims (no-figures policy) ----
    claim_text = strip_allowed_claims(prose)
    for pat in CFG["unsupported_claim_patterns"]:
        for m in re.finditer(pat, claim_text, re.I):
            ctx = claim_text[max(0, m.start() - 60): m.end() + 60].replace("\n", " ")
            add("unsupported-claim", "unsupported_claim_severity",
                f"unsupported numerical/factual claim {m.group(0)!r}: ...{ctx.strip()}...")
            break  # one finding per pattern is enough to block + point at it

    # ---- FAQ quality ----
    faqs = faq_section(body)
    if faqs is None:
        add("faq", "faq_missing_severity", "no 'Frequently Asked Questions' section")
    else:
        if len(faqs) < CFG["min_faqs"]:
            add("faq", "faq_missing_severity",
                f"only {len(faqs)} FAQ(s) (minimum {CFG['min_faqs']})")
        seen_q = set()
        for q, a in faqs:
            if not q.endswith("?"):
                add("faq", "faq_quality_severity",
                    f"FAQ question does not end with '?': {q!r}")
            if len(a.split()) < CFG["min_faq_answer_words"]:
                add("faq", "faq_quality_severity",
                    f"FAQ answer is very short ({len(a.split())} words): {q!r}")
            if norm(q) in seen_q:
                add("faq", "critical", f"duplicate FAQ question: {q!r}")
            seen_q.add(norm(q))
            # cost figures inside FAQ answers are the #3 no-figures rule
            # (standard facts from the allowlist, e.g. 92.5% sterling, don't count)
            a_clean = strip_allowed_claims(a)
            for pat in CFG["unsupported_claim_patterns"][:4]:
                if re.search(pat, a_clean, re.I):
                    add("faq-cost-figure", "critical",
                        f"FAQ answer contains a cost/number figure: {q!r}")
                    break
        # cross-article duplicate FAQ questions/answers
        for other_slug, (_ofm, obody) in all_articles.items():
            if other_slug == slug:
                continue
            ofaqs = faq_section(obody) or []
            for oq, oa in ofaqs:
                for q, a in faqs:
                    if norm(q) == norm(oq):
                        add("duplicate-content", "duplicate_content_severity",
                            f"FAQ question duplicates article '{other_slug}': {q!r}")
                    if len(a) > 60 and norm(a) == norm(oa):
                        add("duplicate-content", "duplicate_content_severity",
                            f"FAQ answer duplicates article '{other_slug}': {q!r}")

    # ---- image licensing: AI-photo disclosure ----
    if not re.search(CFG["disclosure_regex"], body, re.S):
        add("image-licensing", "disclosure_severity",
            "AI-photo disclosure line missing (must state the images are AI-generated)")

    # ---- word count ----
    wc = word_count(body)
    if wc < CFG["min_words"]:
        add("word-count", "critical",
            f"article is only {wc} words (minimum {CFG['min_words']})")
    elif wc > CFG["max_words"]:
        add("word-count", "word_count_severity",
            f"article is {wc} words (house range tops at {CFG['max_words']})")

    return findings


def check_link(link, findings, add, rel, valid_slugs, valid_cats, ids, external_links):
    if link.startswith("#"):
        anchor = link[1:]
        if anchor and anchor not in ids:
            add("broken-link", "internal_link_severity",
                f"anchor link #{anchor} matches no heading in this article")
        return
    if link.startswith("/articles/"):
        parts = [p for p in link.split("/") if p]
        slug = parts[1] if len(parts) > 1 else ""
        if slug not in valid_slugs:
            add("broken-link", "internal_link_severity",
                f"internal link to missing article: {link}")
        return
    if link.startswith("/category/"):
        parts = [p for p in link.split("/") if p]
        cat = parts[1] if len(parts) > 1 else ""
        if cat not in valid_cats:
            add("broken-link", "internal_link_severity",
                f"internal link to unknown category: {link}")
        return
    if link.startswith("https://coutureblush.com/articles/"):
        slug = link.rstrip("/").split("/")[-1]
        if slug not in valid_slugs:
            add("broken-link", "internal_link_severity",
                f"absolute link to missing article: {link}")
        return
    if link.startswith("http://"):
        add("broken-link", "critical", f"insecure http:// link: {link}")
        return
    if link.startswith("https://"):
        external_links.append(link)
        return
    if link.startswith("/"):
        return  # other site-root paths (/, /blog/, /about/) — Astro pages, not articles
    # relative links inside articles are not used; flag them
    add("broken-link", "warning", f"relative link (use a root-relative path): {link}")


# ---------------------------------------------------------------- driver
def load_all_articles():
    out = {}
    for name in sorted(os.listdir(ARTICLES_DIR)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(ARTICLES_DIR, name)
        text = open(path, encoding="utf-8").read()
        fm, body = parse_frontmatter(text, path)
        out[os.path.splitext(name)[0]] = (fm or {}, body)
    return out


def check_external_links(external_links):
    """Optional HEAD check (off by default: slow and network-dependent)."""
    import urllib.request
    bad = []
    for link in sorted(set(external_links)):
        if "pinterest.com" in link:
            continue
        try:
            req = urllib.request.Request(link, method="HEAD")
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status >= 400:
                    bad.append((link, resp.status))
        except Exception as exc:  # noqa: BLE001 - report, don't crash
            bad.append((link, str(exc)[:80]))
    return bad


def main(argv):
    check_external = "--check-external" in argv
    argv = [a for a in argv if a != "--check-external"]
    report_path = None
    json_path = None
    rest = []
    i = 0
    while i < len(argv):
        if argv[i] == "--report" and i + 1 < len(argv):
            report_path = argv[i + 1]
            i += 2
        elif argv[i] == "--json" and i + 1 < len(argv):
            json_path = argv[i + 1]
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if not rest:
        print(__doc__.strip().split("\n\n")[0])
        print("Usage: validate-article.py <article.md> [...] | --all [--report F] [--json F] [--check-external]")
        return 2
    if rest == ["--all"]:
        paths = [os.path.join(ARTICLES_DIR, n) for n in sorted(os.listdir(ARTICLES_DIR))
                 if n.endswith(".md")]
    else:
        paths = []
        for p in rest:
            if p == "--all":
                continue
            paths.append(p if os.path.isabs(p) else os.path.join(os.getcwd(), p))
    all_articles = load_all_articles()
    results = {}
    all_external = []
    for path in paths:
        if not os.path.exists(path):
            print(f"ERROR: no such file: {path}", file=sys.stderr)
            return 2
        findings = validate_article(path, all_articles)
        results[path] = findings
        # collect external links for the optional check
        text = open(path, encoding="utf-8").read()
        _, body = parse_frontmatter(text, path)
        all_external += re.findall(r"https://[^\s\"')]+", body or "")

    total_critical = sum(1 for fs in results.values() for f in fs if f.severity == "critical")
    total_warning = sum(1 for fs in results.values() for f in fs if f.severity == "warning")
    lines = []
    lines.append("CoutureBlush article validation")
    lines.append(f"Config: {CONFIG_PATH}")
    lines.append(f"Articles checked: {len(results)}")
    lines.append("")
    for path, findings in results.items():
        crit = [f for f in findings if f.severity == "critical"]
        warn = [f for f in findings if f.severity == "warning"]
        status = "FAIL (critical)" if crit else ("PASS with warnings" if warn else "PASS")
        lines.append(f"{os.path.basename(path)}: {status} "
                     f"({len(crit)} critical, {len(warn)} warnings)")
        for f in findings:
            lines.append(f.text())
        lines.append("")
    if check_external:
        bad = check_external_links(all_external)
        lines.append(f"External link check: {len(bad)} broken/unreachable "
                     f"(of {len(set(all_external))} unique)")
        for link, why in bad:
            lines.append(f"  [WARNING ] broken-external-link: {link} -> {why}")
            total_warning += 1
        lines.append("")
    lines.append(f"TOTAL: {total_critical} critical, {total_warning} warnings "
                 f"across {len(results)} article(s)")
    lines.append("RESULT: " + ("BLOCKED — do not publish until critical findings are fixed"
                               if total_critical else "OK to publish"))
    report = "\n".join(lines)
    print(report)
    if report_path:
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write(report + "\n")
        print(f"\nReport written to {report_path}")
    if json_path:
        data = {
            "articles_checked": len(results),
            "critical": total_critical,
            "warnings": total_warning,
            "blocked": total_critical > 0,
            "articles": {
                os.path.basename(p): [
                    {"rule": f.rule, "severity": f.severity,
                     "message": f.message, "location": f.location}
                    for f in fs
                ]
                for p, fs in results.items()
            },
        }
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        print(f"JSON report written to {json_path}")
    return 1 if total_critical else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
