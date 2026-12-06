import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Frontend de AI Video Summarizer : build statique servi par FastAPI, proxy /api et /health
// vers le serveur local en développement.
export default defineConfig({
  base: "/",
  plugins: [react()],
  build: {
    outDir: "dist",
    sourcemap: false,
  },
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/health": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
