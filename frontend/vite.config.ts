import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In production Django serves the build, with assets under /static/.
export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === "build" ? "/static/" : "/",
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
}));
