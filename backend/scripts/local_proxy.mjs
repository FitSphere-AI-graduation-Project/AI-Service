/**
 * Local reverse proxy for the Kaggle tunnel (docs/04 §7).
 * Reads AI_SERVICE_TUNNEL_URL from .env (repo root) and forwards /api/* there,
 * so the .NET backend can keep using http://localhost:8001 while the tunnel URL
 * changes after each Kaggle restart.
 *
 *   node scripts/local_proxy.mjs        # -> http://localhost:8001
 */
import http from "node:http";
import { readFileSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const envPath = resolve(here, "..", ".env");
let target = process.env.AI_SERVICE_TUNNEL_URL || "";

if (!target && existsSync(envPath)) {
  const env = readFileSync(envPath, "utf8");
  const m = env.match(/^AI_SERVICE_TUNNEL_URL=(.*)$/m);
  if (m) target = m[1].trim();
}
target = target.replace(/\/$/, "");

if (!target) {
  console.error("Set AI_SERVICE_TUNNEL_URL in .env (e.g. https://abc-def.trycloudflare.com)");
  process.exit(1);
}

const PORT = Number(process.env.AI_PROXY_PORT || 8001);
console.log(`proxy :${PORT} -> ${target}`);

http
  .createServer((req, res) => {
    const upstream = new URL(target + req.url);
    const proxyReq = http.request(
      {
        hostname: upstream.hostname,
        port: upstream.port || 443,
        path: upstream.pathname + upstream.search,
        method: req.method,
        headers: { ...req.headers, host: upstream.host, "x-forwarded-host": req.headers.host },
      },
      (proxyRes) => {
        res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
        proxyRes.pipe(res);
      },
    );
    proxyReq.on("error", (e) => {
      res.writeHead(502, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: { code: "tunnel_unreachable", message: String(e.message) } }));
    });
    req.pipe(proxyReq);
  })
  .listen(PORT, "127.0.0.1");
