"""
solver.py
----------
VertexCoverSolver: Implementación integral de algoritmos para el problema de
Cobertura de Vértices (Vertex Cover), adaptados para la ubicación óptima de
Sistemas de Detección de Intrusos (IDS) en topologías de red:

    1. greedy_degree_vertex_cover (baseline O(V * E))
    2. greedy_degree_vertex_cover_optimized (O((V + E) log V) con cola de prioridad y desempate canónico)
    3. maximal_matching_vertex_cover (2-aproximación determinística O(V + E log(E+1)))
    4. exact_vertex_cover_bruteforce (Óptimo por fuerza bruta, O(2^V * E), |V| <= 20)
    5. exact_vertex_cover_ilp (Óptimo escalable via ILP / Branch & Bound con cota de matching)

Incluye instrumentación de rendimiento (tiempo en ms y memoria con tracemalloc).
"""

from __future__ import annotations

import heapq
import time
import tracemalloc
from itertools import combinations
from typing import Hashable

from .graph import Graph, label_key
from .verify import is_vertex_cover


class VertexCoverSolver:
    def __init__(self, graph: Graph):
        self.graph = graph

    def _sorted_edges(self) -> list[tuple]:
        """
        Devuelve las aristas en un orden canónico y determinístico.
        Garantiza reproducibilidad estricta frente al hashing de Python.
        """
        return self.graph.canonical_edges()

    # ------------------------------------------------------------------
    # 1. Greedy por grado (Baseline Avance 1 & 2)
    # ------------------------------------------------------------------
    def greedy_degree_vertex_cover(self) -> set:
        """
        En cada paso elige el vértice con mayor número de aristas incidentes
        no cubiertas, lo agrega a la cobertura y descarta dichas aristas.
        Complejidad: O(V * E).
        """
        remaining_edges = self._sorted_edges()
        cover: set = set()

        while remaining_edges:
            degree_count: dict[Hashable, int] = {}
            for u, v in remaining_edges:
                degree_count[u] = degree_count.get(u, 0) + 1
                degree_count[v] = degree_count.get(v, 0) + 1

            best_vertex = max(degree_count, key=degree_count.get)
            cover.add(best_vertex)

            remaining_edges = [
                (u, v) for (u, v) in remaining_edges
                if u != best_vertex and v != best_vertex
            ]

        return cover

    # ------------------------------------------------------------------
    # 2. Greedy por grado Optimizado (Entrega 2)
    # ------------------------------------------------------------------
    def greedy_degree_vertex_cover_optimized(self) -> set:
        """
        Implementación de alta eficiencia con max-heap (heapq) y actualización perezosa.
        Complejidad: O((V + E) log V).
        Capaz de procesar grafos reales de internet con decenas de miles de routers
        y enlaces en fracciones de segundo, preservando el determinismo canónico.
        """
        adj: dict[Hashable, set] = {v: set(self.graph.neighbors(v)) for v in self.graph.vertices}
        cover: set = set()

        # Heap de tuplas: (-grado_actual, string_canonico, vertice)
        heap = [(-len(neighbors), label_key(v), v) for v, neighbors in adj.items() if neighbors]
        heapq.heapify(heap)

        while heap:
            neg_deg, _, v = heapq.heappop(heap)
            current_deg = len(adj[v])

            # Poda o actualización si el grado cambió por vecinos ya cubiertos
            if current_deg == 0:
                continue
            if -neg_deg != current_deg:
                heapq.heappush(heap, (-current_deg, label_key(v), v))
                continue

            # Agregar a cobertura y desconectar vecinos
            cover.add(v)
            neighbors_to_clear = list(adj[v])
            for u in neighbors_to_clear:
                adj[u].discard(v)
            adj[v].clear()

        return cover

    # ------------------------------------------------------------------
    # 3. Matching maximal (2-aproximación)
    # ------------------------------------------------------------------
    def maximal_matching_vertex_cover(self) -> set:
        """
        2-Aproximación por emparejamiento maximal determinístico.
        Complejidad: O(V + E log(E+1)) incluyendo el orden canónico.
        Garantía matemática: |C| <= 2 * |C*|.
        """
        cover: set = set()
        matched: set = set()

        for u, v in self.graph.canonical_edges():
            if u not in matched and v not in matched:
                cover.add(u)
                cover.add(v)
                matched.add(u)
                matched.add(v)

        return cover

    # ------------------------------------------------------------------
    # 4. Solución exacta de referencia (Fuerza Bruta)
    # ------------------------------------------------------------------
    def exact_vertex_cover_bruteforce(self, max_vertices: int = 20) -> set:
        """
        Búsqueda exhaustiva por combinaciones de tamaño creciente k = 1, 2, ...
        Complejidad: O(2^V * E). Solo para instancias pequeñas (|V| <= 20).
        """
        n = self.graph.num_vertices()
        if n > max_vertices:
            raise ValueError(
                f"Instancia demasiado grande para fuerza bruta "
                f"({n} > {max_vertices} vértices). Usar exact_vertex_cover_ilp o greedy."
            )

        vertices = sorted(self.graph.vertices, key=label_key)
        edges = self.graph.canonical_edges()

        if not edges:
            return set()

        for k in range(1, n + 1):
            for subset in combinations(vertices, k):
                candidate = set(subset)
                if all(u in candidate or v in candidate for u, v in edges):
                    return candidate

        return set(vertices)

    # ------------------------------------------------------------------
    # 5. Exacto escalable: Branch & Bound con Cota de Matching
    # ------------------------------------------------------------------
    def exact_vertex_cover_branch_and_bound(self, time_limit: float | None = 30.0) -> set:
        """
        Algoritmo Exacto Branch & Bound con poda basada en cota inferior de Matching
        y ramificación sobre el router de mayor grado. Resuelve exactamente instancias
        medianas (decenas de routers) de manera instantánea y autónoma.
        """
        edges = self.graph.canonical_edges()
        if not edges:
            return set()

        adj = {v: set(self.graph.neighbors(v)) for v in self.graph.vertices}
        # Cota superior inicial: Greedy Optimizado
        best_cover = self.greedy_degree_vertex_cover_optimized()
        best_size = len(best_cover)
        deadline = float("inf") if time_limit is None else time.monotonic() + time_limit

        def matching_lower_bound(current_adj: dict) -> int:
            matched = set()
            count = 0
            for u in sorted(current_adj.keys(), key=label_key):
                if u not in matched:
                    for v in sorted(current_adj[u], key=label_key):
                        if v not in matched:
                            matched.add(u)
                            matched.add(v)
                            count += 1
                            break
            return count

        def branch(current_adj: dict, current_cover: set):
            nonlocal best_cover, best_size

            if time.monotonic() >= deadline:
                raise TimeoutError("Branch & Bound agotó el tiempo sin certificar el óptimo.")

            active = [v for v, neigh in current_adj.items() if neigh]
            if not active:
                if len(current_cover) < best_size:
                    best_size = len(current_cover)
                    best_cover = set(current_cover)
                return

            lb = len(current_cover) + matching_lower_bound(current_adj)
            if lb >= best_size:
                return

            # Ramificar sobre el router de mayor grado
            v = max(active, key=lambda u: (len(current_adj[u]), str(u)))
            neighbors = set(current_adj[v])

            # Rama 1: Incluir v en la cobertura
            new_adj1 = {u: set(neigh) for u, neigh in current_adj.items()}
            for u in neighbors:
                new_adj1[u].discard(v)
            new_adj1[v].clear()
            branch(new_adj1, current_cover | {v})

            # Rama 2: Excluir v -> todos sus vecinos deben ser incluidos
            if len(current_cover) + len(neighbors) < best_size:
                new_adj2 = {u: set(neigh) for u, neigh in current_adj.items()}
                for u in neighbors:
                    for w in new_adj2[u]:
                        new_adj2[w].discard(u)
                    new_adj2[u].clear()
                new_adj2[v].clear()
                branch(new_adj2, current_cover | neighbors)

        branch(adj, set())
        return best_cover

    # ------------------------------------------------------------------
    # 6. Solución exacta via ILP (Programación Lineal Entera)
    # ------------------------------------------------------------------
    def exact_vertex_cover_ilp(self, time_limit: int | None = 60) -> tuple[set, str]:
        """Devuelve un óptimo certificado. Un límite vencido produce TimeoutError."""
        try:
            import pulp
        except ImportError:
            pulp = None
        if pulp is None or not pulp.HiGHS().available():
            return self.exact_vertex_cover_branch_and_bound(time_limit), "Optimal"
        if not self.graph.num_edges():
            return set(), "Optimal"
        prob = pulp.LpProblem("VertexCover", pulp.LpMinimize)
        variables = {v: prob.add_variable(f"x_{i}", cat="Binary")
                     for i, v in enumerate(sorted(self.graph.vertices, key=label_key))}
        prob += pulp.lpSum(variables.values())
        for u, v in self.graph.canonical_edges():
            prob += variables[u] + variables[v] >= 1
        status = prob.solve(pulp.HiGHS(msg=False, timeLimit=time_limit)).status.name
        if status == "TimeLimit":
            raise TimeoutError("HiGHS agotó el tiempo sin certificar el óptimo.")
        if status != "Optimal":
            raise RuntimeError(f"HiGHS terminó con estado {status}.")
        cover = {v for v, x in variables.items() if x.value() > 0.5}
        if not is_vertex_cover(self.graph, cover):
            raise RuntimeError("HiGHS devolvió una cobertura inválida.")
        return cover, status

    # ------------------------------------------------------------------
    # Interfaz Unificada con Instrumentación de Desempeño
    # ------------------------------------------------------------------
    def solve(self, algorithm: str = "greedy_fast", **kwargs) -> dict:
        """
        Ejecuta el algoritmo solicitado midiendo tiempo transcurrido y memoria pico.
        Algoritmos disponibles:
          - 'greedy_fast': Greedy optimizado O((V+E) log V)
          - 'greedy_legacy': Greedy básico O(V*E)
          - 'matching': 2-Aproximación por matching maximal O(V + E log(E+1))
          - 'ilp': Exacto por programación lineal entera / Branch & Bound
          - 'bruteforce': Exacto por fuerza bruta O(2^V)
        """
        own_trace = not tracemalloc.is_tracing()
        if own_trace:
            tracemalloc.start()
        try:
            start_time = time.perf_counter()

            status_note = "OK"
            if algorithm == "greedy_fast":
                cover = self.greedy_degree_vertex_cover_optimized()
            elif algorithm == "greedy_legacy":
                cover = self.greedy_degree_vertex_cover()
            elif algorithm == "matching":
                cover = self.maximal_matching_vertex_cover()
            elif algorithm == "ilp":
                time_limit = kwargs.get("time_limit", 60)
                cover, status_note = self.exact_vertex_cover_ilp(time_limit=time_limit)
            elif algorithm == "bruteforce":
                max_v = kwargs.get("max_vertices", 20)
                cover = self.exact_vertex_cover_bruteforce(max_vertices=max_v)
            else:
                raise ValueError(f"Algoritmo desconocido: {algorithm}")

            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            current_mem, peak_mem = tracemalloc.get_traced_memory()
        finally:
            if own_trace:
                tracemalloc.stop()

        valid = is_vertex_cover(self.graph, cover)

        if not valid:
            raise RuntimeError(f"{algorithm} devolvió una cobertura inválida.")
        optimum = None
        if self.graph.num_vertices() <= 20:
            reference = cover if algorithm == "bruteforce" else self.exact_vertex_cover_bruteforce()
            if not is_vertex_cover(self.graph, reference):
                raise RuntimeError("Referencia exhaustiva inválida.")
            optimum = len(reference)
            if algorithm == "ilp" and len(cover) != optimum:
                raise RuntimeError("El solver exacto discrepa de la enumeración.")
            if algorithm == "matching" and len(cover) > 2 * optimum:
                raise RuntimeError("El matching excede su garantía.")
        return {
            "optimal_size": optimum,
            "algorithm": algorithm,
            "cover": cover,
            "size": len(cover),
            "time_ms": elapsed_ms,
            "memory_peak_kb": peak_mem / 1024.0,
            "is_valid": valid,
            "status": status_note,
            "num_vertices": self.graph.num_vertices(),
            "num_edges": self.graph.num_edges(),
        }
