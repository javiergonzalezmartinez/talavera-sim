/* El sonido de la plaza, hecho al vuelo: no hay grabaciones. Campanas, murmullo, lluvia, pájaros y la caja. */
(function (raiz) {
  "use strict";
  let ac = null, m, murm, llu, suena = false, ant = null, pajaro = 0;
  function abre() {
    ac = new (raiz.AudioContext || raiz.webkitAudioContext)(); m = ac.createGain(); m.gain.value = .55; m.connect(ac.destination);
    const n = ac.sampleRate * 4, b = ac.createBuffer(1, n, ac.sampleRate), d = b.getChannelData(0); let r = 0; for (let i = 0; i < n; i++) { r = r * .97 + (Math.random() * 2 - 1) * .12; d[i] = r; } for (let i = 0; i < 4000; i++) d[n - 4000 + i] = d[n - 4000 + i] * (1 - i / 4000) + d[i] * i / 4000;
    const ruido = (tipo, f, q) => { const s = ac.createBufferSource(), fi = ac.createBiquadFilter(), g = ac.createGain(); s.buffer = b; s.loop = true; fi.type = tipo; fi.frequency.value = f; fi.Q.value = q; g.gain.value = 0; s.connect(fi).connect(g).connect(m); s.start(0, Math.random() * 3); return g; };
    murm = [ruido("bandpass", 420, .8), ruido("bandpass", 900, 1.4)]; llu = ruido("highpass", 1800, .3);
    const o = ac.createOscillator(), og = ac.createGain(); o.frequency.value = .37; og.gain.value = .02; o.connect(og).connect(murm[1].gain); o.start();
  }
  function tono(f, cuando, dura, vol, tipo = "sine") { const o = ac.createOscillator(), g = ac.createGain(); o.type = tipo; o.frequency.value = f; g.gain.setValueAtTime(0, cuando); g.gain.linearRampToValueAtTime(vol, cuando + .006); g.gain.exponentialRampToValueAtTime(.0001, cuando + dura); o.connect(g).connect(m); o.start(cuando); o.stop(cuando + dura + .05); }
  function campana(cuando, f = 262, vol = .3) { for (const [k, v, d] of [[.5, .55, 5], [1, 1, 4], [1.19, .5, 3], [1.5, .3, 2.4], [2, .6, 2], [2.67, .25, 1.2], [4.1, .12, .6]]) tono(f * k * (1 + Math.random() * .001), cuando, d, vol * v * .5); }
  /* Las campanadas de esta media vuelta: qué suena entre dos horas del reloj. [segundo, frecuencia] */
  function golpes(a, b, fiesta) {
    const g = [], H = 3600; for (let h = Math.floor(a / H); h <= Math.ceil(b / H); h++) { const m0 = h * H; if (h === 24 && fiesta) { for (let k = 0; k < 4; k++) g.push([m0 - 20 + k * 5, 392], [m0 - 19 + k * 5, 330]); for (let k = 0; k < 12; k++) g.push([m0 + k * 3, 262]); } else { if (h >= 8 && h <= 23) for (let k = 0; k < ((h + 11) % 12) + 1; k++) g.push([m0 + k * 2.2, 262]); if (h >= 8 && h < 23) g.push([m0 + 1800, 330]); } } return g.filter(x => x[0] > a && x[0] <= b);
  }
  raiz.TIENDA_SONIDO = {
    golpes, si: () => suena,
    pon(v) { suena = v; try { if (v && !ac) abre(); if (ac) v ? ac.resume() : ac.suspend(); } catch (e) { suena = false; } ant = null; return suena; },
    /* gente: 0 a 1. dentro: si se mira desde dentro. */
    paso(t, ritmo, {gente, llueve, dentro, dia, fiesta}) {
      if (!suena || !ac) return; const ya = ac.currentTime, k = dentro ? .55 : 1; murm[0].gain.setTargetAtTime(.1 + gente * .5, ya, .4); murm[1].gain.setTargetAtTime(.03 + gente * .2, ya, .4); llu.gain.setTargetAtTime(llueve ? .5 * k : 0, ya, .5);
      if (ant != null && t > ant && t - ant < 90) { const g = golpes(ant, t, fiesta); if (ritmo <= 20) for (const [s, f] of g) campana(ya + Math.max(0, (s - ant) / ritmo), f, .32 * k); else if (g.length) campana(ya, 262, .2 * k); } ant = t;
      if (!llueve && dia > .5 && ya > pajaro) { pajaro = ya + 2 + Math.random() * 7; const f = 2600 + Math.random() * 1400; for (let i = 0; i < 2 + Math.random() * 4; i++) tono(f * (1 + Math.random() * .2), ya + i * .11, .08, .025 * k); }
    },
    venta() { if (suena && ac) { tono(1320, ac.currentTime, .25, .06); tono(1760, ac.currentTime + .09, .45, .06); } },
  };
  if (typeof module === "object" && module.exports) module.exports = raiz.TIENDA_SONIDO;
})(typeof self !== "undefined" ? self : globalThis);
