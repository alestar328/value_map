# Lima en Value Map (T18, 2026-12-01)

## Qué hay
- **Mapa:** 43 distritos y 9.940 hexágonos urbanizados (de 22.583). Solo se puntúan los servicios,
  con las reglas de T8 y comparando cada zona solo con el resto de Lima. Confianza total baja.
  El Callao no se puntúa, pero sus servicios sí cuentan para las zonas cercanas.
- **Comparador:** precio por m² que piden (los dos en soles o los dos en dólares, sin conversión) y
  notas de servicios. Con las dos direcciones, también distancias a pie. Si falta una, se usan los
  distritos en los dos. No estima el valor. Código: `web/src/comparadorLima.js` y `ComparadorLima.jsx`.
- **Ficha y PDF:** con los textos y las fuentes de Lima. **El informe de precios es solo de España.**

## Datos
Todo sale de OpenStreetMap (ODbL), descargado con Overpass. Servicios encontrados el 2026-12-01:
37 de metro o tren, 2.751 de bus, 6.204 colegios, 969 de salud y 286 supermercados. Son registros
de OSM: puede faltar alguno o estar repetido, y afecta a la nota. No hay precios de venta,
seguridad, ruido ni tráfico. Otras fuentes: `docs/DATOS_LIMA.md`.

## Actualizar
En WSL: `~/.venvs/value_map/bin/python scripts/t18_lima.py` (`--refresh` vuelve a descargarlo todo).
- No entra en el cálculo mensual y no usa la base de datos.
- Overpass responde 502 a ratos. Si el script se para, relánzalo **sin** `--refresh`: aprovecha lo
  descargado en `data/raw/osm_lima/`.
- Si cambia `TESELAS`, borra antes `red_*.json` y `calles_*.json`: cada número pasa a ser otra zona.
- Genera `web/public/data/lima/` y `web/datos/lima/`. **Hay que subir las dos carpetas.**

## Servicios externos
- **Direcciones:** Photon (komoot). Pide un uso moderado, no garantiza el servicio y no aclara el uso
  comercial: hay que resolverlo antes de vender. A veces no encuentra el número y da un punto de
  la calle; la web lo avisa.
- **Mapa base:** OpenFreeMap, sin clave ni garantía. Los rótulos se cambian a español (`enEspañol`).
  Si falla su estilo, se usa un fondo liso.

## Catastro: solo enlaces
No se ha encontrado una API pública con licencia que dé m², planta y año por vivienda. La ficha y el
comparador enlazan a páginas oficiales (`enlacesCatastroLima` en `web/src/ciudades.js`), que
**no se han abierto para comprobarlas**. No se extraen datos de los visores. El Catastro español
no recibe ningún punto de Lima. Para rellenar los datos haría falta un acuerdo, por ejemplo con
una municipalidad.
