import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// En développement, l'API Rafik tourne sur le port 8010 ; en production, FastAPI sert le dossier dist/.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8010" } },
  build: { outDir: "dist", sourcemap: false },
});
