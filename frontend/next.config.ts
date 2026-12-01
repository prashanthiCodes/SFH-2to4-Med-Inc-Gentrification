

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "export",

  // GitHub Pages repository URL prefix
  basePath: "/SFH-2to4-Med-Inc-Gentrification",

  // Generate directory-based static pages
  trailingSlash: true,

  // Static export does not use Next.js image optimization
  images: {
    unoptimized: true,
  },

  devIndicators: false,

  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
