import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// `npm run dev` proxies API calls to the Python server (python -m assistant.web).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { "/api": { target: "http://127.0.0.1:8765", changeOrigin: true } },
  },
  // The server's Content-Security-Policy allows only same-origin files, so nothing is inlined as data: URLs.
  build: { outDir: "dist", emptyOutDir: true, assetsInlineLimit: 0 },
});
