# CoutureBlush article validation — README

Permanent automated content-quality gate for the daily article workflow
(added Dec 2026 after the audit found that over-long titles/descriptions and
British spelling kept regressing in new batches — items H-1/H-2/H-3 fixed
live, but the brief/build scripts had no check).

## Files

- `validate-article.py` — the validator (Python 3, standard library only).
- `validation-config.json` — every rule, limit and severity. **Change the
  JSON, not the code.** Limits are the site's own house rules (title ≤ 60
  chars, description ≤ 155, US English, no invented price figures), not
  universal SEO law — if a limit is wrong, fix the config and say why.
- This README.

## Running it

```bash
cd ~/workspace/coutureblush/site
python3 scripts/validate-article.py <article.md>            # one article
python3 scripts/validate-article.py --all                   # all 22 articles
python3 scripts/validate-article.py --all --report validation-report.txt
python3 scripts/validate-article.py --all --json validation-report.json
python3 scripts/validate-article.py --all --check-external  # also HEAD-check external links (slow)
```

Exit code: **0** = no critical findings (OK to publish), **1** = one or more
critical findings (**do not publish** — fix and re-run), 2 = usage error.

## What it checks

Frontmatter fields · title ≤ 60 chars · description ≤ 155 chars · unique
title/description across all articles · primary-keyword (tags[0]) relevance ·
proper H1 (the layout renders it from the title, so the body must contain no
`# ` heading) · logical H2/H3 hierarchy (no skipped levels, anchors use
Astro/github-slugger ids — `&` becomes a double dash, e.g.
`#glazed--pearl-chrome`) · US English spelling in prose, alt text, pin
descriptions, figcaptions **and** URL-encoded share-link descriptions (the
Dec 4 audit fixed the visible copies but the encoded href copies were
missed — the validator scans both raw and decoded text) · common
misspellings and grammar heuristics (repeated words, placeholders) ·
duplicate content (verbatim paragraphs, duplicate FAQ questions/answers
across articles) · internal links resolve (article slugs, categories,
in-article anchors) · image alt text present and non-generic · image files
exist on disk (incl. `-520.webp` variants) · no externally hosted images ·
unsupported factual/cost claims — the **no-figures policy**: `$` amounts,
currency words, `%` figures and `studies show` claims are critical unless
the exact phrase is allowlisted in the config (standard facts only, e.g.
sterling silver is 92.5% pure) · FAQ quality (section present, ≥ 5
questions, each ending with `?`, answers ≥ 20 words, no duplicate questions,
no cost figures in answers) · AI-photo disclosure line present · word count
in house range.

Severities: `critical` blocks publishing; `warning` does not but is reported.
Both are configurable per rule in `validation-config.json`.

## The gate (daily 14:00 build job)

After building the day's articles and **before** `npm run build` / push, run:

```bash
python3 scripts/validate-article.py --all --report validation-report-YYYY-MM-DD.txt
```

- If the result is `BLOCKED`, fix every critical finding and re-run until the
  result is `OK to publish`. Never push an article with critical failures.
- If an article cannot be fixed in the run, hold that article (build fewer
  that day), say so plainly in the run report, and do not push it.
- Warnings do not block, but read them: repeated warnings about the same
  rule mean the brief or a build script needs fixing, not the article.

## Known non-blocking warnings (live site, accepted)

- A few henna/mehndi articles share a FAQ question (`How do I make my henna
  darker?`, `How long does henna last on hands?`, `What is Arabic mehndi
  design?`) with different answers — topical overlap, not copied content.
- Two primary keywords are close variants of the title wording (`classy
  nails`, `long hair hairstyles`) — the titles use natural variants; the
  tags stay as the keyword targets.
