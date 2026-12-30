"""Pedestrian network: graph build, nearest-node lookup and Dijkstra."""
from __future__ import annotations

import heapq
import math
from collections import defaultdict

from .osm import CLASS_PENALTY


class Graph:
    def __init__(self) -> None:
        self.nodes: dict[tuple[float, float], tuple[float, float]] = {}
        self.adj: dict[tuple[float, float], list[tuple[tuple[float, float], float, int]]] = defaultdict(list)
        self.segments: list[dict] = []
        self._grid: dict[tuple[int, int], list[tuple[float, float]]] = defaultdict(list)
        self._cell = 100.0

    # -- construction -----------------------------------------------------
    @classmethod
    def build(cls, segments: list[dict]) -> "Graph":
        g = cls()
        g.segments = segments
        for idx, seg in enumerate(segments):
            a, b = seg["a"], seg["b"]
            g.nodes[a] = a
            g.nodes[b] = b
            cost = seg["length"] * CLASS_PENALTY.get(seg["highway"], 1.2)
            g.adj[a].append((b, cost, idx))
            if not seg.get("oneway"):
                g.adj[b].append((a, cost, idx))
        for key in g.nodes:
            g._grid[(int(key[0] // g._cell), int(key[1] // g._cell))].append(key)
        return g

    # -- queries ----------------------------------------------------------
    def nearest_node(self, x: float, y: float, max_ring: int = 30) -> tuple[float, float] | None:
        cx, cy = int(x // self._cell), int(y // self._cell)
        best = None
        best_d = float("inf")
        for ring in range(max_ring):
            found = False
            for i in range(cx - ring, cx + ring + 1):
                for j in range(cy - ring, cy + ring + 1):
                    if ring and max(abs(i - cx), abs(j - cy)) != ring:
                        continue
                    for key in self._grid.get((i, j), ()):
                        d = (key[0] - x) ** 2 + (key[1] - y) ** 2
                        if d < best_d:
                            best_d, best = d, key
                            found = True
            if best is not None and (found or ring >= 2):
                if math.sqrt(best_d) <= ring * self._cell:
                    return best
            if ring > 0 and best is not None and math.sqrt(best_d) < (ring - 1) * self._cell:
                return best
        return best

    def dijkstra(self, source: tuple[float, float], noise: dict[int, float] | None = None):
        """Return (dist, prev_node, prev_seg) from source over the undirected-walk graph.

        ``noise`` optionally scales each segment's cost, which is how the assignment
        spreads trips over parallel streets instead of piling them on one shortest path.
        """
        dist = {source: 0.0}
        prev_node: dict = {source: None}
        prev_seg: dict = {source: -1}
        heap = [(0.0, source)]
        adj = self.adj
        while heap:
            d, node = heapq.heappop(heap)
            if d > dist.get(node, float("inf")):
                continue
            for nbr, cost, seg_idx in adj[node]:
                nd = d + (cost * noise[seg_idx] if noise else cost)
                if nd < dist.get(nbr, float("inf")):
                    dist[nbr] = nd
                    prev_node[nbr] = node
                    prev_seg[nbr] = seg_idx
                    heapq.heappush(heap, (nd, nbr))
        return dist, prev_node, prev_seg

    def path_segments(self, prev_node, prev_seg, target):
        """Walk back from target; return list of segment indices."""
        out = []
        node = target
        guard = 0
        while node is not None and prev_node.get(node) is not None:
            seg = prev_seg.get(node, -1)
            if seg >= 0:
                out.append(seg)
            node = prev_node[node]
            guard += 1
            if guard > 10000:
                break
        return out
