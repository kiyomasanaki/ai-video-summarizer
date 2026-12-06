import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";

const schema = z.object({
  title: z.string(),
  description: z.string().optional(),
});

// Internal documentation (self-hosting, CLI, configuration): dev server only.
const docs = defineCollection({
  loader: glob({ pattern: "**/*.mdx", base: "./src/content/docs" }),
  schema,
});

// Public client documentation.
const help = defineCollection({
  loader: glob({ pattern: "**/*.mdx", base: "./src/content/help" }),
  schema,
});

export const collections = { docs, help };
