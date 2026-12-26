import json
import os
import sys
from itertools import combinations
from subprocess import run

import pytest

from src.graph import Graph
from src.solver import VertexCoverSolver
from src.verify import coverage_statistics, is_vertex_cover


@pytest.mark.parametrize(("graph", "opt"), [
    (Graph(), 0),
    (Graph(["a", "b"]), 0),
    (Graph(edges=[(1, "1")]), 1),
    (Graph(edges=[("centro", i) for i in range(7)]), 1),
    (Graph(edges=combinations(range(6), 2)), 5),
    (Graph(edges=zip("zbrayu", "brayuz")), 3),
])
def test_casos_con_referencia(graph, opt):
    for name in ("bruteforce", "ilp", "greedy_fast", "greedy_legacy", "matching"):
        res = VertexCoverSolver(graph).solve(name)
        assert is_vertex_cover(graph, res["cover"])
        if name in ("bruteforce", "ilp"):
            assert res["size"] == opt
        elif name == "matching":
            assert res["size"] <= 2 * opt
        else:
            assert res["size"] >= opt


def test_trampa_greedy():
    # Cada componente tiene un camino de cinco vértices y una arista aislada.
    # El centro del camino gana el desempate. Tres aristas disjuntas por
    # componente certifican la cota inferior, alcanzable con tres vértices.
    g = Graph()
    certificate = set()
    for i in range(4):
        a, b, c, d, e, f, h = [f"{v}{i}" for v in "abcdefh"]
        for u, v in [(d, b), (b, a), (a, c), (c, e), (f, h)]:
            g.add_edge(u, v)
        certificate.update((b, c, f))
    solver = VertexCoverSolver(g)
    assert is_vertex_cover(g, certificate) and len(certificate) == 12
    for name in ("greedy_fast", "greedy_legacy"):
        assert solver.solve(name)["size"] == 16
    assert solver.solve("ilp")["size"] == 12


@pytest.mark.parametrize("payload", [
    "{", {"vertices": ["a"], "edges": [["a", "a"]]},
    {"vertices": ["a"], "edges": [["a", "b"]]},
    {"vertices": [True], "edges": []}, {"vertices": [[]], "edges": []},
    {"vertices": [""], "edges": []}, {"vertices": ["a"], "edges": ["ab"]},
])
def test_cli_rechaza_instancia(tmp_path, payload):
    path = tmp_path / "red.json"
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    result = run([sys.executable, "demo.py", "--instance", str(path)], capture_output=True)
    assert result.returncode != 0 and b"Error" in result.stderr
    assert b"Traceback" not in result.stderr


def test_validacion_y_porcentaje():
    g = Graph(edges=combinations(range(6), 2))
    assert not is_vertex_cover(g, {0, 1})        # K6: {0,1} no cubre aristas 2..5
    assert is_vertex_cover(g, set(range(5)))     # 5 de 6 sí cubre K6
    assert coverage_statistics(g, set())["edge_coverage_pct"] == 0
    assert len(coverage_statistics(g, set())["uncovered_sample"]) == 10


def test_tiempo_agotado_no_certifica_optimo():
    with pytest.raises(TimeoutError):
        VertexCoverSolver(Graph(edges=[("a", "b")])).exact_vertex_cover_branch_and_bound(0)


def test_barabasi_agrega_m_enlaces_por_router():
    assert Graph.barabasi_albert(50, 3, seed=42).num_edges() == 3 + 47 * 3


def test_c6_mismos_vertices_con_dos_semillas_de_hash():
    program = """
from src.graph import Graph
from src.solver import VertexCoverSolver
g = Graph(vertices=set('zbrayu'), edges=set(zip('zbrayu', 'brayuz')))
solver = VertexCoverSolver(g)
for name in ('greedy_legacy', 'greedy_fast', 'matching', 'bruteforce'):
    print(name, sorted(solver.solve(name)['cover']))
"""
    outputs = []
    for seed in ("0", "12345"):
        result = run([sys.executable, "-c", program], capture_output=True, check=True,
                     env={**os.environ, "PYTHONHASHSEED": seed})
        outputs.append(result.stdout)
    assert outputs[0] == outputs[1]
