import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone", // small Docker image for the prod compose service
};

export default nextConfig;
