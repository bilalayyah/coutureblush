import { getCollection } from 'astro:content';

// Auto-publish: an article exists on the live site only once its pubDate has
// passed at build time. A build before that moment hides it everywhere —
// article page, homepage, /blog/, category and author listings, search
// index, and sitemap (which is generated from the built pages).
// A deploy-hook rebuild at a publish slot makes that slot's article appear.
// pubDate carries the slot time (e.g. 2026-12-02T09:00:00+04:00), so
// same-day articles appear one slot at a time, not all at midnight.
export async function getPublishedArticles() {
  const now = new Date();
  const articles = await getCollection('articles');
  return articles
    .filter((a) => a.data.pubDate.getTime() <= now.getTime())
    .sort((a, b) => b.data.pubDate.valueOf() - a.data.pubDate.valueOf());
}
