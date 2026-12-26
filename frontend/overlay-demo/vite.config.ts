import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";

const lib = fileURLToPath(new URL("..", import.meta.url));
const modelsDir = join(lib, "public", "models");

/** Serve the git-ignored model/wasm files from the library public dir. */
function modelsPlugin() {
  const types: Record<string, string> = {
    ".task": "application/octet-stream",
    ".wasm": "application/wasm",
    ".js": "text/javascript",
  };
  return {
    name: "fitsphere-models",
    configureServer(server: any) {
      server.middlewares.use("/models", (req: any, res: any, next: any) => {
        const name = decodeURIComponent((req.url ?? "/").split("?")[0]).replace(/^\//, "");
        const file = join(modelsDir, name);
        if (!name || !existsSync(file)) return next();
        const ext = name.slice(name.lastIndexOf("."));
        res.setHeader("Content-Type", types[ext] ?? "application/octet-stream");
        res.end(readFileSync(file));
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), modelsPlugin()],
  publicDir: "public",
  resolve: {
    alias: { "@lib": lib + "/src" },
  },
  server: {
    fs: { allow: [lib] },
  },
});
