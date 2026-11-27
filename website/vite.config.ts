import { defineConfig } from "vite";

export default defineConfig({
  // The shared brand kit lives one level up in ../brand
  server: { fs: { allow: [".."] } },
});
