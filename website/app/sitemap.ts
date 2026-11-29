import type { MetadataRoute } from "next";

// Written to out/sitemap.xml by the static export. Add each new page here.
export const dynamic = "force-static";

const SITE = "https://maxio.services";

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: `${SITE}/`, changeFrequency: "weekly", priority: 1 },
    { url: `${SITE}/download/`, changeFrequency: "weekly", priority: 0.8 },
    { url: `${SITE}/roadmap/`, changeFrequency: "weekly", priority: 0.7 },
  ];
}
