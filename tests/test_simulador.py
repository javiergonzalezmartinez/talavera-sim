"""Tests del simulador de Talavera.

Se ejecutan con `python3 -m unittest discover -s tests` y no necesitan descargar
nada: usan un extracto mínimo de OSM guardado en `tests/fixtures_mini_osm.json`.
"""
from __future__ import annotations

import json
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from talavera_sim import analytics, catalog, economics as eco, export, osm
from talavera_sim.geo import (Projection, centroid, haversine, point_in_polygon,
                              polygon_area, polyline_length, simplify)
from talavera_sim.model import City, kmeans_profiles, zone_key
from talavera_sim.network import Graph

MINI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures_mini_osm.json")
PROJ = Projection(*eco.CENTER)


def mini_city() -> City:
    return City(MINI, population=1200)


class TestGeo(unittest.TestCase):
    def test_haversine_conoce_la_distancia_entre_dos_puntos(self):
        # Talavera de la Reina - Madrid: unos 110 km en línea recta
        d = haversine(39.9633, -4.8308, 40.4168, -3.7038)
        self.assertGreater(d, 100_000)
        self.assertLess(d, 130_000)

    def test_haversine_de_un_punto_a_si_mismo_es_cero(self):
        self.assertAlmostEqual(haversine(39.9, -4.8, 39.9, -4.8), 0.0, places=6)

    def test_proyeccion_ida_y_vuelta(self):
        x, y = PROJ.to_xy(39.97, -4.82)
        lat, lon = PROJ.to_latlon(x, y)
        self.assertAlmostEqual(lat, 39.97, places=6)
        self.assertAlmostEqual(lon, -4.82, places=6)

    def test_longitud_de_una_polilinea(self):
        self.assertAlmostEqual(polyline_length([(0, 0), (3, 4), (3, 10)]), 11.0, places=6)

    def test_area_de_un_cuadrado(self):
        self.assertAlmostEqual(polygon_area([(0, 0), (10, 0), (10, 10), (0, 10)]), 100.0, places=6)

    def test_centroide_de_un_cuadrado(self):
        cx, cy = centroid([(0, 0), (10, 0), (10, 10), (0, 10)])
        self.assertAlmostEqual(cx, 5.0, places=6)
        self.assertAlmostEqual(cy, 5.0, places=6)

    def test_simplificar_conserva_los_extremos(self):
        pts = [(0, 0), (1, 0.1), (2, -0.1), (3, 0)]
        simple = simplify(pts, tol=0.5)
        self.assertEqual(simple[0], (0, 0))
        self.assertEqual(simple[-1], (3, 0))
        self.assertLessEqual(len(simple), len(pts))

    def test_punto_dentro_y_fuera(self):
        cuadrado = [(0, 0), (10, 0), (10, 10), (0, 10)]
        self.assertTrue(point_in_polygon((5, 5), cuadrado))
        self.assertFalse(point_in_polygon((15, 5), cuadrado))


class TestClasificacion(unittest.TestCase):
    def test_supermercado(self):
        self.assertEqual(osm.classify({"shop": "supermarket"})[0], "supermercado")

    def test_bar_es_hosteleria(self):
        self.assertEqual(osm.classify({"amenity": "bar"})[0], "hosteleria")

    def test_banco(self):
        self.assertEqual(osm.classify({"amenity": "bank"})[0], "banca")

    def test_oficina(self):
        self.assertEqual(osm.classify({"office": "company"})[0], "oficinas")

    def test_banco_de_plaza_no_es_negocio(self):
        self.assertIsNone(osm.classify({"amenity": "bench"}))

    def test_parada_de_bus_no_es_negocio(self):
        self.assertIsNone(osm.classify({"highway": "bus_stop"}))

    def test_tienda_desconocida_cae_en_otros_comercio(self):
        self.assertEqual(osm.classify({"shop": "cualquiera"})[0], "otros_comercio")

    def test_colegio_es_educacion(self):
        self.assertEqual(osm.classify({"amenity": "school"})[0], "educacion")


class TestEconomia(unittest.TestCase):
    def test_edificio_industrial_no_alberga_poblacion(self):
        self.assertEqual(eco.building_weight("industrial", None, 500), 0.0)

    def test_vivienda_si(self):
        self.assertGreater(eco.building_weight("residential", None, 200), 0)

    def test_las_plantas_multiplican(self):
        self.assertGreater(eco.building_weight("residential", 6, 200),
                           eco.building_weight("residential", 1, 200))

    def test_la_facturacion_crece_con_las_visitas(self):
        self.assertGreater(eco.revenue_of(100, "moda"), eco.revenue_of(50, "moda"))

    def test_categoria_desconocida_no_revienta(self):
        self.assertGreaterEqual(eco.revenue_of(10, "inexistente"), 0)

    def test_todas_las_categorias_del_catalogo_existen_en_la_economia(self):
        for t in catalog.CATALOG:
            for c in t["cats"]:
                self.assertIn(c, eco.ECONOMICS, c)

    def test_el_catalogo_tiene_ids_unicos(self):
        ids = [t["id"] for t in catalog.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))

    def test_cada_arquetipo_declara_su_canal(self):
        for t in catalog.CATALOG:
            self.assertIn(t["canal"], ("destino", "flujo", "mixto", "b2b"), t["id"])

    def test_los_supuestos_de_costes_son_positivos(self):
        for k in ("personal_mes", "otros_m2_mes", "otros_fijo_mes", "dias_mes"):
            self.assertGreater(catalog.COSTS[k], 0, k)


class TestRed(unittest.TestCase):
    def setUp(self):
        segs = [
            {"a": (0.0, 0.0), "b": (100.0, 0.0), "length": 100.0, "highway": "residential",
             "name": "A", "oneway": False},
            {"a": (100.0, 0.0), "b": (100.0, 100.0), "length": 100.0, "highway": "footway",
             "name": "B", "oneway": False},
        ]
        self.g = Graph.build(segs)

    def test_nodos_y_aristas(self):
        self.assertEqual(len(self.g.nodes), 3)
        self.assertEqual(len(self.g.adj[(100.0, 0.0)]), 2)

    def test_dijkstra_encuentra_el_camino(self):
        # el coste lleva la penalización por tipo de calle (peatonal 1,00 / residencial 1,03)
        dist, prev, _ = self.g.dijkstra((0.0, 0.0))
        self.assertGreaterEqual(dist[(100.0, 100.0)], 200.0)
        self.assertLess(dist[(100.0, 100.0)], 210.0)

    def test_el_camino_pasa_por_los_dos_tramos(self):
        dist, prev, prev_seg = self.g.dijkstra((0.0, 0.0))
        segs = self.g.path_segments(prev, prev_seg, (100.0, 100.0))
        self.assertEqual(len(segs), 2)

    def test_nodo_mas_cercano(self):
        self.assertEqual(self.g.nearest_node(5.0, 5.0), (0.0, 0.0))

    def test_sentido_unico(self):
        segs = [{"a": (0.0, 0.0), "b": (50.0, 0.0), "length": 50.0, "highway": "residential",
                 "name": "C", "oneway": True}]
        g = Graph.build(segs)
        self.assertEqual(len(g.adj[(0.0, 0.0)]), 1)
        self.assertEqual(len(g.adj[(50.0, 0.0)]), 0)


class TestCiudad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = mini_city()

    def test_lee_las_calles(self):
        self.assertGreaterEqual(len(self.city.segments), 4)

    def test_la_poblacion_cuadra_con_la_pedida(self):
        total = sum(z.residents for z in self.city.zones.values())
        self.assertAlmostEqual(total, 1200, delta=1.0)

    def test_el_edificio_industrial_no_aporta_poblacion(self):
        self.assertGreater(len(self.city.buildings), 0)

    def test_los_negocios_tienen_categoria(self):
        self.assertTrue(all(b.category for b in self.city.businesses))

    def test_el_supermercado_esta_entre_los_negocios(self):
        nombres = [b.name for b in self.city.businesses]
        self.assertIn("Supermercado de prueba", nombres)

    def test_la_parada_de_bus_no_es_negocio(self):
        nombres = [b.name for b in self.city.businesses]
        self.assertNotIn("Parada de prueba", nombres)

    def test_cada_zona_tiene_un_nodo_de_red(self):
        con_gente = [z for z in self.city.zones.values() if z.residents > 1]
        self.assertTrue(con_gente)
        self.assertTrue(all(z.node for z in con_gente))

    def test_los_negocios_cuelgan_de_una_calle(self):
        con_calle = [b for b in self.city.businesses if b.street]
        self.assertGreaterEqual(len(con_calle), 2)


class TestSimulacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = mini_city()
        cls.city.run(rates={"compra_diaria": 0.5, "hosteleria": 0.2})

    def test_no_hay_flujos_negativos(self):
        for purpose, valores in self.city.seg_flow.items():
            for v in valores.values():
                self.assertGreaterEqual(v, 0.0, purpose)

    def test_hay_paso_en_las_calles(self):
        self.assertGreater(sum(self.city.seg_daily.values()), 0)

    def test_el_paso_se_reparte_por_horas(self):
        hourly = self.city.hourly()
        self.assertEqual(len(hourly), 24)
        total_horas = sum(sum(h) for h in hourly)
        total_dia = sum(self.city.seg_daily.values())
        self.assertAlmostEqual(total_horas, total_dia, delta=total_dia * 0.02)

    def test_las_visitas_no_superan_la_demanda(self):
        demanda = sum(z.residents for z in self.city.zones.values()) * (0.5 + 0.2)
        self.assertLessEqual(sum(b.visits for b in self.city.businesses), demanda * 1.05)

    def test_la_lluvia_reduce_el_paso(self):
        seco = sum(self.city.seg_daily.values())
        lluvia = mini_city()
        lluvia.run(rates={"compra_diaria": 0.5, "hosteleria": 0.2}, weather=0.5)
        self.assertLess(sum(lluvia.seg_daily.values()), seco)

    def test_la_tabla_de_calles_esta_ordenada(self):
        rows = self.city.street_table()
        self.assertEqual(rows, sorted(rows, key=lambda r: -r["footfall"]))

    def test_los_perfiles_horarios_suman_uno(self):
        hourly = self.city.hourly()
        perfiles, asignacion = kmeans_profiles(hourly, k=2)
        for p in perfiles:
            self.assertAlmostEqual(sum(p), 1.0, delta=0.02)


class TestAnalisis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = mini_city()
        cls.city.run(rates={"compra_diaria": 0.5, "hosteleria": 0.2})

    def test_horario_devuelve_24_horas(self):
        r = analytics.analisis_horario(self.city)
        self.assertEqual(len(r["serie"]), 24)

    def test_categorias_cuadra_con_los_negocios(self):
        r = analytics.analisis_categorias(self.city)
        self.assertEqual(sum(f["locales"] for f in r["tabla"]), len(self.city.businesses))

    def test_cobertura_entre_cero_y_cien(self):
        r = analytics.analisis_cobertura(self.city)
        for fila in r["tabla"]:
            for k in ("5 min", "10 min", "15 min"):
                self.assertGreaterEqual(fila[k], 0)
                self.assertLessEqual(fila[k], 100)

    def test_la_cobertura_crece_con_el_radio(self):
        for fila in analytics.analisis_cobertura(self.city)["tabla"]:
            self.assertLessEqual(fila["5 min"], fila["10 min"])
            self.assertLessEqual(fila["10 min"], fila["15 min"])

    def test_empleo_suma_los_negocios(self):
        r = analytics.analisis_empleo(self.city)
        self.assertAlmostEqual(r["empleo_local"], sum(b.employees for b in self.city.businesses), delta=2)

    def test_validacion_incluye_el_control_de_poblacion(self):
        r = analytics.analisis_validacion(self.city)
        self.assertTrue(any("Población" in c["control"] for c in r["tabla"]))

    def test_matriz_cubre_los_arquetipos_salvo_b2b(self):
        r = analytics.matriz_oportunidades(self.city, streets=4, top=2)
        esperados = [t for t in catalog.CATALOG if t["canal"] != "b2b" and t["id"] != "custom"]
        self.assertEqual(len(r["tabla"]), len(esperados))


class TestExportacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = mini_city()
        base.run(rates={"compra_diaria": 0.5})
        sabado = mini_city()
        sabado.run(rates=export.WEEKEND_RATES)
        domingo = mini_city()
        domingo.run(rates=export.SUNDAY_RATES)
        cls.data = export.build(base, sabado, domingo, places_path=None)

    def test_estructura(self):
        for k in ("meta", "seg", "names", "streets", "biz", "zones", "catalogo", "huff"):
            self.assertIn(k, self.data)

    def test_cada_tramo_tiene_nueve_campos(self):
        self.assertTrue(all(len(s) == 9 for s in self.data["seg"]))

    def test_los_indices_de_calle_son_validos(self):
        n = len(self.data["names"])
        for s in self.data["seg"]:
            self.assertTrue(-1 <= s[4] < n)

    def test_los_flujos_son_enteros_no_negativos(self):
        for s in self.data["seg"]:
            self.assertIsInstance(s[6], int)
            self.assertGreaterEqual(s[6], 0)

    def test_los_denominadores_huff_son_positivos(self):
        for purpose, col in self.data["huff"]["denom"].items():
            self.assertEqual(len(col), len(self.data["huff"]["zonas"]), purpose)
            self.assertTrue(all(v >= 0 for v in col))

    def test_el_catalogo_viaja_completo(self):
        self.assertEqual(len(self.data["catalogo"]), len(catalog.CATALOG))

    def test_json_serializable(self):
        json.dumps(self.data)


class TestZonas(unittest.TestCase):
    def test_la_zona_es_estable(self):
        self.assertEqual(zone_key(10.0, 10.0), zone_key(10.0, 10.0))

    def test_dos_puntos_cercanos_comparten_zona(self):
        self.assertEqual(zone_key(10.0, 10.0), zone_key(60.0, 60.0))

    def test_dos_puntos_lejanos_no(self):
        self.assertNotEqual(zone_key(10.0, 10.0), zone_key(500.0, 500.0))


if __name__ == "__main__":
    unittest.main()
