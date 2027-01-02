/* Las ocho torres albarranas que quedan de la muralla: separadas de ella y unidas por un arco alto. El sitio y la planta salen del
 * mapa (OpenStreetMap); los 13,5 metros, del láser del IGN en dos de ellas; el arco y las almenas siguen fotos de Google Maps, a ojo. */
(function (raiz) {
  "use strict";
  // arranque en la muralla (dos puntos) y frente (otros dos), en metros y en los ejes de la tienda
  const L = [[62.6, -22.6, 67.7, -20.2, 57.5, .1, 52.4, -2.2], [123.5, 4.7, 129.3, 4.2, 119.9, 27.7, 114.4, 25.5], [-62.5, -190, -59.9, -185, -80.9, -176, -82.9, -181], [-35, -107, -34.1, -100.6, -54.8, -93.7, -57, -99],
    [207.8, 30.3, 213.2, 32.3, 212.7, 56.3, 207.3, 56.2], [309.9, -4.1, 315.3, -6.2, 326.5, 12.5, 321.2, 14.9], [385.7, -41.8, 390.9, -44.6, 401.2, -24, 396.7, -21.9], [-88.6, -272, -86, -266.4, -105.9, -261.7, -107.4, -267.4]];
  const H = 13.5, MURO = 1.4, VANO = 4.2, ARCO = 7.6;      // alto, lo que va pegado a la muralla, ancho del paso y altura a la que arranca el arco
  const lista = L.map(([ax, az, bx, bz, cx, cz, dx, dz]) => { const x = (ax + bx) / 2, z = (az + bz) / 2, X = (cx + dx) / 2, Z = (cz + dz) / 2, l = Math.hypot(X - x, Z - z), w = Math.hypot(cx - dx, cz - dz); return {x, z, vx: (X - x) / l, vz: (Z - z) / l, l, w}; });
  /* De metros a lo ancho (u) y hacia fuera (v) a metros del mapa, y al revés. */
  const en = (t, u, v) => [t.x + t.vx * v - t.vz * u, t.z + t.vz * v + t.vx * u], de = (t, x, z) => [-(x - t.x) * t.vz + (z - t.z) * t.vx, (x - t.x) * t.vx + (z - t.z) * t.vz];
  const trozo = (t, a, b) => [[-1, a], [1, a], [1, b], [-1, b]].map(([s, v]) => en(t, s * t.w / 2, v)), pies = t => [trozo(t, -.4, MURO), trozo(t, MURO + VANO, t.l)];
  /* La planta de la muralla sin sus torres: se quitan los puntos que caen en ellas y el muro queda seguido. */
  const fuera = (x, z) => !lista.some(t => { const [u, v] = de(t, x, z); return Math.abs(u) < t.w / 2 + .9 && v > 2.2 && v < t.l + 1; });
  const sin = p => { const q = p.filter(a => fuera(a[0], a[1])); return q.length === p.length ? p : q; };
  const API = {lista, en, de, pies, sin, fuera, H, MURO, VANO, ARCO}; if (typeof module === "object" && module.exports) module.exports = API; raiz.TIENDA_TORRES = API;
})(typeof self !== "undefined" ? self : this);
