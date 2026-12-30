"""The Talavera city model: population, demand, destination choice and pedestrian assignment."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from . import censo, datos, osm, sectores
from . import economics as eco
from .geo import Projection, haversine
from .network import Graph

ZONE_SIZE = 200.0  # metres
#: Días de cada clase en 2027, con 14 festivos.
LABORABLES, SABADOS, FESTIVOS = 250, 51, 64


def zone_key(x: float, y: float) -> tuple[int, int]:
    return (int(math.floor(x / ZONE_SIZE)), int(math.floor(y / ZONE_SIZE)))


@dataclass
class Zone:
    key: tuple[int, int]
    x: float
    y: float
    residents: float = 0.0
    jobs: float = 0.0
    businesses: list[int] = field(default_factory=list)
    node: tuple[float, float] | None = None
    klass: str = "barrio"
    label: str = ""
    edificios: float = 0.0          # peso de las viviendas dibujadas en OSM
    renta: float = datos.RENTA["talavera"]
    menores: float = 0.0
    mayores: float = 0.0


class City:
    """Builds and runs the whole model. One instance = one simulated day-type baseline."""

    def __init__(self, raw_path: str, projection: Projection | None = None,
                 radius: float = eco.URBAN_RADIUS_M, population: float = eco.POP_CITY_2025):
        self.proj = projection or Projection(*eco.CENTER)
        self.radius = radius
        self.population = population
        roads, buildings, pois, extras = osm.load(raw_path, self.proj)
        self.raw_roads = roads
        self.buildings = [b for b in buildings if self._dist(b.lat, b.lon) < radius]
        self.pois = [p for p in pois if self._dist(p.lat, p.lon) < radius]
        self.landuse = [l for l in extras["landuse"] if self._dist(l["lat"], l["lon"]) < radius]
        self.transit = [t for t in extras["transit"] if self._dist(t["lat"], t["lon"]) < radius]
        self.segments = self._urban_segments(roads)
        self.graph = Graph.build(self.segments)
        self.zones: dict[tuple[int, int], Zone] = {}
        self.businesses: list[eco.Business] = []
        self.seg_flow: dict[str, list[float]] = {}
        self.gasto_visita: dict[str, float] = {}
        self.dias_ano: dict[str, float] = {}
        self._build_zones()
        self._allocate_population()
        self._build_businesses()
        self._attach_nodes()

    # ------------------------------------------------------------------ util
    def _dist(self, lat: float, lon: float) -> float:
        return haversine(eco.CENTER[0], eco.CENTER[1], lat, lon)

    def _urban_segments(self, roads) -> list[dict]:
        segs = osm.road_segments(roads, self.proj)
        out = []
        for s in segs:
            if s["highway"] in ("track", "path", "corridor"):
                continue
            mx = (s["a"][0] + s["b"][0]) / 2
            my = (s["a"][1] + s["b"][1]) / 2
            lat, lon = self.proj.to_latlon(mx, my)
            if self._dist(lat, lon) > self.radius:
                continue
            out.append(s)
        return out

    def _zone(self, x: float, y: float) -> Zone:
        key = zone_key(x, y)
        zone = self.zones.get(key)
        if zone is None:
            cx = (key[0] + 0.5) * ZONE_SIZE
            cy = (key[1] + 0.5) * ZONE_SIZE
            zone = Zone(key=key, x=cx, y=cy)
            self.zones[key] = zone
        return zone

    def _build_zones(self) -> None:
        for seg in self.segments:
            self._zone(*seg["a"])
            self._zone(*seg["b"])
        self._con_calle = set(self.zones)

    def _allocate_population(self) -> None:
        weights: dict[tuple[int, int], float] = defaultdict(float)
        for b in self.buildings:
            w = eco.building_weight(b.kind, b.levels, b.area_m2)
            if w <= 0:
                continue
            x, y = self.proj.to_xy(b.lat, b.lon)
            weights[zone_key(x, y)] += w
        total = sum(weights.values()) or 1.0
        for key, w in weights.items():
            z = self._zone((key[0] + 0.5) * ZONE_SIZE, (key[1] + 0.5) * ZONE_SIZE)
            z.residents = self.population * w / total
        # a light blur spreads part of the population into neighbouring cells, standing in
        # for dwellings OSM does not have mapped yet
        blurred: dict[tuple[int, int], float] = defaultdict(float)
        for key, zone in list(self.zones.items()):
            if zone.residents <= 0:
                continue
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    w = 0.62 if (di == 0 and dj == 0) else 0.0475
                    blurred[(key[0] + di, key[1] + dj)] += zone.residents * w
        for key, value in blurred.items():
            z = self._zone((key[0] + 0.5) * ZONE_SIZE, (key[1] + 0.5) * ZONE_SIZE)
            z.edificios = value
        self._reparte_vecinos()

    def _reparte_vecinos(self) -> None:
        """Vecinos, renta y edad de cada celda según el padrón por sección censal."""
        self.control_censo = censo.reparte(
            [z for z in self.zones.values() if z.edificios > 0 or z.key in self._con_calle],
            ZONE_SIZE, self.population)

    def _build_businesses(self) -> None:
        for i, p in enumerate(self.pois):
            x, y = self.proj.to_xy(p.lat, p.lon)
            zone = self._zone(x, y)
            b = eco.Business(
                id=f"b{i}", name=p.name, category=p.category, osm_kind=p.osm_kind,
                osm_value=p.osm_value, lat=p.lat, lon=p.lon, x=x, y=y,
                employees=eco.employees_for(p.category, p.tags), tags=p.tags,
            )
            zone.businesses.append(len(self.businesses))
            self.businesses.append(b)
        for b in self.businesses:
            b.zone = hash(zone_key(b.x, b.y))
            b.sector = sectores.sector_de(b.category, b.osm_value)
        self._assign_business_streets()
        for zone in self.zones.values():
            zone.jobs = sum(self.businesses[i].employees for i in zone.businesses)

    def _assign_business_streets(self) -> None:
        # nearest segment within 60 m gives the street name and the passing footfall
        index: dict[tuple[int, int], list[int]] = defaultdict(list)
        for idx, seg in enumerate(self.segments):
            mx = (seg["a"][0] + seg["b"][0]) / 2
            my = (seg["a"][1] + seg["b"][1]) / 2
            index[(int(mx // 100), int(my // 100))].append(idx)
        for b in self.businesses:
            cx, cy = int(b.x // 100), int(b.y // 100)
            best, best_d = None, 1e9
            for i in range(cx - 1, cx + 2):
                for j in range(cy - 1, cy + 2):
                    for idx in index.get((i, j), ()):
                        seg = self.segments[idx]
                        mx = (seg["a"][0] + seg["b"][0]) / 2
                        my = (seg["a"][1] + seg["b"][1]) / 2
                        d = (mx - b.x) ** 2 + (my - b.y) ** 2
                        if d < best_d:
                            best_d, best = d, idx
            if best is not None and math.sqrt(best_d) < 60:
                b.street = self.segments[best]["name"]
                b.tags["_seg"] = best

    def _attach_nodes(self) -> None:
        for zone in self.zones.values():
            zone.node = self.graph.nearest_node(zone.x, zone.y)

    # --------------------------------------------------------------- demand
    def _attraction(self, purpose: str) -> dict[tuple[int, int], float]:
        if purpose == "trabajo":
            return {k: z.jobs for k, z in self.zones.items() if z.jobs > 0}
        cats = eco.PURPOSE_CATEGORIES.get(purpose)
        if cats is None:
            cats = {"educacion": 1.0}
        out: dict[tuple[int, int], float] = defaultdict(float)
        for b in self.businesses:
            w = cats.get(b.category, 0.0)
            if w:
                out[zone_key(b.x, b.y)] += w * b.employees
        return out

    def _gateway_zones(self) -> list[Zone]:
        zones = []
        for t in self.transit:
            if t["kind"] == "bus_stop":
                continue
            x, y = self.proj.to_xy(t["lat"], t["lon"])
            zones.append(self._zone(x, y))
        # main car parks and the bus station if OSM names them
        for name in ("Estación Autobuses",):
            for b in self.businesses:
                if name.lower() in b.name.lower():
                    zones.append(self.zones[zone_key(b.x, b.y)])
        return zones

    def run(self, rates: dict[str, float] | None = None, weather: float = 1.0,
            visitor_share: float = eco.ASSUMPTIONS["visitor_share"], seed: int = 7):
        import random
        rng = random.Random(seed)
        rates = dict(rates or eco.TRIP_RATES)
        if weather != 1.0:
            # la lluvia reduce los viajes a pie, no solo el dibujo del mapa
            rates = {k: v * (1.0 if k == "trabajo" else weather) for k, v in rates.items()}
        flows: dict[str, dict[int, float]] = {p: defaultdict(float) for p in rates}
        self.od_summary: dict[tuple[str, tuple[int, int]], float] = defaultdict(float)
        self.business_trips: dict[int, float] = defaultdict(float)

        origins = [z for z in self.zones.values() if z.residents > 1 and z.node]
        for purpose, rate in rates.items():
            if rate <= 0:
                continue
            beta = eco.BETA[purpose]
            # a per-purpose preference jitter on link costs: no two purposes share the
            # exact same path, which keeps the flow field from collapsing onto one axis
            noise = {i: 1.0 + rng.uniform(-0.12, 0.12) for i in range(len(self.segments))}
            if purpose in ("trabajo", "colegio"):
                od = self._zone_demand(purpose, origins, rate, beta)
            else:
                od = self._business_demand(purpose, origins, rate, beta)
            self._assign(purpose, od, flows[purpose], noise)

        if visitor_share > 0:
            gates = self._gateway_zones()
            if gates:
                v_legs = eco.POP_CITY_2025 * visitor_share * 2.2
                motivos = ("compra_ocio", "hosteleria", "paseo")
                # el total del día se reparte entre los motivos; no se repite en cada uno
                per_gate = v_legs / len(gates) / len(motivos)
                for purpose in motivos:
                    beta = 2500.0
                    noise = {i: 1.0 + rng.uniform(-0.12, 0.12) for i in range(len(self.segments))}
                    od = self._business_demand(purpose, gates, per_gate, beta,
                                               absolute=True, tag_visitors=True)
                    self._assign(purpose, od, flows[purpose], noise)


        self.seg_flow = flows
        self._business_visits()
        return self

    def _zone_demand(self, purpose, origins, rate, beta):
        attract = self._attraction(purpose)
        dests = [self.zones[k] for k in attract if k in self.zones and self.zones[k].node]
        od = []
        for o in origins:
            trips = o.residents * rate
            row, denom = [], 0.0
            for d in dests:
                dist = math.hypot(d.x - o.x, d.y - o.y) * eco.ASSUMPTIONS["detour_factor"]
                u = attract[d.key] * math.exp(-dist / beta)
                row.append(u)
                denom += u
            if denom <= 0:
                continue
            for d, u in zip(dests, row):
                t = trips * u / denom
                if t > 0.02:
                    od.append((o, d, t))
                    self.od_summary[(purpose, d.key)] += t
        return od

    def _business_demand(self, purpose, origins, rate, beta, absolute=False,
                         tag_visitors=False):
        cats = eco.PURPOSE_CATEGORIES.get(purpose, {"educacion": 1.0})
        dests = [(i, b) for i, b in enumerate(self.businesses) if cats.get(b.category, 0.0) > 0]
        if not dests:
            return []
        weights = [cats.get(b.category, 0.0) * max(b.employees, 1.0) for _, b in dests]
        od = []
        for o in origins:
            trips = rate if absolute else o.residents * rate
            row, denom = [], 0.0
            for (i, b), w in zip(dests, weights):
                dist = math.hypot(b.x - o.x, b.y - o.y) * eco.ASSUMPTIONS["detour_factor"]
                u = w * math.exp(-dist / beta)
                row.append(u)
                denom += u
            if denom <= 0:
                continue
            for (i, b), u in zip(dests, row):
                t = trips * u / denom
                if t > 0.02:
                    zk = zone_key(b.x, b.y)
                    zone = self.zones.get(zk)
                    if zone is None or not zone.node:
                        continue
                    od.append((o, zone, t))
                    self.od_summary[(purpose, zk)] += t
                    self.business_trips[i] += t
        return od

    def _assign(self, purpose: str, od, target: dict[int, float], noise=None) -> None:
        if not hasattr(self, "camino_medio"):
            self.camino_medio = defaultdict(list)
        by_dest: dict[tuple[float, float], list] = defaultdict(list)
        for o, d, t in od:
            by_dest[d.node].append((o, t, d.key))
        for node, pairs in by_dest.items():
            if sum(t for _, t, _ in pairs) < 5:
                continue
            dist, prev_node, prev_seg = self.graph.dijkstra(node, noise)
            for o, t, destino in pairs:
                if o.node not in dist:
                    continue
                camino = self.graph.path_segments(prev_node, prev_seg, o.node)
                for seg_idx in camino:
                    target[seg_idx] += t
                self.camino_medio[destino].append((t, len(camino)))

    def _business_visits(self) -> None:
        for i, b in enumerate(self.businesses):
            # de cada viaje solo cuenta la ida: la vuelta a casa no es otra visita
            b.visits = self.business_trips.get(i, 0.0) * datos.IDA
            b.revenue = b.visits * self.gasto_visita.get(b.sector, 0.0)
        daily = defaultdict(float)
        for values in self.seg_flow.values():
            for seg, v in values.items():
                daily[seg] += v
        self.seg_daily = daily
        for b in self.businesses:
            seg = b.tags.get("_seg")
            if seg is not None:
                b.passing = daily.get(seg, 0.0)

    def ventas_ano(self, b: eco.Business) -> float:
        return b.revenue * self.dias_ano.get(b.category, 0.0)

    def calibra_ventas(self, sabado: "City", domingo: "City") -> None:
        """Gasto por visita de cada sector para que un local medio venda lo que dice el INE.

        El reparto entre locales lo ponen las visitas del modelo; el total, la estadística.
        """
        del_ano: dict[str, float] = defaultdict(float)
        por_cat: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
        cuantos: dict[str, int] = defaultdict(int)
        for b, s, d in zip(self.businesses, sabado.businesses, domingo.businesses):
            if not b.sector:
                continue
            visitas = LABORABLES * b.visits + SABADOS * s.visits + FESTIVOS * d.visits
            del_ano[b.sector] += visitas
            cuantos[b.sector] += 1
            por_cat[b.category][0] += visitas
            por_cat[b.category][1] += b.visits
        self.gasto_visita = {k: round(sectores.VENTAS[k] * min(cuantos[k], sectores.mercado(k, cuantos[k])) / v, 3) for k, v in del_ano.items() if v}
        self.dias_ano = {k: round(a / b, 1) for k, (a, b) in por_cat.items() if b}
        for b in self.businesses:
            b.revenue = b.visits * self.gasto_visita.get(b.sector, 0.0)

    # -------------------------------------------------------------- outputs
    def hourly(self, purpose_flows: dict[str, dict[int, float]] | None = None) -> list[list[float]]:
        purpose_flows = purpose_flows if purpose_flows is not None else self.seg_flow
        out = []
        n = len(self.segments)
        for h in range(24):
            row = [0.0] * n
            for purpose, values in purpose_flows.items():
                share = eco.HOURLY.get(purpose, [0.0] * 24)[h] / 100.0
                if share <= 0:
                    continue
                for seg, v in values.items():
                    row[seg] += v * share
            out.append(row)
        return out

    def street_table(self) -> list[dict]:
        agg = defaultdict(lambda: {"flow": 0.0, "length": 0.0, "segs": 0, "businesses": 0})
        for idx, seg in enumerate(self.segments):
            name = seg["name"] or "(sin nombre)"
            a = agg[name]
            a["flow"] += self.seg_daily.get(idx, 0.0) * seg["length"]
            a["length"] += seg["length"]
            a["segs"] += 1
        for b in self.businesses:
            if b.street:
                agg[b.street]["businesses"] += 1
        rows = []
        for name, a in agg.items():
            footfall = a["flow"] / a["length"] if a["length"] else 0.0
            klass = ("centro" if footfall > 6000 else "eje" if footfall > 2500
                     else "barrio" if footfall > 800 else "periferia")
            rows.append({
                "name": name,
                "footfall": footfall,
                "length_m": a["length"],
                "segments": a["segs"],
                "businesses": a["businesses"],
                "class": klass,
            })
        rows.sort(key=lambda r: -r["footfall"])
        return rows


def kmeans_profiles(hourly: list[list[float]], k: int = 8, iters: int = 25):
    """Cluster segment hourly shapes into k normalised profiles (pure Python)."""
    n = len(hourly[0])
    series = []
    for idx in range(n):
        vals = [hourly[h][idx] for h in range(24)]
        total = sum(vals)
        if total < 5:
            continue
        series.append((idx, [v / total for v in vals], total))
    if not series:
        return [], {}
    series.sort(key=lambda s: -s[2])
    centers = [list(s[1]) for s in series[:k]]
    while len(centers) < k:
        centers.append([1 / 24] * 24)
    assign = {}
    for _ in range(iters):
        buckets = [[0.0] * 24 for _ in range(k)]
        counts = [0] * k
        assign = {}
        for idx, vec, _w in series:
            best, best_d = 0, 1e18
            for ci, c in enumerate(centers):
                d = sum((vec[i] - c[i]) ** 2 for i in range(24))
                if d < best_d:
                    best_d, best = d, ci
            assign[idx] = best
            counts[best] += 1
            for i in range(24):
                buckets[best][i] += vec[i]
        for ci in range(k):
            if counts[ci]:
                centers[ci] = [v / counts[ci] for v in buckets[ci]]
    return centers, assign


def build(raw_path: str) -> City:
    city = City(raw_path)
    city.run()
    return city
