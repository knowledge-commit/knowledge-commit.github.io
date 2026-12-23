import { defineCollection } from "astro:content";
import { z } from "astro/zod";
import { docsLoader } from "@astrojs/starlight/loaders";
import { docsSchema } from "@astrojs/starlight/schema";

export const collections = {
  docs: defineCollection({
    loader: docsLoader(),
    schema: docsSchema({
      extend: z.object({
        author: z.string().nullish(),
        topic: z.string().nullish(),
        group: z.string().nullish(),
        downloads: z
          .array(z.object({ name: z.string().nullish(), url: z.string().nullish() }))
          .nullish(),
        files: z.union([z.string(), z.array(z.string())]).nullish(),
      }),
    }),
  }),
};
