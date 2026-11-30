import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import { readdirSync, readFileSync } from 'node:fs';

// --- Sitemap data (M-01): lastmod + image entries ---------------------------
// @astrojs/sitemap only sees page URLs, so article dates/images are parsed
// here at config time from the article Markdown frontmatter (<img> gallery
// tags carry the alt text used as the image caption). Non-article pages use
// 2026-11-30, the "Last updated" date printed on the trust pages.
const SITE = 'https://coutureblush.com';
const FALLBACK_LASTMOD = '2026-11-30';

const articleMeta = new Map(); // slug -> { lastmod, images: [{ url, title?, caption? }] }
try {
  const dir = new URL('./src/content/articles/', import.meta.url);
  for (const file of readdirSync(dir)) {
    if (!file.endsWith('.md')) continue;
    const src = readFileSync(new URL(file, dir), 'utf8');
    const frontmatter = src.match(/^---\n([\s\S]*?)\n---/)?.[1] ?? '';
    const slug = file.replace(/\.md$/, '');
    const title = frontmatter.match(/^title:\s*["']?(.*?)["']?\s*$/m)?.[1]?.trim();
    const pubDate = frontmatter.match(/^pubDate:\s*(.+)$/m)?.[1]?.trim();
    const hero = frontmatter.match(/^image:\s*(.+)$/m)?.[1]?.trim();
    const images = [];
    if (hero) images.push({ url: SITE + hero, title, caption: title });
    for (const m of src.matchAll(/<img\s+[^>]*src="([^"]+)"[^>]*alt="([^"]*)"/g)) {
      images.push({ url: SITE + m[1], caption: m[2] || undefined });
    }
    articleMeta.set(slug, {
      lastmod: pubDate ? new Date(pubDate).toISOString() : undefined,
      images,
    });
  }
} catch {
  // If the articles directory cannot be read, the sitemap still builds —
  // entries just fall back to the site-wide lastmod with no image entries.
}

export default defineConfig({
  site: SITE,
  integrations: [
    sitemap({
      serialize(item) {
        // Astro excludes src/pages/404.astro from the sitemap automatically.
        const slug = item.url.match(/\/articles\/([^/]+)\/?$/)?.[1];
        const meta = slug ? articleMeta.get(slug) : undefined;
        item.lastmod = meta?.lastmod ?? new Date(FALLBACK_LASTMOD).toISOString();
        // Image entries: the underlying `sitemap` library renders `img` as
        // <image:image> elements. (Verified by the local build — see report.)
        if (meta?.images?.length) item.img = meta.images;
        return item;
      },
    }),
  ],
});
