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
| Trabajo | 0,09 | 2.500 m |
| Colegio | 0,16 | 1.200 m |
| Compra diaria | 0,40 | 450 m |
| Compra de ocio | 0,24 | 700 m |
| Bares y restaurantes | 0,26 | 900 m |
| Servicios (peluquería, banco, gestoría) | 0,18 | 600 m |
| Salud | 0,06 | 1.200 m |
| Paseo | 0,29 | 700 m |

Total: unos **130.000 viajes peatonales al día** y **10,2 millones de pasos por tramo**, porque cada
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
| Día de lluvia | los viajes a pie × 0,72 | −24,0% de paso, −24,9% de visitas |
| Domingo comercial | tasas de fin de semana con tiendas abiertas | +18,0% de paso, +19,9% de visitas |
| Sin turismo | sin visitantes de fuera | −11,3% de paso, −12,7% de visitas |
| Barrio nuevo | +5.000 residentes al norte | +12,1% de paso, +5,6% de visitas |
| Centro comercial | hipermercado y 30 locales en el polígono | no crea demanda neta: la mueve |
| Peatonalizar Sol y Trinidad | +18% de atractivo en sus locales | efecto agregado pequeño, concentrado |
| 250 empleos en Noblejas | +87 residentes en la ciudad | +0,1%: el empleo de la comarca no mueve el paso urbano |
| Mercadillo semanal (40 puestos) | 40 puestos nuevos en el parque grande | −0,2% global, pero −7,7% en Calle Don Aurelio y +5% en Plaza de San Jerónimo: mueve el paso, no lo crea |
| Línea de bus nueva | +8% de accesibilidad en 300 m de la línea | +1,1% de paso y +1,3% de facturación; +9% en las calles del recorrido |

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

## 10. Anclas y aglomeración

Un local no solo consume paso: también lo produce. Para cada negocio se cuentan sus visitas y los
tramos que recorre la gente hasta él (el modelo guarda la longitud media del camino de cada zona).
Multiplicando ambas cosas sale **cuántos pases mete en la red**; sumando el número de locales a
150 m sale el **índice de ancla**, que premia a quien arrastra gente a un entorno con comercio.

| Local | Visitas/día | Pases inducidos | Locales a 150 m |
| --- | --- | --- | --- |
| Hospital Ntra. Sra. del Prado | 1.168 | ~105.600 | 0 |
| El Prado (centro comercial) | 500 | ~16.200 | 54 |
| Primaprix | 240 | ~9.100 | 119 |

La **aglomeración** compara los locales de cada categoría que tienen vecinos de lo suyo a 300 m con
los que están solos: bares +9,2% de visitas por local, moda +8,2%, banca +3,0%, automoción +1,5%.

## 11. Estacionalidad

Índices mensuales por categoría sobre la media anual (supuestos de comercio español de ciudad media,
declarados como tales en `talavera_sim/analytics.py`). Agosto hunde moda (−45%) y hogar (−35%);
diciembre sube moda (+45%) y alimentación (+25%).

## 12. Vitalidad y aforo

- **Vitalidad** = paso peatonal × (0,5 + diversidad). La diversidad es `1 − HHI` sobre las categorías
  de la calle: una calle con veinte tiendas iguales es más frágil que una con diez usos.
- **Aforo**: cada local se compara con lo que su superficie aguanta (2,5 clientes/m²/día en comercio,
  4 en hostelería, 1,5 en usos con cita). Solo dos locales superan el 90% y los dos son sanitarios,
  que quedan fuera del control.

## 13. Sensibilidad y Monte Carlo

**Tornado del negocio**: se mueve cada supuesto ±15-30% y se mide cuánto cambia el beneficio mensual.

**Tornado del modelo**: se reejecuta la ciudad entera con cada supuesto cambiado.

| Variante | Pases | Visitas | Facturación |
| --- | --- | --- | --- |
| Viajes a pie +20% | +18,6% | +17,8% | +18,1% |
| Tolerancia a la distancia −30% | −9,2% | +0,2% | +0,3% |
| Ocupación 50% (en vez de 42%) | +3,6% | 0,0% | 0,0% |

La tasa de viajes manda; la tolerancia a la distancia solo reparte; la ocupación apenas mueve el
comercio porque el trabajo no es una categoría comercial.

**Monte Carlo**: 600 tiradas por negocio con ruido del ±15% en ticket y atracción, ±20% en conversión
y ±10% en personal y metros. Devuelve P10, mediana, P90 y probabilidad de perder dinero.

## 14. Locales en alquiler (datos reales)

`scripts/alquiler.py` lee los anuncios de idealista, los normaliza y los cruza con el callejero por
nombre de calle. En la carga del 30-12-2026: 23 anuncios, 16 colocados, mediana **6,29 €/m²/mes**.
El modelo supone 4,5-13 €/m² según el tipo de calle; la comparación por calle está en la app.

## 15. El recomendador

`build_avanzado.py` cruza 20 arquetipos con las 133 calles de mayor captación y calcula, para cada
combinación, visitas, ingresos, P50 y P10 (beneficio menos 1,28 desviaciones, con σ = 30% del margen
bruto), inversión estimada (350 €/m² de obra + 3 meses de alquiler) y probabilidad de pérdida.
El ranking va por **P10**: si sale con mala suerte, sale.

## 16. Lo que sigue sin estar

- Tráfico rodado, aparcamiento y competencia de centros comerciales no mapeados.
- Horarios de apertura reales por local (el modelo usa un horario tipo por arquetipo).
- Estacionalidad turística de la ciudad (solo el 3% de visitantes, constante todo el año).
- Precios de venta y obra reales: la inversión es una horquilla de trabajo.

## 16 bis. Contraste con el plan de movilidad de la ciudad (PMUS)

El Plan de Movilidad Urbana Sostenible de Talavera (2024) da el reparto modal real:

| Dato del PMUS | Valor |
| --- | --- |
| Viajes internos a pie | 47,33% |
| Viajes totales a pie (incluye salidas del municipio) | 30,91% |
| Desplazamientos al trabajo a pie | 10,23% |
| Bicicleta | 0,44% |

El modelo, con 1,64 viajes a pie por persona y día sobre unos 3,4 viajes internos, da un **48% de
viajes internos a pie**: cuadra con el plan. Donde no cuadraba era en el trabajo: daba un 36% de
desplazamientos al trabajo a pie frente al 10,23% del PMUS. Se corrigió bajando el motivo trabajo de
0,30 a 0,09 y repartiendo esos viajes a compra, hostelería y paseo, sin cambiar el total. Ahora da
11%, en línea con el plan.

## 17. ¿Se queda el dinero en el barrio? (calibración con el INE)

El gasto de los hogares no es infinito. La Encuesta de Presupuestos Familiares de 2024 (INE) da un
gasto medio de **34.044 € por hogar y año**, con estos grupos: alimentos 5.391 €, restaurantes y
alojamiento 3.374 €, transporte 3.877 €, vivienda 11.029 €, menaje 1.274 €, vestido 1.432 €,
sanidad 1.377 €, ocio 1.692 €. Con un hogar medio de 2,4 personas sale el gasto por persona, y de ahí
la capacidad de gasto de cada zona según sus residentes.

Comparando esa capacidad con lo que factura el comercio simulado:

| Categoría | Cobertura (facturación / gasto de los vecinos) |
| --- | --- |
| Otro comercio | 299% |
| Alimentación (súper, panadería, tienda) | 149% |
| Bares y restaurantes | 185% |
| Servicios personales | 99% |
| Moda y complementos | 93% |
| Automoción | 85% |
| Ocio y cultura | 69% |
| **Total comercial** | **129%** |

Dos conclusiones:

1. **El modelo es un 29% generoso en el total**, y bastante más en alimentación y hostelería. Puede
   ser generosidad del modelo o que Talavera capture gasto de su comarca: el modelo solo mete un 3%
   de visitantes de fuera, y la ciudad ejerce de capital de comarca. Con un 25% de demanda externa
   cuadraría. Las dos explicaciones están vivas y no se pueden separar con los datos disponibles.
2. Por eso el recomendador **descuenta cada categoría** con su cobertura antes de ordenar
   (supermercado ×0,66, hostelería ×0,67, otros comercio ×0,33). Nunca infla al alza.

## 18. Robustez del ranking

Repitiendo el recomendador con los viajes a pie un 20% por debajo y por encima, **ninguna de las 20
mejores combinaciones sigue en el top-20 en las tres variantes**.
Traducido: con números calibrados, la calle concreta depende más del supuesto que del sitio. El
simulador sirve para descartar zonas, comparar clusters y poner orden de magnitud a la inversión; no
para elegir un portal sin pisar la calle.

## 18 bis. El efecto comarca como escenario

La comarca no es una nota a pie de página: es demanda. El escenario «La comarca compra aquí» mete
25.000 personas de alrededor con una tasa de visita del 15% diario (unos 3.750 visitantes al día
frente a los 2.377 del escenario base). El resultado: **+18% de paso peatonal, +20% de visitas a
locales y +16,8% de facturación** en la ciudad. Las calles del borde de la ciudad y las de acceso son
las que más notan, que es justo lo que cabría esperar y lo que no se ve en un modelo que solo cuenta
residentes.

## 19. El contraste con los locales que ya existen (y la cuenta del local familiar)

Un modelo de demanda puede ser coherente y aun así estar ciego. La prueba más dura no es un control
interno: es comparar lo que el modelo cree viable con los locales que la ciudad ya sostiene hoy.

Para cada categoría comercial se cuentan los locales reales mapeados en OpenStreetMap y se mira si el
modelo encuentra, en alguna de las 140 calles probadas, un tipo de negocio de esa categoría con
beneficio positivo en el escenario pesimista (P10).

- Con la cuenta de una sociedad normal (alquiler de la calle y todos los empleados en nómina), el
  modelo no ve viable ningún tipo en el **49%** de los 1.121 locales reales: moda, ocio, hogar,
  supermercado de proximidad, panadería, educación, otro comercio. Y sin embargo ahí están.
- Con la cuenta del **local familiar** (el dueño trabaja dentro y no cobra nómina, alquiler del cuarto
  más barato de los anuncios reales: 4,5 €/m²) —los dos supuestos a la vez—, la cifra sin explicar baja al **14%** y los tipos
  viables pasan de 6 a 12 de 21 (la consultoría y el coworking entran por el canal de empresas). Aparecen moda, cerámica, floristería, gimnasio, gourmet, heladería,
  clínica dental en casi cualquier calle.

Lo que sigue sin explicar ni así: supermercado de proximidad (71 locales), educación (59) y panadería
(30). Los tres tienen algo en común: compiten con cadenas y franquicias, o son servicios con
subvención o con locales cedidos, y el modelo los trata como negocio independiente con alquiler de
mercado.

La lectura práctica para quien quiera abrir algo: **si va a trabajar dentro, el abanico de negocios que
salen las cuentas se duplica**. Si va a poner empleados desde el primer día, se queda en hostelería,
peluquería y clínica dental, y en las calles con paso. Ese es el dato que separa un plan de negocio de
un deseo.

Implementación: `talavera_sim/analytics.py:analisis_contraste` (por categoría, no por tipo, porque OSM
no distingue un colmado de una tienda gourmet) y `build_avanzado.recomendador(..., familiar=True)`.

En la app, la pestaña **Probar un negocio** tiene la casilla *Yo trabajo en el negocio*: descuenta una
nómina y pone el alquiler del cuarto más barato de los anuncios. Y la tabla de **Qué abrir y dónde**
enseña, para cada tipo, en cuántas de las 140 calles sale viable de una forma y de la otra.

## 20. El canal de empresas (consultoría y compañía)

Una consultoría no vive del peatón: vive de la cartera de clientes. Meterla en el mismo modelo que una
panadería sería un error, así que tiene su propia cuenta, anclada a un dato publicado:

- **Cifra de negocios por persona ocupada** en «Actividades profesionales, científicas y técnicas»:
  135.525 M€ de facturación entre 1.169.535 ocupados = **115.880 € por persona y año** (INE,
  Estadística Estructural de Empresas, sector Servicios, 2024; nota de prensa de 31-3-2026).
- **La calle no trae clientes, pero cambia lo que puedes cobrar y lo que te cuesta el local**: factor
  1,10 en el centro, 1,00 en eje comercial, 0,95 en barrio, 0,85 en periferia.
- **Competencia**: oficinas y asesorías a menos de 1 km descuentan poco a poco (factor 1/(1+0,004·(n−1)):
  con 58 oficinas cerca, ×0,80). No se descuenta más porque el dato del INE ya es un promedio del sector
  en toda España, competencia incluida.
- **Margen bruto 68%**: en servicios profesionales el coste grande es la gente, y la gente ya está en
  la línea de personal. Dejarlo en el 55% de un comercio era contar dos veces el mismo coste.

Resultado con dos personas: unos 13.400 €/mes de facturación y **3.700 €/mes de beneficio** en una calle
de barrio, y sale viable en **131 de las 140 calles** con dos sueldos pagados, 140 de 140 con el dueño
trabajando dentro. Es el negocio menos dependiente de la ubicación de todo el catálogo: el local importa
por imagen y acceso, no por paso. El coworking, en cambio, no aguanta a los precios y metros de hoy
(200 m², 18 puestos): sale negativo en todas las calles.

## 21. Comparar dos calles: la misma cuenta, dos sitios

La pestaña «Comparar dos calles» no tiene modelo propio: usa exactamente las mismas fórmulas,
la misma calibración por gasto de los hogares y el mismo alquiler por tipo de calle que el ranking
de «Qué abrir y dónde». Eso es deliberado, porque una comparación que no cuadre con el ranking
no sirve para decidir. Se comprobó fila por fila: para las 60 combinaciones del ranking, las 60 del
ranking con el dueño dentro y el mejor sitio de los 21 tipos, el P10 calculado en el navegador
coincide con el calculado en Python al euro (tolerancia 2%, desviación real 0-1 €).

Qué enseña cada fila:

- **Peatones/día y habitantes a 10 min**: el paso de la calle y su mercado de proximidad.
- **Clientes/día**: la demanda que sale del modelo de atracción, no del paso bruto.
- **Alquiler €/m² y alquiler/mes**: el precio medio del tipo de calle; si el dueño trabaja dentro,
  baja al cuarto más barato de los anuncios reales (4,5 €/m²).
- **Inversión de partida**: obra (350 €/m²) más tres meses de alquiler.
- **Beneficio P10 y P50**, en las dos formas de montarlo: con todo el personal en nómina y con el
  dueño dentro sin sueldo.
- **Probabilidad de perder dinero** y **retorno**, que es lo que de verdad ordena una decisión.

El P10 se calcula como en el resto del simulador: P50 menos 1,28 desviaciones típicas, con una
desviación del 30% del margen bruto. Es el escenario pesimista, no un desastre: un año flojo.

Límite honesto: la calle se mide por su centro y su paso medio. Dos portales de la misma calle
pueden diferir más que estas dos calles; para eso está la ficha del tramo en el mapa.

## 22. El mapa de «dónde sale bien»

La capa nueva del mapa colorea cada calle por el beneficio pesimista (P10) del negocio elegido en esa
calle: verde si con mala suerte sigue ganando dinero, rojo si lo pierde, y la intensidad crece con la
distancia a cero. Es el ranking convertido en mapa, con las mismas cuentas de la pestaña «Comparar dos
calles», y con dos decisiones que conviene entender:

- **Escala robusta**: el color se satura al percentil 90 de los valores absolutos, no al máximo. Si se
  escalara al máximo, las cuatro calles extremas apagarían las otras 659.
- **Todas las calles, no las 140 del ranking**: aquí se pintan las 663 calles con nombre. El ranking
  ordena solo las 140 con más población a 10 minutos, que son las que compiten por el mismo cliente.
  Por eso una calle pequeña puede salir verde en el mapa y no aparecer en la tabla: en el mapa se ve
  que el negocio aguanta, en el ranking se ve cuál de las calles grandes es la mejor.

Lo que enseña de un vistazo, con los datos de hoy: la consultoría sale bien en 652 de las 663 calles
(el negocio menos dependiente del sitio de todo el catálogo), el restaurante en 506, el gimnasio en 26,
y la panadería, la farmacia, la librería y la tienda gourmet en ninguna. El centro histórico aparece
verde en casi todos los tipos: es donde el alquiler alto se compensa con el paso.

Aviso de lectura: que una calle salga verde no significa que haya un local libre, ni que el local sea
bueno. Significa que las cuentas del modelo aguantan ahí con los supuestos a la vista.

## 23. Lo que la ciudad tiene y el simulador no sabía probar

Contando los 1.121 negocios reales de OpenStreetMap por categoría y cruzándolos con el catálogo, salió
el hueco más grande: **automoción, 51 locales reales**, sin ningún tipo que los representara. Se añadió
el taller mecánico con el mismo criterio que la consultoría, y con un dato que lo respalda: el contraste
de gasto de los hogares (INE, EPF 2024) deja la categoría de automoción al **84,5%** de cobertura: la
facturación modelada de la categoría cabe en el gasto estimado de los vecinos. «Otro comercio» está al
**298,6%** (el comercio simulado factura tres veces lo que los vecinos pueden gastar) y salud al 293,4%.
Un 85% es condición necesaria para que quepa un local más; un 300% dice que la categoría ya no cabe.
Ninguno de los dos números prueba que haya hueco: no miden locales libres, ni competencia real, ni si
ese gasto se queda en Talavera.

Con el taller dentro, el catálogo cubre **1.076 de los 1.121 negocios mapeados**. Los 45 que faltan son
banca (26), administración (17) y alojamiento (2): los dos primeros no son negocios que se abran (una
sucursal la decide el banco, una oficina pública la decide la administración) y del tercero OSM solo
tiene dos ejemplos, así que no hay con qué calibrar la demanda turística por calle.

El taller enseña algo que ningún otro tipo del catálogo enseñaba: **sale mejor en la periferia barata
que en el centro**. No vive del peatón, vive de la avería, así que 810 €/mes de alquiler en una calle
de periferia sin paso ganan a 2.340 € en el centro. Con dos sueldos pagados no sale en ninguna de las
140 calles del ranking; con el dueño dentro, en 145 de las 663 calles de la ciudad.

## 24. A qué hora pasa la gente

La ficha del negocio enseña ahora el paso peatonal hora a hora de esa calle, con las horas de apertura
del negocio en verde y el resto en azul, y tres cifras que sirven para decidir horario:

- **Qué parte del paso cae dentro de tu horario.** Una panadería en la Corredera del Cristo (7:00-20:00)
  pilla el 85% del paso del día; un bar de copas en la misma calle (20:00-2:00), solo el 14%. El mismo
  local, dos negocios, dos ciudades distintas.
- **Tu mejor hora.** No la hora punta de la calle, sino la mejor dentro de tu horario: para el bar de
  copas la calle está llena a las 11:00, pero su mejor hora es las 20:00, con 47,8 clientes estimados.
- **Cuánto suma abrir una hora antes y cerrar una hora más tarde**, valorado con el paso real de esa
  hora concreta. En la panadería, cerrar a las 21:00 en vez de las 20:00 vale 1.548 €/mes más; abrir a
  las 6:00, 359 €.

Los clientes se reparten en proporción al paso dentro del horario, así que la suma nunca puede pasar del
total diario que ya enseña la ficha. Dos límites dichos en la app: el reparto por horas es el perfil de
la ciudad (PMUS de Talavera), no un aforo medido en esa calle; y en los negocios de destino o de empresa
el modelo no premia alargar horas, porque su clientela no viene del paso.

## 25. El informe que se lleva al banco

El informe para imprimir (botón «Ver informe para imprimir o guardar en PDF») ya no es solo texto:
lleva dos gráficos en SVG, no en canvas, para que salgan nítidos en papel y escalen al ancho de la hoja.

- **El año, mes a mes**: barras del beneficio de cada mes con la estacionalidad de la categoría, con la
  línea del cero a la vista (los meses malos se hunden, los buenos suben) y el total del año debajo.
- **A qué hora pasa la gente**: barras del paso por hora, en verde las horas de apertura del negocio y en
  gris las de cierre, con el porcentaje del paso que cae dentro del horario.

Además, para que el papel se lea solo: la cabecera con negocio, calle y fecha; una línea con las dos
formas de montarlo (con todo el personal en nómina y con el dueño dentro); una tabla de supuestos
(ticket, conversión, atracción, metros, personal, margen, alquiler €/m², inversión de partida); y un pie
con las fuentes (INE padrón y EPF, OpenStreetMap, PMUS de Talavera) y el aviso de que es una estimación.

Un fallo de coherencia que salió al montar el papel: el punto muerto en clientes/día no descontaba los
ingresos de eventos y degustaciones, así que el informe podía pedir 133 clientes/día cuando el negocio
ya salía en positivo con 129. Ahora el punto muerto resta primero lo que aportan los eventos: 122.

Detalle de impresión: en `@media print` se fuerza fondo blanco en `html`, `body` y `main`, y se ocultan
todas las pestañas. Antes la segunda página salía con un bloque negro enorme, que es lo que veía
cualquiera que guardara el informe en PDF.

## 26. Coherencia del escenario «dueño dentro» (revisión externa)

Una revisión independiente del repositorio encontró que el escenario familiar estaba escrito de dos
formas distintas: `build_avanzado.py` usaba siempre 4,50 €/m² y el navegador usaba
`min(alquiler de la calle, 4,50)`. Con las clases de calle actuales (centro 13, eje 9,5, barrio 6,5,
periferia 4,5) las dos fórmulas dan lo mismo, pero no lo darían en una calle de polígono (3,5 €/m²),
donde el modelo habría cobrado al dueño un alquiler más caro que el de su propia calle. Ahora las dos
usan `min(alquiler de la calle, 4,50)` y hay un test de paridad que recorre las cuatro clases y
comprueba también el caso por debajo de 4,50.

La misma revisión pidió sacar a la vista el sueldo del dueño. El escenario familiar no paga nómina del
dueño, y eso se leía como beneficio limpio cuando en realidad es «lo que te queda si trabajas gratis».
Ahora el comparador y el informe enseñan tres filas: con el dueño dentro sin sueldo, y lo que queda si
te pagas 1.200, 1.650 o 2.200 €/mes, más el efecto de un alquiler un 20% más caro o más barato.

## 27. Comparar dos locales que están anunciados, no dos calles parecidas

Hasta ahora el comparador enfrentaba dos calles y aplicaba el alquiler medio de cada clase de calle
(centro 13, eje 9,5, barrio 6,5, periferia 4,5 €/m²). Eso sirve para descartar zonas, pero la decisión
real es entre dos locales concretos con su precio en el cartel. El comparador tiene ahora dos listas:
las calles de la ciudad y los 45 locales de los anuncios de idealista que se han podido colocar en el
callejero (27 de 45).

Cuando se elige un anuncio se usan sus dos datos tal cual: el precio del mes y los metros. El alquiler
del cálculo es `m² × €/m² del anuncio`, que es exactamente el precio anunciado, y no se le aplica la
rebaja del escenario familiar: si el local cuesta 2.050 €/mes, cuesta eso tanto si trabajas dentro como
si no. Los metros sí entran en los costes (alquiler, acondicionamiento a 350 €/m², suministros), pero no
en la facturación: el modelo saca los ingresos de la demanda de la calle y de la conversión del negocio,
así que un local más grande no vende más por sí solo. Si el anuncio tiene menos metros de los que el
modelo da a ese tipo de negocio, la app lo dice: la facturación puede no caber.

La ficha de cada anuncio lleva al mismo cálculo: «Probar un negocio en este local» carga el precio y los
metros del anuncio en los controles, y «Comparar este local con otro sitio» abre el comparador con ese
local ya puesto.

### Un dato que no cuadraba

Al añadir los anuncios al comparador, un test nuevo comprobó que el €/m² de cada fila fuera
`precio / m²`. Dos de 45 no lo cumplían: la ficha del portal daba 6,36 €/m² para un local de 860 € y
220 m² (que son 3,91) y 9,47 €/m² para uno de 900 € y 75 m² (que son 12,00). El €/m² que manda ahora es
siempre `precio / m²`, el que se puede recalcular con los dos datos del anuncio; cuando el portal dice
otra cosa se guarda aparte en `eur_m2_anuncio`. Con eso la mediana de los anuncios colocados pasa de
6,33 a 6,25 €/m² y el contraste de la calle Tercios del Alcázar de 7,54 a 6,93 €/m². Cambia poco, pero
el número que se enseña ahora se puede comprobar a mano.

### Enlaces para compartir

El comparador guarda su estado en la dirección: `#tab=comparar&biz=gourmet&a=local:38&b=calle:Calle Corredera del Cristo`.
Un sitio puede ser una calle (`calle:Nombre`) o un anuncio (`local:<índice>`, el mismo índice de
`window.ALQUILER.locales`); también se acepta la forma corta `localA=38&localB=3`. Abrir ese enlace deja
el comparador con los dos sitios ya elegidos, que es lo que se pega en un WhatsApp.
