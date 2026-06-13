import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "path";

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // REST API
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      // WebSocket endpoints
      "/ws": {
        target: "ws://127.0.0.1:8000",
        ws: true,
        changeOrigin: true,
        rewriteWsOrigin: true,
      },
      // Video files served by FastAPI
      "/live": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      // Output artifacts (highlight videos) served by FastAPI
      "/output": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "../apps/rldeck/ui",
    emptyOutDir: true,
  },
});
