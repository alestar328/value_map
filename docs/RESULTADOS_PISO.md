# Resultados: pisos concretos y evolución (T17, 2026-11-30)

Reglas: `PROTOCOLO_PISO.md`, escritas antes de descargar los datos. La del apartado 3 se añadió
después de ver los resultados y antes de comprobar ese rango con la fórmula C. Cifras:
`resultados_piso.json`. Resumen de 2 páginas: `COMPARATIVA_MODELOS.pdf` (uso interno).

**Conclusión: no se da por buena ninguna fórmula nueva. La fórmula del comparador no cambia;
después se amplió su rango por decisión del usuario (apartado 3).**

## 1. Pisos concretos: precios pedidos en 2018

Se aprende con 29.601 pisos (marzo-septiembre) y se prueba con 16.239 que no aparecían antes
(diciembre), en 65 barrios.

| Método | Error medio | Error mediano | Error ≤ 20 % | Sesgo | Cobertura del rango del 80 % |
| --- | --- | --- | --- | --- | --- |
| A. Media del barrio | 18,36 % | 13,75 % | 67,1 % | +1,3 % | — |
| B. Tesis, con el nivel de cada barrio de 2018 | 16,39 % | 12,69 % | 70,9 % | −1,5 % | 63,7 % |
| C. Value Map actual | 17,29 % | 12,95 % | 69,9 % | +2,8 % | **63,6 %** |
| **D. Value Map nuevo** | **15,95 %** | **12,22 %** | **72,2 %** | −1,1 % | **80,9 %** |
| E. D + ruido, tráfico y servicios | 15,94 % | 12,24 % | 72,2 % | −1,1 % | 80,9 % |

- **D no cumple todos los criterios.** Tiene un 7,8 % menos de error que C (intervalo del
  95 %: de 1,03 a 1,68 puntos menos), gana en el 87,5 % de 64 barrios y su cobertura es
  correcta. Pero solo tiene un **2,7 % menos que B; se pedía un 5 %**.
- **El rango que tenía el comparador era demasiado estrecho en esta prueba.** Decía ser del 80 %,
  pero acertó el 63,6 %. Se ha cambiado: ver el apartado 3.
- **Parte de la mejora puede hacerse sin nuevos coeficientes.** B usa los mismos de la tesis
  que C, pero recalcula el nivel de cada barrio. No se puede pasar tal cual al producto: usa
  anuncios de 2018 piso a piso, y los Registradores solo dan medias.
- **Las notas de ruido, tráfico y servicios no ayudan de forma apreciable** (diferencia entre
  −0,03 y +0,01 puntos). Son de 2022-2026, posteriores a los precios, y la fórmula ya tiene el
  barrio. No se ha probado el índice completo ni se demuestra que la zona no importe.
- **Comparador con el precio de los Registradores de 2018** (secundario, 15.973 pisos): error
  del 18,51 %, sesgo del +1,1 % y cobertura del 59,4 %. Compara precios pedidos y registrados: no
  mide el error frente al precio de venta.

**Límites:** un solo año, solo Barcelona y precios pedidos, algo modificados por los autores. Un
mismo piso podría estar con dos identificadores. Los 5 casos del PDF (semilla 2018) salieron mejor
que la media (5,7 % con D): no representan el error general. **El 16 % no es el error de Value
Map hoy ni frente a ventas.** Los datos de prueba ya se han visto: una fórmula ajustada
después de estos resultados necesita otros datos para validarse.

## 2. Evolución de los precios medios (exploratoria)

| Método | Error a 1 año (2016-2024) | Error a 3 años (2018-2022) |
| --- | --- | --- |
| Sin cambio | 8,95 % | **11,22 %** |
| Como la ciudad | 8,61 % | 19,14 % |
| Value Map, evolución | **8,42 %** | 12,24 % |

**No es prometedora en ninguno de los dos plazos.** A 1 año mejora un 2 % relativo (se pedía un 10 %) y gana
en el 55,6 % de los años. A 3 años es peor que suponer que el precio no cambia. Los datos ya se
conocían y la idea de frenar la subida salió de T13, así que no sería una validación aunque
hubiera ganado. **La tesis no calcula la evolución posterior a 2001.**

## 3. Rango nuevo en el comparador (decisión del usuario)

La recomendación era dejar el rango como orientativo, sin usar el nuevo. El usuario decidió usarlo.
La fórmula sigue siendo C, y el rango se calculó para D, así que se comprobó si servía:

| Rango | Con C y la media de los anuncios | Con C y los Registradores de 2018 (como en la web) |
| --- | --- | --- |
| Anterior (tesis): −16 % a +19 % | 63,6 % | 59,4 % |
| **Nuevo (de D): −22 % a +29 %** | **79,3 %** | **75,5 %** |

Con C y la media de los anuncios está entre el 75 % y el 85 %, así que la regla lo elige tal cual.
El propio de C (−0,2952 y +0,2132 en logaritmo) cubre el 80,9 %, pero la regla no lo elige. **La
web dice 75 %, no 80 %**, porque usa los precios de los Registradores. Solo en Barcelona. **No es
una validación nueva:** los pisos de prueba ya se habían visto, y son precios pedidos en 2018.

## Comprobaciones

- El lector `.rda` coincide con la documentación en registros, pisos únicos, precio mínimo,
  mediano y máximo, y porcentaje con ascensor. `UNITPRICE` = precio / m².
- `valorHoy()` del comparador da el mismo resultado que el método C en 200 pisos al azar.
- 10 pruebas con datos inventados (`tests/test_t17_prueba_piso.py`): separación de pisos, sin
  usar los precios de prueba ni datos futuros, fórmulas y criterios.

## Datos y licencia

[idealista18](https://github.com/paezha/idealista18), **ODbL 1.0**. Se descargó con permiso del
usuario; SHA-256: `b296bac84123d7365d417bb31e1e0a7ead7debed07fe37df87c2bc848c390c97`. La licencia
permite el uso comercial con obligaciones (citar la fuente y compartir las bases derivadas que
se usen públicamente), pero la página del proyecto habla de uso «científico y educativo».
**Los pisos no se guardan en git ni entran en el producto.** Desde el 2026-11-30, el comparador usa
dos cifras calculadas con ellos (los límites del rango), por decisión del usuario, y cita
idealista18 y la ODbL. **Revisar la licencia antes de un uso comercial o público.**
**Antes de compartir el PDF fuera o en un repositorio público,** revisar esta licencia y los
derechos de la tesis: incluye 5 pisos, sin identificador, coordenadas ni dirección.

**Siguiente paso:** ventas recientes piso a piso, con permiso, y un protocolo nuevo. La fórmula
D sería la candidata y B, la referencia que debe superar.
