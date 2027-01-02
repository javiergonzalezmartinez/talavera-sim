/* Todo lo que la tienda es: género, muebles, proveedores, gente, calendario, tareas y precios.
 *
 * Lo que tiene fuente va en FUENTES con su enlace. Lo que no la tiene es un supuesto, va en SUPUESTOS
 * y se enseña como tal. Precios de venta con IVA; costes sin IVA.
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica();
  else raiz.TIENDA_DATOS = fabrica();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const FAMILIAS = {
    queso: {n: "Quesos al corte", iva: .04, color: "#e7b84b"},
    iberico: {n: "Ibéricos al corte", iva: .10, color: "#a63a32"},
    vino: {n: "Vinos y vermut", iva: .21, color: "#5d1f36"},
    cerveza: {n: "Cerveza artesana", iva: .21, color: "#b9782a"},
    aceite: {n: "Aceites y vinagre", iva: .04, color: "#7d8b2f"},
    conserva: {n: "Conservas", iva: .10, color: "#c9572c"},
    dulce: {n: "Dulces y miel", iva: .10, color: "#d99a3d"},
    despensa: {n: "Despensa", iva: .10, color: "#8a6a45"},
    pan: {n: "Pan", iva: .04, color: "#c99a5b"},
    ceramica: {n: "Cerámica de Talavera", iva: .21, color: "#2458a6"},
    barra: {n: "Solo para la barra", iva: .10, color: "#6f7a80"},
  };

  /* Por unidades: [id, nombre, familia, PVP con IVA, coste sin IVA, vida en días, proveedor, mueble, en la balda, caja, peso, forma, color, extra] */
  const U = [
    ["men_joven", "Garnacha joven, DO Méntrida", "vino", 9.9, 5.4, 900, "bodega", "vinos", 14, 6, 10, "botella", "#4a1525"],
    ["men_vieja", "Garnacha de viñas viejas, DO Méntrida", "vino", 16.9, 9.4, 1500, "bodega", "vinos", 10, 6, 7, "botella", "#3b0f1e"],
    ["mancha_temp", "Tempranillo, DO La Mancha", "vino", 7.5, 4.0, 900, "bodega", "vinos", 14, 12, 9, "botella", "#5c1c2c"],
    ["ucles", "Tinto roble, DO Uclés", "vino", 12.9, 7.2, 1200, "bodega", "vinos", 10, 6, 5, "botella", "#451421"],
    ["pago", "Tinto de pago de la provincia", "vino", 24.9, 14.6, 1800, "bodega", "vinos", 8, 6, 3, "botella", "#2b0a15"],
    ["rioja", "Crianza, DOCa Rioja", "vino", 13.5, 7.8, 1500, "bodega", "vinos", 10, 6, 6, "botella", "#4f1626"],
    ["ribera", "Crianza, DO Ribera del Duero", "vino", 19.5, 11.6, 1500, "bodega", "vinos", 8, 6, 4, "botella", "#350d19"],
    ["vermut", "Vermut artesano", "vino", 11.9, 6.6, 700, "bodega", "vinos", 8, 6, 5, "botella", "#6b2b16"],
    ["blanco", "Blanco verdejo", "vino", 8.9, 4.9, 500, "bodega", "nevera", 10, 6, 7, "botella", "#a7a64a", {verano: 1.5}],
    ["rosado", "Rosado de garnacha", "vino", 8.5, 4.6, 500, "bodega", "nevera", 8, 6, 3, "botella", "#d9797b", {verano: 2}],
    ["espumoso", "Espumoso brut nature", "vino", 12.5, 6.9, 700, "bodega", "nevera", 8, 6, 5, "botella", "#2f4a2c", {navidad: 5}],
    ["rubia", "Cerveza artesana rubia, 33 cl", "cerveza", 3.2, 1.6, 240, "bebidas", "nevera", 18, 12, 9, "botellin", "#c98a2b", {verano: 1.6}],
    ["tostada", "Cerveza artesana tostada, 33 cl", "cerveza", 3.4, 1.7, 240, "bebidas", "nevera", 12, 12, 5, "botellin", "#6e3716"],
    ["torta", "Torta de oveja cremosa, 400 g", "queso", 15.9, 10.4, 35, "queseria", "nevera", 6, 4, 5, "rueda", "#f0dca6", {frio: 1}],

    ["aove500", "AOVE cornicabra, DOP Montes de Toledo, 500 ml", "aceite", 9.9, 6.5, 420, "almazara", "aceites", 14, 12, 11, "botella", "#6e7f22"],
    ["aove_temp", "AOVE de cosecha temprana, 500 ml", "aceite", 15.9, 10.4, 420, "almazara", "aceites", 10, 6, 5, "frasca", "#3f5a1c"],
    ["aove_lata", "AOVE en lata, 2,5 l", "aceite", 28.9, 21.2, 420, "almazara", "aceites", 6, 4, 4, "lata", "#8a8f2a"],
    ["aove_mini", "AOVE para regalo, 250 ml", "aceite", 6.5, 4.0, 420, "almazara", "aceites", 12, 12, 5, "frasca", "#8c9a33"],
    ["vinagre", "Vinagre de garnacha", "aceite", 6.9, 3.8, 900, "almazara", "aceites", 8, 6, 2, "botella", "#6b2a22", {iva: .10}],

    ["ventresca", "Ventresca de bonito", "conserva", 8.9, 5.6, 1400, "conservas", "conservas", 12, 12, 7, "latita", "#2c6ea8"],
    ["anchoas", "Anchoas del Cantábrico, 12 filetes", "conserva", 11.5, 7.4, 180, "conservas", "conservas", 10, 12, 6, "latita", "#c43d2e"],
    ["mejillones", "Mejillones en escabeche", "conserva", 7.9, 4.9, 1400, "conservas", "conservas", 12, 12, 6, "latita", "#e08a26"],
    ["berberechos", "Berberechos al natural", "conserva", 14.9, 9.8, 1400, "conservas", "conservas", 8, 12, 3, "latita", "#3e8f8a"],
    ["perdiz", "Perdiz en escabeche", "conserva", 13.9, 8.8, 1100, "conservas", "conservas", 8, 6, 4, "tarro", "#a3552b"],
    ["pate", "Paté de perdiz", "conserva", 5.9, 3.5, 900, "conservas", "conservas", 12, 12, 6, "tarrito", "#b98a5a"],
    ["esparragos", "Espárragos blancos extra", "conserva", 8.5, 5.4, 1100, "conservas", "conservas", 8, 6, 3, "tarro", "#e8e0b8"],
    ["pisto", "Pisto manchego", "conserva", 4.5, 2.6, 900, "conservas", "conservas", 10, 12, 4, "tarro", "#c4462a"],
    ["aceitunas", "Aceitunas aliñadas", "conserva", 3.9, 2.1, 400, "conservas", "conservas", 12, 12, 6, "tarro", "#77803a"],

    ["mazapan", "Mazapán de Toledo IGP, 300 g", "dulce", 12.9, 7.9, 120, "dulces", "isla1", 14, 12, 8, "caja", "#f3e3b8", {navidad: 7, turista: 2.5}],
    ["turron", "Turrón artesano", "dulce", 11.5, 7.0, 240, "dulces", "isla1", 14, 12, 1.2, "caja", "#8d5a2b", {navidad: 26}],
    ["chocolate", "Chocolate negro artesano", "dulce", 4.9, 2.8, 300, "dulces", "isla1", 16, 12, 8, "tableta", "#4a2a1a"],
    ["galletas", "Pastas de almendra", "dulce", 5.5, 3.1, 90, "dulces", "isla1", 12, 12, 6, "caja", "#dba35d"],
    ["miel", "Miel de La Alcarria DOP, 500 g", "dulce", 9.5, 5.9, 700, "dulces", "isla1", 12, 12, 6, "tarro", "#d08a1d"],
    ["mermelada", "Mermelada de higos", "dulce", 4.9, 2.8, 500, "dulces", "isla1", 12, 12, 5, "tarrito", "#6a2c4d"],

    ["legumbre", "Garbanzo pedrosillano, 1 kg", "despensa", 4.9, 3.0, 500, "dulces", "isla2", 10, 10, 5, "saco", "#d8b98a", {iva: .04, invierno: 1.7}],
    ["judiones", "Judiones, 1 kg", "despensa", 9.9, 6.6, 500, "dulces", "isla2", 8, 10, 3, "saco", "#efe6d0", {iva: .04, invierno: 1.8}],
    ["azafran", "Azafrán de La Mancha DOP, 1 g", "despensa", 9.5, 6.0, 700, "dulces", "isla2", 12, 12, 4, "cajita", "#b3202a", {turista: 2}],
    ["pimenton", "Pimentón de la Vera, lata", "despensa", 3.5, 1.9, 600, "dulces", "isla2", 14, 12, 6, "cajita", "#c2341d", {turista: 1.6}],
    ["almendras", "Almendra marcona frita", "despensa", 5.5, 3.3, 180, "dulces", "isla2", 14, 12, 8, "bolsa", "#d9b27a"],
    ["cafe_grano", "Café en grano, 250 g", "despensa", 8.5, 5.2, 180, "bebidas", "isla2", 12, 8, 5, "bolsa", "#3a2418"],
    ["picos", "Picos y regañás", "despensa", 2.6, 1.3, 120, "conservas", "isla2", 14, 16, 9, "bolsa", "#cfa766"],

    ["hogaza", "Hogaza de masa madre", "pan", 3.6, 2.0, 1, "obrador", "panera", 14, 1, 10, "hogaza", "#b67a3c"],
    ["barra_pan", "Barra de pan", "pan", 1.4, .75, 1, "obrador", "panera", 16, 1, 6, "barra", "#cf9850"],

    ["plato", "Plato de Talavera pintado a mano", "ceramica", 24, 13, 0, "alfar", "ceramica", 6, 3, 2, "plato", "#2458a6", {turista: 5}],
    ["aceitera", "Aceitera de cerámica", "ceramica", 29, 16, 0, "alfar", "ceramica", 5, 2, 1.4, "jarra", "#2f6bbd", {turista: 5}],
    ["azulejo", "Azulejo pintado", "ceramica", 6.5, 2.9, 0, "alfar", "ceramica", 14, 6, 3, "azulejo", "#e0c04a", {turista: 6}],

    ["cafe_barra", "Café para la barra, 1 kg", "barra", 0, 17, 180, "bebidas", null, 0, 1, 0, null, "#000"],
    ["agua", "Agua, botella 33 cl", "barra", 0, .28, 500, "bebidas", null, 0, 24, 0, null, "#000"],
  ];

  /* Al corte: [id, nombre, familia, PVP €/kg, coste €/kg de la pieza, vida cerrada, proveedor, kg por pieza, aprovechable, vida abierta, segundos por 100 g, peso, forma, color, extra] */
  const K = [
    ["manchego_c", "Manchego curado DOP", "queso", 29.9, 19.4, 240, "queseria", 3, .95, 24, 24, 11, "queso", "#e2b04a"],
    ["manchego_s", "Manchego semicurado DOP", "queso", 26.9, 17.4, 150, "queseria", 3, .95, 20, 22, 9, "queso", "#ecc873"],
    ["manchego_v", "Manchego viejo DOP", "queso", 36.9, 24.2, 360, "queseria", 3, .94, 30, 28, 5, "queso", "#c98e2c"],
    ["cabra", "Cabra semicurado de los Montes", "queso", 26.5, 17.0, 120, "queseria", 1.6, .96, 18, 22, 6, "queso", "#f3ead2"],
    ["romero", "Oveja al romero", "queso", 29.5, 19.2, 150, "queseria", 1.6, .94, 20, 22, 4, "queso", "#6f7a45"],
    ["azul", "Cabrales DOP", "queso", 31, 20.4, 60, "queseria", 2.2, .95, 12, 26, 3, "queso", "#cdd3d6"],
    ["bellota", "Jamón de bellota ibérico", "iberico", 168, 46, 300, "ibericos", 8, .42, 28, 95, 5, "jamon", "#8b2f2a", {pata: 1}],
    ["cebo", "Jamón ibérico de cebo de campo", "iberico", 92, 25.5, 300, "ibericos", 8, .42, 26, 95, 8, "jamon", "#a03c33", {pata: 1}],
    ["lomo", "Lomo ibérico", "iberico", 66, 41, 150, "ibericos", 1.2, .96, 22, 26, 6, "embutido", "#8f2b2b"],
    ["chorizo", "Chorizo ibérico", "iberico", 28.9, 17.2, 120, "ibericos", 1.2, .97, 20, 20, 7, "embutido", "#b53a22"],
    ["salchichon", "Salchichón ibérico", "iberico", 28.9, 17.2, 120, "ibericos", 1.2, .97, 20, 20, 6, "embutido", "#a5645a"],
    ["cecina", "Cecina de vaca", "iberico", 49, 30, 150, "ibericos", 2.5, .92, 18, 28, 3, "embutido", "#5b1d1f"],
  ];

  const ARTICULOS = [];
  for (const [id, n, fam, pvp, coste, vida, prov, mueble, cara, caja, peso, forma, color, x = {}] of U)
    ARTICULOS.push({id, n, fam, pvp, coste, vida, prov, mueble, cara, caja, peso, forma, color, iva: x.iva ?? FAMILIAS[fam].iva, ...x, corte: false});
  for (const [id, n, fam, pvp, kg, vida, prov, pieza, util, abierta, seg, peso, forma, color, x = {}] of K)
    ARTICULOS.push({id, n, fam, pvp, vida, prov, mueble: "vitrina", cara: 1, caja: 1, peso, forma, color, iva: FAMILIAS[fam].iva, ...x,
                    corte: true, frio: 1, pieza, util, abierta, seg, costeKgPieza: kg, coste: kg * pieza, costeKg: kg / util});
  const POR_ID = Object.fromEntries(ARTICULOS.map((a, i) => (a.i = i, [a.id, a])));

  /* La carta de la barra. ``usa``: gramos si es al corte, unidades (o parte) si no. IVA del 10 % en todo, también en el vino. */
  const CARTA = [
    {id: "copa", n: "Copa de garnacha de Méntrida", pvp: 3.2, bebe: 1, seg: 35, peso: 10, usa: {men_joven: 1 / 6}},
    {id: "copa_buena", n: "Copa de viñas viejas", pvp: 4.8, bebe: 1, seg: 35, peso: 5, usa: {men_vieja: 1 / 6}},
    {id: "copa_blanco", n: "Copa de verdejo", pvp: 3, bebe: 1, seg: 35, peso: 5, usa: {blanco: 1 / 6}},
    {id: "vermut_c", n: "Vermut con aceituna", pvp: 3.5, bebe: 1, seg: 45, peso: 7, usa: {vermut: 1 / 8}},
    {id: "cana", n: "Cerveza artesana", pvp: 3.6, bebe: 1, seg: 25, peso: 9, usa: {rubia: 1}},
    {id: "cafe", n: "Café", pvp: 1.6, bebe: 1, seg: 45, peso: 6, usa: {cafe_barra: .009}},
    {id: "agua_b", n: "Agua", pvp: 1.6, bebe: 1, seg: 12, peso: 3, usa: {agua: 1}},
    {id: "tabla_q", n: "Tabla de quesos", pvp: 11.5, seg: 210, peso: 6, usa: {manchego_c: 45, cabra: 40, romero: 35, picos: .25}},
    {id: "tabla_i", n: "Tabla de ibéricos", pvp: 14.5, seg: 260, peso: 5, usa: {cebo: 40, lomo: 30, salchichon: 30, picos: .25}},
    {id: "tosta", n: "Tosta de anchoa y tomate", pvp: 5.2, seg: 130, peso: 7, usa: {anchoas: 1 / 6, barra_pan: .25}},
    {id: "tosta_p", n: "Tosta de paté de perdiz", pvp: 4.8, seg: 110, peso: 4, usa: {pate: 1 / 3, barra_pan: .25}},
    {id: "lata", n: "Mejillones con picos", pvp: 9.9, seg: 60, peso: 4, usa: {mejillones: 1, picos: .25}},
  ];

  /* La cesta de Navidad para empresas */
  const CESTA = {desc: .08, caja: 2.1, lleva: ["mancha_temp", "aove_mini", "mazapan", "turron", "chocolate", "pate", "almendras"]};

  const PROVEEDORES = {
    queseria: {n: "Quesería de los Montes", pide: [1], plazo: 2, min: 150, portes: 0, hora: 10.6, min_desc: 9, frio: 1},
    ibericos: {n: "Secadero ibérico", pide: [2], plazo: 3, min: 250, portes: 0, hora: 11.4, min_desc: 9, frio: 1},
    bodega: {n: "Distribuidora de vinos", pide: [3], plazo: 2, min: 200, portes: 0, hora: 12.1, min_desc: 14},
    almazara: {n: "Almazara de Montes de Toledo", pide: [4], plazo: 5, min: 180, portes: 9, hora: 11, min_desc: 10},
    conservas: {n: "Distribuidora de conservas", pide: [1], plazo: 4, min: 200, portes: 12, hora: 12.6, min_desc: 12},
    dulces: {n: "Dulces, miel y despensa", pide: [2], plazo: 2, min: 120, portes: 7, hora: 10.9, min_desc: 11},
    bebidas: {n: "Cervezas y café", pide: [3], plazo: 1, min: 60, portes: 0, hora: 11.7, min_desc: 8},
    alfar: {n: "Alfar de Talavera", pide: [1], plazo: 3, min: 90, portes: 0, hora: 13.1, min_desc: 9},
    obrador: {n: "Obrador de pan", pide: [0, 1, 2, 3, 4, 5, 6], plazo: 0, min: 0, portes: 0, hora: 9.35, min_desc: 3},
  };

  /* Quién entra. ``fam``: qué probabilidad hay de que se lleve algo de cada familia. ``cuanto``: gramos por corte. */
  const TIPOS = {
    barrio: {n: "Vecino del barrio", parte: .36, compra: .66, barra: .05, cuanto: 190, prisa: 1,
      fam: {queso: .42, iberico: .40, vino: .14, cerveza: .05, aceite: .10, conserva: .20, dulce: .15, despensa: .20, pan: .42}},
    centro: {n: "Trabaja en el centro", parte: .21, compra: .55, barra: .20, cuanto: 150, prisa: 1.4,
      fam: {queso: .28, iberico: .30, vino: .20, cerveza: .09, aceite: .05, conserva: .18, dulce: .20, despensa: .13, pan: .26}},
    comarca: {n: "De compras desde un pueblo", parte: .15, sabado: 1.7, compra: .60, barra: .15, cuanto: 260, prisa: .8,
      fam: {queso: .46, iberico: .48, vino: .26, cerveza: .07, aceite: .16, conserva: .26, dulce: .24, despensa: .20, pan: .14}},
    turista: {n: "Turista", parte: .08, sabado: 2, domingo: 2.4, compra: .52, barra: .26, cuanto: 160, prisa: .7,
      fam: {queso: .34, iberico: .22, vino: .22, cerveza: .05, aceite: .24, conserva: .12, dulce: .36, despensa: .22, ceramica: .30}},
    regalo: {n: "Busca un regalo", parte: .07, navidad: 2.6, compra: .74, barra: .02, cuanto: 250, prisa: 1,
      fam: {queso: .26, iberico: .26, vino: .62, aceite: .34, conserva: .30, dulce: .44, despensa: .14, ceramica: .16}},
    cocinillas: {n: "Cocinillas", parte: .13, compra: .80, barra: .10, cuanto: 170, prisa: .7,
      fam: {queso: .62, iberico: .44, vino: .42, cerveza: .10, aceite: .22, conserva: .46, dulce: .18, despensa: .40, pan: .28}},
  };
  const TAPEO = {n: "Viene a la barra", prisa: .8, compraLuego: .10};

  const NOMBRES = ("Carmen,Antonio,Pilar,Javier,Lola,Manuel,Rosa,Jesús,Ángela,Luis,Marta,Paco,Elena,Julián,Sara,Diego,Consuelo,Raúl,Inés,Tomás,Nuria,Félix,Gloria," +
    "Andrés,Teresa,Rubén,Mercedes,Óscar,Alba,Emilio,Beatriz,Víctor,Lucas,Noelia,Gema,Santiago,Amparo,Iván,Celia,Ramón,Irene,Agustín,Paula,Ismael,Soledad,Hugo").split(",");

  /* La tienda por dentro, en metros. x: ancho (entrando, 0 queda a la derecha y 8 a la izquierda); z: fondo (0 es la fachada). */
  const LOCAL = {
    ancho: 8, fondo: 15, tabique: 10.4, alto: 3.4, puerta: [3.35, 4.65],
    muebles: {
      vinos: {n: "Pared de vinos", x: 0, z: 1.3, w: .45, d: 3.9, h: 2.3, baldas: 6, mira: "x", cliente: [1.0, 3.2]},
      aceites: {n: "Aceites", x: 0, z: 5.4, w: .45, d: 1.9, h: 2.1, baldas: 5, mira: "x", cliente: [1.0, 6.3]},
      conservas: {n: "Conservas", x: 0, z: 7.5, w: .45, d: 2.5, h: 2.1, baldas: 6, mira: "x", cliente: [1.0, 8.7]},
      isla1: {n: "Mesa de dulces", x: 2.35, z: 2.3, w: 1.1, d: 1.7, h: .85, baldas: 2, isla: 1, cliente: [3.9, 3.2]},
      isla2: {n: "Mesa de despensa", x: 2.35, z: 4.9, w: 1.1, d: 1.7, h: .85, baldas: 2, isla: 1, cliente: [3.9, 5.8]},
      nevera: {n: "Nevera de bebidas", x: 7.35, z: .95, w: .6, d: 1.35, h: 2.1, baldas: 5, mira: "-x", cliente: [6.85, 1.6]},
      vitrina: {n: "Vitrina de quesos e ibéricos", x: 5.6, z: 3.9, w: .95, d: 4.1, h: 1.25, mira: "-x", cliente: [5.15, 5.9]},
      panera: {n: "Panera", x: 7.6, z: 2.6, w: .4, d: 1.1, h: 1.9, baldas: 3, mira: "-x", cliente: [5.15, 3.2]},
      ceramica: {n: "Cerámica de Talavera", x: .6, z: 10.02, w: 2.9, d: .38, h: 2.0, baldas: 4, mira: "-z", cliente: [1.9, 9.5]},
    },
    caja: {x: 5.6, z: 2.7, w: .95, d: 1.2, h: 1.0}, barra: {x: 5.6, z: 8.0, w: .95, d: 2.1, h: 1.08},
    trasera: {x: 7.45, z: 3.9, w: .55, d: 6.2, h: .92},
    taburetes: [[5.2, 8.25], [5.2, 8.72], [5.2, 9.19], [5.2, 9.66]],
    mesas: [{x: 2.9, z: 7.75, p: [[2.35, 7.75], [3.45, 7.75]]}, {x: 2.9, z: 9.0, p: [[2.35, 9.0], [3.45, 9.0]]}],
    almacen: {x: 0, z: 12.7, w: 3.1, d: 2.3}, camara: {x: .1, z: 12.75, w: 2.0, d: 2.1}, despacho: {x: .1, z: 10.6, w: 1.6, d: .7},
    aseo: {x: 5.4, z: 12.7, w: 2.6, d: 2.3}, fregadero: {x: 7.5, z: 10.7, w: .5, d: 1.7},
    puntos: {
      calleI: [-9, -3.2], calleD: [17, -3.4], calleF: [4.6, -13], puerta: [4, -.6], dentro: [4, .9], escaparate: [2, -.9],
      caja: [5.15, 3.2], cajaT: [6.95, 3.2], mostradorT: [6.98, 5.4], mostradorT2: [6.98, 7.2], barraT: [6.98, 9.0], cortadora: [6.98, 4.4],
      paso: [6.98, 10.25], camara: [2.5, 13.7], almacen: [3.4, 12.0], despacho: [.95, 11.7], fregadero: [7.1, 11.5], escaparateDentro: [2, 1.0], aseo: [5.0, 12.1], recibe: [3.6, 1.3], cuadro: [4.6, 11.0],
    },
  };

  /* Rutina: [tarea, minutos, dónde, ¿la puede partir un cliente?] */
  const APERTURA = [
    ["Quitar la alarma y encender luces", 2, "cuadro"], ["Apuntar temperaturas de cámara, vitrina y nevera", 3, "camara", "temperaturas"],
    ["Contar el fondo de caja: 150 €", 3, "cajaT"], ["Montar la vitrina de quesos e ibéricos", 14, "mostradorT", "vitrina"],
    ["Retirar lo caducado y rebajar lo que está a punto", 5, "vinos", "caducados"], ["Repasar el día: qué llega, qué falta y qué se empuja", 4, "despacho", "repaso"],
    ["Limpiar cristales y sacar la pizarra", 6, "dentro"],
  ];
  const CIERRE = [
    ["Guardar la vitrina en la cámara", 9, "mostradorT"], ["Desmontar y desinfectar la cortadora", 9, "cortadora"], ["Lavavasos y barra", 6, "barraT"],
    ["Fregar el suelo", 9, "isla1"], ["Contar la caja y cerrar el día", 7, "cajaT", "arqueo"], ["Hacer los pedidos", 8, "despacho", "pedidos"],
    ["Sacar la basura", 3, "dentro"],
  ];
  /* Lo de cada semana y cada mes: [tarea, minutos, dónde, cuándo(día de la semana, día del mes, mes, fecha)] */
  const PERIODICAS = [
    ["Limpieza a fondo de vitrina y neveras", 40, "mostradorT", s => s === 1], ["Papeles: albaranes, facturas y banco", 40, "despacho", s => s === 3],
    ["Cambiar el escaparate", 55, "escaparateDentro", (s, d) => s === 2 && (d <= 7 || (d > 14 && d <= 21))],
    ["Inventario: contar todo", 95, "vinos", (s, d) => d >= 25 && s === 4 || false],
    ["Preparar los impuestos del trimestre", 60, "despacho", (s, d, m) => [1, 4, 7, 10].includes(m) && s === 2 && d >= 8 && d <= 14],
    ["Plan del mes: compras, catas y campaña", 45, "despacho", (s, d) => s === 1 && d <= 7], ["Actualizar etiquetas, alérgenos y precios", 30, "aceites", s => s === 5],
  ];

  /* Año 2027 */
  const FESTIVOS = {"01-01": "Año Nuevo", "01-06": "Reyes", "03-25": "Jueves Santo", "03-26": "Viernes Santo", "05-01": "Día del Trabajo", "05-15": "San Isidro",
    "05-27": "Corpus", "05-31": "Día de Castilla-La Mancha", "09-08": "Virgen del Prado", "10-12": "Fiesta Nacional", "11-01": "Todos los Santos",
    "12-06": "Constitución", "12-08": "Inmaculada", "12-25": "Navidad"};
  /* [desde, hasta, nombre, cuánta más gente entra] */
  const EVENTOS = [["01-02", "01-05", "Compras de Reyes", 1.25], ["02-12", "02-14", "San Valentín", 1.1], ["03-20", "03-28", "Semana Santa", 1.12],
    ["05-13", "05-16", "Ferias de San Isidro", 1.15], ["09-18", "09-23", "Ferias de San Mateo", 1.12], ["11-26", "11-27", "Viernes de noviembre", 1.1],
    ["12-04", "12-12", "Puente de diciembre", 1.2], ["12-13", "12-24", "Compras de Navidad", 1.45], ["12-26", "12-31", "Nochevieja", 1.25]];
  /* Festivos y domingos de diciembre en que la tienda abre por la mañana aunque no abra los domingos */
  const ABRE_IGUAL = ["12-06", "12-08", "12-12", "12-19"];
  /* Toledo, normales 1982-2010 de AEMET: máxima, mínima, días de lluvia */
  const CLIMA = [[11.5, 1.3, 4.9], [14, 2.6, 4.7], [18.1, 5, 3.9], [19.9, 7.2, 6.4], [24.2, 11, 6.4], [30.5, 15.9, 2.9], [34.6, 18.9, 1], [34, 18.6, 1.5],
    [29, 14.9, 2.9], [22.1, 10.2, 6.8], [15.6, 5.3, 5.9], [11.6, 2.5, 6.3]];

  /* Aparatos: vatios en marcha */
  const EQUIPOS = {vitrina: {n: "Vitrina refrigerada", w: 700, pone: 4}, camara: {n: "Cámara", w: 1100, pone: 3}, nevera: {n: "Nevera de bebidas", w: 380, pone: 6},
    luces: {n: "Luces", w: 1050}, rotulo: {n: "Rótulo y escaparate", w: 180}, cafetera: {n: "Cafetera", w: 2900}, lavavasos: {n: "Lavavasos", w: 2800},
    clima: {n: "Calor y frío", w: 4200}, varios: {n: "Caja, router y alarma", w: 130}};
  const LUZ = {punta: .181, llano: .114, valle: .090, potencia: 65.3, kw: 9.9, impuesto: .0511269};

  /* La base: el local que se traspasa hoy en la plaza y una forma corriente de llevarlo. */
  const BASE = {
    horario: "partido", domingo: false, empleados: 1, media: 0, precio: 1, barra: true, probar: true, catas: 3, cestas: 60, surtido: "completo",
    pedido: "ojo", rebajas: true, envasado: false, alarma: false, agosto: true, tiron: 1, alquiler: 800, m2: 120, sueldo: 1500,
    ahorros: 45000, prestamo: 45000, interes: .068, anos: 5, obra: 18000, equipo: 14000, traspaso: 19900, resto: 9000, rampa: false, paro: false, semilla: 7, reparto: "",
  };
  const HORARIOS = {
    partido: {n: "Partido", d: "10:00–14:00 y 17:30–21:00; sábados, media hora más por tramo", lv: [[10, 14], [17.5, 21]], s: [[10, 14.5], [17.5, 21.5]]},
    continuo: {n: "Continuo", d: "10:00–21:00 sin cerrar a mediodía", lv: [[10, 21]], s: [[10, 21.5]]},
    corto: {n: "Solo mañanas y viernes y sábado tarde", d: "10:00–14:30; viernes y sábado, también de 17:30 a 21:30", lv: [[10, 14.5]], v: [[10, 14.5], [17.5, 21.5]], s: [[10, 14.5], [17.5, 21.5]]},
  };
  const DOMINGO = [[10.5, 14.5]];

  /* Gastos al mes sin IVA, salvo alquiler, luz, nóminas y cuota, que se calculan */
  const FIJOS = {seguro: ["Seguro del local", 48], gestoria: ["Gestoría", 95], telefono: ["Teléfono, internet y caja", 62], agua: ["Agua y basura", 46],
    alarma: ["Alarma", 32], limpieza: ["Limpieza, bolsas y papel", 135], publicidad: ["Publicidad y redes", 90], mantenimiento: ["Mantenimiento y desinsectación", 70],
    prevencion: ["Prevención y control de higiene", 38], varios: ["Roturas y pequeños gastos", 60]};

  /* Palancas que se prueban solas en «Qué mejora». */
  const PALANCAS = [
    {id: "prevision", n: "Pedir con previsión de ventas", d: "Los pedidos salen de lo que se vende cada semana y de la fecha, no a ojo.", c: {pedido: "prevision"}},
    {id: "precio5", n: "Subir los precios un 5 %", d: "Entra algo menos de gente y compra algo menos.", c: {precio: 1.05}},
    {id: "precio_5", n: "Bajar los precios un 5 %", d: "Al revés que la anterior.", c: {precio: .95}},
    {id: "domingo", n: "Abrir los domingos por la mañana", d: "De 10:30 a 14:30. Una tienda de menos de 300 m² puede.", c: {domingo: true}},
    {id: "continuo", n: "No cerrar a mediodía", d: "De 10:00 a 21:00.", c: {horario: "continuo"}},
    {id: "corto", n: "Abrir solo de mañana entre semana", d: "Y viernes y sábado también por la tarde.", c: {horario: "corto"}},
    {id: "mediamas", n: "Contratar media jornada más", d: "Refuerza jueves, viernes y sábado.", c: {media: 1}},
    {id: "solo", n: "Llevarla sin empleados", d: "Todas las horas las haces tú.", c: {empleados: 0}},
    {id: "sinbarra", n: "Quitar la barra", d: "Solo tienda: sin copas ni tablas.", c: {barra: false, catas: 0}},
    {id: "catas6", n: "Seis catas al mes en vez de tres", d: "Los jueves y algún viernes al cerrar.", c: {catas: 6}},
    {id: "sincatas", n: "No hacer catas", d: "", c: {catas: 0}},
    {id: "cestas", n: "Vender 200 cestas a empresas en Navidad", d: "En vez de 60.", c: {cestas: 200}},
    {id: "corto_s", n: "Quitar el género que menos sale", d: "Un tercio de las referencias fuera.", c: {surtido: "corto"}},
    {id: "sinprobar", n: "No dar a probar", d: "Ahorra género y tiempo; se vende menos.", c: {probar: false}},
    {id: "envasado", n: "Dejar parte ya cortado por la mañana", d: "Menos cola en el mostrador a cambio de 25 minutos antes de abrir.", c: {envasado: true}},
    {id: "agosto", n: "No cerrar en agosto", d: "La base cierra dos semanas.", c: {agosto: false}},
  ];

  const S = {
    ine: "https://www.ine.es/jaxiT3/Tabla.htm?t=36194", rd: "https://boe.es/buscar/pdf/2022/BOE-A-2022-21681-consolidado.pdf",
  };
  const FUENTES = [
    ["El sitio", "Gente que pasa por la Plaza del Reloj", "11.054 un laborable, 9.142 un sábado y 7.457 un domingo", "Simulador de negocios de Talavera (estimado, sin aforo real)", "../index.html#tab=negocio&biz=gourmet&en=Plaza%20del%20Reloj"],
    ["El sitio", "Local de 120 m² en la plaza", "800 € al mes y 19.900 € de traspaso", "Anuncio de idealista de una carnicería, dic. 2026", "https://javiergonzalezmartinez.github.io/talavera-sim/"],
    ["El sitio", "La torre del reloj se derribó en 1934 y el edificio actual lleva otro reloj", "", "Archivo Histórico Provincial de Toledo", "https://ahpto.wordpress.com/2018/03/14/la-plaza-del-reloj-de-talavera-de-la-reina/"],
    ["El sitio", "La ciudad alrededor", "519 edificios con detalle, 347 tramos de calle, 956 árboles, dos puentes y el Tajo", "Overture Maps y OpenStreetMap, dic. 2026", "https://www.openstreetmap.org/copyright"],
    ["Talavera entera", "Edificios, calles, ríos y nombres, a unos 7 km a la redonda, con Prado del Arca", "17.742 edificios, 964 km de calles, caminos y vías, unos 2.800 negocios con su nombre, la muralla, tapias, setos y pasos de cebra", "Overture Maps y OpenStreetMap, dic. 2026", "https://www.openstreetmap.org/copyright"],
    ["Talavera entera", "Plantas de los edificios de fuera del centro", "10.430 edificios medidos", "Instituto Geográfico Nacional, CC BY 4.0, en Overture Maps", "https://www.ign.es/"],
    ["Talavera entera", "Altura de los edificios, medida con láser desde un avión", "15.021 edificios, con una a cinco medidas cada uno, y 451 en cuadrícula, para separar las torres de sus bajos; el vuelo tiene años y lo construido después no sale", "Mapa LiDAR, Instituto Geográfico Nacional, CC BY 4.0 scne.es", "https://pnoa.ign.es/"],
    ["Talavera entera", "Color del suelo y los tejados, arboledas, y qué calles son de asfalto", "foto aérea a 0,8 m por píxel hasta 1,6 km de la plaza y en Prado del Arca, y a 4,7 m en lo demás", "PNOA, Instituto Geográfico Nacional, CC BY 4.0 scne.es", "https://pnoa.ign.es/"],
    ["Talavera entera", "Color del suelo y los campos a más de 7 km", "foto del 27 de abril de 2026, a 10 m por píxel", "Contiene datos de Copernicus Sentinel-2 de 2026", "https://dataspace.copernicus.eu/"],
    ["Talavera entera", "Textura del asfalto, las losas y la hierba", "fotos genéricas, no de Talavera: Asphalt 04, Concrete Pavement 02 y Grass Ground", "Poly Haven, CC0", "https://polyhaven.com/license"],
    ["Talavera entera", "Agua del Tajo", "el código es propio; las rachas de viento, la calma de la orilla y el reflejo que se ensancha con la ola siguen las ideas de Cozywater. Los carrizos de la orilla son supuestos", "Cozywater, LeanEntropy, licencia MIT", "https://github.com/LeanEntropy/cozywater"],
    ["Talavera entera", "Árboles", "36.893: del mapa de copas a 1,2 m por píxel, del mapa y de la foto aérea", "Meta y World Resources Institute, CC BY 4.0", "https://registry.opendata.aws/dataforgood-fb-forests/"],
    ["Talavera entera", "Altura de los pocos edificios que el láser no ve", "estimada con radar a 30 m por píxel", "Copernicus DEM GLO-30, © DLR y Airbus, ESA", "https://registry.opendata.aws/copernicus-dem/"],
    ["Talavera entera", "Relieve, hasta 24 km", "", "Terrain Tiles (SRTM y otros)", "https://registry.opendata.aws/terrain-tiles/"],
    ["Talavera entera", "El puente de Castilla-La Mancha", "pilono de 192 m, vano de 318 m y tablero de 36 m", "American Concrete Institute", "https://www.concrete.org/publications/internationalconcreteabstractsportal/m/details/id/51709255"],
    ["El sitio", "Cómo son las fachadas", "Vistas en las fotos que la gente y los comercios suben a Google Maps. No se ha copiado ninguna", "Google Maps, consultado el 31 dic. 2026 y el 1 ene. 2027", "https://www.google.com/maps/search/?api=1&query=Plaza%20del%20Reloj%20Talavera%20de%20la%20Reina"],
    ["El sitio", "Procesiones que pasan por la plaza", "Martes, Miércoles, Jueves y Viernes Santo", "Vivir Ediciones, 2026", "https://vivirediciones.es/la-semana-santa-de-talavera-entra-en-sus-dias-clave-conoce-todas-las-procesiones/"],
    ["El sitio", "Cortejo de Mondas", "De la plaza del Pan a la Basílica del Prado, con unas 75 agrupaciones y un carro tirado por carneros", "Guías Viajar, 2026", "https://guias-viajar.com/"],
    ["El sitio", "Qué negocios hay en el centro y en la Ronda del Cañillo", "430 negocios con su nombre, su ramo y su sitio; los de la plaza y los de la Ronda, del 28 al 35, repasados uno a uno", "Google Maps, consultado el 1 ene. 2027", "https://www.google.com/maps/search/?api=1&query=Ronda%20del%20Ca%C3%B1illo%20Talavera%20de%20la%20Reina"],
    ["El sitio", "Plano de la plaza", "111 edificios, 5 árboles, 3 setos, el quiosco, la parada y los negocios", "OpenStreetMap y Overture Maps, dic. 2026", "https://overturemaps.org/"],
    ["El sitio", "Edificios art déco", "los de los números 1, 3 y 12, y el de Arco de San Pedro 1", "Cultura Diversa", "https://culturadiversa.es/2017/08/edificios-art-deco-de-castilla-la-mancha.html"],
    ["El sitio", "El suelo: piezas de granito sobre hormigón negro, más juntas cerca de las fachadas", "proyecto de 2014", "Hombre de Palo", "https://hombredepalo.com/talavera-reconfiguracion-plaza-reloj-corredera-del-cristo"],
    ["El sitio", "Las campanadas de Nochevieja volvieron a la plaza", "31 de diciembre de 2018", "La Única FM", "https://launicafm.com/vuelven-las-campanadas-a-la-plaza-del-reloj/"],
    ["La gente", "Entran y compran", "40–60 % en alimentación, 10–20 % en tiendas de regalo", "TruRating, con datos de Dor de 2026; muestra no publicada", "https://trurating.com/blog/what-is-retail-conversion-rate/"],
    ["La gente", "Pago principal en comercios", "57 % efectivo, 27 % tarjeta, 15 % móvil", "Banco de España", "https://clientebancario.bde.es/pcb/es/blog/el-efectivo-sigue-siendo-el-medio-de-pago-principal-en-los-establecimientos-fisicos.html"],
    ["La gente", "Cuánto baja la calle con lluvia", "un 28 %", "Supuesto del simulador de negocios", "https://javiergonzalezmartinez.github.io/talavera-sim/"],
    ["El género", "Queso manchego curado", "23–34 €/kg, según quesería", "La ruta del queso, oct. 2026", "https://larutadelqueso.es/precio-del-queso/"],
    ["El género", "Jamón ibérico", "pieza de bellota 30–70 €/kg; loncheado 10–30 € los 100 g", "Dehesas Ibéricas, jun. 2026", "https://dehesasibericas.es/blog/precios-jamon-iberico-2026/"],
    ["El género", "Margen bruto del sector", "29,5 %; con barra de degustación, sobre el 43 %", "Rolty", "https://rolty.com/modelos/tienda-gourmet"],
    ["El género", "Pérdidas en el comercio", "0,9 % de las ventas", "Rolty", "https://rolty.com/modelos/tienda-gourmet"],
    ["El género", "Vida de lo loncheado y fraccionado", "5 días en frío para cocidos y quesos de menos de 8 semanas; en curados no fija días", "AESAN, 2024", "https://www.aesan.gob.es/dam/jcr:be041301-b8a2-458d-821a-6cda72ccf10a/VIDA_uTIL_LONCHEADOS_CI_13.03.24_.pdf"],
    ["Las normas", "Higiene en el comercio al por menor", "temperaturas, registros y etiquetado", "Real Decreto 1021/2022", S.rd],
    ["Las normas", "IVA", "queso, aceite, pan y legumbre 4 %; embutido, conservas y dulces 10 %; vino 21 % para llevar y 10 % en la barra", "TaxDown", "https://taxdown.es/informacion-impuestos/iva-alimentos"],
    ["Las normas", "Domingos y festivos de apertura", "12 en 2027 para el comercio en general", "CLM24, Orden 151/2026", "https://www.clm24.es/economia/domingos-festivos-apertura-comercial-clm-2027/20261029164953484881.html"],
    ["Las normas", "Festivos de Talavera en 2027", "14, con San Isidro y la Virgen del Prado", "Calendarios laborales", "https://calendarioslaborales.com/calendario-laboral-talavera-de-la-reina-2027.htm"],
    ["Las normas", "Verifactu", "obligatorio antes del 6 de octubre de 2028", "Real Decreto-ley 43/2026", "https://www.saulsanchez.agency/verifactu-aplazamiento-2028/"],
    ["Las normas", "Jornada", "1.794 horas al año, 26 días laborables de vacaciones y 50 % más en domingo", "Convenio de comercio de alimentación de Toledo", "https://ccoo.app/convenio/convenio-colectivo-comercio-de-alimentacion-de-toledo/"],
    ["Los gastos", "Coste de una persona a jornada completa", "23.801 € al año (salario mínimo de 2027 y cotización)", "Simulador de negocios", "https://javiergonzalezmartinez.github.io/talavera-sim/"],
    ["Los gastos", "Luz con tramos horarios", "0,181 punta, 0,114 llano y 0,090 valle €/kWh, más 65,3 € por kW al año", "Rankia, sept. 2026", "https://www.rankia.com/blog/autonomos-y-emprendedores/6808885-mejores-tarifas-luz-empresas"],
    ["Los gastos", "Comisión de la tarjeta", "0,38 % de media; 1,49 % sin cuota mensual", "SumUp, con datos del Banco de España", "https://www.sumup.com/es-es/tpv-comisiones/"],
    ["Los gastos", "Lo que vende y compra una tienda así", "183.988 € al año por local; las compras se llevan el 75 %", "INE, Estadística Estructural de Empresas 2024", S.ine],
    ["El tiempo", "Temperaturas y días de lluvia", "normales de Toledo, 1982–2010", "AEMET", "https://www.aemet.es/es/serviciosclimaticos/datosclimatologicos/valoresclimatologicos?l=3260B&k=clm"],
  ];
  const SUPUESTOS = [
    "El reparto por dentro es inventado: sé los metros y el precio del local, no su planta. Tampoco sé en qué lado de la plaza está: lo he puesto en el edificio de los números 5 a 7, enfrente del reloj.",
    "De la plaza son reales la planta de los edificios, las calles, los árboles, los setos, el quiosco, la parada y los negocios que figuran en el mapa. Las fachadas del edificio del reloj, de los números 1 y 3, de la casa que hay entre los dos y de Arco de San Pedro 1 siguen fotos de Google Maps de 2021 a 2026, con las medidas a ojo. En las demás, los colores, los balcones y las ventanas son supuestos, igual que el sitio de los bancos y las farolas.",
    "De los 111 edificios, el mapa solo dice las plantas de unos pocos. Las demás alturas están puestas a ojo.",
    "Los rótulos de Nueva España, Bulería, Origen, Tabacos, Family Chic, Sugar, La Espartería y la farmacia llevan los colores de sus fotos; los de la joyería y los demás son inventados. Su sitio es el de la ficha de cada uno, así que la puerta puede bailar unos metros. Donde no consta ningún negocio hay un portal o un cierre echado. Las terrazas de Nueva España y Origen existen; cuántas mesas hay y dónde es supuesto. El autobús cada media hora y los coches también son supuestos.",
    "De la ciudad son reales la planta de los edificios, las calles con su nombre, los árboles, los parques, los puentes y el río. Las alturas están medidas con láser y la teja o la terraza de cada edificio sale de la foto aérea. Son supuestos las fachadas, la forma de las iglesias y del puente viejo (la Colegial y San Francisco sí siguen una foto), y cuánta gente y cuántos coches hay por cada calle.",
    "Los negocios por dentro: los muebles, el suelo, los carteles y los sitios son los de un local normal de su clase, no de uno concreto. En el día cliente a cliente, los clientes y su hora salen del simulador de negocios. Son supuestos lo que dura cada visita, a cuántos atiende una persona (de uno en un taller a dieciséis en una academia), lo que se reparte el gasto y que alguien espera entre 3 y 15 minutos, según el negocio, antes de irse.",
    "Talavera entera: el mapa no dice las plantas de 7.345 edificios, sobre todo en el centro. Las he sacado de la altura medida con láser, a 3,25 m por planta, y pueden fallar en una. El ancho de las aceras es el hueco hasta las fachadas; el de las calzadas y los sitios de aparcar, el habitual de cada tipo de calle. El sentido de cada calle, los stops, los cedas y los semáforos son los del mapa; las tapias y los setos de los chalés son casi todos supuestos. En la Ronda del Cañillo, las letras, las palmeras y la Virgen están puestas a ojo siguiendo fotos. Son inventados los colores de las fachadas, las ventanas, los balcones, las tiendas cerradas, las farolas, los coches y la gente. Los rótulos llevan nombres de Google Maps y del mapa, y alguno puede haber cerrado. En la Ronda del Cañillo, Reale, El Colibrí y Zinco Zentido siguen su foto; los demás llevan colores supuestos. De El Corte Inglés son reales la planta, la altura y la azotea; no encontré ninguna foto de su fachada, así que es supuesta.",
    "El terreno es llano hasta un kilómetro de la plaza, aunque en la calle hay cuestas. De ahí en adelante suben los cerros de verdad; la vega está algo allanada para que el río quede siempre por debajo. El número de tirantes del puente nuevo y cómo se anclan en tierra son supuestos.",
    "Lo que se ve en los escaparates es inventado: sigue el tipo de tienda cuando el mapa lo dice.",
    "La plaza de 1930: los solares son los de hoy. Las casas, el empedrado, la forma de la torre antigua y los rótulos en su sitio son supuestos; de los comercios, la Botica de Serranillos, Sucesores de Moro y Compañía y los almacenes de Marcelino Rodríguez salen en fuentes de la época. Dentro, la tienda es la de ahora.",
    "Las fiestas: los días y las horas de salida de las procesiones son los de 2026 pasados al calendario de 2027. El recorrido dentro de la plaza, la hora de paso, los colores de las túnicas, los pasos y la cantidad de gente son supuestos. También lo son la cabalgata, las banderitas y el baile de San Isidro, y la fecha y el paso del cortejo de Mondas.",
    "Al mover los muebles, lo que se anda y los atascos salen del simulador. Que lo que está más cerca de la puerta se venda algo más es supuesto: como mucho, un 15 % arriba o abajo.",
    "En la partida, lo que ganas atendiendo tú, los imprevistos y lo que sube o baja la fama con ellos son inventados. Lo demás son las mismas cuentas.",
    "Los muebles, el nombre y las visitas de los otros negocios son inventados; los clientes por hora y el dinero salen del simulador de negocios.",
    "Tu negocio: las ventas, los gastos y lo que cuesta abrir salen del simulador de negocios de Talavera. Son supuestos el interés del préstamo, el 10 % de imprevistos, que al abrir se venda la mitad, y que subir un 1 % los precios quite un 2,5 % de lo que se vende. No lleva IRPF ni IVA.",
    "En las calles con comercio, los escaparates sin rótulo son supuestos: dónde hay un local sale de los negocios que trae el mapa cerca, pero no qué vende cada uno. Los que llevan nombre sí constan. De la muralla son reales el sitio y la planta de las ocho torres; el arco y las almenas siguen fotos, y la altura, el láser del IGN en dos de ellas.",
    "Las preguntas: si no cargas tus ventas, el peso de cada día de la semana es supuesto. Parte de los clientes de un día cerrado vuelve otro día: entre el 30 % y el 70 %, según el negocio.",
    "La clase: todas las tiendas abren con la obra pagada. Cuánto atrae la publicidad es inventado. Se reparten un trozo de la ciudad a su medida, para que se noten unas a otras.",
    "Los cambios de la ciudad los calcula el simulador entero, pero su tamaño es supuesto: que la plaza peatonal atraiga un 18 % más, el supermercado de 30 personas o los 5.000 vecinos del barrio nuevo.",
    "En Nochevieja se da por hecho que hay campanadas en la plaza y que se llena. Los fuegos son adorno.",
    "Se simulan 60 artículos. Una tienda así tendría 200 o más: el resto, de poca salida, solo cuenta como 9.000 € de género parado al abrir.",
    "Los precios concretos, los costes, los pesos y las caducidades de cada artículo son cifras de trabajo dentro de lo que se ve en el mercado. Los proveedores no son empresas reales.",
    "Cuánta gente entra sale de ajustar la tienda, abierta de 10 a 22, a las ventas que calcula el simulador de negocios. De ahí en adelante, el horario, las colas y el género mandan.",
    "Los seis tipos de cliente, lo que compran, lo que tardan y lo que aguantan en la cola (unos 7 minutos de media).",
    "Cuánto pesa el precio: un 5 % más caro quita un 3 % de gente y un 6 % de artículos.",
    "Dar a probar añade otra compra a uno de cada seis.", "De quien encuentra cerrado, la mitad vuelve ese día.",
    "Una cata: 16 plazas a 32 €, que se llenan de media al 80 %.", "Una cesta de empresa: unos 50 € con IVA y un 8 % de descuento.",
    "Obra, equipo y gastos fijos menores son estimaciones sin presupuesto.", "La vitrina se avería una vez cada dos años y medio, de media.",
    "La gente de las ferias, la Navidad y Semana Santa se suma a la media de cada mes. Las fechas de las ferias de 2027 son aproximadas.",
  ];

  return {FAMILIAS, ARTICULOS, POR_ID, CARTA, PROVEEDORES, TIPOS, TAPEO, NOMBRES, LOCAL, APERTURA, CIERRE, PERIODICAS, FESTIVOS, ABRE_IGUAL, EVENTOS, CESTA, CLIMA, EQUIPOS, LUZ, BASE,
          HORARIOS, DOMINGO, FIJOS, PALANCAS, FUENTES, SUPUESTOS};
});
