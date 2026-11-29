// Claves de acceso de los clientes (inmobiliarias). Van en la variable de entorno
// VALUE_MAP_CLAVES, nunca en el repo: {"<clave>": "<id de agencia>", ...}.
// La marca de cada agencia (nombre, color, logo, pesos) está en datos/agencias.json.
import crypto from "node:crypto";

function tabla(env = process.env) {
  try {
    return JSON.parse(env.VALUE_MAP_CLAVES || "{}");
  } catch {
    throw new Error("VALUE_MAP_CLAVES no es un JSON válido");
  }
}

/**
 * MODO DEMO (decisión del usuario, 2026-11-29): la API y el PDF funcionan sin clave.
 * Para volver a pedirla: VALUE_MAP_PEDIR_CLAVE=1. Preguntar al usuario antes de publicar.
 */
export const pideClave = (env = process.env) => env.VALUE_MAP_PEDIR_CLAVE === "1";

const huella = (s) => crypto.createHash("sha256").update(String(s)).digest();

/** Clave del encabezado `x-api-key` o `Authorization: Bearer …` (nunca en la URL). */
export function claveDe(request) {
  const h = request.headers;
  const bearer = h.get("authorization")?.match(/^Bearer\s+(.+)$/i)?.[1];
  return (h.get("x-api-key") ?? bearer ?? "").trim() || null;
}

/** Id de agencia de una clave válida, o null. Compara en tiempo constante. */
export function agenciaDe(clave, env = process.env) {
  if (!clave) return null;
  const h = huella(clave);
  let encontrada = null;
  for (const [k, agencia] of Object.entries(tabla(env))) {
    if (crypto.timingSafeEqual(huella(k), h)) encontrada = agencia;
  }
  return encontrada;
}
