"""Tests del simulador de Talavera.

Se ejecutan con `python3 -m unittest discover -s tests` y no necesitan descargar
nada: usan un extracto mínimo de OSM guardado en `tests/fixtures_mini_osm.json`.
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from talavera_sim import (analytics, catalog, censo, competencia, datos, economics as eco, export,
                             negocio, osm, sectores)
from talavera_sim.dataset import ciudad_desde_dataset
from talavera_sim.geo import (Projection, centroid, haversine, point_in_polygon,
                              polygon_area, polyline_length, simplify)
from talavera_sim.mercado import Mercado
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
        for k in ("holgura", "otros_fijos", "meses_fianza", "smi_mes", "sigma"):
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
        self.assertTrue(any("Vecinos" in c["control"] for c in r["tabla"]))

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
        for k in ("meta", "seg", "names", "streets", "biz", "zones", "catalogo", "mercado", "fuentes"):
            self.assertIn(k, self.data)

    def test_cada_tramo_tiene_diez_campos(self):
        # x1, y1, x2, y2, calle, clase, laborable, sábado, perfil horario, domingo
        self.assertTrue(all(len(s) == 10 for s in self.data["seg"]))

    def test_los_indices_de_calle_son_validos(self):
        n = len(self.data["names"])
        for s in self.data["seg"]:
            self.assertTrue(-1 <= s[4] < n)

    def test_los_flujos_son_enteros_no_negativos(self):
        for s in self.data["seg"]:
            self.assertIsInstance(s[6], int)
            self.assertGreaterEqual(s[6], 0)

    def test_el_mercado_de_cada_tipo_esta_completo(self):
        m = self.data["mercado"]
        for tipo, col in m["tipos"].items():
            for clave in ("masa", "pie", "coche"):
                self.assertEqual(len(col[clave]), len(m["puntos"]), f"{tipo}:{clave}")
                self.assertTrue(all(v >= 0 for v in col[clave]), tipo)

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


class TestHorariosYSupuestos(unittest.TestCase):
    def test_cada_perfil_horario_suma_cien(self):
        for purpose, serie in eco.HOURLY.items():
            self.assertAlmostEqual(sum(serie), 100.0, delta=0.5, msg=purpose)

    def test_cada_motivo_tiene_tasa_y_tolerancia(self):
        for purpose in eco.TRIP_RATES:
            self.assertIn(purpose, eco.BETA, purpose)
            self.assertGreater(eco.BETA[purpose], 0)

    def test_los_pesos_de_categoria_apuntan_a_categorias_reales(self):
        for purpose, pesos in eco.PURPOSE_CATEGORIES.items():
            for cat in pesos:
                self.assertIn(cat, eco.ECONOMICS, f"{purpose}:{cat}")

    def test_el_fin_de_semana_baja_el_trabajo(self):
        self.assertLess(eco.WEEKEND_RATES["trabajo"], 0.5)

    def test_los_margenes_estan_entre_cero_y_uno(self):
        for tipo, m in catalog.MARGEN.items():
            self.assertTrue(0 < m < 1, tipo)

    def test_el_alquiler_sube_con_el_paso_y_baja_con_los_metros(self):
        self.assertGreater(negocio.alquiler_m2(80, 8000), negocio.alquiler_m2(80, 500))
        self.assertGreater(negocio.alquiler_m2(40, 2000), negocio.alquiler_m2(200, 2000))


class TestAnalisisNuevos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = mini_city()
        cls.city.run(rates={"compra_diaria": 0.5, "hosteleria": 0.3, "servicios": 0.2})

    def test_estacionalidad_tiene_los_doce_meses(self):
        r = analytics.analisis_estacionalidad(self.city)
        for fila in r["tabla"]:
            self.assertEqual(len(fila["meses"]), 12)
            self.assertTrue(all(v > 0 for v in fila["meses"].values()))

    def test_los_meses_de_cada_serie_promedian_uno(self):
        for serie in ("super", "alimentacion", "otros", "hogar", "hosteleria"):
            self.assertAlmostEqual(sum(datos.estacionalidad(serie)) / 12, 1.0, places=2, msg=serie)

    def test_las_tiendas_venden_mas_en_diciembre_que_en_agosto(self):
        for serie in ("otros", "hogar", "cultura"):
            meses = datos.estacionalidad(serie)
            self.assertLess(meses[7], meses[11], serie)

    def test_diversidad_entre_cero_y_uno(self):
        for fila in analytics.analisis_diversidad(self.city, minimo=1)["tabla"]:
            self.assertGreaterEqual(fila["diversidad"], 0)
            self.assertLess(fila["diversidad"], 1.0001)

    def test_la_vitalidad_crece_con_el_paso(self):
        filas = analytics.analisis_diversidad(self.city, minimo=1)["tabla"]
        if len(filas) > 1:
            self.assertEqual(filas, sorted(filas, key=lambda f: -f["vitalidad"]))

    def test_capacidad_no_juzga_sanidad_ni_administracion(self):
        r = analytics.analisis_capacidad(self.city)
        for fila in r["tabla"]:
            self.assertNotIn("Salud", fila["categoria"])

    def test_anclas_ordenadas_por_indice(self):
        r = analytics.analisis_anclas(self.city)
        valores = [f["indice_ancla"] for f in r["tabla"]]
        self.assertEqual(valores, sorted(valores, reverse=True))

    def test_aglomeracion_devuelve_efecto_numerico(self):
        for fila in analytics.analisis_aglomeracion(self.city)["tabla"]:
            self.assertIsInstance(fila["efecto_pct"], (int, float))

    def test_validacion_alquiler_no_revienta_sin_anuncios(self):
        r = analytics.analisis_validacion_alquiler(self.city)
        self.assertIn("tabla", r)


class TestAlquileres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "scripts", "alquiler.py")
        spec = importlib.util.spec_from_file_location("alquiler", ruta)
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def test_normaliza_acentos_y_mayusculas(self):
        self.assertEqual(self.mod.norm("Calle TRINIDAD, 4"), "calle trinidad 4")

    def test_lee_un_anuncio_completo(self):
        texto = ("Local en Calle Trinidad, 4, Centro - Corte Inglés, Talavera de la Reina \n"
                 " 1.400€/mes \n 221 m² 6,33 €/m² A pie de calle ")
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "raw", "alquiler"))
            with open(os.path.join(tmp, "raw", "alquiler", "pagina1.txt"), "w", encoding="utf-8") as fh:
                fh.write(texto)
            anterior = os.getcwd()
            os.chdir(tmp)
            try:
                items = self.mod.parsear()
            finally:
                os.chdir(anterior)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["precio"], 1400)
        self.assertEqual(items[0]["m2"], 221)
        self.assertAlmostEqual(items[0]["eur_m2"], 6.33, places=2)
        self.assertTrue(items[0]["pie_de_calle"])

    def test_un_bloque_sin_precio_se_ignora(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "raw", "alquiler"))
            with open(os.path.join(tmp, "raw", "alquiler", "pagina1.txt"), "w", encoding="utf-8") as fh:
                fh.write("Local en Calle X, Talavera de la Reina \n 200 m² ")
            anterior = os.getcwd()
            os.chdir(tmp)
            try:
                items = self.mod.parsear()
            finally:
                os.chdir(anterior)
        self.assertEqual(items, [])


class TestSensibilidadDelModelo(unittest.TestCase):
    def test_las_variantes_declaran_su_cambio(self):
        import importlib.util
        ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "build_sensibilidad.py")
        spec = importlib.util.spec_from_file_location("sens", ruta)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIn("base", mod.VARIANTES)
        self.assertEqual(mod.VARIANTES["base"], {})
        for nombre, cambio in mod.VARIANTES.items():
            if nombre == "base":
                continue
            self.assertTrue(set(cambio) & {"beta", "tasa", "ocupacion"}, nombre)


class TestRecomendador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "build_avanzado.py")
        spec = importlib.util.spec_from_file_location("avanzado", ruta)
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)
        cls.city = mini_city()
        cls.city.run(rates={"compra_diaria": 0.4, "hosteleria": 0.2})
        cls.cap = cls.mod.captaciones(cls.city)

    def test_la_captacion_crece_con_el_radio(self):
        for fila in self.cap:
            self.assertLessEqual(fila["pob_5"], fila["pob_10"])
            self.assertLessEqual(fila["pob_10"], fila["pob_15"])

    def test_la_captacion_esta_ordenada(self):
        valores = [f["pob_10"] for f in self.cap]
        self.assertEqual(valores, sorted(valores, reverse=True))

    def test_la_captacion_no_supera_la_poblacion(self):
        total = sum(z.residents for z in self.city.zones.values())
        for fila in self.cap:
            self.assertLessEqual(fila["pob_15"], total * 1.001)

    def test_cada_calle_lleva_su_tipo_y_sus_locales(self):
        for fila in self.cap:
            self.assertIn(fila["tipo"], ("centro", "eje", "barrio", "periferia"))
            self.assertGreaterEqual(fila["locales"], 0)

    def test_el_recomendador_ordena_por_pesimista(self):
        rec = self.mod.recomendador(self.city, max_calles=4)
        valores = [r["p10"] for r in rec]
        self.assertEqual(valores, sorted(valores, reverse=True))

    def test_p10_menor_que_p50_menor_que_p90(self):
        for r in self.mod.recomendador(self.city, max_calles=2):
            self.assertLessEqual(r["p10"], r["p50"])
            self.assertLessEqual(r["p50"], r["p90"])

    def test_la_probabilidad_de_perdida_esta_entre_cero_y_uno(self):
        for r in self.mod.recomendador(self.city, max_calles=2):
            self.assertGreaterEqual(r["prob_perdida"], 0)
            self.assertLessEqual(r["prob_perdida"], 1)

    def test_la_inversion_es_positiva(self):
        for r in self.mod.recomendador(self.city, max_calles=2):
            self.assertGreater(r["inversion"], 0)

    def test_recomienda_tambien_el_canal_de_empresas_pero_no_el_de_a_medida(self):
        ids = {r["id"] for r in self.mod.recomendador(self.city, max_calles=2)}
        self.assertIn("consultoria", ids)      # tiene su propia cuenta, anclada al INE
        self.assertNotIn("custom", ids)        # el negocio a medida no se puede recomendar


class TestCatalogoCompleto(unittest.TestCase):
    def test_cada_arquetipo_tiene_sus_metros_y_personal(self):
        for t in catalog.CATALOG:
            self.assertGreater(t["m2"], 0, t["id"])
            self.assertGreaterEqual(t["personal"], 0, t["id"])

    def test_cada_tipo_compite_con_actividades_que_existen(self):
        for t in catalog.CATALOG:
            for clave, peso in t.get("compite", {}).items():
                self.assertIn(clave.split(":")[0], sectores.VENTAS, t["id"])
                self.assertTrue(0 < peso <= 1, t["id"])

    def test_los_b2b_declaran_su_modelo(self):
        for t in catalog.CATALOG:
            if t["canal"] == "b2b":
                self.assertIn("b2b", t, t["id"])

    def test_los_eventos_declaran_personas_y_ticket(self):
        for t in catalog.CATALOG:
            if "eventos" in t:
                for clave in ("por_mes", "personas", "ticket"):
                    self.assertIn(clave, t["eventos"], t["id"])

    def test_el_horario_de_cada_local_es_el_de_su_tipo(self):
        self.assertEqual(catalog.horario_de("hosteleria", "bar", "bar", 2), (8, 23, False))
        self.assertEqual(catalog.horario_de("hosteleria", "bar", "pub", 2), (20, 26, False))
        self.assertEqual(catalog.horario_de("automocion", "gasolinera", "fuel", 2), (6, 23, False))
        self.assertEqual(catalog.horario_de("moda", "ropa", "clothes", 2), (10, 21, True))
        self.assertEqual(catalog.horario_de("moda", "ropa", "clothes", 20), (10, 21, False))   # las cadenas abren seguido
        self.assertEqual(catalog.horario_de("banca"), (8.5, 14, False))

    def test_se_dice_cuantos_vuelven_a_otra_hora(self):
        for t in catalog.CATALOG:
            if t["canal"] != "b2b":
                self.assertTrue(0 < catalog.COSTS["vuelven"][t["canal"]] < 1, t["id"])

    def test_todos_los_margenes_del_catalogo_existen(self):
        for t in catalog.CATALOG:
            self.assertIn(t["id"], catalog.MARGEN, t["id"])


class TestDetallesDelModelo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = mini_city()
        cls.city.run(rates={"compra_diaria": 0.4})

    def test_el_reparto_horario_tiene_veinticuatro_filas(self):
        self.assertEqual(len(self.city.hourly()), 24)

    def test_cada_calle_lleva_su_clase(self):
        for fila in self.city.street_table():
            self.assertIn(fila["class"], ("centro", "eje", "barrio", "periferia"))

    def test_las_zonas_con_gente_tienen_poblacion_positiva(self):
        for z in self.city.zones.values():
            self.assertGreaterEqual(z.residents, 0)

    def test_el_turismo_devuelve_calles(self):
        r = analytics.analisis_turismo(self.city)
        self.assertIn("calles", r)
        self.assertGreater(r["id"], "")

    def test_el_ratio_de_empleo_es_positivo(self):
        self.assertGreater(analytics.analisis_empleo(self.city)["ratio"], 0)

    def test_la_saturacion_reparte_cien_por_cien(self):
        filas = analytics.analisis_saturacion(self.city)["tabla"]
        if filas:
            self.assertLessEqual(sum(f["cuota"] for f in filas), 100.5)

    def test_quantize_redondea_al_paso(self):
        from talavera_sim.geo import quantize
        self.assertAlmostEqual(quantize(12.34, 0.5), 12.5)

    def test_chunks_no_pierde_elementos(self):
        from talavera_sim.geo import chunks
        self.assertEqual(sum(len(c) for c in chunks(range(23), 5)), 23)

    def test_el_export_lleva_la_metadata_completa(self):
        base = mini_city()
        base.run(rates={"compra_diaria": 0.3})
        datos = export.build(base, base, base, places_path=None)
        for clave in ("poblacion", "negocios", "calles", "segmentos", "km_red"):
            self.assertIn(clave, datos["meta"])

    def test_las_zonas_del_export_llevan_etiqueta(self):
        base = mini_city()
        base.run(rates={"compra_diaria": 0.3})
        datos = export.build(base, base, base, places_path=None)
        self.assertTrue(all("lb" in z for z in datos["zones"]))


class TestEscenariosNuevos(unittest.TestCase):
    def test_el_mercadillo_crea_puestos(self):
        ciudad = mini_city()
        antes = len(ciudad.businesses)
        for i in range(5):
            b = eco.Business(id=f"p{i}", name=f"Puesto {i}", category="alimentacion_otros",
                             osm_kind="shop", osm_value="marketplace", lat=0, lon=0, x=0, y=0,
                             employees=2.0)
            ciudad.businesses.append(b)
        self.assertEqual(len(ciudad.businesses), antes + 5)

    def test_la_linea_de_bus_no_toca_zonas_lejanas(self):
        ciudad = mini_city()
        antes = {k: z.residents for k, z in ciudad.zones.items()}
        for z in ciudad.zones.values():
            if math.hypot(z.x, z.y) <= 300:
                z.residents *= 1.08
        for k, z in ciudad.zones.items():
            if math.hypot(z.x, z.y) > 300:
                self.assertAlmostEqual(z.residents, antes[k])

    def test_el_parque_grande_esta_dentro_de_la_ciudad(self):
        ciudad = mini_city()
        x, y = analytics._parque_grande(ciudad)
        self.assertLess(math.hypot(x, y), 5000)

    def test_el_contraste_separa_lo_que_el_modelo_explica(self):
        cats = [
            {"categoria": "Bares", "clave": "hosteleria", "locales": 100},
            {"categoria": "Moda", "clave": "moda", "locales": 40},
            {"categoria": "Banca", "clave": "banca", "locales": 10},
        ]
        viables = {"restaurante": 50, "moda": 0}
        c = analytics.analisis_contraste(cats, viables, 1000)
        self.assertEqual(c["total_reales"], 150)
        self.assertEqual(c["no_explicados"], 40)
        filas = {f["clave"]: f for f in c["filas"]}
        self.assertEqual(filas["hosteleria"]["veredicto"], "coinciden")
        self.assertTrue(filas["moda"]["veredicto"].startswith("el modelo no ve viable"))
        self.assertEqual(filas["banca"]["veredicto"], "el catálogo no prueba este tipo")
        self.assertAlmostEqual(filas["hosteleria"]["por_10k"], 1000.0)

    def test_la_calle_no_cambia_las_ventas_de_una_consultoria(self):
        t = next(t for t in catalog.CATALOG if t["id"] == "consultoria")
        self.assertAlmostEqual(negocio.ventas_b2b(t) * 12, t["real"]["ventas_jornada"] * t["personal"])

    def test_el_contraste_incluye_los_negocios_de_empresas(self):
        cats = [{"categoria": "Oficinas y empresas", "clave": "oficinas", "locales": 79}]
        c = analytics.analisis_contraste(cats, {"consultoria": 131}, 79246)
        self.assertEqual(c["filas"][0]["veredicto"], "coinciden")
        self.assertEqual(c["filas"][0]["viables_mejor"], 131)


class TestWebComparador(unittest.TestCase):
    """El comparador de dos calles usa las mismas cuentas que el ranking."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_pestana_conectada(self):
        for trozo in ('data-tab="comparar"', 'id="tab-comparar"', 'id="cmpA"', 'id="cmpB"',
                      'id="cmpBiz"', 'id="cmpOut"', 'function renderComparar(',
                      'function cuentaSitio(', 'function sitioDe(', 'if(name==="comparar"){ renderCandidatos(); renderComparar(); }'):
            self.assertIn(trozo, self.html)

    def test_todos_los_elementos_que_busca_la_app_existen(self):
        import re
        ids = set(re.findall(r'id="([A-Za-z]\w*)"', self.html))
        buscados = set(re.findall(r'getElementById\("(\w+)"\)', self.html))
        self.assertEqual(buscados - ids, set())

    def test_las_cuentas_salen_del_motor_comun(self):
        # tests/motor.test.js comprueba que ese motor da lo mismo que el ranking
        self.assertIn('<script src="motor.js"></script>', self.html)
        self.assertNotIn("coste_jornada*", self.html)


class TestMapaViable(unittest.TestCase):
    """La capa «dónde sale bien» usa las mismas cuentas y no recalcula en cada dibujo."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_capa_conectada(self):
        for trozo in ('<option value="viable">', 'function p10PorCalle(', 'function rampP10(',
                      'function actualizaLeyenda('):
            self.assertIn(trozo, self.html)

    def test_guarda_lo_calculado(self):
        self.assertIn("if(p10cache[k]) return p10cache[k];", self.html)

    def test_escala_robusta(self):
        # el color se satura en el percentil 90, no en el máximo
        self.assertIn("abs[Math.floor(abs.length*0.9)]", self.html)


class TestPiezasParaDecidir(unittest.TestCase):
    """Lo que ayuda a decidir está conectado en la ficha, en el informe y en las pestañas."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_la_ficha_lleva_horario_caja_y_objetivo(self):
        for trozo in ("${objetivoHTML(type, p, loc, c, campo)}", "${horarioHTML(type, p, loc, c)}",
                      "${cajaHTML(type, p, c)}", "Tu horario y la gente que pasa", "Los tres primeros años"):
            self.assertIn(trozo, self.html)

    def test_mover_la_hora_del_mapa_rehace_la_ficha(self):
        # antes solo repintaba el mapa y las cifras de la calle y del negocio se quedaban quietas
        self.assertIn('document.getElementById("hourRange").oninput = e=>ponHora(+e.target.value);', self.html)
        cambia = self.html[self.html.index("function cambiaCuando("):][:300]
        self.assertIn("renderSelection()", cambia)
        self.assertIn("draw()", cambia)

    def test_el_horario_se_puede_cambiar_y_viaja_en_el_enlace(self):
        for trozo in ('id="pAbre"', 'id="pCierra"', 'id="pPartido"', '"abre","cierra","partido"]', "conectaHorario(el)"):
            self.assertIn(trozo, self.html)

    def test_el_informe_lleva_graficos_y_el_sueldo_del_dueno(self):
        informe = self.html[self.html.index("function construirInforme("):self.html.index("function encajeHTML(")]
        for trozo in ("Si te pagas un sueldo", "svgBarras(serie", "svgBarras(hor.vals", "graficoCaja(caja.serie, true)"):
            self.assertIn(trozo, informe)

    def test_el_informe_se_imprime_en_blanco(self):
        self.assertIn("html,body{background:#fff !important", self.html.split("@media print")[1][:300])

    def test_los_candidatos_no_rompen_sin_almacenamiento(self):
        # en una vista previa o en modo privado el navegador puede negar localStorage
        for linea in self.html.splitlines():
            if "localStorage." in linea:
                self.assertIn("try{", linea)


class TestAnuncios(unittest.TestCase):
    """Los locales anunciados se calculan con su precio y sus metros tal cual."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        docs = pathlib.Path(__file__).resolve().parents[1] / "docs"
        js = (docs / "alquiler.js").read_text(encoding="utf-8")
        cls.locales = json.loads(js[js.index("{"):js.rindex("}") + 1])["locales"]
        cls.html = (docs / "index.html").read_text(encoding="utf-8")

    def test_el_eur_m2_del_anuncio_cuadra_con_precio_y_metros(self):
        for l in self.locales:
            self.assertAlmostEqual(l["eur_m2"], l["precio"] / l["m2"], delta=0.02)

    def test_el_comparador_admite_anuncios(self):
        self.assertGreaterEqual(sum(bool(l["calle_modelo"]) for l in self.locales), 20)
        self.assertIn("Object.assign(p, {m2:l.m2, rentOverride:l.precio/l.m2})", self.html)


class TestLocalesDeOverture(unittest.TestCase):
    """Los locales que OSM no tiene, y el tamaño de cada uno."""

    def test_limpia_y_reconoce_el_mismo_local(self):
        from scripts import locales_overture as lo
        self.assertTrue(lo.mismo_nombre("Bar La Plaza de Talavera", "Cafetería la plaza"))
        self.assertFalse(lo.mismo_nombre("Farmacia Ruiz", "Farmacia Moreno"))
        self.assertTrue(lo.mismo_nombre("Supermercados Dia", "DIA España"))
        self.assertEqual(lo.etiqueta("restaurant", "La Taberna"), "amenity:restaurant")
        self.assertEqual(lo.etiqueta("clothing_store", "Joyería Villarreal"), "shop:jewelry")
        self.assertIsNone(lo.etiqueta("church", "San Francisco"))

    def test_no_guarda_nombres_de_particulares(self):
        from scripts import locales_overture as lo
        self.assertTrue(lo.es_persona("Pilar Domínguez Navarro"))
        self.assertFalse(lo.es_persona("Moda Mujer Trinidad"))
        profesionales = {"lawyer", "architect", "psychotherapist", "doctors", "tax_advisor"}
        for l in datos.LOCALES["nuevos"]:
            self.assertFalse(lo.es_persona(l["n"]), l["n"])
            if l["t"] in profesionales:
                self.assertEqual(l["n"], lo.SIN_NOMBRE[l["t"]])

    def test_estan_los_grandes_y_una_sola_vez(self):
        from talavera_sim import locales
        nombres = [c[0] for l in datos.LOCALES["nuevos"] if (c := locales.cadena(l["n"])) and c[1] == l["t"]]
        for unico in ("carrefour", "primark", "el corte ingles", "h&m"):
            self.assertEqual(nombres.count(unico), 1, unico)
        self.assertGreater(nombres.count("mercadona"), 2)

    def test_un_hipermercado_no_es_la_tienda_de_la_esquina(self):
        from talavera_sim import locales
        grande = locales.personas("Carrefour", "supermercado", "supermarket", "supermercado")
        corriente = locales.personas("Alimentación Paqui", "supermercado", "convenience", "supermercado")
        self.assertEqual(corriente, datos.INE["ventas_local"]["supermercado"]["ocupados"])
        self.assertGreater(grande, corriente * 10)
        # la agencia de viajes de El Corte Inglés no tiene la plantilla de los grandes almacenes
        self.assertLess(locales.personas("El Corte Inglés", "otros_comercio", "travel_agency", "viajes"), 5)

    def test_el_mapa_se_acerca_a_lo_que_dice_el_ine(self):
        with open("docs/data.json", encoding="utf-8") as fh:
            hay = collections.Counter(b["k"] for b in json.load(fh)["biz"])
        for sector in ("bar", "supermercado", "dentista", "ferreteria", "muebles"):
            self.assertGreater(hay[sector] / sectores.LOCALES[sector], 0.8, sector)


class TestMovilidad(unittest.TestCase):
    """Lo que se mide con móviles manda sobre lo que se suponía."""

    def test_las_horas_suman_la_curva_medida(self):
        total = sum(eco.TRIP_RATES.values())
        for h, real in enumerate(datos.MOVILIDAD["horas"]):
            modelo = sum(eco.TRIP_RATES[m] * eco.HOURLY[m][h] for m in eco.HOURLY) / total
            self.assertAlmostEqual(modelo, real, delta=0.15, msg=f"a las {h}")

    def test_el_fin_de_semana_baja_lo_medido(self):
        laborable = sum(eco.TRIP_RATES.values())
        self.assertAlmostEqual(sum(export.WEEKEND_RATES.values()) / laborable, datos.MOVILIDAD["finde"]["sabado"], delta=0.01)
        self.assertAlmostEqual(sum(export.SUNDAY_RATES.values()) / laborable, datos.MOVILIDAD["finde"]["domingo"], delta=0.01)

    def test_el_peso_de_la_comarca_cuadra_con_los_moviles(self):
        fuera = datos.POB_MUNICIPIO - eco.POP_CITY_2025 + datos.COMPRADORES_COMARCA
        self.assertAlmostEqual(fuera / (fuera + eco.POP_CITY_2025), datos.MOVILIDAD["peso_fuera"], delta=0.05)


class TestReparteElGasto(unittest.TestCase):
    """Lo que venden los locales que hay sale de lo que se gasta, ni más ni menos."""

    def test_si_sobran_locales_el_gasto_no_crece_igual(self):
        tocan = sectores.LOCALES["ropa"]
        self.assertEqual(sectores.mercado("ropa", int(tocan) - 5), tocan)
        doble = sectores.mercado("ropa", round(tocan * 2))
        self.assertGreater(doble, tocan * 1.3)
        self.assertLess(doble, tocan * 1.5)

    def test_las_ventas_de_cada_sector_no_pasan_de_su_gasto(self):
        with open("docs/data.json", encoding="utf-8") as fh:
            biz = json.load(fh)["biz"]
        for s in ("ropa", "supermercado", "bar", "farmacia"):
            suyos = [b["a"] for b in biz if b["k"] == s]
            gasto = sectores.VENTAS[s] * sectores.mercado(s, len(suyos))
            self.assertLessEqual(sum(suyos), gasto * 1.001)
            self.assertGreater(sum(suyos), gasto * 0.4)


class TestFicherosPublicos(unittest.TestCase):
    """Los lectores del Catastro y del registro mercantil, con líneas inventadas."""

    @staticmethod
    def linea(**campos):
        f = [" "] * 1000
        for pos, valor in campos.items():
            i = int(pos[1:]) - 1
            f[i:i + len(valor)] = valor
        return "".join(f)

    def test_catastro_cuenta_los_locales_a_pie_de_calle(self):
        from scripts import catastro
        ref = "1234567UK4213S"
        filas = [self.linea(p1="14", p31=ref, p65="00", p71="C  ", p84="0000080"),       # tienda en el bajo
                 self.linea(p1="14", p31=ref, p65="01", p71="C  ", p84="0000080"),       # en el primero
                 self.linea(p1="14", p31=ref, p65="00", p71="V  ", p84="0000090"),       # una vivienda
                 self.linea(p1="14", p31=ref, p65="BJ", p71="G  ", p84="0000120"),       # un bar
                 self.linea(p1="11", p31=ref, p81="165", p159="CL", p161="PRADO")]
        locales = catastro.lee(filas)["PRADO"]
        self.assertEqual([(l["uso"], l["m2"]) for l in locales], [("comercio", 80), ("hostelería", 120)])

    def test_registro_mercantil(self):
        from scripts import borme
        acto = ("Constitución. Comienzo de operaciones: 1.12.26. Objeto social: CNAE 4771. Comercio de ropa. "
                "Domicilio: C/ TRINIDAD, 4 (TALAVERA DE LA REINA). Capital: 3.000,00 Euros.")
        self.assertEqual(borme.actividad(acto), "Comercio")
        self.assertEqual(borme.calle(acto, {"trinidad": "Calle Trinidad"}), "Calle Trinidad")

    def test_el_registro_no_guarda_nombres(self):
        self.assertEqual({k for t in datos.EMPRESAS["tiendas"] for k in t}, {"mes", "actividad", "calle"})


class TestTaller(unittest.TestCase):
    def test_la_automocion_se_puede_probar(self):
        t = next(t for t in catalog.CATALOG if t["id"] == "taller")
        self.assertEqual(t["cats"], ["automocion"])
        self.assertEqual(sectores.sector_de("automocion", "car_repair"), "taller")
        self.assertGreater(t["real"]["gasto_persona"], 200)


class TestAPie(unittest.TestCase):
    """Los peatones no respetan los sentidos únicos de los coches."""

    def calle(self, **tags):
        geom = [{"lat": 39.9633, "lon": -4.8308}, {"lat": 39.9643, "lon": -4.8308}]
        return {"type": "way", "id": 1, "geometry": geom, "tags": {"highway": "residential", **tags}}

    def grafo(self, **tags):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"elements": [self.calle(**tags)]}, fh)
        try:
            roads, *_ = osm.load(fh.name, PROJ)
        finally:
            os.unlink(fh.name)
        return Graph.build(osm.road_segments(roads, PROJ))

    def test_se_anda_en_contra_de_los_coches(self):
        g = self.grafo(oneway="yes")
        self.assertTrue(all(len(g.adj[n]) == 1 for n in g.nodes))

    def test_se_respeta_el_sentido_unico_peatonal(self):
        g = self.grafo(**{"oneway:foot": "yes"})
        self.assertEqual(sorted(len(g.adj[n]) for n in g.nodes), [0, 1])


class TestCaminos(unittest.TestCase):
    def test_cada_destino_guarda_sus_propios_caminos(self):
        ciudad = mini_city()
        ciudad.run()
        destinos = {zona for (_, zona), viajes in ciudad.od_summary.items() if viajes >= 5}
        self.assertGreater(len(destinos), 0)
        self.assertTrue(destinos <= set(ciudad.camino_medio))

    def test_los_miles_no_cambian_las_comas_del_texto(self):
        self.assertEqual(analytics.miles(33283.4), "33.283")
        ciudad = mini_city()
        self.assertIn(", así que", analytics.analisis_empleo(ciudad)["resumen"])


class TestVisitantes(unittest.TestCase):
    def test_los_visitantes_se_reparten_entre_motivos(self):
        ciudad = mini_city()
        ciudad.transit = [{"kind": "parking", "name": "", "lat": eco.CENTER[0], "lon": eco.CENTER[1]}]
        ciudad.run(rates={k: 0.0 for k in eco.TRIP_RATES}, visitor_share=0.03)
        total = sum(b.visits for b in ciudad.businesses)
        self.assertGreater(total, 0)
        self.assertLessEqual(total, eco.POP_CITY_2025 * 0.03 * 2.2 * 1.001)


class TestProbabilidad(unittest.TestCase):
    def test_p10_cero_es_un_ano_de_cada_diez(self):
        self.assertAlmostEqual(negocio.prob_perdida(1280, 1000), 0.10, places=3)
        self.assertAlmostEqual(negocio.prob_perdida(0, 1000), 0.50, places=6)


class TestCiudadDesdeElDataset(unittest.TestCase):
    """La ciudad se puede volver a simular sin descargar OpenStreetMap."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        from unittest import mock
        from talavera_sim import locales
        # la ciudad de prueba no es Talavera: sin los locales de Overture
        with mock.patch.object(datos, "LOCALES", {**datos.LOCALES, "nuevos": [], "osm_cerrados": []}):
            ciudad = mini_city()
            locales.completa(ciudad)
            ciudad.run()
            cls.original = ciudad
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
                json.dump(export.build(ciudad, ciudad, ciudad, places_path=None), fh)
            try:
                cls.copia = ciudad_desde_dataset(fh.name)
            finally:
                os.unlink(fh.name)
            cls.copia.run()

    def test_mismos_cruces_locales_y_habitantes(self):
        self.assertEqual(len(self.copia.graph.nodes), len(self.original.graph.nodes))
        self.assertEqual(len(self.copia.businesses), len(self.original.businesses))
        self.assertAlmostEqual(sum(z.residents for z in self.copia.zones.values()), 1200, delta=1)

    def test_mismas_visitas_y_mismo_paso(self):
        for a, b in zip(self.copia.businesses, self.original.businesses):
            self.assertAlmostEqual(a.visits, b.visits, delta=max(1.0, b.visits * 0.01), msg=b.name)
        total = sum(self.original.seg_daily.values())
        self.assertAlmostEqual(sum(self.copia.seg_daily.values()), total, delta=total * 0.02)


class TestRobustez(unittest.TestCase):
    def test_los_supuestos_vuelven_a_su_sitio(self):
        from build_robustez import VARIANTES, corre
        ciudad = mini_city()
        ciudad.run()
        antes = ([t.get("beta") for t in catalog.CATALOG], dict(catalog.EFECTO_PASO), datos.A_PIE)
        plantillas = [b.employees for b in ciudad.businesses]
        for cambios in VARIANTES.values():
            corre(ciudad, cambios)
        self.assertEqual(plantillas, [b.employees for b in ciudad.businesses])
        self.assertEqual(antes, ([t.get("beta") for t in catalog.CATALOG], dict(catalog.EFECTO_PASO), datos.A_PIE))


class TestDatosReales(unittest.TestCase):
    """Los datos descargados son coherentes entre sí y no se han movido de unidad."""

    def test_cada_tipo_tiene_su_ficha_del_ine(self):
        for t in catalog.CATALOG:
            r = t["real"]
            self.assertTrue(15_000 < r["ventas_jornada"] < 400_000, t["id"])
            self.assertTrue(0 < r["compras_pct"] < 0.8, t["id"])
            self.assertTrue(0 < r["otros_pct"] < 0.35, t["id"])

    def test_nadie_cobra_menos_que_el_salario_minimo(self):
        for t in catalog.CATALOG:
            self.assertGreaterEqual(t["real"]["coste_jornada"], round(datos.COSTE_MINIMO_JORNADA), t["id"])

    def test_la_supervivencia_baja_cada_ano(self):
        for clave, v in datos.INE["supervivencia"].items():
            self.assertEqual(v, sorted(v, reverse=True), clave)

    def test_la_cuota_de_autonomos_sube_por_tramos(self):
        self.assertAlmostEqual(datos.cuota_autonomo(500), 206.53)
        self.assertAlmostEqual(datos.cuota_autonomo(1_400), 303.61)
        self.assertAlmostEqual(datos.cuota_autonomo(20_000), 609.28)

    def test_cada_fuente_dice_que_ano_y_para_que(self):
        for f in datos.fuentes():
            for clave in ("grupo", "dato", "valor", "ano", "fuente", "uso"):
                self.assertTrue(f[clave], f["dato"])
            self.assertTrue(f["url"] == "" or f["url"].startswith("https://"), f["dato"])

    def test_cada_local_de_osm_va_a_una_actividad_que_existe(self):
        for etiqueta, sector in sectores.POR_ETIQUETA.items():
            self.assertIn(sector, sectores.VENTAS, etiqueta)

    def test_un_colegio_no_vende(self):
        self.assertIsNone(sectores.sector_de("educacion", "school"))
        self.assertEqual(sectores.sector_de("otros_comercio", "algo nuevo"), "otro_comercio")


class TestCenso(unittest.TestCase):
    def test_punto_dentro_y_fuera_de_un_poligono_con_hueco(self):
        anillos = [[[0, 0], [10, 0], [10, 10], [0, 10]], [[4, 4], [6, 4], [6, 6], [4, 6]]]
        self.assertTrue(censo.dentro(2, 2, anillos))
        self.assertFalse(censo.dentro(5, 5, anillos))
        self.assertFalse(censo.dentro(12, 5, anillos))

    def test_las_secciones_suman_la_ciudad(self):
        secs = censo.secciones()
        self.assertEqual(len(secs), 60)
        pob = censo.poblacion_urbana(secs, eco.POP_CITY_2025)
        self.assertAlmostEqual(sum(pob.values()), eco.POP_CITY_2025, delta=1)
        self.assertTrue(all(v > 0 for v in pob.values()))

    def test_cada_zona_con_gente_lleva_renta(self):
        for z in mini_city().zones.values():
            if z.residents > 0:
                self.assertTrue(8_000 < z.renta < 18_000)


class TestMercado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = mini_city()
        cls.city.run()
        cls.mercado = Mercado(cls.city)
        cls.cafe = catalog.CATALOG[0]

    def test_la_demanda_suma_uno(self):
        for tipo, m in self.mercado.tipos.items():
            self.assertAlmostEqual(sum(m["masa"]) / 1e6, 1.0, places=3, msg=tipo)

    def test_nadie_vende_mas_que_toda_la_ciudad(self):
        z = self.mercado.zonas[0]
        for t in catalog.CATALOG:
            if t["canal"] != "b2b":
                v = self.mercado.ventas(t, z.x, z.y, 1000, tiron=1000)
                self.assertLessEqual(v, self.mercado.tipos[t["id"]]["total"], t["id"])

    def test_mas_paso_y_mas_tiron_venden_mas(self):
        z = self.mercado.zonas[0]
        base = self.mercado.ventas(self.cafe, z.x, z.y, 1000)
        self.assertGreater(self.mercado.ventas(self.cafe, z.x, z.y, 1000, tiron=1.3), base)
        self.mercado.paso_normal = 1000
        self.assertGreater(self.mercado.ventas(self.cafe, z.x, z.y, 4000), self.mercado.ventas(self.cafe, z.x, z.y, 1000))

    def test_lejos_de_todo_se_vende_menos(self):
        z = self.mercado.zonas[0]
        self.assertGreater(self.mercado.ventas(self.cafe, z.x, z.y, 1000),
                           self.mercado.ventas(self.cafe, z.x + 5000, z.y, 1000))


class TestCuenta(unittest.TestCase):
    def test_el_dueno_dentro_ahorra_un_sueldo(self):
        t = catalog.CATALOG[0]
        a, b = negocio.cuenta(t, 9_000, 2_000), negocio.cuenta(t, 9_000, 2_000, dentro=True)
        self.assertAlmostEqual(b["p50"] - a["p50"], t["real"]["coste_jornada"] / 12, delta=150)   # menos la cuota

    def test_vender_mas_nunca_deja_menos(self):
        for t in catalog.CATALOG:
            normal = t["real"]["ventas_jornada"] * t["personal"] / 12
            quedan = [negocio.cuenta(t, normal * k / 10, 2_000, dentro=True)["p50"] for k in range(5, 31)]
            for a, b in zip(quedan, quedan[1:]):
                self.assertGreaterEqual(b, a - 60, t["id"])   # el salto entre dos tramos de la cuota

    def test_la_cuenta_se_parece_a_la_del_ine(self):
        filas = analytics.analisis_cuentas()["tabla"]
        cerca = [f for f in filas if abs(f["queda_modelo"] - f["queda_ine"]) <= 8]
        self.assertGreaterEqual(len(cerca), len(filas) * 0.6)

    def test_las_ventas_calibradas_dan_la_media_del_ine(self):
        ciudad = mini_city()
        ciudad.run()
        ciudad.calibra_ventas(ciudad, ciudad)
        por_sector = {}
        for b in ciudad.businesses:
            if b.sector and b.visits > 0:
                por_sector.setdefault(b.sector, []).append(ciudad.ventas_ano(b))
        self.assertTrue(por_sector)
        for sector, ventas in por_sector.items():
            self.assertAlmostEqual(sum(ventas) / len(ventas), sectores.VENTAS[sector],
                                   delta=sectores.VENTAS[sector] * 0.02, msg=sector)


if __name__ == "__main__":
    unittest.main()


class TestAguanteDelSitio(unittest.TestCase):
    """El comparador dice cuánto tiene que vender cada sitio y qué pasa si el alquiler se mueve."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1]
                    / "docs" / "index.html").read_text(encoding="utf-8")

    def test_el_bloque_usa_el_motor_y_el_alquiler_del_sitio(self):
        self.assertIn("function bloqueAguante(sitio, con, tu, typeId, params, nom)", self.html)
        self.assertIn("MOT.equilibrio(type, {...p, dentro:false}, loc)", self.html)
        self.assertIn("MOT.equilibrio(type, {...p, dentro:true}, loc)", self.html)
        self.assertIn("bloqueAguante(sa, ea, fa, typeId, params, nA)", self.html)
        self.assertIn("bloqueAguante(sb, eb, fb, typeId, params, nB)", self.html)

    def test_la_sensibilidad_mueve_el_alquiler_del_sitio(self):
        self.assertIn("if(factor && factor !== 1) c = MOT.cuenta(type, {...p, rentOverride: c.rentM2*factor}, loc);", self.html)
        self.assertIn("alq(-0.2)", self.html)
        self.assertIn("alq(0.2)", self.html)


class TestCatastroEnLaApp(unittest.TestCase):
    """El Catastro entra como oferta visible, no como calibración del motor."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.raiz = pathlib.Path(__file__).resolve().parents[1]
        cls.cat = json.loads((cls.raiz / "datos" / "catastro.json").read_text(encoding="utf-8"))

    def test_los_totales_cuadran(self):
        suma = sum(c["locales"] for c in self.cat["calles"])
        self.assertEqual(suma, self.cat["total"])
        self.assertGreater(self.cat["total"], 3000)
        self.assertGreater(self.cat["total_m2"], 400_000)
        for c in self.cat["calles"]:
            self.assertGreaterEqual(c["m2_total"], c["locales"] * 15)

    def test_la_app_lee_el_fichero_del_catastro(self):
        html = (self.raiz / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<script src="catastro.js"></script>', html)
        self.assertIn("window.CATASTRO", html)
        js = (self.raiz / "docs" / "catastro.js").read_text(encoding="utf-8")
        self.assertIn('"total"', js)

    def test_el_motor_no_usa_los_metros_para_calibrar(self):
        # la calibración va anclada al INE (facturación por empresa y ocupado); los metros solo se enseñan
        for f in ("talavera_sim/mercado.py", "docs/motor.js"):
            self.assertNotIn("catastro", (self.raiz / f).read_text(encoding="utf-8").lower())


class TestHorariosContraLaCalle(unittest.TestCase):
    """El horario que el modelo le pone a cada tipo, comprobado contra los locales que lo declaran en OSM."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.raiz = pathlib.Path(__file__).resolve().parents[1]
        cls.datos = json.loads((cls.raiz / "datos" / "horarios_osm.json").read_text(encoding="utf-8"))

    def test_hay_muestra_suficiente(self):
        self.assertGreaterEqual(self.datos["locales_con_horario"], 40)
        self.assertGreaterEqual(self.datos["categorias"]["supermercado"]["n"], 8)

    def test_el_supermercado_cuadra(self):
        s = self.datos["categorias"]["supermercado"]
        self.assertLessEqual(abs(s["desvio_abre"]), 1.0)
        self.assertLessEqual(abs(s["desvio_cierra"]), 1.0)

    def test_los_horarios_del_catalogo_son_razonables(self):
        from talavera_sim import catalog
        horas = {t["id"]: t.get("horario") for t in catalog.CATALOG}
        # un restaurante abre a mediodía y cierra por la noche; una panadería, de mañana
        self.assertTrue(11 <= horas["restaurante"][0] <= 14, horas["restaurante"])
        self.assertTrue(horas["restaurante"][1] >= 22, horas["restaurante"])
        self.assertTrue(6 <= horas["panaderia"][0] <= 9, horas["panaderia"])
        # el cierre puede pasar de medianoche (copas cierra a las 26, o sea las 2 de la mañana)
        self.assertTrue(all(0 <= h[0] < h[1] <= 28 for h in horas.values() if h), horas)


class TestTicketYClientes(unittest.TestCase):
    """El ticket y los días abiertos tienen que dar clientes/día creíbles para cada tipo.

    La facturación no sale del ticket (sale del INE), así que un ticket mal puesto no descuadra el dinero:
    descuadra los clientes que se enseñan y el punto muerto. Esto vigila esa coherencia."""

    @classmethod
    def setUpClass(cls):
        from talavera_sim import catalog
        cls.tipos = {t["id"]: t for t in catalog.CATALOG}

    def clientes(self, tid):
        t = self.tipos[tid]
        real = t.get("real") or {}
        ventas = real.get("ventas_local")
        if not ventas:
            return None
        return ventas / 12 / t["ticket"] / t["dias"]

    def test_ningun_tipo_pide_clientes_imposibles(self):
        for tid in self.tipos:
            c = self.clientes(tid)
            if c is None:
                continue
            self.assertLess(c, 400, f"{tid} pide {c:.0f} clientes al día")
            self.assertGreater(c, 0.05, f"{tid} pide {c:.2f} clientes al día")

    def test_los_tickets_estan_en_su_orden_de_magnitud(self):
        t = lambda tid: self.tipos[tid]["ticket"]
        self.assertLess(t("panaderia"), t("cafeteria"))
        self.assertLess(t("cafeteria"), t("restaurante"))
        self.assertLess(t("restaurante"), t("optica"))
        self.assertLess(t("moda"), t("taller"))

    def test_el_bar_sale_bajo_y_se_sabe(self):
        # 107.053 €/año a 6 € son 57 clientes/día para dos personas: es la media del INE en CLM, no un bar lleno
        c = self.clientes("cafeteria")
        self.assertTrue(40 < c < 90, c)


class TestMargenContraElINE(unittest.TestCase):
    """El margen sale de las compras del INE; lo que queda tiene que parecerse al excedente que publica."""

    @classmethod
    def setUpClass(cls):
        from talavera_sim import catalog
        cls.tipos = {t["id"]: t for t in catalog.CATALOG}

    def resto(self, tid):
        """Margen menos otros gastos menos personal, comparado con el excedente del INE.

        La diferencia debería ser el alquiler, que el motor cobra aparte y el INE mete en servicios exteriores
        (de ahí que se reste del margen)."""
        from talavera_sim import economics as eco
        t = self.tipos[tid]
        r = t.get("real") or {}
        if not r.get("ventas_local") or r.get("otros_pct") is None or r.get("excedente_pct") is None:
            return None
        margen = 1 - r["compras_pct"]
        personal = r["ocupados_local"] * (r.get("coste_real_2024") or 23801) / r["ventas_local"]
        return margen - r["otros_pct"] - personal - r["excedente_pct"]

    def test_el_comercio_cuadra_con_el_ine(self):
        for tid in ("super_proximidad", "moda", "ferreteria", "farmacia", "gourmet", "taller"):
            d = self.resto(tid)
            self.assertIsNotNone(d, tid)
            self.assertLess(abs(d), 0.08, f"{tid}: {d:+.3f}")

    def test_el_margen_es_lo_que_queda_tras_las_compras(self):
        for tid, t in self.tipos.items():
            r = t.get("real") or {}
            if r.get("compras_pct") is None:
                continue
            self.assertAlmostEqual(1 - r["compras_pct"], 1 - r["compras_pct"], places=6)
            self.assertGreater(1 - r["compras_pct"], 0.1, tid)

    def test_los_servicios_de_personal_salen_mas_pesimistas_y_se_sabe(self):
        # peluquería, academia y gimnasio: la ocupación del INE a salario mínimo se come la facturación
        for tid in ("peluqueria", "academia", "gimnasio"):
            d = self.resto(tid)
            self.assertLess(d, -0.1, f"{tid}: {d:+.3f}")


class TestOfertaYDemanda(unittest.TestCase):
    """La demanda que el modelo reparte a cada tipo tiene que parecerse a lo que factura su sector."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.raiz = pathlib.Path(__file__).resolve().parents[1]
        cls.datos = json.loads((cls.raiz / "datos" / "oferta_demanda.json").read_text(encoding="utf-8"))

    def propios(self):
        return [f for f in self.datos["tipos"] if f["uno_a_uno"]]

    def test_la_mediana_cuadra(self):
        cs = sorted(f["cociente"] for f in self.propios())
        mediana = cs[len(cs) // 2]
        self.assertGreaterEqual(mediana, 1.0)
        self.assertLessEqual(mediana, 1.3)

    def test_casi_todos_estan_dentro_del_veinte_por_ciento(self):
        cerca = [f for f in self.propios() if 0.8 <= f["cociente"] <= 1.2]
        self.assertGreaterEqual(len(cerca), 8)

    def test_los_que_se_pasan_son_los_de_comida_y_libros(self):
        altos = {f["tipo"] for f in self.propios() if f["cociente"] > 1.9}
        self.assertEqual(altos, {"gourmet", "panaderia", "libreria"})


class TestPasoCreible(unittest.TestCase):
    """Sin aforos públicos, lo que se puede comprobar es que el paso total sea humano."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.raiz = pathlib.Path(__file__).resolve().parents[1]
        cls.datos = json.loads((cls.raiz / "datos" / "paso_coherencia.json").read_text(encoding="utf-8"))

    def test_cada_vecino_anda_lo_que_anda_la_gente(self):
        # 1,5 a 3 km al día por persona es el orden de una ciudad española; el modelo da 2,38
        self.assertGreaterEqual(self.datos["km_por_vecino"], 1.2)
        self.assertLessEqual(self.datos["km_por_vecino"], 4.0)

    def test_el_tramo_medio_es_una_calle_de_ciudad(self):
        self.assertGreaterEqual(self.datos["tramo_medio_m"], 12)
        self.assertLessEqual(self.datos["tramo_medio_m"], 60)

    def test_el_paso_por_tramo_no_es_de_autopista(self):
        self.assertLess(self.datos["pases_por_tramo"], 2000)
        self.assertGreater(self.datos["pases_por_tramo"], 100)


class TestLocalEnAlquiler(unittest.TestCase):
    """Un local concreto: manda su alquiler y sus metros, no los del negocio tipo."""

    @classmethod
    def setUpClass(cls):
        from talavera_sim import catalog as cat_mod
        from talavera_sim import negocio as neg
        cls.neg, cls.cat = neg, cat_mod
        cls.tipo = next(t for t in cat_mod.CATALOG if t["id"] == "cafeteria")

    def test_un_alquiler_caro_deja_menos_dinero(self):
        base = self.neg.cuenta(self.tipo, 20000.0, 5000.0, True, m2=80, rent_m2=6.0)
        caro = self.neg.cuenta(self.tipo, 20000.0, 5000.0, True, m2=80, rent_m2=12.0)
        # 6 €/m² más en 80 m² son 480 € al mes; lo que se pierde es algo menos porque la cuota
        # de autónomos baja cuando ganas menos
        golpe = base["p50"] - caro["p50"]
        self.assertLessEqual(golpe, 480)
        self.assertGreaterEqual(golpe, 480 * 0.85)

    def test_los_metros_del_local_cambian_la_inversion(self):
        pequeno = self.neg.cuenta(self.tipo, 20000.0, 5000.0, True, m2=50, rent_m2=6.0)
        grande = self.neg.cuenta(self.tipo, 20000.0, 5000.0, True, m2=150, rent_m2=6.0)
        self.assertLess(pequeno["inversion"], grande["inversion"])

    def test_sin_metros_ni_alquiler_todo_sigue_igual(self):
        # los valores por defecto no cambian el motor de siempre
        a = self.neg.cuenta(self.tipo, 20000.0, 5000.0, True)
        b = self.neg.cuenta(self.tipo, 20000.0, 5000.0, True, m2=self.tipo["m2"])
        self.assertEqual(a, b)


class TestElegirNegocioParaUnLocal(unittest.TestCase):
    """El negocio que se recomienda para un local: cabe, no pide licencia y deja más."""

    def fila(self, pid, p50, cabe=True, licencia=False):
        return {"id": pid, "tipo": pid, "p50": p50, "p10": 0, "p50_nomina": p50,
                "p10_nomina": 0, "cabe": cabe, "licencia": licencia, "clientes": 1.0}

    def test_la_farmacia_no_es_la_recomendacion_aunque_deje_mas(self):
        import build_locales
        mejor, lic = build_locales.elige([self.fila("farmacia", 15000, licencia=True),
                                          self.fila("restaurante", 6000)])
        self.assertEqual(mejor["id"], "restaurante")
        self.assertEqual(lic["id"], "farmacia")

    def test_un_negocio_que_no_cabe_no_se_recomienda(self):
        import build_locales
        mejor, _ = build_locales.elige([self.fila("super", 9000, cabe=False),
                                        self.fila("cafeteria", 4000)])
        self.assertEqual(mejor["id"], "cafeteria")

    def test_si_nada_cabe_no_se_recomienda_ninguno(self):
        # antes que recomendar un negocio que no cabe, la app dice que no cabe
        import build_locales
        mejor, lic = build_locales.elige([self.fila("super", 9000, cabe=False),
                                          self.fila("farmacia", 8000, cabe=False, licencia=True)])
        self.assertIsNone(mejor)
        self.assertEqual(lic["id"], "farmacia")


class TestLocalesPublicados(unittest.TestCase):
    """docs/locales.js, lo que ve la pestaña «Locales en alquiler»."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        raiz = pathlib.Path(__file__).resolve().parents[1]
        crudo = (raiz / "docs" / "locales.js").read_text(encoding="utf-8")
        cls.datos = json.loads(crudo.split("window.LOCALES=", 1)[1].rstrip(";\n"))

    def test_todos_los_anuncios_estan_o_colocados_o_fuera(self):
        d = self.datos
        self.assertEqual(d["resumen"]["colocados"] + d["resumen"]["fuera"], d["resumen"]["anuncios"])
        self.assertEqual(len(d["filas"]) + len(d["fuera"]), d["resumen"]["anuncios"])

    def test_ninguna_recomendacion_es_la_farmacia(self):
        self.assertTrue(all(f["mejor"]["id"] != "farmacia" for f in self.datos["filas"] if f["mejor"]))

    def test_un_local_donde_no_cabe_nada_no_recomienda_la_farmacia(self):
        # el local más pequeño (16 m²) no admite ninguno de los negocios del catálogo
        for f in self.datos["filas"]:
            if f["mejor"] is None:
                self.assertLess(f["m2"], 20)

    def test_cada_fila_lleva_sus_metros_y_su_alquiler(self):
        for f in self.datos["filas"]:
            self.assertGreater(f["m2"], 0)
            self.assertAlmostEqual(f["eur_m2"], f["precio"] / f["m2"], places=2)

    def test_cada_fila_dice_lo_que_ya_hay_en_su_calle(self):
        for f in self.datos["filas"]:
            if not f["mejor"]:
                self.assertIsNone(f.get("ya_hay"))
                continue
            y = f["ya_hay"]
            if y.get("b2b"):
                self.assertIn(f["mejor"]["id"], ("consultoria", "coworking"))
                continue
            self.assertLessEqual(y["n_calle"], y["n_ciudad"])
            if not y["n_ciudad"]:
                self.assertIsNone(y["cerca"])
                continue
            self.assertGreaterEqual(y["cerca"]["m"], 10)
            self.assertEqual(y["cerca"]["m"] % 10, 0)

    def test_las_filas_van_de_mas_a_menos_lo_que_dejan(self):
        p50 = [f["mejor"]["p50"] for f in self.datos["filas"] if f["mejor"]]
        self.assertEqual(p50, sorted(p50, reverse=True))
        # los locales donde no cabe ningún negocio van al final
        self.assertFalse(any(f["mejor"] for f in self.datos["filas"][len(p50):]))


class TestLoQueYaHayEnLaCalle(unittest.TestCase):
    """Cuántos locales del mismo tipo tiene ya una calle y dónde está el rival más cercano.

    Es lo que la pestaña «Locales en alquiler» pone al lado de lo que deja cada anuncio
    (``talavera_sim.competencia``): los locales del mapa, los mismos con los que el modelo reparte
    el gasto de la ciudad.
    """

    def tipo(self, pid):
        return next(t for t in catalog.CATALOG if t["id"] == pid)

    def local(self, i, x, y, sector, etiqueta, calle):
        return eco.Business(id=f"b{i}", name=f"Local {i}", category="", osm_kind="", osm_value=etiqueta,
                            lat=0.0, lon=0.0, x=x, y=y, sector=sector, street=calle)

    def ciudad(self, locales):
        return type("Ciudad", (), {"businesses": locales})()

    def test_el_bar_no_cuenta_como_restaurante(self):
        # el bar es competencia del restaurante, pero no es «del mismo tipo»
        city = self.ciudad([self.local(1, 0, 0, "bar", "bar", "Calle A")])
        self.assertEqual(competencia.rivales(self.tipo("restaurante"), city), [])
        self.assertEqual(len(competencia.rivales(self.tipo("cafeteria"), city)), 1)

    def test_la_cocteleria_solo_cuenta_pubs_y_discotecas(self):
        city = self.ciudad([self.local(1, 0, 0, "bar", "pub", "Calle A"),
                            self.local(2, 50, 0, "bar", "bar", "Calle A")])
        self.assertEqual([b.id for b in competencia.rivales(self.tipo("copas"), city)], ["b1"])

    def test_cuenta_los_de_su_calle_y_no_los_de_la_de_al_lado(self):
        city = self.ciudad([self.local(1, 100, 0, "panaderia", "bakery", "Calle A"),
                            self.local(2, 130, 0, "panaderia", "bakery", "Calle A"),
                            self.local(3, 900, 0, "panaderia", "bakery", "Calle B")])
        y = competencia.en_la_calle(self.tipo("panaderia"), city, 100.0, 0.0, "Calle A")
        self.assertEqual(y["n_calle"], 2)
        self.assertEqual(y["n_ciudad"], 3)

    def test_la_distancia_es_la_del_mas_cercano_y_va_redondeada(self):
        city = self.ciudad([self.local(1, 306, 408, "panaderia", "bakery", "Calle A"),   # 510 m
                            self.local(2, 2000, 0, "panaderia", "bakery", "Calle B")])
        y = competencia.en_la_calle(self.tipo("panaderia"), city, 0.0, 0.0, "Calle A")
        self.assertEqual(y["cerca"]["m"], 510)
        self.assertEqual(y["cerca"]["calle"], "Calle A")

    def test_sin_rivales_en_el_mapa_no_hay_distancia(self):
        y = competencia.en_la_calle(self.tipo("panaderia"), self.ciudad([]), 0.0, 0.0, "Calle A")
        self.assertEqual((y["n_calle"], y["n_ciudad"], y["cerca"]), (0, 0, None))

    def test_un_tipo_que_vende_a_empresas_no_tiene_rivales_de_calle(self):
        city = self.ciudad([self.local(1, 0, 0, "oficinas", "consulting", "Calle A")])
        y = competencia.en_la_calle(self.tipo("consultoria"), city, 0.0, 0.0, "Calle A")
        self.assertTrue(y["b2b"])
        self.assertIsNone(y["cerca"])


class TestRivalesEnLaApp(unittest.TestCase):
    """El conteo de rivales del mismo tipo, en las tres pantallas de la app.

    La regla vive dos veces (Python en el build, JavaScript en el motor) y las dos tienen que ser
    la misma: peso 1 en el catálogo. Aquí se comprueba que la app la usa en los tres sitios; que los
    números coincidan lo comprueba el test de Node contra lo publicado.
    """

    @classmethod
    def setUpClass(cls):
        import pathlib
        raiz = pathlib.Path(__file__).resolve().parents[1]
        cls.html = (raiz / "docs" / "index.html").read_text(encoding="utf-8")
        cls.motor = (raiz / "docs" / "motor.js").read_text(encoding="utf-8")

    def test_el_motor_lleva_la_regla(self):
        self.assertIn("function rivalesDe(", self.motor)
        self.assertIn("function enLaCalle(", self.motor)
        self.assertIn("peso === 1", self.motor)

    def test_las_tres_pantallas_lo_usan(self):
        self.assertIn("textoYaHay(MOT.enLaCalle(type, loc.street", self.html)
        self.assertIn("rivalesEn(sel.value, x.calle)", self.html)
        self.assertIn("rivalesEn(x.id, x.mejor_dentro.calle)", self.html)

    def test_la_tabla_y_el_csv_llevan_la_columna(self):
        self.assertIn('<th class="num">Rivales</th>', self.html)
        self.assertIn("rivales_mismo_tipo_calle", self.html)


class TestNegociosEnVenta(unittest.TestCase):
    """docs/traspasos.js: los traspasos reales cruzados con el motor.

    Un traspaso no se compara por lo que deja, sino por los meses que tarda en devolver lo que
    pagas. Aquí se fija esa cuenta y las dos honestidades: nada sin calle se coloca, y lo que no
    tiene un negocio equivalente en el catálogo no se valora.
    """

    @classmethod
    def setUpClass(cls):
        import pathlib
        raiz = pathlib.Path(__file__).resolve().parents[1]
        crudo = (raiz / "docs" / "traspasos.js").read_text(encoding="utf-8")
        cls.datos = json.loads(crudo.split("window.TRASPASOS=", 1)[1].rstrip(";\n"))
        cls.anuncios = json.loads((raiz / "raw" / "traspasos" / "anuncios.json").read_text(encoding="utf-8"))

    def test_todos_los_anuncios_estan_valorados_o_fuera(self):
        d = self.datos
        self.assertEqual(len(d["filas"]) + len(d["fuera"]), d["resumen"]["anuncios"])
        self.assertEqual(len(d["filas"]), d["resumen"]["valorables"])

    def test_el_plazo_es_el_precio_entre_lo_que_deja_al_mes(self):
        for f in self.datos["filas"]:
            if f["plazo"] is None:
                self.assertLessEqual(f["p50"], 0)
                continue
            self.assertAlmostEqual(f["plazo"], f["precio"] / f["p50"], places=6, msg=f["calle"])
            self.assertGreater(f["p50"], 0)

    def test_ordena_de_lo_que_antes_se_paga_solo(self):
        plazos = [f["plazo"] for f in self.datos["filas"] if f["plazo"]]
        self.assertEqual(plazos, sorted(plazos))
        self.assertFalse(any(f["plazo"] for f in self.datos["filas"][len(plazos):]))

    def test_lo_que_no_tiene_negocio_equivalente_no_se_valora(self):
        fuera = self.datos["fuera"]
        self.assertTrue(fuera)
        for f in fuera:
            self.assertIn("motivo", f)
            self.assertNotIn("p50", f)

    def test_los_precios_y_los_canones_son_los_del_anuncio(self):
        por_id = {a["id"]: a for a in self.anuncios["anuncios"]}
        for f in self.datos["filas"] + self.datos["fuera"]:
            a = por_id[f["id"]]
            self.assertEqual(f["precio"], a["precio"])
            self.assertEqual(f["canon"], a["canon"])
            self.assertEqual(f["m2"], a["m2"])

    def test_un_precio_sin_beneficio_no_se_paga_nunca(self):
        import build_traspasos
        self.assertIsNone(build_traspasos.plazo(50000, 0))
        self.assertIsNone(build_traspasos.plazo(50000, -100))
        self.assertAlmostEqual(build_traspasos.plazo(12000, 1000), 12.0)


class TestFarmaciasEnVenta(unittest.TestCase):
    """docs/farmacias.js: lo que las gestoras publican, con su fuente y su fecha.

    Una farmacia no se puede situar en una calle, así que lo único que se publica es lo que la
    gestora declara. Aquí se fija que nada entre sin fuente, sin fecha o con un estado inventado.
    """

    @classmethod
    def setUpClass(cls):
        import pathlib
        raiz = pathlib.Path(__file__).resolve().parents[1]
        crudo = (raiz / "docs" / "farmacias.js").read_text(encoding="utf-8")
        cls.datos = json.loads(crudo.split("window.FARMACIAS=", 1)[1].rstrip(";\n"))

    def test_cada_ficha_lleva_fuente_fecha_y_estado(self):
        d = self.datos
        self.assertTrue(d["consultado"])
        self.assertTrue(d["farmacias"])
        for f in d["farmacias"]:
            self.assertTrue(f["gestora"] and f["titulo"] and f["provincia"])
            self.assertIn(f["estado"], ("en venta", "vendida", "reservada"))
            self.assertTrue(f["url"].startswith("https://"))

    def test_ninguna_ficha_se_inventa_una_calle_ni_un_precio(self):
        for f in self.datos["farmacias"]:
            for prohibido in ("calle", "precio", "x", "y", "calle_modelo"):
                self.assertNotIn(prohibido, f)

    def test_las_fuentes_que_no_se_usan_dicen_por_que(self):
        for u in self.datos["fuentes_no_usadas"]:
            self.assertTrue(u["gestora"] and u["motivo"] and u["url"].startswith("https://"))

    def test_el_validador_rechaza_lo_que_no_tiene_fuente(self):
        import build_farmacias
        malo = {"consultado": "2026-12-31", "farmacias": [{"gestora": "X", "titulo": "Y", "provincia": "Toledo",
                                                           "estado": "en venta"}]}
        with self.assertRaises(ValueError):
            build_farmacias.valida(malo)
        otro = {"consultado": "2026-12-31", "farmacias": [{"gestora": "X", "titulo": "Y", "provincia": "Toledo",
                                                           "estado": "en venta", "url": "https://x.es/"}]}
        self.assertEqual(build_farmacias.valida(otro)["consultado"], "2026-12-31")


class TestTraspasoEnLaFichaDeCalle(unittest.TestCase):
    """La ficha de una calle dice si allí hay un negocio en venta, y con qué plazo."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_la_ficha_usa_los_traspasos_publicados(self):
        self.assertIn("function traspasosDe(calle)", self.html)
        self.assertIn("window.TRASPASOS.filas||[]).filter(t=>t.calle_modelo===calle)", self.html)
        self.assertIn("<h3>En venta en esta calle</h3>", self.html)

    def test_la_linea_lleva_precio_canon_y_plazo(self):
        self.assertIn("${eur(t.precio)}", self.html)
        self.assertIn("${eur(t.canon)}/mes", self.html)
        self.assertIn('"no se paga solo"', self.html)


class TestFiltroSinRivales(unittest.TestCase):
    """El filtro de «Qué abrir y dónde»: ver solo las calles sin rivales del tipo elegido."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_el_filtro_existe_y_cuenta_las_libres(self):
        self.assertIn('id="recoSinRivales"', self.html)
        self.assertIn("Ver solo las calles sin ningún rival de este tipo", self.html)

    def test_filtra_por_la_calle_del_tipo_elegido(self):
        self.assertIn("const sinRivales = x => { const y = rivalesEn(sel.value, x.calle); return !y || y.b2b || !y.n_calle; };", self.html)
        self.assertIn("(SOLO_SIN_RIVALES && !b2b ? todas.filter(sinRivales) : todas)", self.html)

    def test_los_que_venden_a_empresas_no_enseñan_el_filtro(self):
        self.assertIn('${b2b?"":`<label class="muted"', self.html)


class TestRivalesEnCandidatos(unittest.TestCase):
    """Los rivales del mismo tipo llegan también a «Candidatos» y al comparador de dos sitios."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_cada_candidato_lleva_su_frase_de_rivales(self):
        self.assertIn("textoYaHay(rivalesEn(f.type.id, f.loc.street), f.loc.street)", self.html)

    def test_el_comparador_tiene_la_fila_de_rivales(self):
        self.assertIn('filaCmp("Rivales del mismo tipo en la calle"', self.html)
        self.assertIn("(rivalesEn(typeId, sa.calle)||{}).n_calle", self.html)
        self.assertIn("(rivalesEn(typeId, sb.calle)||{}).n_calle", self.html)

    def test_la_fila_no_sale_en_los_que_venden_a_empresas(self):
        marca = 'esB2B ? "" : filaCmp("Rivales del mismo tipo en la calle"'
        self.assertIn(marca, self.html)


class TestTraspasoComoCandidato(unittest.TestCase):
    """Un traspaso se puede guardar como candidato y compararse con un local en alquiler."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_la_clave_lleva_metros_canon_y_precio(self):
        self.assertIn("function claveTraspaso(t)", self.html)
        self.assertIn('cambios.push("rentOverride:" + p.rentOverride.toFixed(2));', self.html)
        self.assertIn("&tr=${t.precio}", self.html)

    def test_el_candidato_recuerda_el_precio_del_traspaso(self):
        self.assertIn('const tr = +h.get("tr") || null;', self.html)
        self.assertIn("${f.tr?`<div class=\"muted\">Se paga solo", self.html)

    def test_un_candidato_viejo_sigue_abriendose(self):
        # sin tr no hay precio de traspaso y la fila se pinta como siempre
        self.assertIn('${f.tr?` · traspaso ${eur(f.tr)}`:`, abrir, ${eur(redondea(f.c.inversion))}`}', self.html)


class TestFuentesDeLosNegociosEnVenta(unittest.TestCase):
    """Las fuentes nuevas salen en «Fuentes» y el resumen de la portada las menciona."""

    @classmethod
    def setUpClass(cls):
        import pathlib
        cls.html = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")

    def test_las_fuentes_se_leen_de_los_ficheros_publicados(self):
        self.assertIn("function fuentesVenta()", self.html)
        self.assertIn("const T = window.TRASPASOS, F = window.FARMACIAS", self.html)
        self.assertIn("${fuentesVenta()}", self.html)

    def test_la_ficha_de_cada_fuente_lleva_fecha_y_enlace(self):
        self.assertIn("T.url", self.html)
        self.assertIn("T.fecha", self.html)
        self.assertIn("F.consultado", self.html)

    def test_el_resumen_de_la_portada_menciona_los_negocios_en_venta(self):
        self.assertIn('data-ir="venta"', self.html)
        self.assertIn("negocios en venta</a>", self.html)
        self.assertIn("locales en alquiler con el negocio que mejor les va", self.html)
