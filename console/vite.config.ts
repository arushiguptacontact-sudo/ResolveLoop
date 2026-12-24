import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Served by FastAPI at /console/ (same origin as the API, so no CORS).
// `npm run dev` proxies API calls to a local `make serve` on :8000.
export default defineConfig({
  base: "/console/",
  plugins: [react()],
  server: {
    proxy: {
      "/cases": "http://localhost:8000",
      "/approve": "http://localhost:8000",
      "/healthz": "http://localhost:8000",
      "/health": "http://localhost:8000",
      "/me": "http://localhost:8000",
      "/resolve": "http://localhost:8000",
      "/customers": "http://localhost:8000",
    },
  },
});
