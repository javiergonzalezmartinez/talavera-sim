/*
 * El brazo de la cámara, como en los juegos de ciudad: va de lo que se mira a la cámara y, si hay un edificio en medio, se acorta
 * hasta quedarse delante. Cuando lo que se mira está dentro de un edificio (un tejado tocado desde arriba), sale antes de él.
 * ``lleno(x, y, z, r)`` dice si ahí, con un margen r, hay algo macizo. No depende de three.js, para poder probarlo en Node.
 */
(function (raiz) {
  "use strict";
  const R = .6, HUECO = 1.4, ANTES = .3;
  /* o: lo que se mira. d: hacia la cámara, de largo uno. quiere: lo lejos que se querría estar. */
  function largo(lleno, o, d, quiere) {
    const en = (s, r) => lleno(o[0] + d[0] * s, o[1] + d[1] * s, o[2] + d[2] * s, r), paso = s => Math.min(.9, Math.max(.2, s * .02)), dentro = en(0, .05);
    if (!dentro) { for (let s = .1; s < quiere + ANTES; s += paso(s)) if (en(s, Math.min(R, .05 + s * .25))) return Math.max(.15, Math.min(quiere, s - ANTES)); return quiere; }
    /* Dentro de algo macizo: el primer hueco por el que se sale. */
    let a = -1; const fin = Math.max(quiere, 30) * 2 + 60; for (let s = .2; s < fin; s += paso(s)) { const ll = en(s, R); if (!ll && a < 0) a = s; if (a < 0) continue; if (ll) { if (s - a >= HUECO) return Math.min(Math.max(quiere, a + .4), s - ANTES); a = -1; } else if (s > quiere && s - a >= HUECO) return Math.max(quiere, a + .4); }
    return -1; // no hay por dónde salir: que decida quien llama
  }
  const API = {largo, R}; if (typeof module === "object" && module.exports) module.exports = API; else raiz.TIENDA_BRAZO = API;
})(typeof self !== "undefined" ? self : this);
