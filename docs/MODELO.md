# El modelo, paso a paso

Todo lo que sale en la app viene de aquí. No hay cifras escritas a mano: si un número aparece en
pantalla, lo ha producido una de estas cuentas.

## 1. La ciudad

Se descarga de OpenStreetMap (Overpass) todo lo que hay dentro del término municipal de Talavera de
la Reina y se recorta a un radio de 4 km desde la Plaza del Pan, que es donde está la ciudad real:

| Elemento | Cantidad |
| --- | --- |
| Tramos de calle | 16.150 |
| Calles con nombre | 663 |
| Cruces (nodos de la red) | 14.257 |
| Edificios | 6.538 |
| Locales con nombre | 1.121 |

La red peatonal incluye aceras, calles peatonales, residenciales, de servicio, travesías y caminos
urbanos; se excluyen autovías y pistas rurales. Cada tramo lleva un coste = longitud × penalización
por tipo de calle (una acera es más cómoda que una travesía con tráfico), y ese coste es lo que
después usan las rutas. Los sentidos únicos son para los coches: a pie se anda en las dos direcciones, salvo
que OpenStreetMap diga lo contrario para peatones (`oneway:foot`).

## 2. La población

La ciudad tiene **79.246 habitantes** (el municipio, 84.757 según el INE a 1-1-2026) y se divide en celdas de
**200 × 200 m**. El INE publica cuántos vecinos, qué renta y qué edad tiene cada una de las 62 secciones censales
de Talavera. Cada celda recibe los vecinos de las secciones que pisa; dentro de una sección, los edificios residenciales
de OpenStreetMap (huella × plantas) dicen en qué parte hay viviendas.

Antes solo se usaban los edificios. Como OSM tiene muchos sin dibujar, 19.846 vecinos (el 25%) caían en una sección que
no es la suya. **Ejemplo:** en la 01004 salían 4.733 vecinos y en su parte de la ciudad viven 838.

Quedan fuera las dos secciones de las pedanías. Las cuatro que se extienden kilómetros por el campo solo ponen la parte
que hace falta para que la suma dé los 79.246.

## 3. Los viajes

Cada residente genera, de media y en un día laborable, estos desplazamientos **a pie**:

| Motivo | Viajes por persona y día | Distancia media que tolera |
| --- | --- | --- |
| Trabajo | 0,17 | 2.500 m |
| Colegio | 0,15 | 1.200 m |
| Compra diaria | 0,38 | 450 m |
| Compra de ocio | 0,19 | 700 m |
| Bares y restaurantes | 0,25 | 900 m |
| Servicios (peluquería, banco, gestoría) | 0,17 | 600 m |
| Salud | 0,06 | 1.200 m |
| Paseo | 0,27 | 700 m |

Suman 1,64, unos **130.000 viajes al día**: el 48% de los viajes internos, frente al 47% del PMUS de Talavera. El del
trabajo sale de datos: trabaja el 38,1% de los vecinos (56,75% de actividad y 21,06% de paro), el 26% va andando (INE,
2021), ida y vuelta, y un 15% no va ese día. El reparto del resto entre motivos es un supuesto.

Entran además **2.640 personas de fuera al día**: 498 turistas (181.917 al año, medidos con móviles) y 2.142 compradores
de la comarca (14.993 habitantes equivalentes, una vez por semana).

De cada viaje solo cuenta como visita la ida. La encuesta de movilidad de Madrid dice que el 91,8% de los viajes tiene la
casa en un extremo, así que 46 de cada 100 son la vuelta.

## 4. A dónde va cada viaje (modelo de Huff)

Cada viaje elige destino comparando el tamaño del destino con lo lejos que está:

```
P(destino d | origen o) = A_d · e^(−d_od / β) / Σ A_k · e^(−d_ok / β)
```

- `A_d` es el atractivo del destino: empleados del local × peso de su categoría en ese motivo. Un
  supermercado tiene más peso que una panadería; un hospital, más que una consulta.
- `β` es la tolerancia a la distancia del motivo (tabla de arriba).
- `d_od` es la distancia en línea recta multiplicada por 1,25 (rodeo de la red).

Cada motivo usa su propio juego de pesos y su propia `β`. El resultado es una matriz origen-destino
dispersa: solo se guardan los pares con más de 0,02 viajes.

## 5. De viajes a paso por calle

Para cada destino con demanda se calcula el camino mínimo desde él hasta todos los orígenes (Dijkstra
sobre la red peatonal) y se va sumando el viaje por cada tramo del camino. Para que la gente no se
concentre toda en la misma calle, cada motivo aplica una **perturbación aleatoria de ±12%** al coste
de cada tramo antes de enrutar: son preferencias distintas (el que va al colegio no elige la misma
calle que el que va de compras), y eso reparte el flujo como en la realidad.

El paso de cada calle se da en **peatones por día**, y se reparte por horas con perfiles horarios por
motivo (el pico de la compra es a media mañana; el del paseo y la hostelería, a media tarde). Los
perfiles de las calles se agrupan en 8 formas típicas con k-medias, para que la app pueda enseñar la
curva de cada calle sin guardar 24 números por tramo.

## 6. Cuánto vendería un negocio

Las ventas no salen de los viajes: salen del INE. Es un modelo de Huff anclado en euros.

1. **El mercado.** Para cada tipo se suman los locales con los que compite, dibujados o no, por lo que vende uno medio
   de su actividad en Castilla-La Mancha. Cuántos tocan a Talavera sale de los que hay en la región por habitante.
2. **De dónde sale el dinero.** De cada celda, según sus vecinos y su renta: `vecinos × (renta / media)^ε`. La `ε` sale
   de comparar los hogares del quintil que más gasta con los del que menos (0,70 en comida, 1,34 en restaurantes). Se suman
   la comarca y los turistas, que entran por los aparcamientos y la estación.
3. **Quién se lo lleva.** El 47,33% de los clientes va a pie y el resto en coche. En cada grupo:

```
parte del nuevo = A · e^(−d/β) / (Σ A_k · e^(−d_k/β) + A · e^(−d/β))
A (tirón, en €) = ventas por persona del sector × personas × tirón × efecto del paso
efecto del paso = (peatones / 1.086)^γ     γ: 0,05 si van a propósito, 0,15 mixto, 0,25 si vive del que pasa
```

`β` va de 450 a 1.200 m andando y es de 2.500 m en coche. Un negocio corriente en un sitio corriente vende justo la
media de su sector; `docs/motor.js` y los tests lo comprueban.

La comarca se mide con la ley de Reilly: cada pueblo reparte sus compras entre los municipios de alrededor según sus
tiendas y el cuadrado de la distancia. **Ejemplo:** Pepino, 3.497 vecinos a 8 km, hace en Talavera el 50%.

## 6 bis. Lo que queda, con un ejemplo entero

Cafetería de 70 m² con dos personas, una de ellas tú, en Calle Trinidad. Euros de noviembre de 2026, sin IVA, un mes medio:

| Paso | Cuenta | € |
| --- | --- | --- |
| Lo que vende una normal | 52.953 € al año por jornada (INE) × 2 ÷ 12 | 8.826 |
| El sitio | × 1,51 (vecinos, renta, competencia y 8.532 peatones) | **13.353** |
| Compras | 47,7% de las ventas (INE) | −6.369 |
| Sueldos | 1,5 jornadas × 1.983 € (con esas ventas hacen falta 2,5 personas) | −2.975 |
| Alquiler | 70 m² × 9,94 €/m² | −696 |
| Luz, seguro, gestoría | 8,7% en el sector; la mitad es fija | −965 |
| Cuota de autónomos | tramo de 2027 | −429 |
| **Te queda** | antes de impuestos | **1.919** |
| En un año malo | −1,28 × 30% del margen bruto | −762 |

- **Sueldos.** El coste real por jornada de cada sector (INE), llevado a Castilla-La Mancha y a 2026, nunca por debajo
  del salario mínimo de 2027: 18.004 € × 1,322 = 23.801 € al año.
- **Plantilla.** Una persona atiende hasta un 25% más que la media de su sector. A partir de ahí se contrata por medias
  jornadas o se dejan pasar clientes: lo que deje más dinero.
- **Alquiler.** Ajuste sobre 27 anuncios: `6,50 × (m²/120)^−0,436 × (peatones/2.000)^0,131` (R² = 0,48).
- **Dinero para abrir.** Obra (650 €/m² en una cafetería), equipo, primer género, dos meses de fianza y uno por adelantado.
- **Riesgo.** El margen bruto varía un 30% de un año a otro. Es un supuesto; en hostelería da un riesgo parecido a los
  cierres reales (19% y 18% al año).

## 7. Los escenarios

Cada escenario se ejecuta sobre una ciudad recién cargada y se compara con el día laborable base:

| Escenario | Qué cambia | Paso | Visitas | Ventas |
| --- | --- | --- | --- | --- |
| Día de lluvia | viajes a pie × 0,72 | −23,7% | −26,8% | −26,7% |
| Domingo con comercio abierto | tasas de ocio de fin de semana | +22,1% | +26,1% | +30,2% |
| Sin visitantes de fuera | solo residentes | −4,8% | −5,3% | −6,2% |
| La comarca viene el doble | 2.142 compradores más al día | +4,3% | +4,3% | +5,1% |
| Barrio nuevo | 5.000 vecinos al norte | +14,8% | +6,1% | +6,4% |
| Centro comercial | hipermercado y tiendas en el polígono | −2,3% | 0,0% | −0,7% |
| Peatonalizar Sol y Trinidad | +18% de atractivo en sus locales | 0,0% | 0,0% | −0,1% |
| 250 empleos en Noblejas | 87 vecinos más | +0,1% | +0,1% | +0,1% |
| Mercadillo semanal | 40 puestos en el parque | 0,0% | 0,0% | −0,2% |
| Línea de bus | +8% de accesibilidad a 300 m | +1,7% | +1,9% | +1,8% |

El centro comercial, el mercadillo y la peatonalización mueven las compras de sitio, no las crean.

## 8. Qué se puede contrastar

| Qué | Simulador | Real | Fuente |
| --- | --- | --- | --- |
| Riesgo anual de una cafetería | 19% | 18% | Cierres en hostelería, INE |
| Riesgo anual de una librería | 9% | 18% | Cierres en comercio, INE |
| Lo que deja al año una cafetería corriente | 15.168 € | 11.650 € | Excedente de los bares de 2 a 9 personas, INE |
| Ventas de la hostelería, con IVA | 88 M€ | 80 M€ | Lo que dicen gastar los vecinos, INE |
| Viajes al trabajo andando | 26% | 26% | INE; es un dato de entrada |
| Viajes internos a pie | 48% | 47% | PMUS; es un dato de entrada |

El análisis «La cuenta del simulador contra la del INE» lo hace para 21 negocios: en 17, lo que queda de cada 100 €
vendidos se aparta 8 € o menos. El paso de cada calle no se puede contrastar: no hay aforos públicos.

## 9. Los supuestos, todos juntos

Están en `talavera_sim/datos.py` (`SUPUESTOS`) y en la pestaña Fuentes: hasta dónde camina la gente, cuánto ayuda el paso,
cuánto varía un año, cuánto aguanta una persona, cada cuánto viene la comarca, cuánto compra un turista, el ticket de casi
todos los negocios y el equipo y el primer género de cada tipo.

## 10. ¿Aguanta si cambian los supuestos?

`build_robustez.py` deja quietos los datos del INE y mueve lo que no tiene fuente: la gente camina un 30% menos o más, el
paso cuenta la mitad o el doble, y va en coche el 70% o el 35%. De las 1.808 combinaciones que dan un sueldo, 1.612 lo
dan en los siete casos. De las diez mejores calles de cada negocio se mantienen 3,1. Quedarse con la primera cuesta como
mucho 59 € al mes en el negocio mediano: hay muchas calles casi iguales.

`build_sensibilidad.py` hace lo mismo con la ciudad entera: caminar un 30% menos quita un 12,2% de paso y un 30% más
suma un 8,1%; con un 20% más o menos de viajes, el paso cambia un 19,6%.

## 11. Estacionalidad

Índices mensuales del INE (comercio al por menor y servicios, media de 2023 a 2025), corregidos con lo que Castilla-La
Mancha se aparta de España cada mes. La hostelería va de −17% en febrero a +16% en agosto; las tiendas de ropa y otros
artículos hacen +20% en diciembre y −8% en agosto. Peluquerías, gimnasios, academias y dentistas no tienen índice: se
dejan planos y la app lo dice.

## 12. Negocios que viven de empresas

La consultoría vende lo que una media de su sector, y la calle solo le cambia el alquiler. El coworking se mide en puestos
ocupados (18 al 60%, supuesto) por la cuota.

## 13. Los locales que ya existen

Cada local de OpenStreetMap se asocia a una actividad del INE (`sectores.py`). La media de los de un mismo sector vende lo
que dice el INE; las visitas del modelo reparten quién más y quién menos. Los que no venden al público no llevan ventas.

## 14. Comparar dos sitios y el mapa

Usan la misma cuenta que todo lo demás, con los ajustes que tengas puestos. Un sitio puede ser una calle o un local
anunciado. El anuncio va con su precio y sus metros; los metros cambian el alquiler, la obra y la fianza, no las ventas. El
€/m² es siempre `precio ÷ metros`: en dos de los 45 anuncios el del portal no cuadraba con sus propias cifras (6,36 donde
salen 3,91, y 9,47 donde salen 12,00) y se guarda aparte.

En el mapa, verde es que deja al menos el
salario mínimo si trabajas dentro, o que gana dinero si pagas a todo el personal.

## 15. Qué tendría que pasar

Dos cuentas al revés, con el objetivo de llegar al salario mínimo si trabajas dentro, o de no perder si pagas a todos:

- **Vender más o menos.** Se busca el tirón con el que queda justo el objetivo. Tiene en cuenta que a partir de cierto punto
  hay que contratar; por eso a veces no hay ninguno.
- **Cobrar más o menos.** Con los mismos clientes y las mismas compras, `subida = lo que falta ÷ (ventas × (1 − gastos
  variables))`.

**Ejemplo:** una peluquería en Calle Trinidad deja 592 €. Vender más no basta, porque obliga a contratar. Cobrar 32,3 € en
vez de 24 €, sí.

## 16. Los tres primeros años

La cuenta empieza en lo que cuesta abrir. El primer mes se vende la mitad de lo normal y se sube en línea recta hasta el
mes que tú digas (6 si no lo cambias). Cada mes lleva su índice del INE, los sueldos y el alquiler enteros, la tarifa plana
de autónomos los 12 primeros meses y lo que sacas para vivir. Sin préstamo ni impuestos.

**Ejemplo:** una panadería en Calle Trinidad que abre en enero, tarda seis meses y saca 1.000 € al mes necesita 56.814 €:
54.952 para abrir y 1.861 para el bache. Recupera lo puesto en el mes 23.

## 17. Cuántos llegarían a cinco años

Se parte de los cierres reales del sector (INE) y se mueven según el riesgo calculado aquí frente al de un negocio normal:

```
cierre = cierre del sector × √(riesgo aquí / riesgo de uno normal)     entre la mitad y el doble
vivos a 5 años = (1 − cierre)^5
```

La raíz es un supuesto: evita que un riesgo muy bajo prometa demasiado. Así, donde el simulador ve menos riesgo del real
(las tiendas), el punto de partida lo pone el INE.

## 18. A qué hora pasa la gente

El paso de cada hora es el de la calle, repartido con los perfiles por motivo de viaje del apartado 5. La app dice qué parte
cae dentro del horario y cuál es la mejor hora. Abrir una hora más suma, como mucho, ventas en proporción a la gente que
pasa en ella, y cuesta el sueldo de una persona: su coste anual entre 1.780 horas, por los días que se abre.

**Ejemplo:** la panadería de Calle Trinidad abre de 7:00 a 20:00 y pilla el 85% del paso. Cerrar a las 21:00 suma hasta
1.278 € de ventas y deja 159 €. Abrir a las 6:00 pierde 182 €.

## 19. Los locales que se alquilan

Para cada anuncio situado se prueban los negocios cuyos metros encajan (entre 0,6 y 1,8 veces los suyos), con el precio y los
metros del anuncio. Fuera quedan la farmacia, que necesita licencia, y los que viven de empresas. No sabe si el local sirve
para ese uso.
