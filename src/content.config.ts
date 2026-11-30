import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const articles = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/articles' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    category: z.string(),
    pubDate: z.coerce.date(),
    image: z.string().optional(),
    heroPortrait: z.boolean().optional(),
    tags: z.array(z.string()).optional(),
    heroAlt: z.string().optional(),
    standfirst: z.string().optional(),
    updatedDate: z.coerce.date().optional(),
  }),
});

export const collections = { articles };
