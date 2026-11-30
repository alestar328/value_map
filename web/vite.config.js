import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// En Vercel, web/api/*.js son funciones del servidor. En local (`npm run dev`) este
// plugin las sirve igual, sin necesitar la CLI de Vercel. Cada módulo exporta
// GET o POST (request: Request) → Response (estándar web).
function apiLocal() {
  return {
    name: "api-local",
    configureServer(server) {
      server.middlewares.use("/api", async (req, res, next) => {
        const url = new URL(req.originalUrl ?? req.url, "http://localhost");
        const nombre = url.pathname.replace(/^\/api\//, "").replace(/\/$/, "");
        if (!/^[a-z0-9_-]+$/i.test(nombre) || nombre.startsWith("_")) return next();
        try {
          const mod = await server.ssrLoadModule(`/api/${nombre}.js`);
          const handler = mod[req.method];
          if (!handler) {
            res.statusCode = 405;
            return res.end();
          }
          const headers = new Headers();
          for (const [k, v] of Object.entries(req.headers)) if (typeof v === "string") headers.set(k, v);
          const trozos = [];
          for await (const t of req) trozos.push(t);
          const body = ["GET", "HEAD"].includes(req.method) ? undefined : Buffer.concat(trozos);
          const r = await handler(new Request(url, { method: req.method, headers, body }));
          res.statusCode = r.status;
          r.headers.forEach((v, k) => res.setHeader(k, v));
          res.end(Buffer.from(await r.arrayBuffer()));
        } catch (e) {
          if (String(e?.message).includes("Failed to load url")) return next();
          server.config.logger.error(String(e?.stack ?? e));
          res.statusCode = 500;
          res.end("Error interno");
        }
      });
    },
  };
}

// Rutas relativas: el build se puede servir desde cualquier carpeta (hosting estático).
export default defineConfig(({ mode }) => {
  // Variables de .env.local (VALUE_MAP_CLAVES) disponibles para la API local.
  Object.assign(process.env, loadEnv(mode, process.cwd(), "VALUE_MAP_"));
  return {
    plugins: [react(), apiLocal()],
    base: "./",
    // Se carga al crear el informe: si Vite la preparase en ese momento, recargaría la página.
    optimizeDeps: { include: ["pdf-lib"] },
  };
});
