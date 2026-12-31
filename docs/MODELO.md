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
| Locales de OpenStreetMap | 1.121 |
| Locales añadidos de Overture Maps | 1.057 |

La red peatonal incluye aceras, calles peatonales, residenciales, de servicio, travesías y caminos
urbanos; se excluyen autovías y pistas rurales. Cada tramo lleva un coste = longitud × penalización
por tipo de calle (una acera es más cómoda que una travesía con tráfico), y ese coste es lo que
después usan las rutas. Los sentidos únicos son para los coches: a pie se anda en las dos direcciones, salvo
que OpenStreetMap diga lo contrario para peatones (`oneway:foot`).

### Los locales que faltaban

A OpenStreetMap le faltaba la mitad de los comercios, entre ellos el centro comercial Los Alfares, con Carrefour y Primark, El
Corte Inglés, Lidl y varios Mercadona. `scripts/locales_overture.py` los toma de Overture Maps Places, un catálogo abierto que
sale cada mes. De 4.684 fichas quedan 1.057: se quitan las que no son una tienda (1.817), las que solo vienen de un registro de
empresas, porque su dirección es la fiscal (1.128), las dudosas (233), las que ya estaban (283), las repetidas (76) y las que no
están donde dicen (85). De las que dan una calle conocida, el 91% cae a menos de 60 m de ella.

Dos fuentes independientes se acercan así: hay 259 bares en el mapa y el INE diría 292; 88 supermercados y 102; 41 dentistas y 46.

**El tamaño.** El INE dice cuánta gente trabaja en un local medio de cada actividad. A las cadenas grandes se les pone una cifra
de trabajo (un Mercadona, 45; el Carrefour, 120) y el resto de la plantilla se reparte entre los demás, con 1,5 personas como
mínimo.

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

Entran además **18.907 personas de otros municipios un laborable** a algo que no es trabajar; 16.616 un sábado y 9.240 un
domingo. Lo mide el Ministerio de Transportes con móviles (28 días de 2024). Se supone que el 47% aparca y anda, como los
vecinos, y el resto va en coche hasta la puerta. Con los 498 turistas que duermen aquí, son 9.447 personas andando.
Antes se suponía que la comarca venía una vez por semana, y salían 2.640.

De los móviles salen también **cuánto baja el fin de semana** (el sábado hay el 85% de los viajes de un laborable y el domingo,
el 71%) y **a qué hora se mueve la gente**, con el pico de 14:00 a 15:00 y otro de 19:00 a 21:00.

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
motivo. Qué horas prefiere cada motivo es un supuesto; la suma de todos se ajusta a la curva medida con móviles. Los
perfiles de las calles se agrupan en 8 formas típicas con k-medias, para que la app pueda enseñar la
curva de cada calle sin guardar 24 números por tramo.

## 6. Cuánto vendería un negocio

Las ventas no salen de los viajes: salen del INE. Es un modelo de Huff anclado en euros.

1. **El mercado.** Lo que vende un local medio de su actividad en Castilla-La Mancha por los que tocan a Talavera según su
   población. Si en el mapa hay más de los que tocan, la ciudad atrae a gente de fuera, pero no tanta como para que todos
   vendan la media: se toma el punto medio (`√(tocan × hay)`). **Ejemplo:** tocan 77 tiendas de ropa y hay 112; el mercado da para 93.
2. **De dónde sale el dinero.** De cada celda, según sus vecinos y su renta: `vecinos × (renta / media)^ε`. La `ε` sale
   de comparar los hogares del quintil que más gasta con los del que menos (0,70 en comida, 1,34 en restaurantes). Se suman
   la comarca y los turistas, que entran por los aparcamientos y la estación.
3. **Quién se lo lleva.** El 47,33% de los clientes va a pie y el resto en coche. En cada grupo:

```
parte del nuevo = A · e^(−d/β) / (Σ A_k · e^(−d_k/β) + A · e^(−d/β))
A (tirón, en €) = ventas por persona del sector × personas × tirón × efecto del paso
efecto del paso = (peatones / 816)^γ     γ: 0,05 si van a propósito, 0,15 mixto, 0,25 si vive del que pasa
```

`β` va de 450 a 1.200 m andando y es de 2.500 m en coche. En las 140 calles con más
vecinos cerca, un negocio corriente vende entre un 10% menos y un 26% más que la media de su sector, porque son las mejores
situadas.

La comarca se mide con la ley de Reilly: cada pueblo reparte sus compras entre los municipios de alrededor según sus
tiendas y el cuadrado de la distancia. **Ejemplo:** Pepino, 3.497 vecinos a 8 km, hace en Talavera el 50%.

## 6 bis. Lo que queda, con un ejemplo entero

Cafetería de 70 m² con dos personas, una de ellas tú, en Calle Trinidad. Euros de noviembre de 2026, sin IVA, un mes medio:

| Paso | Cuenta | € |
| --- | --- | --- |
| Lo que vende una normal | 52.953 € al año por jornada (INE) × 2 ÷ 12 | 8.826 |
| El sitio | × 1,73 (vecinos, renta, competencia y 9.972 peatones) | 15.283 |
| Lo que atienden 2,5 personas | contratar a otra costaría más de lo que deja | **13.790** |
| Compras | 47,7% de las ventas (INE) | −6.578 |
| Sueldos | 1,5 jornadas × 1.983 € (con esas ventas hacen falta 2,5 personas) | −2.975 |
| Alquiler | 70 m² × 10,06 €/m² | −704 |
| Luz, seguro, gestoría | 8,7% en el sector; la mitad es fija | −984 |
| Cuota de autónomos | tramo de 2027 | −429 |
| **Te queda** | antes de impuestos | **2.120** |
| En un año malo | −1,28 × 30% del margen bruto | −649 |

- **Sueldos.** El coste real por jornada de cada sector (INE), llevado a Castilla-La Mancha y a 2026, nunca por debajo
  del salario mínimo de 2027: 18.004 € × 1,322 = 23.801 € al año.
- **Plantilla.** Una persona atiende hasta un 25% más que la media de su sector. A partir de ahí se contrata por medias
  jornadas o se dejan pasar clientes: lo que deje más dinero.
- **Alquiler.** Ajuste sobre 36 anuncios: `6,82 × (m²/120)^−0,507 × (peatones/2.000)^0,072` (R² = 0,61). Lo recalcula `scripts/alquiler.py`.
- **Dinero para abrir.** Obra (650 €/m² en una cafetería), equipo, primer género, dos meses de fianza y uno por adelantado.
- **Riesgo.** El margen bruto varía un 30% de un año a otro. Es un supuesto; en hostelería da un riesgo parecido a los
  cierres reales (16% y 18% al año).

## 7. Los escenarios

Cada escenario se ejecuta sobre una ciudad recién cargada y se compara con el día laborable base:

| Escenario | Qué cambia | Paso | Visitas | Ventas |
| --- | --- | --- | --- | --- |
| Día de lluvia | viajes a pie × 0,72 | −20,0% | −23,7% | −23,5% |
| Domingo con comercio abierto | un domingo comprando como un sábado | −18,2% | +0,8% | +1,4% |
| Sin visitantes de fuera | solo residentes | −20,0% | −16,9% | −17,9% |
| La comarca viene el doble | 18.907 visitas más al día | +19,3% | +16,0% | +17,0% |
| Barrio nuevo | 5.000 vecinos al norte | +12,6% | +5,4% | +5,5% |
| Otro centro comercial | como Los Alfares, en el polígono | −1,0% | +0,1% | −2,8% |
| Peatonalizar Sol y Trinidad | +18% de atractivo en sus locales | 0,0% | 0,0% | −0,1% |
| 250 empleos en Noblejas | 87 vecinos más | +0,1% | +0,1% | +0,1% |
| Mercadillo semanal | 40 puestos en el parque | +0,1% | 0,0% | −0,2% |
| Línea de bus | +8% de accesibilidad a 300 m | +1,5% | +1,7% | +1,6% |

El centro comercial, el mercadillo y la peatonalización mueven las compras de sitio, no las crean. Todo se compara con un
laborable: el domingo con comercio abierto tiene menos paso que un martes, pero las mismas ventas.

## 8. Qué se puede contrastar

| Qué | Simulador | Real | Fuente |
| --- | --- | --- | --- |
| Riesgo anual de una cafetería | 16% | 18% | Cierres en hostelería, INE |
| Riesgo anual de una librería | 9% | 18% | Cierres en comercio, INE |
| Lo que deja al año una cafetería corriente | 20.244 € | 11.650 € | Excedente de los bares de 2 a 9 personas, INE |
| Ventas de la hostelería, con IVA | 93 M€ | 80 M€ | Lo que dicen gastar los vecinos, INE |
| Compras de la gente de fuera | 21% | 23% | Visitas medidas con móviles, basado en datos abiertos MITMA |
| Ventas en el distrito 2, centro y este | 43% | 45% | Lo mismo |
| Ventas en el distrito 1, sur | 12% | 11% | Lo mismo |
| Ventas en el distrito 3, norte | 35% | 24% | Lo mismo |
| Ventas en el distrito 4, oeste | 9% | 20% | Lo mismo |
| Viajes al trabajo andando | 26% | 26% | INE; es un dato de entrada |
| Viajes internos a pie | 48% | 47% | PMUS; es un dato de entrada |

El análisis «La cuenta del simulador contra la del INE» lo hace para 21 negocios: en 17, lo que queda de cada 100 €
vendidos se aparta 8 € o menos. El paso de cada calle no se puede contrastar: no hay aforos públicos. Las visitas
por distrito incluyen ir al médico, a ver a la familia o al polígono, así que no tienen por qué coincidir del todo con las compras.

## 9. Los supuestos, todos juntos

Están en `talavera_sim/datos.py` (`SUPUESTOS`) y en la pestaña Fuentes: hasta dónde camina la gente, cuánto ayuda el paso,
cuánto varía un año, cuánto aguanta una persona, cada cuánto viene la comarca, cuánto compra un turista, el ticket de casi
todos los negocios y el equipo y el primer género de cada tipo.

## 10. ¿Aguanta si cambian los supuestos?

`build_robustez.py` deja quietos los datos del INE y mueve lo que no tiene fuente: la gente camina un 30% menos o más, el
paso cuenta la mitad o el doble, va en coche el 70% o el 35%, y las cadenas son un 50% más grandes o un 33% más pequeñas. De
las 1.958 combinaciones que dan un sueldo, 1.658 lo dan en los nueve casos. De las diez mejores calles de cada negocio se
mantienen 1,5, pero quedarse con la primera cuesta como mucho 142 € al mes en el negocio mediano: hay muchas calles casi
iguales. El que menos aguanta es el supermercado de barrio: de 122 calles que dan un sueldo quedan 10.

`build_sensibilidad.py` hace lo mismo con la ciudad entera: caminar un 30% menos quita un 11,4% de paso y un 30% más
suma un 8,1%; con un 20% más o menos de viajes, el paso cambia un 16,7%.

## 11. Estacionalidad

Índices mensuales del INE (comercio al por menor y servicios, media de 2023 a 2025), corregidos con lo que Castilla-La
Mancha se aparta de España cada mes. La hostelería va de −17% en febrero a +16% en agosto; las tiendas de ropa y otros
artículos hacen +20% en diciembre y −8% en agosto. Peluquerías, gimnasios, academias y dentistas no tienen índice: se
dejan planos y la app lo dice.

## 12. Negocios que viven de empresas

La consultoría vende lo que una media de su sector, y la calle solo le cambia el alquiler. El coworking se mide en puestos
ocupados (18 al 60%, supuesto) por la cuota.

## 13. Los locales que ya existen

Cada local se asocia a una actividad del INE (`sectores.py`). El gasto de cada actividad se reparte entre los que hay, y los
que faltan, por su tamaño, su sitio y su competencia, a pie y en coche. Los que no venden al público no llevan ventas.

## 14. Comparar dos sitios y el mapa

Usan la misma cuenta que todo lo demás, con los ajustes que tengas puestos. Un sitio puede ser una calle o un local
anunciado. El anuncio va con su precio y sus metros; los metros cambian el alquiler, la obra y la fianza, no las ventas. El
€/m² es siempre `precio ÷ metros`: en dos de los 42 anuncios el del portal no cuadraba con sus propias cifras (6,36 donde
salen 3,91, y 9,47 donde salen 12,00) y se guarda aparte.

En el mapa, verde es que deja al menos el
salario mínimo si trabajas dentro, o que gana dinero si pagas a todo el personal.

## 15. Qué tendría que pasar

Dos cuentas al revés, con el objetivo de llegar al salario mínimo si trabajas dentro, o de no perder si pagas a todos:

- **Vender más o menos.** Se busca el tirón con el que queda justo el objetivo. Tiene en cuenta que a partir de cierto punto
  hay que contratar; por eso a veces no hay ninguno.
- **Cobrar más o menos.** Con los mismos clientes y las mismas compras, `subida = lo que falta ÷ (ventas × (1 − gastos
  variables))`.

**Ejemplo:** una peluquería en Calle Trinidad deja 652 €. Vender más no basta, porque obliga a contratar. Cobrar 31,6 € en
vez de 24 €, sí.

## 16. Los tres primeros años

La cuenta empieza en lo que cuesta abrir. El primer mes se vende la mitad de lo normal y se sube en línea recta hasta el
mes que tú digas (6 si no lo cambias). Cada mes lleva su índice del INE, los sueldos y el alquiler enteros, la tarifa plana
de autónomos los 12 primeros meses y lo que sacas para vivir. Sin préstamo ni impuestos.

**Ejemplo:** una panadería en Calle Trinidad que abre en enero, tarda seis meses y saca 1.000 € al mes necesita 56.949 €:
55.033 para abrir y 1.915 para el bache. Recupera lo puesto en el mes 23.

## 17. Cuántos llegarían a cinco años

Se parte de los cierres reales del sector (INE) y se mueven según el riesgo calculado aquí frente al de un negocio normal:

```
cierre = cierre del sector × √(riesgo aquí / riesgo de uno normal)     entre la mitad y el doble
vivos a 5 años = (1 − cierre)^5
```

La raíz es un supuesto: evita que un riesgo muy bajo prometa demasiado. Así, donde el simulador ve menos riesgo del real
(las tiendas), el punto de partida lo pone el INE.

## 18. El horario

El paso de cada hora es el de la calle, repartido con los perfiles por motivo de viaje del apartado 5. Pero a las 8 pasan
muchos que van a trabajar y pocos que van a comprar ropa, así que los clientes de cada hora se calculan aparte:

```
clientes a la hora h  ∝  gente que pasa a la hora h × ganas(tipo, h)
ganas(tipo, h) = parte de los viajes a ese tipo de tienda que se hacen a la hora h / parte de todos los viajes a esa hora
llega(horario) = lo que cae con la puerta abierta + lo que cae con la puerta cerrada × los que vuelven a otra hora
tu horario     = llega(el que pongas) / llega(el de siempre en ese negocio)
```

Vuelven a otra hora el 30% si se compra al pasar (panadería), la mitad en una tienda y el 70% si se va a propósito
(peluquería). Es un supuesto. «Tu horario» multiplica el atractivo del local, igual que el tirón, así que lo que ganas lo
pierden otros. Con el horario de siempre vale 1 y la cuenta es la de antes.

Cada hora de más se paga a la gente que hay a la vez en la tienda, por los días que se abre y a lo que cuesta una jornada
entre 1.780 horas. Al abrir menos se ahorran esas horas, salvo las que hagan falta para atender lo que se sigue vendiendo, y
nunca más de lo que se paga en nóminas. A los negocios que viven de empresas el horario no les cambia nada.

**Ejemplo:** la panadería de Calle Trinidad abre de 7:00 a 20:00 y pilla el 67% del paso. Cerrar a las 21:00 suma 552 € de
ventas y 348 € de sueldos: quedan 129 € menos. Cerrar a mediodía quita 3.297 € de ventas y 783 € de sueldos: 483 € menos.

En el mapa, las visitas a pie de un día de cada local se reparten igual entre las horas en que suele abrir uno como él. Ese
horario es un supuesto por tipo de negocio, no el del local: el comercio de menos de seis personas cierra de 14 a 17 y los
domingos solo abren bares, panaderías, ocio, hoteles y gasolineras.

## 19. Los locales que se alquilan

Para cada anuncio situado se prueban los negocios cuyos metros encajan (entre 0,6 y 1,8 veces los suyos), con el precio y los
metros del anuncio. Fuera quedan la farmacia, que necesita licencia, y los que viven de empresas. No sabe si el local sirve
para ese uso.

## 20. Las ayudas

Para quien está apuntado en el paro y se da de alta como autónomo: 960 € de cuota el primer año y otros 960 el segundo, 3.000 €
para empezar (Junta, Decreto 25/2025) y 2.000 € del Ayuntamiento (IPETA). Mujeres, jóvenes y zonas rurales tienen 2.000 € más
el segundo año. En la caja entran de golpe a los nueve meses las del primer año y a los 21 las del segundo; cuándo pagan de
verdad es un supuesto. No cuentan como ventas ni cambian lo que deja el negocio.

## 21. Contar gente

Un conteo son las personas que pasan por una calle en un rato. El modelo sabe cuántas esperaba en esos minutos, con el perfil de
la calle y el tipo de día:

```
error de la calle = contadas / esperadas
nivel             = mediana de los errores            (si en toda la ciudad pasa más o menos gente)
corrección        = (error / nivel)^peso              peso = 0,36 / (0,36 + 1/contadas + 0,09/veces)
```

Hacen falta tres calles para separar el nivel de lo propio de cada una. El nivel no se aplica, porque las cuentas comparan calles
entre sí. El peso hace que un conteo corto corrija poco: 10 personas una vez corrigen el 65% de lo que se ve; 200 personas en
tres días, el 91%. Los 0,09 son cuánto cambia el paso de un día a otro (un 30%) y los 0,36, cuánto se puede equivocar el modelo
en una calle (un 60%); los dos son supuestos.

## 22. Empresas nuevas

`scripts/borme.py` lee doce meses del Registro Mercantil y cuenta las sociedades que se constituyen con domicilio en Talavera, por
actividad y calle. No guarda nombres. Faltan los autónomos y los cierres: al disolverse una empresa, el boletín no dice dónde
estaba. Comparar dos ediciones de Overture no sirve para esto: de noviembre a diciembre de 2026 aparecieron más de 300 fichas,
casi todas por un cambio del catálogo.

## 29. Los locales, del Catastro

Hasta ahora la oferta de locales se contaba con los negocios mapeados en OpenStreetMap, que es la oferta
visible pero no la real: faltan los cerrados. Desde el 31 de diciembre de 2026 el simulador lee el fichero
CAT oficial del Catastro (descarga de la Sede Electrónica, actualización del 14 de agosto de 2026,
municipio 45166) con `scripts/catastro.py`, que deja `datos/catastro.json`: locales dados de alta como
comercio a pie de calle en cada vía, con sus metros.

Qué cuenta y qué no: se toman las construcciones con destino de comercio u hostelería (primera letra del
código de destino C o G) en planta baja o entresuelo y con 15 m² o más. Salen 4.168 locales en 295 calles,
558.741 m², y 537 locales más en vías que el mapa de calles no tiene (urbanizaciones y caminos del
extrarradio).

Con eso, la tabla «locales dados de alta y negocios abiertos» del análisis compara tres cosas por calle:
los locales que el Catastro tiene dados de alta, los negocios que hay mapeados y los anuncios de alquiler.
La resta no se llama vacancia a propósito. Por cada negocio mapeado hay cuatro locales dados de alta como
comercio, y esa diferencia tiene tres causas que este fichero no separa: el uso catastral se queda viejo
cuando un local pasa a almacén, garaje o vivienda; ni OpenStreetMap ni Overture mapean todos los negocios;
y una parte sí está vacía. El número que se enseña es un techo de locales libres, y así está escrito en la
página. Lo único que consta como libre de verdad son los 42 anuncios de alquiler.

## 30. Los metros comerciales no entran en el motor, y por qué

El Catastro da los metros comerciales de cada calle y están en la tabla de calles y en la ficha del tramo.
No entran en la cuenta del negocio, y es una decisión, no un olvido.

El motor reparte el gasto de cada barrio entre los locales que ya hay con un Huff: cada local pesa por su
tirón (lo que vende uno normal de su tamaño y sector) y por la distancia. La calibración está anclada al
INE: un negocio corriente en un sitio corriente vende la media de su sector, y el reparto por barrios usa
la renta y el gasto de cada zona. Meter los metros como medida de oferta obligaría a repartir ese gasto por
superficie en vez de por local, y a reajustar cada sector contra una serie que no existe: el INE da
facturación por empresa y por ocupado, no por metro cuadrado de local. Sin esa serie, cambiar el
denominador es mover todos los números a la vez sin saber hacia dónde.

Así que los metros se usan para lo que sí sirven: enseñar cuánto sitio hay. En la tabla de calles y en la
ficha del tramo aparecen los locales dados de alta, los metros comerciales y los metros por negocio
abierto. Una calle con 73 locales y 27 negocios (Banderas de Castilla) compite distinto que una con 27 y
27, y eso se ve en la ficha aunque la cuenta del negocio no lo cobre: el modelo ya cobra la competencia por
los locales mapeados, que es la que se puede medir con una fuente independiente.

## 31. Los horarios, comprobados contra los locales que los declaran

El horario de cada tipo de negocio es un supuesto (catalog.py: la panadería abre a las 7, el restaurante a
las 13, las copas a las 20). De ese supuesto depende cuánta gente pasa por delante mientras la tienda está
abierta, así que conviene saber si se parece a la calle.

`scripts/horarios_osm.py` baja de OpenStreetMap los locales de Talavera que declaran su horario
(`opening_hours`), los traduce a las categorías del simulador y compara la mediana con el supuesto. Deja el
resultado en `datos/horarios_osm.json`. Son 50 locales con horario legible, y lo que sale:

| Categoría | Locales | Mediana real | Supuesto | Desvío |
| --- | --- | --- | --- | --- |
| Hostelería | 18 | 12:00-23:30 | 8:00-24:00 | +4,0 / −0,5 |
| Supermercado | 14 | 9:00-21:30 | 9:00-21:00 | 0 / +0,5 |
| Hogar | 5 | 10:00-21:00 | 10:00-21:00 | 0 / 0 |
| Alimentación | 3 | 8:30-16:00 | 9:00-21:00 | −0,5 / −5,0 |
| Servicios personales | 3 | 9:30-20:00 | 9:00-20:00 | +0,5 / 0 |
| Moda | 3 | 10:00-21:30 | 10:00-21:00 | 0 / +0,5 |
| Automoción | 2 | 9:00-20:12 | 9:00-19:00 | 0 / +1,2 |
| Panadería | 2 | 9:12-17:12 | 7:00-20:00 | +2,2 / −2,8 |

Donde hay muestra de verdad (supermercado, 14 locales) el supuesto cuadra al minuto. La hostelería es la
excepción y tiene explicación: la categoría mezcla cafeterías que abren a las 7 con restaurantes que abren
a las 12, y la mediana cae en el restaurante. Al separar por etiqueta de OSM, los restaurantes reales dan
12:00-23:30 frente al supuesto 13:00-24:00 (una hora antes, media hora antes), y la comida rápida da
12:00-23:48 frente a 12:00-24:00. Los tipos del catálogo están, por tanto, a menos de una hora de la calle.

Las categorías con dos o tres locales no permiten concluir nada y no se han tocado. El desvío de la
panadería es de dos locales que probablemente sean cafeterías con pan, no panaderías.

Efecto de no cambiarlo: el horario de hostelería del modelo (8:00-24:00) es más ancho que el real, y se usa
para calcular lo que venden los bares y restaurantes que ya existen. Un competidor al que se le supone más
horario del que tiene aparece algo más fuerte de lo que es, lo que deja al negocio nuevo algo por debajo de
su cifra: el error va en contra del que abre, no a su favor.

## 32. El ticket, comprobado por lo que implica

En este motor la facturación no sale del ticket: sale de la cifra de negocios del INE por sector y por
ocupado, repartida con el Huff. El ticket y los días abiertos se usan para lo contrario, para traducir esas
ventas a clientes: los que enseña la app, el punto muerto y la capacidad del local. Por eso un ticket mal
puesto no descuadra el dinero, pero sí puede dar una clientela imposible.

La comprobación es sencilla y está en un test: para cada tipo, ventas anuales del INE / 12 / ticket / días
abiertos tiene que dar una cifra de clientes al día que se pueda creer. Lo que sale:

| Tipo | Ticket | Clientes/día | Personal | Lectura |
| --- | --- | --- | --- | --- |
| Supermercado de proximidad | 19,4 € | 277 | 6 | creíble para 250 m² |
| Heladería | 4,5 € | 250 | 1,5 | alta, pero solo abre temporada |
| Panadería | 4,0 € | 129 | 2 | creíble |
| Farmacia | 17,0 € | 117 | 3 | creíble |
| Restaurante | 19,0 € | 59 | 5 | baja para 140 m² con cinco personas |
| Cafetería / bar | 6,0 € | 57 | 2 | baja: son 5 € por hora y persona |
| Peluquería | 24,0 € | 5 | 1,5 | 110 clientes al mes, bajo |
| Gimnasio | 35,0 € | 3,6 | 1 | 79 socios: muy bajo |

Las tres últimas filas no son un error del ticket: son la media del INE en Castilla-La Mancha, que incluye
locales que abren pocas horas, negocios de temporada y titulares que trabajan solos. Un bar de Talavera lleno
no vende 107.053 € al año, pero la media de los bares de la región sí. El simulador ya lo dice en «Lo que no
sabe» y ahora también está medido: el test fija que la cafetería quede entre 40 y 90 clientes al día, que es
lo que da la media, no lo que da un bar bueno.

Lo que sí se ha arreglado con esto es la vigilancia: si alguien cambia un ticket o unos días abiertos y el
tipo empieza a pedir 500 clientes al día, el test lo caza antes de publicarlo.

## 33. El margen, cuadrado con las cuentas del INE

El margen bruto de cada tipo no es un supuesto: sale de las compras que declara el INE para esa actividad,
`1 − compras_pct`. Lo que sí es decisión del modelo es qué se resta después: otros gastos (una parte
proporcional a las ventas y otra fija), personal y alquiler. La prueba de que esa estructura es razonable es
que, al quitarle al margen los otros gastos y el personal, lo que sobra se parezca al excedente de
explotación que publica el INE. La diferencia debería ser el alquiler, que el motor cobra aparte y el INE
lleva dentro de los servicios exteriores (por eso se descuenta del margen al construir `compras_pct`).

Lo que sale, con el coste de personal de 2024 (el de las cuentas del INE, no el salario mínimo de 2027):

| Tipo | Margen | Otros | Personal | Queda | INE | Diferencia |
| --- | --- | --- | --- | --- | --- | --- |
| Restaurante | 0,596 | 0,124 | 0,374 | 0,098 | 0,085 | +0,013 |
| Panadería | 0,418 | 0,043 | 0,263 | 0,112 | 0,065 | +0,047 |
| Supermercado | 0,257 | 0,059 | 0,090 | 0,107 | 0,065 | +0,042 |
| Farmacia | 0,399 | 0,093 | 0,119 | 0,187 | 0,135 | +0,052 |
| Ferretería | 0,382 | 0,090 | 0,200 | 0,092 | 0,069 | +0,023 |
| Taller | 0,452 | 0,091 | 0,287 | 0,074 | 0,080 | −0,006 |
| Moda | 0,398 | 0,093 | 0,200 | 0,105 | 0,135 | −0,030 |
| Cafetería / bar | 0,523 | 0,087 | 0,401 | 0,035 | 0,110 | −0,075 |
| Peluquería | 0,836 | 0,146 | 0,911 | −0,221 | 0,171 | −0,392 |
| Academia | 0,833 | 0,258 | 0,757 | −0,182 | 0,227 | −0,409 |
| Gimnasio | 0,718 | 0,232 | 0,557 | −0,071 | 0,172 | −0,243 |

En el comercio y la hostelería la estructura cuadra: la diferencia está entre −3 y +5 puntos, que es el
orden de un alquiler sobre ventas. En los tres servicios de personal la diferencia es enorme y negativa, y
no es un fallo del margen: es que la ocupación que declara el INE (1,49 personas en una peluquería) a un
coste laboral legal se come la facturación que declara el mismo INE (31.872 € al año). O el INE cuenta
personas que trabajan pocas horas, o la facturación declarada va por debajo de la real. El simulador no
puede resolver esa contradicción; lo que hace es no esconderla: esos tres tipos salen malos y la app dice
por qué.

Los tests fijan las dos cosas: que el comercio cuadre con el INE dentro de 8 puntos y que los servicios de
personal sigan siendo los más pesimistas (si alguien los "arregla" subiendo el margen, el test lo caza).

## 34. La demanda de cada tipo, contra la oferta que hay

El tirón de un negocio es lo único que el modelo deja en manos del usuario: por defecto vale 1, que quiere
decir «vende lo normal de su sector». Lo que sí se puede comprobar es si el reparto de gasto que el motor le
da a cada tipo está en paz con lo que hoy factura ese sector en la ciudad. `scripts/coherencia_oferta.py`
compara la masa de gasto que el modelo reparte para un tipo con los locales que declara el INE para su
actividad multiplicados por su facturación media. Cociente 1: el modelo da al tipo justo el dinero que el
sector se lleva hoy. Cociente 3: le da tres veces más.

Solo vale para los 14 tipos que tienen una actividad del INE para ellos solos. Los que comparten actividad
(heladería, restaurante, cafetería y copas viven todos de la hostelería; óptica y cerámica del mismo
comercio especializado) no se pueden comparar así, porque cada ficha declara todos los locales del sector.

| Tipo | Demanda | Locales | Oferta | Cociente |
| --- | --- | --- | --- | --- |
| Gourmet | 27,5 M€ | 30 | 5,5 M€ | 4,97 |
| Panadería | 21,3 M€ | 40 | 6,4 M€ | 3,32 |
| Librería | 3,7 M€ | 20 | 1,9 M€ | 1,97 |
| Moda | 37,9 M€ | 77 | 26,8 M€ | 1,41 |
| Mascotas | 4,4 M€ | 26 | 3,3 M€ | 1,32 |
| Gimnasio | 1,0 M€ | 24 | 0,8 M€ | 1,27 |
| Ferretería | 20,5 M€ | 48 | 17,4 M€ | 1,18 |
| Supermercado | 185,5 M€ | 102 | 170,8 M€ | 1,09 |
| Farmacia | 28,6 M€ | 46 | 27,5 M€ | 1,04 |
| Floristería | 3,5 M€ | 26 | 3,4 M€ | 1,01 |
| Peluquería | 7,2 M€ | 226 | 7,2 M€ | 1,00 |
| Academia | 4,3 M€ | 135 | 4,3 M€ | 1,00 |
| Taller | 32,7 M€ | 125 | 32,6 M€ | 1,00 |
| Dental | 8,2 M€ | 46 | 8,3 M€ | 0,99 |

Mediana 1,18. Once de los catorce están entre 0,99 y 1,41, que es lo que se puede pedir a un modelo que
reparte gasto por barrios con la renta del INE.

Los tres que se pasan son de comida y libros, y no es casualidad: son justo los que el análisis de fuga ya
señalaba como categorías donde el gasto de los vecinos supera lo que factura el comercio mapeado
(alimentación al 148%, otros comercios al 298%). El modelo está diciendo que hay dinero que hoy no se gasta
en Talavera, se va fuera o se queda sin atender. Puede ser verdad o puede ser que el INE no vea parte de ese
comercio; el simulador no lo puede decidir, pero al menos los dos análisis cuentan la misma historia.

Tres tests nuevos (183): la mediana de los catorce tiene que estar entre 1,0 y 1,3, al menos ocho tipos
dentro del ±20%, y los que se pasan de 1,9 tienen que ser exactamente gourmet, panadería y librería.

## 35. El paso peatonal: qué se puede comprobar y qué no

El paso de cada calle es la base de todo el simulador y es lo único que no se puede contrastar calle a
calle. Lo he buscado: el PMUS de Talavera trae una campaña de aforos, pero solo de vehículos (Anexo 2.1), y
los datos de movilidad del MITMA van por distrito, no por calle. No hay conteos públicos de peatones en la
ciudad. Por eso la app lo dice tal cual y ofrece la herramienta para que se pueda corregir: en «Contar
gente» se cuentan diez minutos en una calle, el simulador dice cuántos esperaba, y con tres calles se
recalibra solo.

Lo que sí se puede comprobar es el agregado, y cuadra. `scripts/coherencia_paso.py` lo calcula:

- 16.150 tramos de calle, 361,9 km de viario, tramo medio de 22,4 m.
- 8.424.314 pases peatonales al día, que son 522 pases por tramo y día de media.
- Traducido a distancia: 188.785 km andados al día, o sea **2,38 km por vecino y día**.

Dos kilómetros y medio por persona y día es el orden de magnitud de una ciudad española de este tamaño
(entre 1,5 y 3 km). Si el modelo estuviera inventando gente, ese número saldría en 6 u 8 km. No prueba que
el reparto por calles sea correcto, pero sí que el volumen total es humano.

Los tres tests fijan el orden de magnitud: entre 1,2 y 4 km por vecino y día, tramo medio de entre 12 y 60
metros, y entre 100 y 2.000 pases por tramo. Si alguien toca el reparto de viajes o el número de viajes por
persona y el resultado se sale de ahí, el test lo caza.

## 36. El recorrido de la app, revisado en el móvil

La app se usa desde el teléfono, de pie en la calle o en casa mirando dos locales. Una revisión del
recorrido completo a 430 px (el ancho de un móvil normal) dejó cuatro cosas que hacían pensar de más, y
esto es lo que se ha cambiado:

- **El salario mínimo se llamaba igual que la cifra del BOE y no era la misma.** El mínimo de 2027 son
  1.286 € al mes en catorce pagas, o sea 18.004 € al año. El motor compara beneficios mensuales con la
  referencia anual partida en doce: 1.500 € al mes. El número es correcto, pero quien tenga en la cabeza
  los 1.286 € podía creer que la app se equivocaba. Ahora la frase lo dice: «1.500 € al mes: los 18.004 €
  del mínimo anual de 2027 repartidos en doce pagas».
- **La tabla «Lo que deja cada negocio» tenía dos columnas mal rotuladas.** «Calle media» y «La mejor»
  parecían dos calles distintas de la misma fila, cuando la primera es la media de todas las calles
  probadas y la segunda es la calle que mejor le va a ese negocio. Ahora se llaman «Media de calles» y
  «En su mejor calle», y el nombre de la calle va con «en» delante.
- **El margen y los metros no decían qué son.** El tirón y el ticket ya tenían su explicación; el margen
  es lo que queda de cada venta después de pagar la mercancía, y los metros y las personas son los del
  local que se tiene en mente. Ahora se dice en la misma línea de ayuda.
- **Ninguna pestaña fallaba.** Las nueve se cargan sin un solo error de JavaScript en consola, también
  con enlace directo (`#tab=…&biz=…&seg=…`), que es como se comparte una simulación por WhatsApp.

La regla que se ha seguido: si un número en pantalla necesita que alguien pregunte «¿y esto qué es?»,
el fallo es de la pantalla, no de quien pregunta.

## 37. Un local concreto, con su alquiler y sus metros

Hasta ahora la app enseñaba el negocio que mejor le va a una calle, con el alquiler que el modelo
calcula para ese negocio en esa calle. Faltaba lo que uno tiene delante cuando busca local: un anuncio
con unos metros y un precio. La pestaña «Locales en alquiler» cruza las dos cosas.

`build_locales.py` coge los 42 anuncios reales de local (`docs/alquiler.js`), y para cada uno:

- usa **su** alquiler (precio del anuncio entre sus metros) y **sus** metros, no los del negocio tipo;
- calcula el paso peatonal de su calle y la demanda de cada negocio ahí, con el mismo motor de siempre;
- prueba los 21 negocios del catálogo con los dos escenarios (tú dentro y todo en nómina);
- y se queda con el que deja más dinero.

Dos reglas nuevas, y las dos son decisiones, no datos:

- **El tamaño descarta negocios.** Un local de menos de la mitad del tamaño típico de un negocio no
  puede ser ese negocio: un supermercado de 250 m² no cabe en 55. Se descartan y se dice cuántos.
- **La farmacia no entra en la recomendación.** Dejaría más que nadie en casi todos los locales (en el
  mejor de Calle Trinidad, 15.177 € al mes), pero no se puede abrir donde uno quiere: hace falta
  licencia y el traspaso no está en la cuenta. Se enseña aparte, con su cifra, y se explica por qué no
  es una opción.

Lo que la pestaña dice de sí misma, porque es lo que más se puede malinterpretar: de los 36 locales que
se pueden colocar en el callejero, 34 llegan al salario mínimo **con el mejor de los 21 negocios**,
elegido después de ver los resultados. Eso no significa que cualquier negocio lo consiga en cualquier
local; si el negocio ya está decidido, se prueba en «Probar un negocio» con esos metros y ese alquiler
(el botón de cada fila lo hace). Los otros 6 anuncios no están en el callejero del modelo y se quedan
fuera del cálculo antes que inventarles una calle.

El motor gana dos parámetros opcionales (`m2` y `rent_m2` en `negocio.cuenta`), con los valores de
siempre por defecto: sin ellos, todos los números de la app son exactamente los de antes. Hay tests que
lo fijan.

## 38. Lo que ya hay en la calle

Decidir un local no es solo cuánto deja: es cuánto deja con lo que ya hay al lado. Cada fila de
«Locales en alquiler» dice ahora, debajo de la cuenta, cuántos negocios del mismo tipo tiene ya esa
calle y a qué distancia está el más cercano (`talavera_sim/competencia.py`, que escribe
`build_locales.py` en `ya_hay`).

Cuatro decisiones, y las cuatro se pueden discutir:

- **«Del mismo tipo» es lo que el catálogo marca como rival directo** (peso 1 en `compite`). Un
  restaurante no cuenta como cafetería aunque le quite clientes (peso 0,25), y un pub no cuenta como
  bar de copas cualquiera. Eso ya está dentro de la cuenta: el modelo descuenta a todos los rivales,
  directos y parciales, cuando reparte el gasto (`mercado.competidores`). La lista de aquí sale del
  mismo `compite`, así que lo que se enseña y lo que se calcula no pueden contradecirse.
- **Los locales son los del mapa**: OpenStreetMap más los de Overture que OSM no tiene, menos los que
  han cerrado. El mapa no tiene todos los locales de la ciudad. Los que faltan también compiten —el
  motor los reparte por donde vive la gente y donde ya hay comercio—, pero por calle no se pueden
  contar, y por eso el número es un mínimo, no un censo.
- **La calle de cada local es la que le asigna el modelo**: el tramo con nombre más cercano, a menos
  de 60 m. Un local lejos de toda calle con nombre no suma a ninguna.
- **La distancia es en línea recta** desde el punto de la calle que usa el motor para el paso (el
  centro del tramo), no desde el portal del anuncio, y va redondeada a 10 m: las coordenadas de un
  local del mapa no dan para más. En la ciudad hay 167 restaurantes, 88 supermercados de proximidad y
  8 heladerías; en Calle Trinidad, por ejemplo, el supermercado de proximidad que mejor deja tiene ya
  un rival en la calle y el más cercano está a 70 m.

Consultoría y coworking no llevan conteo: venden a empresas, el modelo no les reparte el gasto por el
que pasa y el catálogo no les declara rivales de calle. La fila lo dice en vez de enseñar un cero que
parecería un dato.

La pestaña gana además el orden «Menos competencia»: primero los locales cuya calle no tiene todavía
ninguno de ese tipo y, a igualdad, el rival más lejano. Hay tests del conteo por calle, del redondeo de
la distancia y de que cada fila publicada lleva su bloque.

La misma línea sale en «Probar un negocio», debajo del veredicto y para el negocio que se esté
probando, no solo para el recomendado: quien ya tiene decidido qué abrir ve sus rivales del mismo tipo
antes de mirar la cuenta. Ahí el número no viene publicado: lo calcula la app con los locales que ya
lleva `docs/data.js` (cada uno con su actividad, su etiqueta de OSM y su calle) y la misma regla de
peso 1. Un test de Node compara los 35 locales publicados fila a fila: la cuenta de la app y la de
Python tienen que dar el mismo número de rivales en la calle, el mismo total en el mapa y la misma
distancia. Si alguien cambia una de las dos, se ve ahí.

La tercera pantalla que lo usa es «Qué abrir y dónde», que es donde se comparan calles de verdad: la
tabla de las mejores calles de cada negocio lleva una columna **Rivales** (cuántos del mismo tipo tiene
ya esa calle, y debajo lo lejos que está el más cercano) y el resumen por negocio dice, junto a la
mejor calle, cuántos rivales tiene allí. Para que quepa en un móvil de 430 px sin scroll lateral, «Tú
dentro» y «Año malo» comparten columna: la cifra buena arriba y la del año malo debajo. El CSV completo
lleva las dos columnas nuevas (`rivales_mismo_tipo_calle`, `rival_mas_cercano_m`). Aquí el cálculo se
hace una vez por tipo y se guarda: recorrer 3.080 combinaciones con 2.178 locales delante no puede
costar una lista nueva cada fila.

El mapa no tiene todos los locales, y eso vale para las tres pantallas: el conteo es de los que están
dibujados. Los que faltan siguen dentro de la cuenta —el motor reparte su gasto por donde vive la gente
y donde ya hay comercio—, pero no se pueden señalar en un mapa que no los tiene.

## 39. Los negocios en venta (traspasos)

Un local en alquiler y un negocio en traspaso no son la misma decisión. En el alquiler compras un
sitio vacío y lo montas; en el traspaso compras una clientela, unas instalaciones que ya funcionan y,
casi siempre, el contrato de alquiler del local. Por eso la pestaña «Negocios en venta» no ordena por
lo que deja, sino por **los meses que tarda lo que deja en devolver lo que pagas**: el traspaso
dividido entre el beneficio mensual que el modelo calcula para ese negocio, con esos metros y ese
canon (`build_traspasos.py`).

- **El negocio ya está decidido.** No se buscan los 21 tipos: se valora el que el anuncio ya es
  (cafetería, bar, restaurante…), con la cuenta de siempre y sin elegir el mejor. La tabla de
  equivalencias está en el script, a la vista: el «bar» de Avenida Salvador Allende se valora como
  restaurante porque el anuncio vende restaurante y espacio de eventos; la carnicería de Plaza del
  Reloj no se valora porque el catálogo no tiene carnicería y no se inventa una.
- **La calle se empareja con el mismo criterio que los alquileres** (`scripts/alquiler.py`), así que
  «Avenida Pío XII» cae en «Avenida de Pío XII». Un anuncio con ubicación aproximada se dice
  («ubicación aproximada») y no se le pone número.
- **Lo que deja es del modelo, no del vendedor.** El anuncio no dice cuánto factura ese negocio; dice
  lo que pide. Lo que se paga es, en buena parte, una clientela que el modelo no puede ver, y la
  pestaña lo escribe tal cual. Solo las farmacias declaran facturación, y esas van aparte.
- **Montar y comprar no se suman como si fueran lo mismo.** La fila enseña lo que el modelo pediría
  para abrir ese negocio desde cero, y aclara que aquí ya está montado: lo que pagas es el traspaso.

Los datos son los seis traspasos que idealista tenía en Talavera el 31 de diciembre de 2026, con su
precio, su canon y sus metros (`raw/traspasos/anuncios.json`), y el séptimo anuncio de esa página se
descarta porque no es un traspaso (alquila una sala de 16 m²). El precio y la fecha se enseñan tal
cual: son anuncios públicos y el precio es el que piden, no el que se firma.

Las farmacias no caben en esta tabla y no se fuerzan: su traspaso es la licencia, la dirección no se
publica hasta contactar y el precio casi nunca está en el anuncio. Van en un bloque propio por zonas,
con lo que el vendedor declara y sin inventarles una calle.
