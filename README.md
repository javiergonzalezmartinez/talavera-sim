# Simulador de negocios de Talavera de la Reina

Prueba **cualquier tipo de negocio en cualquier calle** de Talavera y mira cuánto vendería, cuánto te quedaría y
qué riesgo tiene, con la cuenta explicada paso a paso.

Las calles salen de OpenStreetMap; los locales, de OpenStreetMap y Overture Maps; quién se mueve y a qué hora, de los viajes
que el Ministerio de Transportes mide con móviles, y el dinero, del INE: cuánto vende un local medio de cada actividad en Castilla-La
Mancha, qué compra, cuánto paga, cuánto gasta cada vecino, qué renta tiene cada sección censal y cuántas empresas
siguen vivas a los cinco años. El simulador reparte esas ventas entre las 663 calles con nombre.

Es el hermano urbano de [line-sim](https://github.com/javiergonzalezmartinez/line-sim), el simulador
de planta farmacéutica: mismo espíritu, otra escala.

## Qué se puede hacer

- **Mapa de afluencia**: paso peatonal estimado de las 663 calles con nombre, hora a hora (0-23 h) y
  por tipo de día (laborable, sábado, domingo).
- **Probar un negocio**: 22 tipos o números a medida. Se escribe la calle o se toca en el mapa y sale la cuenta de un mes
  línea a línea, con la fórmula y la fuente de cada número, y el año malo.
- **Qué tendría que pasar**: cuánto más habría que vender o cobrar para llegar al salario mínimo o, si ya llegas, cuánto
  puede torcerse.
- **Los tres primeros años**: el dinero de la cuenta mes a mes desde que abres, el bache del principio y cuánto hace
  falta de verdad.
- **Ayudas**: si vienes del paro, suma las de la Junta y el Ayuntamiento (hasta 6.920 €) en el mes en que llegarían y dice
  qué pide cada una.
- **Contar gente**: un contador para el móvil. Con tres calles contadas, el simulador corrige su paso y lo usa en las cuentas.
- **Tu horario**: pon a qué hora abres y cierras, y si cierras a mediodía, y cambian las ventas, los sueldos y lo que te
  queda. Dice también qué pasaría con una hora más o una menos.
- **El mapa, hora a hora**: al mover la hora cambian la calle, cada negocio (visitas, gente por delante y ventas de esa
  hora) y cuáles suelen estar abiertos.
- **Qué abrir y dónde**: 3.080 combinaciones de negocio y calle, trabajando tú dentro y con todo el personal en nómina.
- **Locales que se alquilan**: 42 anuncios de idealista; en los 36 que se han podido situar dice qué negocio dejaría más
  con sus metros y su precio, cuántos de ese mismo tipo tiene ya la calle y a qué distancia está el más cercano.
- **Negocios en venta**: los traspasos reales de la ciudad, con lo que piden, el canon que heredas y **en cuántos meses se
  paga solo** lo que pagas, que es lo que de verdad se compara al comprar un negocio en marcha.
- **Candidatos**: guarda los que te gusten y compáralos en una tabla, aunque sean negocios distintos.
- **Informe para el banco**: veredicto, las dos formas de montarlo, qué queda si te pagas un sueldo, cuenta, supuestos y
  gráficos del año, de la caja y del horario. Se imprime en dos páginas.
- **Ejemplos**: uno calculado para cada negocio, cada concepto y cada análisis.
- **Fuentes**: todos los datos reales con su valor, su año y su enlace, y la lista de lo que es un supuesto.
- **Análisis**: 26, entre ellos las empresas nuevas del último año, lo que vende un negocio medio, cuántos aguantan de verdad, la cuenta del simulador
  contra la del INE, quién vive en cada barrio, la gente de fuera y los locales que faltan en el mapa.
- **Escenarios**: diez, cada uno con la ciudad simulada otra vez (peatonalizar, centro comercial, barrio nuevo,
  lluvia, mercadillo…).
- **Lo que falta**: qué actividades hay de menos en cada zona para sus vecinos, y qué parte de los 2.178 locales del mapa
  es de una categoría que se puede probar.

## Lo que sale

Al mes, en una calle corriente de las 140 con más vecinos cerca y trabajando tú dentro:

| Negocio | Año normal | Calles donde da el salario mínimo (1.500 €) |
| --- | --- | --- |
| Restaurante | 6.645 € | 139 de 140 |
| Tienda de ropa | 4.737 € | 118 |
| Taller mecánico | 3.528 € | 125 |
| Panadería | 2.529 € | 100 |
| Cafetería | 1.687 € | 86 |
| Librería | 1.151 € | 6 |
| Peluquería | 462 € | 0 |

Con todo el personal en nómina, solo la farmacia aguanta un mal año, y su cuenta no incluye la licencia.

Un supermercado de barrio da para vivir en 122 calles, pero solo en 10 si se cambian los supuestos: depende de cuánto pesen
los Mercadona. Es el resultado menos firme de todos.

## La Despensa del Reloj

[`docs/tienda/`](docs/tienda/) es una tienda gourmet de 120 m² en la Plaza del Reloj, simulada segundo a segundo y dibujada en 3D.
Cada cliente entra, mira, espera, pide y paga; cada pieza de queso y cada botella tiene su lote, su coste y su caducidad. Se
puede tocar a cualquiera, saltar a cualquier día del año y cambiar horario, plantilla, precios, barra o catas para ver el año
entero.

Alrededor está la plaza, levantada sobre su plano: 111 edificios, árboles, setos, quiosco, parada y comercios de OpenStreetMap y
Overture Maps, con el sol en su sitio según el día y la hora. Se toca un edificio y dice qué se sabe de él. Cinco
fachadas siguen fotos vistas en Google Maps; las demás, y casi todas las alturas, son supuestas. Los negocios del centro y de la Ronda del Cañillo están en `js/comercios.js`, repasados con sus fichas de Google Maps; donde no consta ninguno hay un portal o un cierre echado. El 31 de diciembre hay campanadas.

Más allá está Talavera entera, unos 5,5 km a la redonda: 15.856 edificios, 831 km de calles, caminos y vías, 31.400 árboles, el Tajo, el
Alberche y el relieve hasta 24 km, con el suelo y los tejados de la foto aérea del IGN. Se recorre andando o volando, y tiene un mapa grande con buscador para tocar un sitio e ir. En el móvil se dibuja una versión más ligera. Las fachadas son
supuestas; la altura de cada edificio está medida con láser (LiDAR del IGN). Además:

- **Tu negocio**: cualquier negocio en cualquier calle, con plan a tres años en PDF, ajuste a las ventas reales de una tienda (CSV), preguntas escritas, una partida para clase y seis cambios de la ciudad.
- **Juega**: un año con la tienda a tu cargo, con pedidos, precios, turnos, clientes que atender e imprevistos.
- **Diseña**: mover los muebles, el rótulo y los colores, y ver qué le hace el reparto a las ventas.
- **Negocios**: otros once negocios en el mismo local, cada uno con su interior y su cuenta.
- **Fiestas y 1930**: Reyes, Semana Santa, Mondas, San Isidro y la plaza con su torre antigua, derribada en 1934.

Abierta de 10 a 22 vende lo que este simulador calcula para esa plaza; a partir de ahí mandan el horario, las colas y el género.
El reparto del local, los clientes y los precios son supuestos, y la página los lista. Si cambian los datos o las cuentas de
`docs/`, hay que volver a escribir sus cifras:

```bash
node scripts/tienda_plaza.js     # paso por la plaza y cuenta del simulador
node scripts/tienda_ajuste.js    # ajuste, palancas y sorteo de 200 años (algo más de un minuto)
python scripts/tienda_plano.py   # el plano de la plaza (necesita pyarrow y red)
python scripts/tienda_ciudad.py  # la ciudad de alrededor, hasta la Basílica y los puentes
python scripts/tienda_ign.py CARPETA  # alturas por láser del IGN (unos diez minutos); después se repite la línea de abajo, que la primera vez baja el mapa
python scripts/tienda_talavera.py CARPETA  # Talavera entera: mapa, satélite, relieve y árboles (además, scipy, pillow y rasterio)
node scripts/tienda_negocios.js  # la cuenta de otros once negocios en el mismo local
python scripts/tienda_escenarios.py  # los seis cambios de la ciudad (un minuto)
node --test tests/tienda.test.js tests/taller.test.js tests/talavera.test.js
```

## Comparar

La pestaña **Comparar** pone la misma cuenta en dos sitios y dice cuál deja más y por qué. Un sitio es una calle o uno de
los 27 locales anunciados que se han podido situar, que va con su precio y sus metros. Si has tocado los ajustes en «Probar
un negocio», compara con ellos. Enlace directo: `#tab=comparar&biz=gourmet&a=local:38&b=calle:Calle%20del%20Prado`; también
vale la forma corta `localA=38&localB=3`.

La capa **Dónde sale bien** del mapa pinta las 663 calles según lo que dejaría el negocio elegido: verde si da un
sueldo, rojo si no.

## Cómo se decide entre dos locales (caso real)

Supón que quieres montar la **tienda gourmet con degustación y eventos** y dudas entre cuatro calles. Mismos
supuestos en todas: 120 m² y 1,5 personas a jornada completa.

| Calle | Peatones/día | El sitio | Ventas/mes | Alquiler/mes | Tú dentro | Tú dentro, año malo | Todo en nómina |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Corredera del Cristo | 8.322 | ×1,53 | 30.522 € | 948 € | 3.127 € | 209 € | 1.321 € |
| Calle del Prado | 9.053 | ×1,58 | 31.186 € | 959 € | 3.242 € | 260 € | 1.403 € |
| Puente Nuevo | 5.971 | ×1,49 | 29.740 € | 904 € | 2.994 € | 150 € | 1.187 € |
| Plaza de Aravaca | 2.495 | ×1,28 | 23.390 € | 799 € | 2.671 € | 435 € | 874 € |

**Vender más no es ganar más.** Corredera vende 7.132 € más al mes que Aravaca y deja solo 456 € más, porque para
atender esas ventas hay que contratar. Y en un año malo Aravaca aguanta mejor.

Cómo se hace en la app, en dos minutos:

1. Abre **Probar un negocio**, elige el tipo y ajusta personas, metros y margen a tu idea.
2. Pulsa **Ver las mejores calles**.
3. Compara dos candidatas en **Comparar dos calles**.
4. Marca o desmarca **Yo trabajo en el negocio** para ver las dos versiones del plan.
5. Guarda los finalistas y míralos juntos en **Comparar**.
6. Descarga el **informe** de cada uno.

## Cómo se abre

- **En el navegador, sin instalar nada**: abre `docs/index.html` (funciona sin conexión).
- **En el móvil**: la misma página; el mapa se mueve con el dedo.
- Los enlaces admiten estado: `index.html#tab=negocio&biz=gourmet&en=Calle%20del%20Prado`. Los botones
  **Compartir enlace** lo escriben por ti, ajustes incluidos.

## Cómo se construye

```bash
python3 build_todo.py                        # lo rehace todo en orden (~10 min con 2 núcleos)
```

No hace falta descargar nada: si no está `raw/osm_urban.json`, la ciudad se reconstruye desde el propio
`docs/data.json` y salen los mismos resultados. Para partir de OpenStreetMap otra vez:

```bash
python3 scripts/descargar_datos.py           # deja los .json en raw/
python3 build_todo.py
```

Cada parte se puede rehacer sola: `build.py` (la ciudad), `build_analisis.py` (análisis y escenarios),
`build_avanzado.py` (ranking), `build_robustez.py` y `build_sensibilidad.py`.

Las estadísticas ya vienen en `datos/`. Para ponerlas al día:

```bash
python3 scripts/estadisticas_ine.py          # empresas, gasto, precios, salarios, supervivencia
python3 -m pip install pyshp pyproj openpyxl
python3 scripts/territorio_ine.py            # secciones censales, comarca y turistas
python3 -m pip install duckdb
PYTHONPATH=. python3 scripts/locales_overture.py   # locales que OpenStreetMap no tiene
PYTHONPATH=. python3 scripts/borme.py              # empresas nuevas de los últimos doce meses
python3 scripts/movilidad.py                       # viajes medidos con móviles (lee 2 GB)
```

Los locales y las empresas nuevas se ponen al día solos: `.github/workflows/datos.yml` corre el día 22 de cada mes, rehace los
cálculos, pasa los tests y deja el cambio en un pull request. Si ese mes no hay datos nuevos, no hace nada. Si GitHub no le
deja abrir el pull request, sube la rama y deja un aviso en *Issues*; el permiso está en *Settings → Actions → General →
Allow GitHub Actions to create and approve pull requests*.

**Tus conteos de peatones** sirven para todos si se pegan en `datos/aforos.csv` tal como los copia la app y se corre `build.py`.

**Locales vacíos.** Con el fichero CAT de Talavera (gratis en la sede del Catastro) se sabe cuántos locales hay en cada calle,
abiertos o no: `PYTHONPATH=. python3 scripts/catastro.py fichero.CAT` y `build_analisis.py`. El lector sigue la especificación
oficial, pero no se ha probado con un fichero real.

## Tests

```bash
python3 -m unittest discover -s tests        # el modelo
node --test tests/motor.test.js              # las cuentas de la app contra el ranking de Python
```

Cubren la geometría, la red, el reparto de vecinos por sección censal, las ventas, la cuenta y los datos del INE. Los de
Node comprueban que la app y Python dan lo mismo en las 440 filas publicadas del ranking, que nadie cuesta menos que el
salario mínimo, que el negocio nuevo no vende más de lo que pierden los demás y que en el punto de equilibrio no se gana
ni se pierde.

## Qué hay dentro

```
talavera_sim/
  geo.py          proyección local, distancias, simplificación, polígonos
  osm.py          lectura del extracto de Overpass y clasificación de locales
  network.py      grafo peatonal, nodo más cercano, Dijkstra
  datos.py        los datos reales, las normas de 2027, las fuentes y los supuestos
  censo.py        vecinos, renta y edad de cada celda según la sección censal
  sectores.py     qué actividad del INE le toca a cada local y cuánto mercado hay
  locales.py      los locales de Overture y cuánta gente trabaja en cada uno
  economics.py    población, viajes a pie, horarios y alquiler
  model.py        zonas, reparto de población, demanda, elección de destino, asignación a calles
  dataset.py      reconstruye la ciudad desde docs/data.json, sin descargar OpenStreetMap
  catalog.py      los tipos de negocio, cada uno con su ficha del INE
  mercado.py      cuánto vendería un negocio en un punto de la ciudad
  negocio.py      la cuenta de un negocio en una calle
  recomendador.py captación de cada calle y ranking negocio × calle
  analytics.py    análisis y escenarios (todo sale del modelo, nada escrito a mano)
  export.py       dataset compacto para la web
datos/            estadísticas, locales, viajes y conteos
scripts/          de dónde se baja cada cosa
build_todo.py     rehace todos los datos de la app
docs/index.html   la app (una página, sin dependencias)
docs/motor.js     las cuentas de la app, las mismas que mercado.py y negocio.py
tests/            pruebas del modelo (Python) y de las cuentas de la app (Node)
docs/MODELO.md    el modelo explicado y sus límites
```

## Datos y fuentes

| Dato | Fuente |
| --- | --- |
| Ventas, compras, personal y tamaño de cada actividad | INE, Estadística Estructural de Empresas 2024 |
| Lo que gasta cada vecino | INE, Encuesta de Presupuestos Familiares 2025 |
| Vecinos, renta y edad por sección censal | INE, Atlas de distribución de renta 2024 y padrón 2026 |
| Empresas que siguen vivas | INE, Demografía Armonizada de Empresas (nacidas en 2019) |
| Meses buenos y malos | INE, índices de comercio y de servicios, 2023 a 2025 |
| Turistas | INE, medición con móviles, 2025 |
| Paro, actividad y viajes al trabajo | INE, Indicadores Urbanos |
| Viajes a pie | PMUS de Talavera, 2024 |
| Horas, fin de semana y gente de fuera | Basado en datos abiertos [MITMA](https://movilidad-opendata.mitma.es), 28 días de 2024 |
| Locales que faltaban en OpenStreetMap | [Overture Maps Places](https://docs.overturemaps.org/guides/places/), dic. 2026 |
| Empresas nuevas | Boletín Oficial del Registro Mercantil, 2026 |
| Ayudas a autónomos | Decreto 25/2025 de Castilla-La Mancha y Ayuntamiento de Talavera |
| Salario mínimo y cuota de autónomos | Normas de 2027 |
| Alquileres | 27 anuncios de idealista situados en su calle |
| Calles, edificios y la mitad de los locales | OpenStreetMap vía Overpass, 30-12-2026 |

La lista completa, con enlaces, está en la pestaña **Fuentes** y en `talavera_sim/datos.py`, junto a los supuestos.

## Con qué se ha comprobado

Comparaciones con datos que el modelo no usa para calcular el resultado:

| Qué | Simulador | Real |
| --- | --- | --- |
| Riesgo de un año en pérdidas de una cafetería, y cierres anuales en hostelería | 16% | 18% |
| Lo mismo en una librería, y cierres anuales en comercio | 9% | 18% |
| Lo que deja al año una cafetería corriente, y excedente de un bar pequeño | 20.244 € | 11.650 € |
| Lo que venden los bares y restaurantes, y lo que dicen gastar los vecinos | 93 M€ | 80 M€ |
| Compras que hace la gente de fuera, y visitas de fuera medidas con móviles | 21% | 23% |
| Ventas en el distrito centro y este, y visitas medidas con móviles | 43% | 45% |
| Lo mismo en el distrito sur | 12% | 11% |
| Lo mismo en el distrito norte | 35% | 24% |
| Lo mismo en el distrito oeste | 9% | 20% |

El peso de la gente de fuera cuadra, y el del centro y el sur también. Entre el norte y el oeste, no. En una cafetería el
simulador es optimista, en parte porque mira las 140 calles con más vecinos. En tiendas ve menos riesgo del que hay.

## Lo que este simulador no sabe

- **El paso de las calles no está contrastado.** No hay aforos públicos de peatones en Talavera. La pestaña **Contar gente**
  es para eso.
- **Es más firme el negocio que la calle.** Al cambiar los supuestos sin fuente (hasta dónde camina la gente, cuánto
  ayuda el paso, cuántos van en coche, cómo de grandes son las cadenas), de las diez mejores calles de cada negocio se
  mantienen 1,5. Elegir la primera cuesta como mucho 142 € al mes en el negocio mediano.
- **La media no eres tú.** El INE dice lo que vende un negocio corriente. Lo que tú vendas de más o de menos es el
  «tirón», y lo pones a mano.
- **Faltan locales en el mapa.** Hay 1.818 de las actividades con datos y a la ciudad le tocan unos 2.280. Los que faltan
  compiten igual, pero repartidos por zonas y sin nombre. Y alguno de los que hay puede haber cerrado.
- **El tamaño de las cadenas es a ojo**: de 4 a 120 personas por tienda.
- **No ve el portal**: aparcamiento, salida de humos, escaparate, obras.
- **Supone que abre uno solo.**
- **Las horas son las de la ciudad**, medidas con móviles, no las de cada calle.
- **Las ayudas hay que pedirlas** y pueden agotarse. Los importes de la Junta para 2027 salen de la prensa.
- **La caja no cuenta préstamos ni impuestos**, y lo que se tarda en vender lo normal lo pones tú.

## Licencia

MIT. Los datos de OpenStreetMap son © colaboradores de OpenStreetMap y se usan bajo ODbL. Los de Overture Maps Places, bajo
CDLA Permissive 2.0 y Apache 2.0. Los viajes están basados en datos abiertos MITMA. Los nombres de profesionales y
particulares se han quitado de la lista de locales.
