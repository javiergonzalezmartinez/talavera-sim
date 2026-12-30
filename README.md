# Simulador de negocios de Talavera de la Reina

Prueba **cualquier tipo de negocio en cualquier calle** de Talavera y mira cuánto vendería, cuánto te quedaría y
qué riesgo tiene, con la cuenta explicada paso a paso.

La ciudad sale de OpenStreetMap y el dinero, del INE: cuánto vende un local medio de cada actividad en Castilla-La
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
- **A qué hora pasa la gente**: qué parte del paso pilla tu horario y si compensa abrir una hora más, contando el sueldo
  de esa hora.
- **Qué abrir y dónde**: 3.080 combinaciones de negocio y calle, trabajando tú dentro y con todo el personal en nómina.
- **Locales que se alquilan**: 45 anuncios de idealista; en los 27 que se han podido situar dice qué negocio dejaría más
  con sus metros y su precio.
- **Candidatos**: guarda los que te gusten y compáralos en una tabla, aunque sean negocios distintos.
- **Informe para el banco**: veredicto, las dos formas de montarlo, qué queda si te pagas un sueldo, cuenta, supuestos y
  gráficos del año, de la caja y del horario. Se imprime en dos páginas.
- **Ejemplos**: uno calculado para cada negocio, cada concepto y cada análisis.
- **Fuentes**: todos los datos reales con su valor, su año y su enlace, y la lista de lo que es un supuesto.
- **Análisis**: 25, entre ellos lo que vende un negocio medio, cuántos aguantan de verdad, la cuenta del simulador
  contra la del INE, quién vive en cada barrio, la gente de fuera y los locales que faltan en el mapa.
- **Escenarios**: diez, cada uno con la ciudad simulada otra vez (peatonalizar, centro comercial, barrio nuevo,
  lluvia, mercadillo…).
- **Lo que falta**: qué actividades hay de menos en cada zona para sus vecinos, y qué parte de los 1.121 locales del mapa
  es de una categoría que se puede probar (1.076; el resto son bancos, oficinas públicas y dos alojamientos).

## Lo que sale

Al mes, en una calle corriente de las 140 con más vecinos cerca y trabajando tú dentro:

| Negocio | Año normal | Calles donde da el salario mínimo (1.500 €) |
| --- | --- | --- |
| Restaurante | 4.447 € | 121 de 140 |
| Tienda de ropa | 4.136 € | 117 |
| Taller mecánico | 2.482 € | 117 |
| Panadería | 2.232 € | 92 |
| Cafetería | 1.264 € | 44 |
| Librería | 1.122 € | 3 |
| Peluquería | 422 € | 0 |

Con todo el personal en nómina, solo la farmacia aguanta un mal año, y su cuenta no incluye la licencia.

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
| Corredera del Cristo | 8.298 | ×1,47 | 29.487 € | 940 € | 2.900 € | 81 € | 1.093 € |
| Calle del Prado | 7.720 | ×1,47 | 29.375 € | 931 € | 2.883 € | 75 € | 1.076 € |
| Puente Nuevo | 5.610 | ×1,42 | 28.506 € | 893 € | 2.724 € | −2 € | 920 € |
| Plaza de Aravaca | 2.381 | ×1,23 | 23.390 € | 798 € | 2.673 € | 436 € | 875 € |

**Vender más no es ganar más.** Corredera vende 6.097 € más al mes que Aravaca y deja solo 227 € más, porque para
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
```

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
  sectores.py     qué actividad del INE le toca a cada local de OpenStreetMap
  economics.py    población, viajes a pie, horarios y alquiler
  model.py        zonas, reparto de población, demanda, elección de destino, asignación a calles
  dataset.py      reconstruye la ciudad desde docs/data.json, sin descargar OpenStreetMap
  catalog.py      los tipos de negocio, cada uno con su ficha del INE
  mercado.py      cuánto vendería un negocio en un punto de la ciudad
  negocio.py      la cuenta de un negocio en una calle
  recomendador.py captación de cada calle y ranking negocio × calle
  analytics.py    análisis y escenarios (todo sale del modelo, nada escrito a mano)
  export.py       dataset compacto para la web
datos/            estadísticas descargadas (INE)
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
| Salario mínimo y cuota de autónomos | Normas de 2027 |
| Alquileres | 27 anuncios de idealista situados en su calle |
| Calles, edificios y locales | OpenStreetMap vía Overpass, 30-12-2026 |

La lista completa, con enlaces, está en la pestaña **Fuentes** y en `talavera_sim/datos.py`, junto a los supuestos.

## Con qué se ha comprobado

Comparaciones con datos que el modelo no usa para calcular el resultado:

| Qué | Simulador | Real |
| --- | --- | --- |
| Riesgo de un año en pérdidas de una cafetería, y cierres anuales en hostelería | 19% | 18% |
| Lo mismo en una librería, y cierres anuales en comercio | 9% | 18% |
| Lo que deja al año una cafetería corriente, y excedente de un bar pequeño | 15.168 € | 11.650 € |
| Lo que venden los bares y restaurantes, y lo que dicen gastar los vecinos | 88 M€ | 80 M€ |

En hostelería cuadra. En tiendas el simulador ve menos riesgo del que hay.

## Lo que este simulador no sabe

- **El paso de las calles no está contrastado.** No hay aforos públicos de peatones en Talavera.
- **Es más firme el negocio que la calle.** Al cambiar los supuestos sin fuente (hasta dónde camina la gente, cuánto
  ayuda el paso, cuántos van en coche), de las diez mejores calles de cada negocio se mantienen 3,1.
- **La media no eres tú.** El INE dice lo que vende un negocio corriente. Lo que tú vendas de más o de menos es el
  «tirón», y lo pones a mano.
- **Faltan locales en el mapa.** Hay 860 de las actividades con datos y a la ciudad le tocan unos 2.280. Los que faltan
  compiten igual, pero repartidos por zonas y sin nombre.
- **No ve el portal**: aparcamiento, salida de humos, escaparate, obras.
- **Supone que abre uno solo.**
- **Las horas son un perfil de ciudad**, no un aforo de cada calle.
- **La caja no cuenta préstamos ni impuestos**, y lo que se tarda en vender lo normal lo pones tú.

## Licencia

MIT. Los datos de OpenStreetMap son © colaboradores de OpenStreetMap y se usan bajo ODbL.
