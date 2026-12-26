import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// While developing, the Python server on :8000 answers the data. The Host header is kept, because
// the server only accepts a POST whose Origin matches the address it was opened on.
const server = { target: "http://127.0.0.1:8000", changeOrigin: false };

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { "/api": server, "/media": server, "/frame": server, "/clips": server, "/timeline.csv": server } },
  // Screens load on demand (see App.tsx); charts only arrive when Analytics is opened.
  build: { chunkSizeWarningLimit: 700 },
});
