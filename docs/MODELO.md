# El modelo, paso a paso

Todo lo que sale en la app viene de aquí. No hay cifras escritas a mano: si un número aparece en
pantalla, lo ha producido una de estas cuentas.

## 1. La ciudad

Se descarga de OpenStreetMap (Overpass) todo lo que hay dentro del término municipal de Talavera de
la Reina y se recorta a un radio de 4 km desde la Plaza del Pan, que es donde está la ciudad real:

| Elemento | Cantidad |
| --- | --- |
| Tramos de calle | 16.150 |
| Calles con nombre | 664 |
| Cruces (nodos de la red) | 14.257 |
| Edificios | 6.538 |
| Locales con nombre | 1.121 |

La red peatonal incluye aceras, calles peatonales, residenciales, de servicio, travesías y caminos
urbanos; se excluyen autovías y pistas rurales. Cada tramo lleva un coste = longitud × penalización
por tipo de calle (una acera es más cómoda que una travesía con tráfico), y ese coste es lo que
después usan las rutas.

## 2. La población

La ciudad tiene **79.246 habitantes** (estimación municipal 2025; el municipio entero tiene 84.757
según el INE a 1-1-2026). Esa población se reparte por los edificios residenciales según su huella y
sus plantas:

```
peso(edificio) = superficie × plantas_estimadas
plantas_estimadas = building:levels, o el valor por defecto del tipo
                    (apartamentos 4, residencial 3, adosado 2, unifamiliar 1,5…)
```

Los edificios industriales, comerciales, docentes y sanitarios no aportan población. Después se
suaviza un 38% hacia las celdas vecinas para representar las viviendas que OSM no tiene dibujadas.
El resultado se normaliza para que la suma cuadre exactamente con los 79.246 habitantes.

La ciudad se divide en celdas de **200 × 200 m** (810 zonas). Cada zona guarda sus residentes, sus
empleos y sus locales.

## 3. Los viajes

Cada residente genera, de media y en un día laborable, estos desplazamientos **a pie**:

| Motivo | Viajes por persona y día | Distancia media que tolera |
| --- | --- | --- |
| Trabajo | 0,30 | 2.500 m |
| Colegio | 0,16 | 1.200 m |
| Compra diaria | 0,34 | 450 m |
| Compra de ocio | 0,24 | 700 m |
| Bares y restaurantes | 0,30 | 900 m |
| Servicios (peluquería, banco, gestoría) | 0,18 | 600 m |
| Salud | 0,06 | 1.200 m |
| Paseo | 0,22 | 700 m |

Total: unos **140.000 viajes peatonales al día** y **11,5 millones de pasos por tramo**, porque cada
viaje recorre de media una decena de tramos.

El sábado y el domingo cambian las tasas (el trabajo casi desaparece, la hostelería y el paseo
suben). Además se añade un **3% de visitantes de fuera** (turismo, comarca, compras) que entran por
la estación de autobuses y los aparcamientos y se mueven por el casco.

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

## 6. Del paso a las cuentas del negocio

Un negocio nuevo capta clientes por dos vías, según su tipo:

- **Destino** (restaurante, tienda de ropa, clínica): entra en el modelo de Huff como un destino más y
  se lleva la parte de la demanda que le toca frente a los locales que ya existen.
- **Flujo** (panadería, heladería, floristería): vive de lo que pasa por delante; capta un porcentaje
  del paso de la calle.
- **Mixto** (gourmet con degustación, cafetería, cerámica): suma las dos cosas.
- **B2B** (consultoría, coworking): no depende del peatón. Se calcula con el tejido de empresas
  (1.045 empresas de 2+ empleados) y un ritmo de captación anual.

Además se aplica un factor de **visibilidad** (0,8 a 1,0 según el paso de la calle): una calle muerta
no vende igual aunque esté en el centro.

La cuenta mensual:

```
ingresos   = clientes/día × conversión × ticket × 26 días (+ eventos)
margen     = ingresos × margen bruto de la categoría
costes     = alquiler (m² × €/m² de la calle) + personal + fijos + 8% variable
beneficio  = margen − costes
```

El personal se ajusta solo: a partir de 9.000 € de ingresos al mes hace falta otra persona, aunque el
usuario haya puesto menos.

## 7. Los escenarios

Cada escenario se ejecuta sobre una ciudad recién cargada y se compara con el día laborable base:

| Escenario | Qué cambia | Efecto medido |
| --- | --- | --- |
| Día de lluvia | los viajes a pie × 0,72 | −20,7% de paso, −24,8% de visitas |
| Domingo comercial | tasas de fin de semana con tiendas abiertas | +15,3% de paso, +19,9% de visitas |
| Sin turismo | sin visitantes de fuera | −10% de paso, −13,1% de facturación |
| Barrio nuevo | +5.000 residentes al norte | +12% de paso, +5,6% de visitas |
| Centro comercial | hipermercado y 30 locales en el polígono | no crea demanda neta: la mueve |
| Peatonalizar Sol y Trinidad | +18% de atractivo en sus locales | efecto agregado pequeño, concentrado |
| 250 empleos en Noblejas | +87 residentes en la ciudad | +0,1%: el empleo de la comarca no mueve el paso urbano |

## 8. Qué se puede contrastar

| Control | Valor del modelo | Referencia | Fuente |
| --- | --- | --- | --- |
| Población de la ciudad | 79.246 | 79.246 | estimación municipal 2025 |
| Población del municipio | 84.757 | 84.757 | INE, padrón 1-1-2026 |
| Locales | 1.121 | sin censo comparable | OpenStreetMap |
| Empleo en locales | 7.559 | 33.283 ocupados (42% de la población) | supuesto de ocupación |

La última fila es la más honesta del documento: **el comercio y la hostelería explican menos de una
cuarta parte del empleo de la ciudad**. El resto (industria, sanidad, educación, administración,
logística) no está en el callejero comercial y el modelo no lo inventa.

## 9. Los supuestos, todos juntos

Están en `talavera_sim/economics.py` y `talavera_sim/catalog.py`, a la vista y cambiables:

- Ocupación: 42% de la población.
- Rodeo de la red: 1,25 × la distancia en línea recta.
- Visitantes de fuera: 3% de los viajes.
- Lluvia: 72% del paso.
- Alquiler: centro 13 €/m², eje 9,5, barrio 6,5, periferia 4,5, polígono 3,5 al mes.
- Personal: 1.650 €/mes por persona (coste empresa).
- Variables: 8% de los ingresos.
- Márgenes por categoría: del 24% del supermercado al 70% del gimnasio y la coctelería.

Cambiar cualquiera de ellos es cuestión de editar una línea y volver a construir; la app también deja
tocar ticket, conversión, metros, personal y margen sin reconstruir nada.
