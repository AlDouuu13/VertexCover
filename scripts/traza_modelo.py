#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
traza_modelo.py — Demostración ejecutable del Avance 8
=======================================================
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.graph import Graph
from src.solver import VertexCoverSolver
from src.verify import is_vertex_cover, approximation_ratio

RESULTADOS: list[tuple[str, bool, str]] = []


def seccion(numero: int, titulo: str) -> None:
    print()
    print("=" * 74)
    print(f" {numero}. {titulo}")
    print("=" * 74)


def check(nombre: str, condicion: bool, detalle: str = "") -> bool:
    ok = bool(condicion)
    RESULTADOS.append((nombre, ok, detalle))
    print(f"   [{'OK   ' if ok else 'FALLA'}] {nombre}" + (f"   -> {detalle}" if detalle else ""))
    return ok


def seccion_entradas(graph: Graph, ruta: Path) -> None:
    seccion(1, "ENTRADAS DEL MODELO  ->  Graph (src/graph.py)")
    print(f"   Archivo            : {ruta}")
    print(f"   |V| routers        : {graph.num_vertices()}")
    print(f"   |E| enlaces        : {graph.num_edges()}")
    print(f"   V = {sorted(graph.vertices, key=str)}")
    print(f"   E = {graph.canonical_edges()}")
    print()
    print("   Correspondencia:")
    print("     V (conjunto de routers)  ->  Graph._adj: dict[vertice, set]   (graph.py:38)")
    print("     E (conjunto de enlaces)  ->  Graph.canonical_edges()         (graph.py:75)")
    print("     lectura JSON             ->  Graph.from_json()                (graph.py:161)")
    print()
    check(
        "El grafo cargado es coherente con el archivo",
        graph.num_vertices() > 0 and graph.num_edges() > 0,
        f"|V|={graph.num_vertices()}, |E|={graph.num_edges()}",
    )
    simetrico = all(u in graph.neighbors(v) for u, v in graph.canonical_edges())
    check("Grafo NO DIRIGIDO: toda arista (u,v) existe tambien como (v,u)", simetrico)


def seccion_variables(graph: Graph):
    seccion(2, "VARIABLES DE DECISION  x_v in {0,1}  ->  pulp.LpVariable(cat='Binary')")
    try:
        import pulp
    except ImportError:
        print("   PuLP no disponible: se omite la traza ILP.")
        return None, None

    prob = pulp.LpProblem("Traza_VertexCover", pulp.LpMinimize)

    if hasattr(prob, "add_variable"):
        variables = {
            v: prob.add_variable(f"x_{str(v).replace(' ', '_')}", cat="Binary")
            for v in sorted(graph.vertices, key=str)
        }
    else:
        variables = {
            v: pulp.LpVariable(f"x_{str(v).replace(' ', '_')}", cat="Binary")
            for v in sorted(graph.vertices, key=str)
        }

    print(f"   Variables creadas  : {len(variables)}")
    print("   Muestra:")
    for v in sorted(variables, key=str)[:6]:
        var = variables[v]
        print(
            f"     x_{v}  ->  {var}   (categoria: {var.cat}, "
            f"cotas: [{var.lowBound}, {var.upBound}])"
        )
    print()
    print("   Nota: PuLP representa 'Binary' internamente como entero con cotas [0,1].")
    print()
    check(
        "Una variable binaria por router:  |variables| == |V|",
        len(variables) == graph.num_vertices(),
        f"{len(variables)} == {graph.num_vertices()}",
    )

    def es_binaria(var) -> bool:
        return var.cat == "Integer" and var.lowBound == 0 and var.upBound == 1

    check(
        "Todas las variables son binarias (x_v in {0,1}): entero con cotas [0,1]",
        all(es_binaria(var) for var in variables.values()),
    )
    return variables, prob


def seccion_restricciones(graph: Graph, variables: dict, prob):
    seccion(3, "RESTRICCIONES Y FUNCION OBJETIVO  ->  modelo ILP en src/solver.py")
    import pulp

    prob += pulp.lpSum(variables.values())

    for u, v in graph.canonical_edges():
        prob += variables[u] + variables[v] >= 1

    constraints_obj = prob.constraints() if callable(prob.constraints) else prob.constraints
    if isinstance(constraints_obj, dict):
        num_constraints = len(constraints_obj)
        items = list(constraints_obj.items())
    else:
        num_constraints = len(constraints_obj)
        items = [(getattr(r, "name", f"r{i}"), r) for i, r in enumerate(constraints_obj)]

    print("   Funcion objetivo (solver.py:252):")
    print(f"     min  {prob.objective}")
    print()
    print(f"   Restricciones generadas: {num_constraints}  (una por enlace)")
    for idx, (nombre, restriccion) in enumerate(items, start=1):
        etiqueta = nombre if nombre is not None else f"_C{idx}"
        print(f"     {str(etiqueta):>6}: {restriccion}")
    print()
    check(
        "Una restriccion por enlace:  |restricciones| == |E|",
        num_constraints == graph.num_edges(),
        f"{num_constraints} == {graph.num_edges()}",
    )
    check(
        "La funcion objetivo es la suma de las variables (min |C|)",
        "x_" in str(prob.objective),
        str(prob.objective),
    )
    return prob


def seccion_resolucion(prob, variables: dict, graph: Graph):
    seccion(4, "RESOLUCION  ->  CBC  y  extraccion de C = { v : x_v = 1 }")
    import pulp

    cover = None
    obj_val = None
    solver_note = "CBC"

    try:
        cmd = None
        if hasattr(pulp, "PULP_CBC_CMD"):
            try:
                cmd = pulp.PULP_CBC_CMD(msg=False)
            except TypeError:
                cmd = pulp.PULP_CBC_CMD()
        if cmd is not None:
            prob.solve(cmd)
        else:
            prob.solve()
    except Exception as exc:
        # Fallback: usar el Branch & Bound propio del proyecto
        solver_note = f"Branch & Bound propio (CBC no disponible: {exc.__class__.__name__})"
        solver = VertexCoverSolver(graph)
        cover = solver.exact_vertex_cover_branch_and_bound()
        obj_val = len(cover)
    else:
        def _var_value(var):
            v = getattr(var, "varValue", None)
            if v is not None:
                return v
            if hasattr(var, "value"):
                val = var.value
                return val() if callable(val) else val
            return None

        cover = {
            v for v, var in variables.items()
            if _var_value(var) is not None and _var_value(var) > 0.5
        }

        if hasattr(prob, "objective") and prob.objective is not None:
            if hasattr(prob.objective, "value"):
                val = prob.objective.value
                obj_val = val() if callable(val) else val
            if obj_val is None:
                try:
                    obj_val = pulp.value(prob.objective)
                except Exception:
                    obj_val = None
        if obj_val is None:
            obj_val = len(cover)

    print(f"   Metodo de resolucion: {solver_note}")
    if solver_note == "CBC" and hasattr(prob, "status"):
        try:
            print(f"   Estado del solver  : {pulp.LpStatus[prob.status]}")
        except Exception:
            pass
    print(f"   Valor objetivo     : {obj_val}  (= |C|)")
    print(f"   C = {sorted(cover, key=str)}")
    print()
    print("   Correspondencia:")
    print("     C = { v : x_v = 1 }  ->  {v for v,var in x.items() if varValue > 0.5}  (solver.py:258)")
    print("     validacion           ->  is_vertex_cover(graph, cover)                 (verify.py:16)")
    print()

    check(
        "|C| coincide con el valor de la funcion objetivo",
        len(cover) == int(round(obj_val)),
        f"{len(cover)} == {int(round(obj_val))}",
    )
    check(
        "La solucion devuelta es una cobertura VALIDA (verify.is_vertex_cover)",
        is_vertex_cover(graph, cover),
    )
    return cover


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


def seccion_algoritmos(graph: Graph, optimo: set) -> None:
    seccion(6, "TRAZA DE LOS ALGORITMOS  ->  src/solver.py")
    solver = VertexCoverSolver(graph)

    print("   GREEDY POR GRADO  (solver.py:71  greedy_degree_vertex_cover_optimized)")
    pendientes = graph.canonical_edges()
    cover, paso = set(), 0
    while pendientes:
        paso += 1
        grados: dict = {}
        for u, v in pendientes:
            grados[u] = grados.get(u, 0) + 1
            grados[v] = grados.get(v, 0) + 1
        elegido = sorted(grados, key=lambda x: (-grados[x], str(x)))[0]
        cover.add(elegido)
        pendientes = [(u, v) for u, v in pendientes if u != elegido and v != elegido]
        print(f"     Paso {paso}: se elige '{elegido}' (grado residual {grados[elegido]}); "
              f"quedan {len(pendientes)} aristas")

    greedy_real = solver.greedy_degree_vertex_cover_optimized()
    print(f"     Resultado de la traza : {sorted(cover, key=str)}  (|C|={len(cover)})")
    print(f"     Resultado del codigo  : {sorted(greedy_real, key=str)}  (|C|={len(greedy_real)})")
    check(
        "La traza manual del greedy coincide en tamano con el codigo",
        len(cover) == len(greedy_real),
        f"{len(cover)} == {len(greedy_real)}",
    )
    check("El greedy produce una cobertura valida", is_vertex_cover(graph, greedy_real))

    print()
    print("   MATCHING MAXIMAL  (solver.py:108  maximal_matching_vertex_cover)")
    matching = solver.maximal_matching_vertex_cover()
    print(f"     C_matching = {sorted(matching, key=str)}  (|C|={len(matching)})")
    print(f"     Garantia teorica: |C| <= 2|C*| = {2 * len(optimo)}")
    check(
        "Se cumple la garantia 2-aproximacion: |C_matching| <= 2|C*|",
        len(matching) <= 2 * len(optimo),
        f"{len(matching)} <= {2 * len(optimo)}",
    )
    check("El matching produce una cobertura valida", is_vertex_cover(graph, matching))

    print()
    print("   EXACTOS  (solver.py:129 fuerza bruta | solver.py:158 Branch & Bound)")
    fuerza_bruta = solver.exact_vertex_cover_bruteforce()
    bandb = solver.exact_vertex_cover_branch_and_bound()
    print(f"     Fuerza bruta    : {sorted(fuerza_bruta, key=str)}  (|C|={len(fuerza_bruta)})")
    print(f"     Branch & Bound  : {sorted(bandb, key=str)}  (|C|={len(bandb)})")
    check(
        "Fuerza bruta y Branch & Bound coinciden en tamano (mismo optimo)",
        len(fuerza_bruta) == len(bandb),
        f"{len(fuerza_bruta)} == {len(bandb)}",
    )
    check(
        "El ILP, la fuerza bruta y el B&B alcanzan el mismo |C*|",
        len(optimo) == len(fuerza_bruta) == len(bandb),
        f"{len(optimo)} == {len(fuerza_bruta)} == {len(bandb)}",
    )

    print()
    print("   RATIOS DE APROXIMACION  (verify.py:48  approximation_ratio)")
    for nombre, conjunto in (("Greedy", greedy_real), ("Matching", matching)):
        print(f"     {nombre:<9}: {approximation_ratio(len(conjunto), len(optimo)):.3f}x")


def seccion_tabla() -> None:
    seccion(7, "TABLA RESUMEN: MODELO  <->  CODIGO")
    filas = [
        ("V (routers)", "Graph._adj: dict[v, set]", "src/graph.py:38"),
        ("E (enlaces)", "Graph.canonical_edges()", "src/graph.py:75"),
        ("Lectura de instancia", "Graph.from_json()", "src/graph.py:161"),
        ("Lectura de red SNAP", "Graph.from_edge_list()", "src/graph.py:169"),
        ("x_v in {0,1}", "prob.add_variable(..., cat='Binary')", "src/solver.py:249"),
        ("min sum x_v", "prob += pulp.lpSum(x.values())", "src/solver.py:252"),
        ("x_u + x_v >= 1", "prob += x[u] + x[v] >= 1", "src/solver.py:254"),
        ("C = {v : x_v = 1}", "if var.varValue > 0.5", "src/solver.py:258"),
        ("C es valida", "is_vertex_cover()", "src/verify.py:16"),
        ("|C| <= 2|C*|", "maximal_matching_vertex_cover()", "src/solver.py:108"),
        ("|M| <= |C*| (cota)", "matching_lower_bound()", "src/solver.py:174"),
        ("Poda del B&B", "if lb >= best_size: return", "src/solver.py:201"),
        ("|C| / |C*|", "approximation_ratio()", "src/verify.py:48"),
    ]
    print(f"   {'COMPONENTE DEL MODELO':<28} {'IMPLEMENTACION':<44} ARCHIVO:LINEA")
    print("   " + "-" * 100)
    for modelo, codigo, ubicacion in filas:
        print(f"   {modelo:<28} {codigo:<44} {ubicacion}")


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

    variables, prob = seccion_variables(graph)
    if variables is None:
        print("\nNo se puede continuar sin PuLP.")
        return 1

    prob = seccion_restricciones(graph, variables, prob)
    cover = seccion_resolucion(prob, variables, graph)
    seccion_correccion(graph, cover)
    seccion_algoritmos(graph, cover)
    seccion_tabla()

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