/** @type {import('next').NextConfig} */
const backend = process.env.BACKEND_URL || "http://localhost:8000";

// DESKTOP_BUILD=1 exports a static site that FastAPI serves itself (single-file Windows build).
const desktop = process.env.DESKTOP_BUILD === "1";

const nextConfig = desktop
  ? {
      output: "export",
      distDir: "out", // static site for FastAPI (frontend/out)
      trailingSlash: true,
      reactStrictMode: true,
      images: { unoptimized: true },
    }
  : {
      output: "standalone",
      reactStrictMode: true,
      poweredByHeader: false,
      async rewrites() {
        // The browser only talks to Next.js; /api/* is proxied to FastAPI.
        return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
      },
    };

export default nextConfig;
