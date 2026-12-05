import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const apiTarget = process.env.VITE_API_PROXY ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      // Keep the Vue admin app on its own internal Vite process, but expose it
      // through the public client origin at http://localhost:5173/admin/.
      "/admin": {
        target: "http://127.0.0.1:5174",
        changeOrigin: true,
        ws: true
      },
      "/api": {
        target: apiTarget,
        changeOrigin: true
      },
      "/media": {
        target: apiTarget,
        changeOrigin: true
      }
    }
  },
  ssr: {
    noExternal: ["react-helmet-async"]
  },
  build: {
    target: "es2022",
    sourcemap: false
  }
});
