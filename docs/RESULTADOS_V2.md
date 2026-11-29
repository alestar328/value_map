# Resultados del modelo v2 (T15, 2026-11-29)

Una sola ejecución con las reglas de `PROTOCOLO_V2.md`, fijadas antes. Todos los
números, también por año, están en `resultados_v2.json`; las fuentes, en
`fuentes_v2.json`.

**V2 no se da por bueno a 1 ni a 3 años. A 5 años no hay evidencia suficiente.**
Como no pasó en desarrollo, **los resultados de la reserva (103 municipios) no se han
calculado**. Después no se ha ajustado nada.

El error es la diferencia media entre el €/m² estimado y el real de cada zona. Son
**medias de zona, no pisos concretos**: el error al estimar un piso será mayor.

## Municipios de desarrollo (104 en total; 75-100 por año)

| Método | 1 año (10 partidas) | 3 años (6) | 5 años (2) |
| --- | --- | --- | --- |
| A. Sin cambio | 8,0 % | 13,5 % | 19,4 % |
| B. Ritmo de los 3 últimos años | 7,4 % | 9,5 % | 15,6 % |
| As. Precio suavizado, sin cambio | 7,6 % | 13,0 % | 18,6 % |
| Ls. Suavizado + inercia y reversión (secundario) | 6,9 % | 8,4 % | 11,2 % |
| Ns. Suavizado + ciclo de España (secundario) | 7,0 % | 12,4 % | 18,0 % |
| **V2 (candidato)** | **7,0 %** | **12,5 %** | **18,2 %** |

| Criterio para V2 | 1 año | 3 años |
| --- | --- | --- |
| Al menos 5 partidas | sí | sí |
| Error un 10 % menor que el mejor entre A, B y As | no (5 % menor que B) | no (32 % **mayor** que B) |
| 60 % de parejas, regularidad y 5 puntos más que As | no (60,8 % frente a 60,1 % de As) | no (56,5 % frente a 59,9 %) |
| Cobertura del 70-90 % | sí (77 %) | no (20 %, con solo 3 años medibles) |

**El 60 % de parejas no demuestra que sepamos qué zona subirá más.** As, que no
predice ninguna subida, llega casi a lo mismo. Compara un precio suavizado con el
precio del año, así que aprovecha el rebote de los precios que salieron altos o bajos
por azar.

## España (parte 1)

| Plazo | Error de N | Mejor cálculo sencillo | Rango del 80 %: aciertos | Resultado |
| --- | --- | --- | --- | --- |
| 1 año (1997-2025) | 4,0 | 5,2 (ritmo) | 68 % | No: los rangos se quedan por poco fuera del 70-90 % |
| 3 años (1999-2023) | 15,2 | 17,2 (media histórica) | 44 % | No: rangos demasiado estrechos |
| 5 años (2001-2021) | 30,2 | 23,9 (sin cambio) | 17 % | Evidencia insuficiente, y peor que no hacer nada |

Error en puntos de subida real (logaritmos × 100); fechas de partida. El ciclo mejora
el valor central a 1 y 3 años, pero **los rangos no son fiables**. A 3 años también
pierde en el último tercio de fechas (13,7 frente a 5,9). Usa datos revisados.

## Barcelona (exploratorio: no confirma nada)

| Plazo | Mejor entre A, B y As | Ls | V2 | V2+G2 | V2+G2+G3 |
| --- | --- | --- | --- | --- | --- |
| 1 año | 8,5 % (B) | 7,6 % | 7,3 % | 7,2 % | 7,2 % |
| 3 años | 11,4 % (As) | 10,0 % | 16,3 % | 16,4 % | 16,5 % |
| 5 años | 14,2 % (As) | 9,8 % | 19,9 % | 19,9 % | 19,9 % |

- A 1 año, V2 tiene un 14 % menos de error que B y una cobertura del 80 %, pero no
  cumple el criterio de parejas (61,8 % frente a 60,2 % de As; hacían falta 5 puntos).
- **Con los grupos 2 y 3 el error apenas cambia:** 0,02 puntos menos a 1 año con el
  grupo 2, y algo más a 3 años. En esta prueba, las variables de tamaño, antigüedad,
  población y locales sin actividad no aportan una mejora útil. Esto no demuestra que
  no influyan en el precio.

## Una hipótesis para la v3, no un resultado

**Ls** no entrena ningún ajuste: usa el precio suavizado, un 2 % anual supuesto y los
coeficientes publicados por Glaeser y Nathanson. Frente al mejor entre A, B y As:

| Dónde | 1 año | 3 años | 5 años |
| --- | --- | --- | --- |
| Desarrollo: error | 6 % menor; gana en 10 de 10 años | 12 % menor; gana en 5 de 6 | 28 % menor; gana en 1 de 2 |
| Desarrollo: cobertura | 80 % | 84 % | 79 % |
| Barcelona: error | 10 % menor; gana en 6 de 10 | 12 % menor; gana en 3 de 6 | 31 % menor; gana en 2 de 2 |
| Barcelona: cobertura | 81 % | **51 %** | **13 %** |

Hay motivos para no darla por buena:

- Era un método secundario, y **se ha destacado después de ver los resultados**.
- A 1 año no llega al 10 % de mejora. A 5 años solo hay 2 partidas.
- En Barcelona, la cobertura a 3 años va del 8 % (2017) al 100 % (2021): el rango
  medio no es fiable.
- Dentro de una misma ciudad o panel, **da la misma subida a todas las zonas desde su
  precio suavizado**. No sirve para decir qué barrio subirá más: sus parejas son las
  de As.
- Los precios locales de la prueba son de 2013-2025. **Ls no se ha probado en una
  caída como la de 2008**, y sus coeficientes vienen de EE. UU.

Si se sigue, hace falta un protocolo v3 con Ls congelado, escrito antes de abrir la
reserva. La reserva comprobaría otros lugares, **no otra época**: comparte años con
desarrollo, así que no confirma por sí sola los años buenos o malos. Además, hay que
comprobarlo con datos futuros.

## La caída posterior a 2007 (solo como descripción)

| Serie | Zona central (mediana) | 80 % central de las zonas |
| --- | --- | --- |
| Índice por barrio de Barcelona, 2007→2011 (69 barrios) | −30 % | de −38 % a −22 % |
| Precio de oferta, 2009→2013 (35 barrios) | −25 % | de −34 % a −14 % |
| Precio de oferta, 2009→2015 (39 barrios) | −21 % | de −37 % a −7 % |

En España, el precio **real** (descontada la inflación) cayó un **44,5 %** entre
2007-T3 y 2013-T4. Son fuentes distintas, y las de barrios no cubren los mismos: no
se unen ni se restan entre sí. Los precios de oferta no son de venta, y falta
comprobar los derechos sobre sus datos de origen. Sirven de referencia para que el
comparador incluya una **caída fuerte** entre sus escenarios.

## Qué significa para el producto

1. **No decir qué piso o barrio se revalorizará más.**
2. Con los escenarios de bajada, estabilidad y subida del comparador, usar los mismos
   porcentajes para todos los pisos de una ciudad e incluir una caída fuerte.
   Presentarlos como supuestos, **no como predicciones del modelo ni con una
   probabilidad**.
3. Estas variables **no han dado una mejora útil en esta prueba**. Los datos que más
   podrían ayudar son más años y ventas piso a piso.
