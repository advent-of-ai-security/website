import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import { doors2026, doorState } from '@/data/editions';
import { startOfDayUTC, slugCollator } from '@/utils/dates';

export const prerender = false;

export const GET: APIRoute = async ({ site, url }) => {
  const entries = await getCollection('doors');
  const today = startOfDayUTC(new Date());

  const doors2025 = entries
    .flatMap((entry) => {
      const date = entry.data.date;
      if (!(date instanceof Date)) return [];
      return [{ slug: entry.id, path: `/2025/${entry.id}`, date }];
    })
    .filter((door) => startOfDayUTC(door.date) <= today)
    .sort((a, b) => slugCollator.compare(a.slug, b.slug));

  const open2026 = doors2026
    .filter((door) => doorState(door.date, false) !== 'locked')
    .map((door) => ({ path: `/2026/${door.n}`, date: door.date }));

  const base = site ?? new URL('/', url);

  const urls = [...doors2025, ...open2026]
    .map((d) => {
      const loc = new URL(d.path, base).toString();
      const lastmod = d.date.toISOString();
      return `\n  <url>\n    <loc>${loc}</loc>\n    <lastmod>${lastmod}</lastmod>\n    <changefreq>never</changefreq>\n    <priority>0.7</priority>\n  </url>`;
    })
    .join('');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls}\n</urlset>`;

  return new Response(xml, {
    status: 200,
    headers: {
      'Content-Type': 'application/xml; charset=UTF-8',
      'Cache-Control': 'public, max-age=3600',
    },
  });
};
