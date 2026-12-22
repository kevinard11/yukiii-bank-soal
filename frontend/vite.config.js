import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5186,
    proxy: {
      "/api": "http://127.0.0.1:8016",
      "/images": "http://127.0.0.1:8016",
    },
  },
});
