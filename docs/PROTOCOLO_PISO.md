# Protocolo: prueba con pisos concretos y evolución (T17)

Escrito el 2026-11-30, **antes de descargar los datos de pisos**. Si algo cambia después, se
anota al final con el motivo. Son dos pruebas distintas que no se mezclan: **cuánto se pide
hoy por un piso** y **cuánto cambia el precio de una zona**.

## Prueba 1. Pisos concretos (2018)

**Datos:** [idealista18](https://github.com/paezha/idealista18), Barcelona, 2018 (ODbL 1.0;
Rey-Blanco, Arbués, López y Páez, doi 10.1177/23998083241242844). Son **precios pedidos, no
ventas**. Los autores han alterado un poco los precios y las coordenadas por privacidad. Uso
interno: no entra en el producto ni se guarda en git.

**Filtros (iguales para todos los métodos):** sin obra nueva (`BUILTTYPEID_1 = 1`); límites del
comparador (20.000-5.000.000 € y 15-500 m²); con coordenadas dentro de un barrio de
Barcelona de nuestro mapa; barrio con 30 pisos o más para aprender. No se quitan pisos por
tener un error grande.

**Separación:** se aprende con los pisos vistos en marzo, junio y septiembre (el último
anuncio de cada uno). Se prueba con los de **diciembre que no aparecen antes**
(`ASSETID` nuevo). Cada piso cuenta una vez.

**Datos del piso (los mismos que pide el formulario):** metros; ascensor; planta
(≤ 0 baja, 1, 2, ≥ 3; si falta, «no lo sé»); estado (a reformar → «malo»; buen estado →
«bueno»); antigüedad con el año del Catastro a 2018 (menos de 1 año → «1-5 años»). No se usa
«ático»: estar en la última planta no es lo mismo.

| Método | Cálculo |
| --- | --- |
| A. Media | m² × media de €/m² del barrio (pisos para aprender) |
| B. Tesis | Coeficientes de la tesis (modelo 4) con el nivel de cada barrio recalculado con los pisos para aprender (media del logaritmo sin el efecto de las características). **No es la tesis original:** sus zonas y precios son de 1998-2001 |
| C. Value Map actual | A × los ajustes del comparador, con el tamaño medio de los pisos para aprender del barrio |
| D. Value Map nuevo (candidato) | Regresión de ln(€/m²): barrio + ln(m²) + ln(m²)² + ascensor + planta + ascensor × planta 3.ª o más + estado + antigüedad. Ridge fijo: 10 para los barrios y 1 para el resto (variables numéricas tipificadas; sin penalizar la constante) |
| E. D + zona (secundario) | D + notas de ruido, tráfico y servicios del hexágono (si faltan, la media). **Son de 2022-2026, posteriores a los precios:** solo mide si ayudan a explicarlos |

**Secundario:** C con el precio de los Registradores de 2018, como en el comparador. Mezcla el
error con la diferencia entre precio pedido y registrado: **no sirve para elegir**. El precio de
los Registradores es la media de todo 2018, incluido el último trimestre.

**Medidas:** error absoluto medio en % (principal) y mediano; porcentaje de pisos con un error
de hasta el 10 % y el 20 %; sesgo (mediana de estimado / pedido − 1); y cobertura del rango
del 80 %. En B y C, ±1,2816 × 0,136 en logaritmo. En D y E, percentiles 10 y 90 de los
errores de una validación en 5 partes, hecha solo con los pisos para aprender.

**D mejora la fórmula actual (C) solo si cumple todo:**
1. Su error medio es al menos un **5 % menor** (relativo) que el de A, B y C.
2. El intervalo del 95 % de la diferencia de error con C queda por debajo de 0
   (1.000 remuestreos **por barrio**).
3. Tiene menos error que C en **dos tercios o más** de los barrios con 20 pisos o más de prueba.
4. Su cobertura está entre el **75 % y el 85 %**.

Aunque lo cumpla, solo se demuestra para **precios pedidos en 2018**. No demuestra que acierte
el precio de venta, el valor actual ni el futuro.

**Las notas de zona aportan** si E reduce el error medio de D en un 2 % o más (relativo) y el
intervalo del 95 % de la diferencia queda por debajo de 0.

**Casos del PDF:** 5 pisos de prueba elegidos al azar con semilla 2018, sin cambiarlos después.
Precios redondeados a miles, sin identificador ni coordenadas.

## Prueba 2. Evolución de los precios medios (2013-2025)

**Datos:** Registradores vía Generalitat (`comparador.json`): medias de barrio con 30 ventas
o más. **No siguen a un mismo piso.** Ya los vimos en T13, así que esta prueba es
**exploratoria: no puede validar la fórmula.** No se usan los datos de T14/T15 ni la reserva.

| Método | Precio en t + h |
| --- | --- |
| Sin cambio | Precio del barrio en t |
| Como la ciudad | Barrio(t) × (1 + g)^h; g = subida media anual de la ciudad en los 3 años anteriores |
| Value Map, evolución (un solo intento, sin ajustes) | Ciudad(t) × relación del barrio con la ciudad (media de t, t − 1 y t − 2) × (1 + g/2)^h |

**La idea** es que un año raro no marque el precio de un barrio y que la subida reciente no siga
entera. Frenarla a la mitad se ha decidido **después de ver T13**, otra razón por la que esto no es
una validación.

**La tesis no tiene fórmula de evolución después de 2001:** en el PDF se indica «no lo calcula».
No se inventa una línea ni se prolonga la subida de 1998-2001.

**Años de partida (los de T13):** 2016-2024 a 1 año y 2018-2022 a 3 años, con los barrios que
tienen t, t − 1, t − 2 y t + h. Se calcula el error medio de cada año y después la media de los
años. Es «prometedora» si su error es al menos un **10 % menor** que el del mejor método
sencillo y gana en dos tercios o más de los años. **Aun así, no entra en el producto** hasta
probarla con datos posteriores. No se mide qué barrio subirá más: la relación media del barrio
puede aprovechar el mismo rebote que hizo poco fiable a T13.

**Casos del PDF:** un piso tipo de 70 m² en los barrios con la serie completa más barato,
mediano y más caro de **2018**. Precio real cada año y estimación hecha en 2022 para 2025.

## Cambios

- **2026-11-30, después de ver los resultados y antes de calcular esto:** el usuario pide usar
  el rango nuevo en el comparador, que sigue con la fórmula C. El rango se calculó para D, así
  que no tiene por qué servir para C. Regla: se usan los percentiles de D si, con C, cubren
  entre el 75 % y el 85 % de los pisos de prueba. Si no, se calculan los percentiles 10 y 90 de
  C con el mismo método (5 partes, solo con los pisos para aprender). Se informa también de la
  cobertura con el precio de los Registradores de 2018, pero no se usa para ajustar el rango.
  **No es una validación nueva:** los pisos de prueba ya se han visto. Los criterios y
  resultados anteriores no cambian.
