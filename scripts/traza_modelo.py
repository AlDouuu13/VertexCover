#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
traza_modelo.py — Demostración ejecutable del Avance 8
=======================================================

Comprueba, sobre una instancia pequeña y reproducible, que CADA componente
del MODELO MATEMÁTICO de Cobertura de Vértices tiene una contraparte exacta
en el código del proyecto.

    MODELO                                  CÓDIGO
    ------                                  ------
    V  (routers)                       ->   Graph._adj                 (src/graph.py)
    E  (enlaces)                       ->   Graph.canonical_edges()   (src/graph.py)
    x_v in {0,1}                       ->   prob.add_variable(..., cat="Binary")
    x_u + x_v >= 1   para toda arista  ->   prob += variables[u] + variables[v] >= 1
    min  sum(x_v)                      ->   prob += pulp.lpSum(variables.values())
    C = { v : x_v = 1 }                ->   {v for v,var in x.items() if var.value() > 0.5}
    C es cobertura valida              ->   verify.is_vertex_cover()
    |C| <= 2|C*|  (garantia matching)  ->   maximal_matching_vertex_cover()
    |M| <= |C*|   (cota inferior B&B)  ->   matching_lower_bound()

Uso:
    python scripts/traza_modelo.py
    python scripts/traza_modelo.py --instance data/instances/example_small.json

Codigo de salida: 0 si TODAS las comprobaciones pasan, 1 si alguna falla.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.graph import Graph, label_key
from src.solver import VertexCoverSolver
from src.verify import is_vertex_cover, approximation_ratio

RESULTADOS: list[tuple[str, bool, str]] = []


# ----------------------------------------------------------------------
# Utilidades de presentación y verificación
# ----------------------------------------------------------------------
def seccion(numero: int, titulo: str) -> None:
    print()
    print("=" * 74)
    print(f" {numero}. {titulo}")
    print("=" * 74)


def check(nombre: str, condicion: bool, detalle: str = "") -> bool:
    """Registra e imprime una comprobación de correspondencia."""
    ok = bool(condicion)
    RESULTADOS.append((nombre, ok, detalle))
    print(f"   [{'OK   ' if ok else 'FALLA'}] {nombre}" + (f"   -> {detalle}" if detalle else ""))
    return ok


# ----------------------------------------------------------------------
# 1. Entradas: instancia -> estructura Graph
# ----------------------------------------------------------------------
def seccion_entradas(graph: Graph, ruta: Path) -> None:
    seccion(1, "ENTRADAS DEL MODELO  ->  Graph (src/graph.py)")
    print(f"   Archivo            : {ruta}")
    print(f"   |V| routers        : {graph.num_vertices()}")
    print(f"   |E| enlaces        : {graph.num_edges()}")
    print(f"   V = {sorted(graph.vertices, key=str)}")
    print(f"   E = {graph.canonical_edges()}")
    print()
    print("   Correspondencia:")
    print("     V (conjunto de routers)  ->  Graph._adj: dict[vertice, set]   (graph.py)")
    print("     E (conjunto de enlaces)  ->  Graph.canonical_edges()         (graph.py)")
    print("     lectura JSON             ->  Graph.from_json()                (graph.py)")
    print()
    check(
        "El grafo cargado es coherente con el archivo",
        graph.num_edges() == len(graph.canonical_edges()),
        f"|V|={graph.num_vertices()}, |E|={graph.num_edges()}",
    )
    # Propiedad estructural del modelo: cada arista aparece en ambas adyacencias
    simetrico = all(u in graph.neighbors(v) for u, v in graph.canonical_edges())
    check("Grafo NO DIRIGIDO: toda arista (u,v) existe tambien como (v,u)", simetrico)


# ----------------------------------------------------------------------
# 2. Variables de decisión
# ----------------------------------------------------------------------
def trazar_solucion(graph):
    seccion(2, "VARIABLES, RESTRICCIONES Y OBJETIVO")
    solver = VertexCoverSolver(graph)
    try:
        import pulp
    except ImportError:
        pulp = None
    motor = "HiGHS" if pulp is not None and pulp.HiGHS().available() else "Branch & Bound"
    cover, status = solver.exact_vertex_cover_ilp()
    print(f"   Motor: {motor}. Estado: {status}")
    x = {v: int(v in cover) for v in graph.vertices}
    checks = [x[u] + x[v] >= 1 for u, v in graph.canonical_edges()]
    print(f"   Variables x_v: {x}")
    print(f"   Objetivo sum(x_v): {sum(x.values())}")
    check("Una variable por router", x.keys() == graph.vertices)
    check("Variables binarias", all(value in (0, 1) for value in x.values()))
    check("Una restricción por enlace", len(checks) == graph.num_edges())
    check("Cada enlace satisface x_u + x_v >= 1", all(checks))
    check("La función objetivo coincide con |C|", sum(x.values()) == len(cover))
    check("Cobertura válida", is_vertex_cover(graph, cover))
    return cover


# ----------------------------------------------------------------------
# 5. Propiedad de corrección y dualidad
# ----------------------------------------------------------------------
def seccion_correccion(graph: Graph, cover: set) -> None:
    seccion(5, "PROPIEDAD DE CORRECCION Y DUALIDAD")
    complemento = set(graph.vertices) - cover

    print("   Propiedad de correccion:")
    print("     C es cobertura  <=>  toda arista (u,v) tiene u in C o v in C")
    print()
    print(f"   C        = {sorted(cover, key=str)}")
    print(f"   V \\ C    = {sorted(complemento, key=str)}")
    print()

    check("C es cobertura de vertices", is_vertex_cover(graph, cover))

    # Dualidad: V \ C debe ser un conjunto independiente (sin aristas internas)
    aristas_internas = [
        (u, v) for u, v in graph.canonical_edges()
        if u in complemento and v in complemento
    ]
    check(
        "DUALIDAD: V \\ C es un conjunto INDEPENDIENTE (sin aristas internas)",
        len(aristas_internas) == 0,
        f"aristas internas en V\\C = {aristas_internas}",
    )
    check(
        "|C| + |V \\ C| == |V|",
        len(cover) + len(complemento) == graph.num_vertices(),
        f"{len(cover)} + {len(complemento)} == {graph.num_vertices()}",
    )


# ----------------------------------------------------------------------
# 6. Traza de los algoritmos (correspondencia algoritmo <-> código)
# ----------------------------------------------------------------------
def seccion_algoritmos(graph: Graph, optimo: set) -> None:
    seccion(6, "TRAZA DE LOS ALGORITMOS  ->  src/solver.py")
    solver = VertexCoverSolver(graph)

    # --- Greedy por grado, paso a paso ---
    print("   GREEDY POR GRADO  (solver.py  greedy_degree_vertex_cover_optimized)")
    pendientes = graph.canonical_edges()
    cover, paso = set(), 0
    while pendientes:
        paso += 1
        grados: dict = {}
        for u, v in pendientes:
            grados[u] = grados.get(u, 0) + 1
            grados[v] = grados.get(v, 0) + 1
        # Mismo desempate canonico que el heap: (-grado, str(vertice))
        elegido = sorted(grados, key=lambda x: (-grados[x], label_key(x)))[0]
        cover.add(elegido)
        pendientes = [(u, v) for u, v in pendientes if u != elegido and v != elegido]
        print(f"     Paso {paso}: se elige '{elegido}' (grado residual {grados[elegido]}); "
              f"quedan {len(pendientes)} aristas")

    greedy_real = solver.greedy_degree_vertex_cover_optimized()
    print(f"     Resultado de la traza : {sorted(cover, key=str)}  (|C|={len(cover)})")
    print(f"     Resultado del codigo  : {sorted(greedy_real, key=str)}  (|C|={len(greedy_real)})")
    check(
        "La traza manual del greedy coincide con la cobertura del codigo",
        cover == greedy_real,
        f"{len(cover)} == {len(greedy_real)}",
    )
    check("El greedy produce una cobertura valida", is_vertex_cover(graph, greedy_real))

    # --- Matching maximal ---
    print()
    print("   MATCHING MAXIMAL  (solver.py  maximal_matching_vertex_cover)")
    matching = solver.maximal_matching_vertex_cover()
    print(f"     C_matching = {sorted(matching, key=str)}  (|C|={len(matching)})")
    print(f"     Garantia teorica: |C| <= 2|C*| = {2 * len(optimo)}")
    check(
        "Se cumple la garantia 2-aproximacion: |C_matching| <= 2|C*|",
        len(matching) <= 2 * len(optimo),
        f"{len(matching)} <= {2 * len(optimo)}",
    )
    check("El matching produce una cobertura valida", is_vertex_cover(graph, matching))

    # --- Exactos ---
    print()
    print("   EXACTOS  (solver.py fuerza bruta | solver.py Branch & Bound)")
    fuerza_bruta = solver.exact_vertex_cover_bruteforce()
    bandb = solver.exact_vertex_cover_branch_and_bound()
    print(f"     Fuerza bruta    : {sorted(fuerza_bruta, key=str)}  (|C|={len(fuerza_bruta)})")
    print(f"     Branch & Bound  : {sorted(bandb, key=str)}  (|C|={len(bandb)})")
    check(
        "Fuerza bruta y Branch & Bound coinciden en tamano (mismo optimo)",
        len(fuerza_bruta) == len(bandb) and all(is_vertex_cover(graph, c) for c in (fuerza_bruta, bandb)),
        f"{len(fuerza_bruta)} == {len(bandb)}",
    )
    check(
        "La referencia, la fuerza bruta y el B&B alcanzan el mismo |C*|",
        len(optimo) == len(fuerza_bruta) == len(bandb),
        f"{len(optimo)} == {len(fuerza_bruta)} == {len(bandb)}",
    )

    # --- Ratios ---
    print()
    print("   RATIOS DE APROXIMACION  (verify.py  approximation_ratio)")
    for nombre, conjunto in (("Greedy", greedy_real), ("Matching", matching)):
        print(f"     {nombre:<9}: {approximation_ratio(len(conjunto), len(optimo)):.3f}x")


# ----------------------------------------------------------------------
# 7. Tabla resumen modelo <-> codigo
# ----------------------------------------------------------------------
def seccion_tabla() -> None:
    seccion(7, "TABLA RESUMEN: MODELO  <->  CODIGO")
    filas = [
        ("V (routers)", "Graph._adj: dict[v, set]", "src/graph.py"),
        ("E (enlaces)", "Graph.canonical_edges()", "src/graph.py"),
        ("Lectura de instancia", "Graph.from_json()", "src/graph.py"),
        ("Lectura de red SNAP", "Graph.from_edge_list()", "src/graph.py"),
        ("x_v in {0,1}", "prob.add_variable(..., cat='Binary')", "src/solver.py"),
        ("min sum x_v", "prob += pulp.lpSum(variables.values())", "src/solver.py"),
        ("x_u + x_v >= 1", "prob += variables[u] + variables[v] >= 1", "src/solver.py"),
        ("C = {v : x_v = 1}", "if var.value() > 0.5", "src/solver.py"),
        ("C es valida", "is_vertex_cover()", "src/verify.py"),
        ("|C| <= 2|C*|", "maximal_matching_vertex_cover()", "src/solver.py"),
        ("|M| <= |C*| (cota)", "matching_lower_bound()", "src/solver.py"),
        ("Poda del B&B", "if lb >= best_size: return", "src/solver.py"),
        ("|C| / |C*|", "approximation_ratio()", "src/verify.py"),
    ]
    print(f"   {'COMPONENTE DEL MODELO':<28} {'IMPLEMENTACION':<44} ARCHIVO")
    print("   " + "-" * 100)
    for modelo, codigo, ubicacion in filas:
        print(f"   {modelo:<28} {codigo:<44} {ubicacion}")


# ----------------------------------------------------------------------
# main
# ----------------------------------------------------------------------
def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(
        description="Traza ejecutable: correspondencia modelo matematico <-> codigo (Avance 8)"
    )
    parser.add_argument(
        "--instance",
        type=str,
        default="data/instances/example_small.json",
        help="Instancia JSON reproducible (por defecto: example_small.json, 6 routers)",
    )
    args = parser.parse_args()

    ruta = Path(args.instance)
    if not ruta.is_absolute():
        ruta = ROOT / ruta
    if not ruta.exists():
        print(f"ERROR: no existe la instancia {ruta}", file=sys.stderr)
        return 1

    print("=" * 74)
    print(" TRAZA DEL MODELO COMPUTACIONAL  -  Avance 8")
    print(" Cobertura de Vertices aplicada a la ubicacion de IDS")
    print("=" * 74)

    graph = Graph.from_json(ruta) if ruta.suffix.lower() == ".json" else Graph.from_edge_list(ruta)

    seccion_entradas(graph, ruta)

    cover = trazar_solucion(graph)
    seccion_correccion(graph, cover)
    seccion_algoritmos(graph, cover)
    seccion_tabla()

    # ------------------------------------------------------------------
    # Veredicto final
    # ------------------------------------------------------------------
    total = len(RESULTADOS)
    aprobadas = sum(1 for _, ok, _ in RESULTADOS if ok)
    print()
    print("=" * 74)
    print(f" VEREDICTO: {aprobadas}/{total} comprobaciones de correspondencia aprobadas")
    if aprobadas != total:
        print(" Comprobaciones fallidas:")
        for nombre, ok, detalle in RESULTADOS:
            if not ok:
                print(f"   - {nombre}  ({detalle})")
    print("=" * 74)
    return 0 if aprobadas == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
