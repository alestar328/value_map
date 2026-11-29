# Protocolo de la prueba con datos pasados (T13)

Escrito el 2026-11-29, **antes de ver ningún resultado**. Si se cambia algo
después, se anota al final con la fecha y el motivo; no se borra lo anterior.

## Pregunta

Con lo que se sabía en el año *t*, ¿se puede estimar el €/m² medio de la vivienda
usada de un barrio en *t + h* (h = 1, 3 y 5 años) mejor que con un cálculo sencillo?
Y, entre dos barrios, ¿se acierta cuál sube más?

Es una prueba de **precios medios de barrio**, no de pisos concretos. No mide el
error al valorar un piso, que será mayor.

## Datos

- Registradores vía Generalitat (T12), vivienda usada, años completos 2013-2025.
- Alquiler por m² (Incasòl, T11), desde 2014.
- Barrios con al menos 30 ventas en *t* y en *t + h*. La condición en *t + h* usa
  información futura: solo sirve para que el precio real sea fiable al medir.
- Precios nominales (sin descontar la inflación).

## Sin ver el futuro

En cada año de partida *t*, el modelo solo aprende de pares (*s*, *s + h*) con
*s + h ≤ t*. Los ajustes (por ejemplo, la regularización) están fijados de antemano.
Todos los métodos se comparan en los mismos años de partida y los mismos barrios.
Se simula que los datos del año *t* están disponibles al cerrar *t*; en realidad
tardan unos 3 meses. Se usan las cifras publicadas hoy, que pueden incluir revisiones.

## Métodos

| Método | Estimación |
| --- | --- |
| A. Sin cambio | El precio no varía |
| B. Como la ciudad | Todos los barrios siguen el ritmo anual de la ciudad en los 3 últimos años (o los que haya) |
| C. Inercia | B + la mitad de la diferencia de ritmo entre barrio y ciudad |
| D. Modelo (candidato principal) | B + ajuste por barrio con regresión ridge (alfa 10, variables tipificadas): precio relativo a la ciudad, ritmo relativo, ventas relativas a su media y alquiler/precio relativo |

**Control de ruido (D-bis):** igual que D, pero con las variables de *t − 1*. Un
precio de *t* que sale bajo por azar parece "subir" después, y D podría aprender ese
rebote, que no es una subida real. Si D acierta y D-bis no, el acierto no es fiable.

**Variables del índice: no se pueden probar.** Los incidentes empiezan en 2022, el
ruido es una única foto de 2022 y los servicios son de 2026. Usar valores de hoy
para "predecir" 2018 sería ver el futuro.

## Medidas

- **Error:** media de |estimado / real − 1| del €/m².
- **Parejas:** de todas las parejas de barrios, en qué porcentaje se acierta cuál
  sube más. El azar es el 50 %. A y B no ordenan barrios.
- **Cobertura:** cuántas veces el precio real cae dentro del rango del 80 %. El rango
  sale de errores anteriores del mismo método, ya conocidos en *t*.

Los periodos se solapan y los barrios se mueven juntos, así que **los años de partida
cuentan mucho más que el número de barrios**. Los resultados se dan también por año.

## Cuándo se da por bueno (por plazo, todo a la vez)

1. Al menos **5 años de partida** evaluables. Si no, "evidencia insuficiente".
2. El error de D es al menos **un 10 % menor** que el del mejor entre A y B.
3. D acierta de media al menos **el 60 % de las parejas**, y más del 50 % en al menos
   dos tercios de los años.
4. La cobertura está entre **el 70 % y el 90 %**.
5. D-bis también supera el **55 %** de parejas.

**A 5 años se sabe de antemano que no se llega al criterio 1:** el primer par para
aprender es 2013→2018, así que solo se pueden evaluar 2018, 2019 y 2020. Se calcula
igualmente, a título informativo.

C es secundario: si gana a D, se apunta como hipótesis para probarla con datos
futuros. No se cambia de candidato después de ver los resultados.

## Sabadell

Solo hay serie de ciudad: se mide el error de A y B, y no se ordenan barrios.

## Cambios

- **2026-11-29, antes de ejecutar la prueba:** al programarla se vio que los años
  evaluables estaban mal contados. El ritmo anterior necesita un año previo, así que
  D aprende desde 2014 y D-bis desde 2015. Como todos los métodos se comparan en los
  mismos años, quedan: a 1 año, 2016-2024 (9); a 3 años, 2018-2022 (5); a 5 años,
  **solo 2020 (1)**, y no 2018-2020. Los criterios no cambian.
