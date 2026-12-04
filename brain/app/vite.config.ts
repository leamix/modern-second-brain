import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Адрес сервера панели для npm run dev; BRAIN_API — чтобы смотреть интерфейс на копии базы.
const API = process.env.BRAIN_API ?? "http://127.0.0.1:8787";

// Сборка лежит в репозитории (brain/app/dist): имена файлов без хеша, чтобы дифф был читаемым.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    rollupOptions: { output: { entryFileNames: "app.js", chunkFileNames: "[name].js", assetFileNames: "[name][extname]" } },
    // GraphPage.js с Three.js весит около 1,6 МБ: грузится только в разделе «Граф», с локального сервера.
    chunkSizeWarningLimit: 1700,
  },
  // npm run dev вместе с `brain serve --dev`: запросы к API уходят на сервер панели.
  server: { port: 5173, proxy: { "/api": API, "/legacy": API } },
});
