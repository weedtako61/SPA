import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  base: "/admin/",
  plugins: [vue()],
  server: {
    host: "0.0.0.0",
    port: 5174,
    strictPort: true,
    proxy: {
      "/api": { target: process.env.VITE_API_PROXY ?? "http://127.0.0.1:8000", changeOrigin: true },
      "/media": { target: process.env.VITE_API_PROXY ?? "http://127.0.0.1:8000", changeOrigin: true }
    }
  },
  build: { sourcemap: false, target: "es2022" }
});
