import {defineConfig} from "vite";
import react from "@vitejs/plugin-react";

const backend = "http://127.0.0.1:8000";
const apiRoutes = [
  "/auth",
  "/products",
  "/categories",
  "/cart",
  "/checkout",
  "/orders",
  "/admin",
  "/payments",
  "/health"
];

export default defineConfig({
  base: "/static/",
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(apiRoutes.map((route) => [route, backend]))
  },
  build: {
    outDir: "../src/amazon/static",
    emptyOutDir: true
  }
});
