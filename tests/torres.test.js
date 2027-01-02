// Las torres albarranas: separadas de la muralla por un arco por el que se pasa andando, y los sitios del menú existen.
"use strict";
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), RA = path.join(__dirname, "../docs/tienda/"), JS = RA + "js/";
const TO = require(JS + "torres.js"), X = require(JS + "talavera3d.js");
test("por el arco de cada torre se pasa y la torre no se atraviesa", async () => {
  const D = require(JS + "talavera.js"), T = X.mundo(await X.lee(D)); assert.equal(TO.lista.length, 8);
  for (const t of TO.lista) { const medio = TO.MURO + TO.VANO / 2, n = `${t.x.toFixed()}, ${t.z.toFixed()}`; for (let u = -t.w / 2 - .5; u <= t.w / 2 + .5; u += .5) assert.ok(!T.muro(...TO.en(t, u, medio), .42), "arco tapado en " + n); assert.ok(T.muro(...TO.en(t, 0, t.l - 3), .3), "torre hueca en " + n); }
});
test("la muralla pierde las torres, pero no su trazado", () => { for (const t of TO.lista) { assert.equal(TO.sin([TO.en(t, 0, 10), TO.en(t, 0, 0)]).length, 1); assert.ok(t.l > 18 && t.w > 4 && t.w < 7); } });
test("cada monumento del menú lleva a un sitio que existe", () => {
  const h = fs.readFileSync(RA + "index.html", "utf8"), m = fs.readFileSync(JS + "mas.js", "utf8"), C = require(JS + "ciudad.js"); assert.ok(h.indexOf("js/torres.js") < h.indexOf("js/ciudad3d.js"));
  for (const [, id] of h.matchAll(/data-ir="([^"]+)"/g)) assert.ok(m.includes(`["${id}"`) || C.hitos[id], id);
});
