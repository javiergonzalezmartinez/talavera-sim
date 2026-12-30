# Simulador de negocios de Talavera de la Reina

Un gemelo digital de la ciudad para probar **cualquier tipo de negocio en cualquier calle** y ver
cuánta gente pasaría por delante, cuántos clientes tendría y si las cuentas salen.

La ciudad se reconstruye con datos abiertos (OpenStreetMap) y población oficial (INE), se simulan
los viajes peatonales de sus 79.246 habitantes y se reparte esa demanda entre sus 1.121 negocios
mapeados. Sobre ese modelo se puede abrir un local nuevo, cerrar una calle, peatonalizar el centro,
meter 5.000 vecinos más o poner a llover, y ver qué cambia.

Es el hermano urbano de [line-sim](https://github.com/javiergonzalezmartinez/line-sim), el simulador
de planta farmacéutica: mismo espíritu, otra escala.

## Qué se puede hacer

- **Mapa de afluencia**: paso peatonal estimado de las 663 calles con nombre, hora a hora (0-23 h) y
  por tipo de día (laborable, sábado, domingo).
- **Probar un negocio**: 22 arquetipos (cafetería, restaurante, gourmet con degustación y eventos,
  consultoría, coworking, farmacia, cerámica de Talavera, gimnasio, óptica, academia…) o números a
  medida. Se toca una calle y salen clientes/día, ingresos, costes, beneficio, punto de equilibrio y
  a quién le quitaría clientes.
- **Mejores calles**: prueba ~1.400 ubicaciones y ordena las mejores para ese negocio.
- **Análisis**: ranking de calles, perfil horario de la ciudad, mapa comercial por categorías,
  cobertura de servicios a 5/10/15 min andando, empleo, competencia puerta con puerta, matriz
  negocio × calle y validación contra datos oficiales.
- **Escenarios**: peatonalización, centro comercial nuevo, barrio nuevo, lluvia, domingo comercial,
  caída del turismo, la comarca comprando aquí, empleo nuevo en la comarca, mercadillo semanal y
  línea de bus nueva. Cada uno reejecuta el modelo entero.
- **Qué abrir y dónde**: 2.940 combinaciones negocio × calle (21 tipos, incluida la consultoría)
  ordenadas por el beneficio pesimista (P10), con inversión estimada, captación de habitantes a
  5/10/15 min andando y en cuántas calles sale viable con empleados y con el dueño trabajando dentro.
- **Locales en alquiler reales**: 45 anuncios de idealista (27 geolocalizados), con su €/m² y el paso
  peatonal de su calle; se pueden probar negocios con el alquiler del anuncio.
- **Análisis**: anclas (qué negocios meten pases en la red), aglomeración por categoría,
  estacionalidad, vitalidad y diversidad de calles, control de aforo, sensibilidad (tornado del
  negocio y de la ciudad entera) y Monte Carlo con probabilidad de perder dinero.

## Comparar dos calles

La pestaña **Comparar dos calles** pone la misma cuenta en dos sitios: peatones, habitantes a 10
minutos, clientes/día, alquiler, inversión, beneficio P10 y P50 (con empleados y con el dueño dentro),
probabilidad de perder dinero y años de retorno, con una frase que dice cuál aguanta mejor y por
cuántos euros. Se calcula con las mismas fórmulas que el ranking, así que las cifras cuadran con él
al euro. Enlace directo con el estado dentro: `#tab=comparar&biz=gourmet&a=Calle%20del%20Prado&b=...`.

## El informe que se lleva al banco

El botón del informe genera un papel que se lee solo: veredicto, demanda, las dos formas de montarlo
(con empleados y con el dueño dentro), cuenta mensual, supuestos a la vista, y dos gráficos en SVG que
imprimen nítidos: el beneficio mes a mes con la estacionalidad y el paso peatonal hora a hora con el
horario del negocio marcado. Al final, las fuentes y el aviso de que es una estimación.

## A qué hora pasa la gente

La ficha de cada negocio enseña el paso peatonal hora a hora de la calle, con las horas de apertura en
verde, y tres cifras: qué parte del paso cae dentro del horario, cuál es tu mejor hora y cuánto suma
abrir una hora antes o cerrar una hora más tarde. Una panadería en la Corredera del Cristo pilla el 85%
del paso del día; un bar de copas en esa misma calle, el 14%.

## Lo que la ciudad tiene y el simulador no sabía probar

Contando los 1.121 negocios reales de OpenStreetMap salió el hueco: **automoción, 51 locales**, sin
tipo equivalente. Ya está en el catálogo como taller mecánico, con un dato que lo respalda (la categoría
está al 84,5% de cobertura: la facturación modelada de la categoría cabe en el gasto estimado de los
vecinos, frente al 298,6% de «otro comercio». Es condición necesaria para que quepa un local más, no
prueba de que haya hueco: no mide locales libres, competencia real ni si ese gasto se queda en la ciudad).
Con eso el simulador cubre 1.076 de los 1.121 negocios mapeados; los 45 que faltan son bancos, oficinas
públicas y dos alojamientos. El taller, además, enseña lo contrario que el resto: sale mejor en la
periferia barata que en el centro, porque no vive del peatón.

## Dónde sale bien cada negocio, en el mapa

La capa **Dónde sale bien** del mapa pinta las 663 calles según el beneficio pesimista del negocio
elegido: verde si aguanta, rojo si pierde, con la intensidad marcando la distancia a cero. Es el
ranking convertido en mapa y sirve para descartar zonas de un vistazo. Con los datos de hoy: la
consultoría sale en 652 de 663 calles, el restaurante en 506, el gimnasio en 26, y la panadería, la
farmacia, la librería y la gourmet en ninguna.

## Cómo se decide entre dos locales (caso real)

Supón que quieres montar la **tienda gourmet con degustación y eventos** y dudas entre cuatro calles:
Corredera del Cristo, Puente Nuevo, calle del Prado y plaza de Aravaca. Los números salen del propio
simulador, con los mismos supuestos para las cuatro (120 m², 2 personas, mismo ticket y conversión):

| Calle | Clientes/día | Ingresos/mes | Beneficio con empleados | Beneficio si trabajas tú |
| --- | --- | --- | --- | --- |
| Corredera del Cristo (centro) | 129 | 27.738 € | 567 €/mes | 3.237 €/mes |
| Calle del Prado (eje) | 116 | 25.169 € | 1.344 €/mes | 4.014 €/mes |
| Plaza de Aravaca (eje) | 114 | 24.695 € | 1.602 €/mes | 3.852 €/mes |
| Puente Nuevo (eje) | 107 | 23.477 € | 1.188 €/mes | 3.438 €/mes |

La calle con más paso y más facturación **no es la que más deja**: Corredera del Cristo factura
2.500 €/mes más que la plaza de Aravaca y gana 1.000 €/mes menos, porque el alquiler de centro
(13 €/m²) se come el paso extra. Y si trabajas dentro, la mejor cambia otra vez: Prado adelanta a
Aravaca, porque el margen que te ahorras de tu propia nómina pesa más en la calle con más ventas.

Cómo se hace en la app, en dos minutos:

1. Abre **Probar un negocio** y elige el tipo. Ajusta metros, personal, ticket y margen a tu idea.
2. Pulsa **Ver las mejores calles**: ordena unas 140 calles para ese negocio por beneficio pesimista.
3. Toca dos o tres candidatas en el mapa y compara la ficha de cada una: clientes, cuenta de
   resultados, competencia a 450 m y punto de equilibrio.
4. Marca o desmarca **Yo trabajo en el negocio** para ver las dos versiones del mismo plan.
5. Descarga el **informe para imprimir** de cada finalista y decide con el papel delante, no con la
   primera impresión del mapa.

Lo que este ejercicio enseña y el mapa solo no enseña: el ranking de calles depende del régimen de
explotación y del alquiler tanto como del paso peatonal. La pregunta correcta no es «qué calle tiene
más gente», sino «qué calle aguanta mi estructura de costes».

## Cómo se abre

- **En el navegador, sin instalar nada**: abre `docs/index.html` (funciona sin conexión).
- **En el móvil**: la misma página; el mapa se mueve con el dedo.
- Los enlaces admiten estado: `index.html#tab=negocio&biz=gourmet&seg=2000`.

## Cómo se construye desde cero

```bash
python3 -m pip install -r requirements.txt   # solo pytest; el motor usa biblioteca estándar

# 1. Descargar los datos de OpenStreetMap (una vez, ~2 s cada consulta)
python3 scripts/descargar_datos.py           # deja los .json en raw/

# 2. Simular la ciudad y exportar el dataset de la app (3 tipos de día, ~90 s)
python3 build.py                             # escribe web/data.json y web/data.js

# 3. Análisis y escenarios (~5 min: cada escenario reejecuta el modelo)
python3 build_analisis.py base
python3 build_analisis.py esc:peatonal,centro
python3 build_analisis.py esc:barrio,lluvia
python3 build_analisis.py esc:domingo,turismo,noblejas
python3 build_analisis.py merge              # escribe web/analysis.js
```

## Tests

```bash
python3 -m unittest discover -s tests
```

108 pruebas sobre geometría, clasificación de locales, economía del local, red peatonal, reparto de
población, coherencia del modelo (sin flujos negativos, la lluvia baja el paso, las visitas no
superan la demanda, los perfiles horarios suman 1) y el contrato del dataset que consume la app.

## Qué hay dentro

```
talavera_sim/
  geo.py          proyección local, distancias, simplificación, polígonos
  osm.py          lectura del extracto de Overpass y clasificación de locales
  network.py      grafo peatonal, nodo más cercano, Dijkstra
  economics.py    población, tasas de viaje, atractivos, economía del local (supuestos)
  model.py        zonas, reparto de población, demanda, elección de destino, asignación a calles
  catalog.py      los 22 arquetipos de negocio y los costes de explotación
  analytics.py    análisis y escenarios (todo sale del modelo, nada escrito a mano)
  export.py       dataset compacto para la web
build.py          construye la ciudad y exporta la app
build_analisis.py análisis y escenarios
docs/index.html    la app (una página, sin dependencias)
tests/            108 pruebas
docs/MODELO.md    el modelo explicado y sus límites
```

## Datos y fuentes

| Dato | Fuente |
| --- | --- |
| Población del municipio (84.757) | INE, padrón a 1-1-2026 |
| Población de la ciudad (79.246) | Estimación municipal, 2025 |
| Reparto modal (47% de viajes internos a pie, 10,23% al trabajo) | PMUS de Talavera, 2024 |
| Gasto por hogar (34.044 €/año) | INE, Encuesta de Presupuestos Familiares 2024 |
| Calles, edificios, locales, río y parques | OpenStreetMap vía Overpass, descarga del 30-12-2026 |
| Costes, tickets, márgenes y alquileres | Supuestos de trabajo del autor, a la vista en `talavera_sim/catalog.py` |

## El contraste que más enseña

Comparando los locales que ya existen en Talavera con lo que el modelo considera viable:

- Con la cuenta de una sociedad normal (alquiler de la calle, todos los empleados en nómina), el
  modelo no ve viable ningún tipo de negocio en el **49%** de los 1.121 locales reales.
- Cambiando **a la vez dos supuestos** (el dueño trabaja dentro sin sueldo y el alquiler baja al
  cuarto más barato de los anuncios reales), la cifra sin explicar baja al **14%** y los tipos
  viables pasan de 6 a 12 de 21.

Qué mide y qué no: mide cuánto pesan esos dos supuestos en la cuenta. **No** demuestra que la
mayoría de los locales mapeados sean familiares; la titularidad y los alquileres reales no están
medidos, y los dos cambios van juntos (quitar una nómina y suponer alquiler barato). Lo que sí se
puede decir es que con estructura de sociedad el modelo no explica cuatro de cada diez locales, y que
el local familiar es una explicación posible, no la única. Está en la pestaña **El modelo**, en
`analytics.analisis_contraste` y en `build_avanzado.recomendador(..., familiar=True)`.

## Lo que este simulador no sabe

- **Faltan locales.** Los que hay son los mapeados en OpenStreetMap; el comercio real es algo mayor,
  sobre todo el pequeño y el reciente. La competencia que ves es un suelo, no un techo.
- **Los precios son supuestos.** Tickets, conversiones, márgenes y alquileres no son datos del
  mercado local: son valores de partida razonables y ajustables en la propia app.
- **No modela tráfico rodado, aparcamiento ni competencia de fuera del callejero.** Un centro
  comercial de la periferia que no esté mapeado no existe para el modelo.
- **La población se reparte por huellas de edificio.** Donde OSM no dibuja edificios, se suaviza
  alrededor; en zonas nuevas o con mucha autopromoción puede quedarse corta.
- **Un resultado negativo no cierra nada.** Dice que con esos números ese negocio en esa calle no
  aguanta. Cambia los supuestos y mira cuánto tendría que mejorar.

## Licencia

MIT. Los datos de OpenStreetMap son © colaboradores de OpenStreetMap y se usan bajo ODbL.
