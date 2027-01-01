"""Partir un edificio en torre y bajos según la cuadrícula de alturas."""
import os
import sys
import unittest

try:
    import numpy, PIL, requests, shapely  # noqa: E401, F401
except ImportError as e:
    raise unittest.SkipTest(f"falta {e.name}: solo hace falta para rehacer los datos") from e

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import tienda_ign as ig  # noqa: E402


class Partes(unittest.TestCase):
    g = shapely.box(0, 0, 60, 30)

    def medidas(self, h):
        return [5, [(x + 2.5, y + 2.5, h(x)) for x in range(0, 60, 5) for y in range(0, 30, 5)]]

    def test_torre_y_bajos(self):
        q = sorted(ig.partes(self.g, self.medidas(lambda x: 40. if x < 20 else 6.)), key=lambda p: p[1])
        self.assertEqual([h for _, h in q], [6., 40.])
        self.assertAlmostEqual(q[1][0].area, 600, delta=60)
        self.assertAlmostEqual(sum(p.area for p, _ in q), self.g.area, delta=40)

    def test_todo_igual_no_se_parte(self):
        self.assertEqual(len(ig.partes(self.g, self.medidas(lambda x: 12.))), 1)


if __name__ == "__main__":
    unittest.main()
