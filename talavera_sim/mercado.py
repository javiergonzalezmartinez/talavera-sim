"""Cuánto vendería un negocio en un punto de la ciudad.

Es un modelo de Huff anclado en ventas reales. La ciudad compra en cada tipo de negocio lo que de
verdad venden los locales que le tocan según el INE, y ese dinero se reparte:

* sale de cada barrio según sus vecinos y su renta, más la comarca y los turistas;
* la mitad de los clientes va a pie y la otra mitad en coche (PMUS de Talavera);
* cada cliente elige entre los locales que ya hay y el nuevo por tirón y por cercanía.

El tirón de un local se mide en euros: lo que vende al año uno normal de su tamaño. Así, un negocio
corriente en un sitio corriente vende justo la media de su sector, ni más ni menos.
"""
from __future__ import annotations

import math
import statistics

from . import catalog as cat_mod
from . import datos
from . import economics as eco
from . import sectores

BETA_COCHE = 2500.0
BETA_APARCADO = 1200.0      # el que viene de fuera aparca y anda
DISTANCIA_MINIMA = 75.0     # la media dentro de una celda de 200 m
TOPE_PASO = (0.6, 1.6)


def cercania(dx: float, dy: float, beta: float) -> float:
    return math.exp(-math.sqrt(dx * dx + dy * dy + DISTANCIA_MINIMA ** 2) * eco.ASSUMPTIONS["detour_factor"] / beta)


def efecto_paso(tipo: dict, peatones: float, paso_normal: float) -> float:
    f = (max(peatones, 1.0) / paso_normal) ** cat_mod.EFECTO_PASO[tipo["canal"]]
    return min(TOPE_PASO[1], max(TOPE_PASO[0], f))


def tiron(b) -> float:
    """Lo que vendería al año un local de su tamaño si fuera uno medio de su actividad."""
    return sectores.VENTAS[b.sector] * b.employees / sectores.OCUPADOS[b.sector]


def faltan(sector: str, city) -> float:
    """Tirón de los locales que el mapa no tiene. Los grandes ya están: los que faltan son pequeños."""
    hay = [b.employees for b in city.businesses if b.sector == sector]
    n = max(0.0, sectores.LOCALES[sector] - len(hay))
    plantilla = sectores.LOCALES[sector] * sectores.OCUPADOS[sector] - sum(hay)
    gente = min(sectores.OCUPADOS[sector], max(sectores.PEQUENO, plantilla / n)) if n else 0.0
    return n * gente / sectores.OCUPADOS[sector] * sectores.VENTAS[sector]


def competidores(tipo: dict, city) -> tuple[list[tuple[float, float, float]], float, float]:
    """Locales que compiten, con su tirón en euros; el tirón de los que faltan en el mapa, y lo que se gasta."""
    fijos, sin_dibujar, total = [], 0.0, 0.0
    for clave, peso in tipo["compite"].items():
        sector, _, etiqueta = clave.partition(":")
        # «restaurante» a secas no vuelve a contar las heladerías que ya van con su propio peso
        aparte = {c.partition(":")[2] for c in tipo["compite"] if c.startswith(sector + ":")} if not etiqueta else set()
        locales = [b for b in city.businesses if b.sector == sector
                   and (b.osm_value == etiqueta if etiqueta else b.osm_value not in aparte)]
        fijos += [(b.x, b.y, peso * tiron(b)) for b in locales]
        if etiqueta:
            total += peso * sectores.VENTAS[sector] * len(locales)
        else:
            hay = sum(1 for b in city.businesses if b.sector == sector)
            sin_dibujar += peso * faltan(sector, city)
            total += peso * sectores.VENTAS[sector] * max(0.0, sectores.mercado(sector, hay) - (hay - len(locales)))
    return fijos, sin_dibujar, total


class Mercado:
    """Reparto del gasto de la ciudad para cada tipo del catálogo."""

    def __init__(self, city):
        self.paso_normal = max(1.0, statistics.median([b.passing for b in city.businesses if b.sector] or [0.0]))
        self.zonas = [z for z in city.zones.values() if z.residents > 1]
        self.puertas = [(z.x, z.y) for z in city._gateway_zones()]
        self.puntos = [(round(z.x, 1), round(z.y, 1)) for z in self.zonas] + \
                      [(round(x, 1), round(y, 1)) for x, y in self.puertas]
        self.tipos: dict[str, dict] = {}
        self._kernel: dict[tuple, list] = {}
        self._reparto_sin_dibujar(city)
        for t in cat_mod.CATALOG:
            if t["canal"] != "b2b":
                self.tipos[t["id"]] = self._mercado(t, city)

    # los locales sin dibujar van mitad donde ya hay comercio, mitad donde vive la gente
    def _reparto_sin_dibujar(self, city) -> None:
        tiendas = [b for b in city.businesses if b.sector]
        vecinos = sum(z.residents for z in self.zonas)
        mitad = 0.5 if tiendas else 1.0
        self.resto = [(b.x, b.y, 0.5 / len(tiendas)) for b in tiendas]
        self.resto += [(z.x, z.y, mitad * z.residents / vecinos) for z in self.zonas]

    def _betas(self, tipo: dict, i: int) -> tuple[float, float]:
        if i >= len(self.zonas):
            return BETA_APARCADO, BETA_COCHE
        return float(tipo["beta"]), BETA_COCHE

    def _suma_resto(self, i: int, beta: float) -> float:
        clave = (i, beta)
        if clave not in self._kernel:
            px, py = self.puntos[i]
            self._kernel[clave] = sum(w * cercania(x - px, y - py, beta) for x, y, w in self.resto)
        return self._kernel[clave]

    def masa(self, tipo: dict) -> tuple[list[float], dict]:
        """Peso de cada punto en la demanda (suma 1) y de dónde sale: vecinos, comarca y turistas."""
        eps = tipo["real"]["elasticidad"]
        edad = tipo.get("edad")
        base = datos.SECCIONES["zonas"]["talavera"]
        out = []
        for z in self.zonas:
            w = z.residents * (z.renta / base["renta"]) ** eps
            if edad:
                w *= getattr(z, edad) / base[edad + "_pct"]
            out.append(w)
        vecinos = sum(out)
        if not self.puertas:   # sin aparcamientos ni estación no hay por dónde entrar
            return [w / vecinos for w in out], {"vecinos": 1.0, "comarca": 0.0, "turistas": 0.0}
        fuera = datos.POB_MUNICIPIO - eco.POP_CITY_2025 + datos.COMPRADORES_COMARCA
        comarca, turistas = fuera * tipo["comarca"], datos.TURISTAS_DIA * tipo["turistas"]
        out += [(comarca + turistas) / len(self.puertas)] * len(self.puertas)
        total = sum(out)
        return [w / total for w in out], {
            "vecinos": round(vecinos / total, 3), "comarca": round(comarca / total, 3),
            "turistas": round(turistas / total, 3)}

    def _mercado(self, tipo: dict, city) -> dict:
        fijos, sin_dibujar, gasto = competidores(tipo, city)
        masa, origen = self.masa(tipo)
        pie, coche = [], []
        for i, (px, py) in enumerate(self.puntos):
            for beta, col in zip(self._betas(tipo, i), (pie, coche)):
                total = sum(a * cercania(x - px, y - py, beta) for x, y, a in fijos)
                col.append(max(1, round(total + sin_dibujar * self._suma_resto(i, beta))))
        return {"total": round(gasto), "origen": origen,
                "dibujados": len(fijos), "masa": [round(m * 1e6) for m in masa], "pie": pie, "coche": coche}

    def ventas(self, tipo: dict, x: float, y: float, peatones: float,
               personas: float | None = None, tiron: float = 1.0) -> float:
        """Ventas al año sin IVA, en euros de noviembre de 2026."""
        m = self.tipos[tipo["id"]]
        personas = tipo["personal"] if personas is None else personas
        a = tipo["real"]["ventas_jornada"] * personas * tiron * efecto_paso(tipo, peatones, self.paso_normal)
        total = 0.0
        for i, (px, py) in enumerate(self.puntos):
            b1, b2 = self._betas(tipo, i)
            u1, u2 = a * cercania(x - px, y - py, b1), a * cercania(x - px, y - py, b2)
            total += m["masa"][i] * (datos.A_PIE * u1 / (m["pie"][i] + u1)
                                     + (1 - datos.A_PIE) * u2 / (m["coche"][i] + u2))
        return m["total"] * total / 1e6

    def ventas_actuales(self, city) -> dict[str, float]:
        """Lo que vende al año cada local que ya existe: el gasto de su actividad, repartido como en ``ventas``."""
        principal = {s: t for t in cat_mod.CATALOG for s, w in t.get("compite", {}).items() if w == 1.0 and ":" not in s}
        corriente = {"real": {"elasticidad": 1.0}, "comarca": 1.0, "turistas": 1.0, "beta": 900}
        por_sector: dict[str, list] = {}
        for b in city.businesses:
            if b.sector:
                por_sector.setdefault(b.sector, []).append(b)
        salida = {}
        for sector, bs in por_sector.items():
            t = principal.get(sector) or corriente
            masa, _ = self.masa(t if "real" in t and "comarca" in t else corriente)
            gasto = sectores.VENTAS[sector] * sectores.mercado(sector, len(bs))
            resto, vende = faltan(sector, city), [0.0] * len(bs)
            pesos = [tiron(b) * efecto_paso(t, b.passing, self.paso_normal) if "canal" in t else tiron(b) for b in bs]
            for i, (px, py) in enumerate(self.puntos):
                for beta, parte in zip(self._betas(t, i), (datos.A_PIE, 1 - datos.A_PIE)):
                    u = [w * cercania(b.x - px, b.y - py, beta) for w, b in zip(pesos, bs)]
                    todo = sum(u) + resto * self._suma_resto(i, beta)
                    if todo > 0:
                        for j, v in enumerate(u):
                            vende[j] += masa[i] * parte * v / todo
            salida.update({b.id: v * gasto for b, v in zip(bs, vende)})
        return salida

    def exporta(self) -> dict:
        return {"puntos": self.puntos, "vecinos": len(self.zonas), "tipos": self.tipos,
                "paso_normal": round(self.paso_normal), "a_pie": datos.A_PIE, "beta_coche": BETA_COCHE,
                "beta_aparcado": BETA_APARCADO, "minima": DISTANCIA_MINIMA, "tope_paso": TOPE_PASO,
                "efecto_paso": cat_mod.EFECTO_PASO, "rodeo": eco.ASSUMPTIONS["detour_factor"]}
