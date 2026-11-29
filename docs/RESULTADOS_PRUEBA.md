# Resultado de la prueba con datos pasados (2026-11-29)

Reglas: `PROTOCOLO_PRUEBA.md` (fijadas antes). Detalle por año: `resultados_prueba.json`.

**Conclusión: el modelo por barrio NO se da por bueno a 1 ni a 3 años. A 5 años la
evidencia es insuficiente. No se debe mostrar qué barrio subirá más.**

| Plazo | Años de partida | Error A (sin cambio) | Error B (como la ciudad) | Error D (modelo) | Parejas D | Parejas D-bis (control) | Cobertura D |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 año | 9 (2016-2024) | 9,0 % | **8,6 %** | 8,9 % | 60,5 % | 50,6 % | 74,6 % |
| 3 años | 5 (2018-2022) | **11,3 %** | 19,1 % | 21,6 % | 61,8 % | 51,5 % | 16,7 % (3 años) |
| 5 años | 1 (2020) | 16,5 % | **7,2 %** | 8,0 % | 62,2 % | 57,1 % | sin dato |

- **El 60 % de parejas acertadas no es fiable.** Con las variables un año antes
  (D-bis) baja al azar a 1 y 3 años. Es lo que se espera si D aprovecha el rebote de
  precios que salieron altos o bajos por azar. El control no demuestra la causa, pero
  impide dar el acierto por bueno.
- **Prolongar la subida de los últimos años puede fallar mucho.** A 3 años, B se
  equivocó un 36 % desde 2018 y un 28 % desde 2019: la subida se frenó. Suponer que
  el precio no cambiaba funcionó mejor de media.
- **La inercia de barrio (C) ordena peor que el azar:** 39,5 % a 1 año y 36,9 % a
  3 años. Invertirla ahora sería ajustar el método tras ver el resultado.
- **Los rangos del modelo tampoco sirven:** a 3 años contienen el precio real un
  16,7 % de las veces (deberían ser un 80 %).
- **5 años:** hay un único año de partida. Que B ganara en 2020 no demuestra nada.
- **Sabadell (solo ciudad):** error de A y B del 7,0 % y 8,2 % a 1 año (11 partidas),
  del 14,1 % y 24,5 % a 3 años (9) y del 20,8 % y 44,1 % a 5 años (7).
- D tuvo menos error que B en las partidas más recientes (2021-2024 a 1 año; 2021 y
  2022 a 3 años). Se ha visto después, así que es solo una hipótesis para probar con
  datos nuevos.

Es el error del **precio medio del barrio**; el de un piso concreto no se ha medido y
será mayor. La serie empieza en 2013 y no incluye una caída como la de 2008. No se ha
podido probar si las variables del índice (seguridad, ruido, servicios) ayudan.
