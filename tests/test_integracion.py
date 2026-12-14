"""
test_integracion.py
-------------------
Pruebas de INTEGRACIÓN para el Avance 9.

A diferencia de las pruebas unitarias (test_graph, test_solver, test_entrega2),
estas pruebas verifican el sistema COMPLETO de punta a punta:

    archivo -> Graph -> Solver -> verify -> salida en consola

Se ejecuta el CLI real (`demo.py`) como proceso externo con `subprocess`,
y se comprueba que:

  1. El flujo completo funciona sobre la instancia didáctica (4 algoritmos).
  2. La salida del CLI coincide con la ejecución directa del núcleo.
  3. Las entradas inválidas fallan con código de error y mensaje claro.
  4. Las instancias aleatorias son reproducibles con la misma semilla.
  5. El sistema procesa una red REAL de Internet (SNAP AS-733, 6474 routers).
  6. El script de trazabilidad modelo<->código (Avance 8) pasa sus 17 checks.
  7. El pipeline interno (Graph -> solve -> verify) es coherente.
  8. La exportación JSON es recargable sin pérdida (round-trip).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from src.graph import Graph
from src.solver import VertexCoverSolver
from src.verify import approximation_ratio, is_vertex_cover

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable

EXAMPLE = ROOT / "data" / "instances" / "example_small.json"
SNAP_AS733 = ROOT / "data" / "instances" / "real" / "as20000102.txt"
TRAZA = ROOT / "scripts" / "traza_modelo.py"

# Expresión regular que captura el tamaño de la cobertura en la salida del CLI
RE_SIZE = re.compile(r"Routers IDS seleccionados \(\|C\|\):\s*([\d,]+)")


def ejecutar_cli(*args: str, timeout: int = 180) -> subprocess.CompletedProcess:
    """Ejecuta `python demo.py ...` como proceso externo, desde la raíz del repo."""
    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    return subprocess.run(
        [PYTHON, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=entorno,
    )


def tamanos_de_salida(salida: str) -> list[int]:
    """Extrae, en orden, los |C| que imprime el CLI."""
    return [int(m.replace(",", "")) for m in RE_SIZE.findall(salida)]


# ----------------------------------------------------------------------
# 1. Flujo completo sobre la instancia didáctica
# ----------------------------------------------------------------------
def test_cli_instancia_didactica_ejecuta_los_cuatro_algoritmos():
    r = ejecutar_cli("demo.py", "--instance", str(EXAMPLE), "--algorithm", "all")

    assert r.returncode == 0, f"El CLI falló:\n{r.stderr}"
    assert "|V| (Routers) = 6" in r.stdout
    assert "|E| (Enlaces) = 6" in r.stdout

    tamanos = tamanos_de_salida(r.stdout)
    assert len(tamanos) == 4, f"Se esperaban 4 algoritmos, se obtuvieron {tamanos}"

    # greedy=3, matching=4, ilp=3, fuerza bruta=3
    assert tamanos == [3, 4, 3, 3], f"Tamaños inesperados: {tamanos}"

    # Los cuatro resultados deben declararse válidos
    assert r.stdout.count("SÍ") >= 4, "No todos los algoritmos reportaron cobertura válida"


# ----------------------------------------------------------------------
# 2. La salida del CLI coincide con la ejecución directa del núcleo
# ----------------------------------------------------------------------
def test_cli_coincide_con_el_nucleo():
    r = ejecutar_cli("demo.py", "--instance", str(EXAMPLE), "--algorithm", "all")
    assert r.returncode == 0, r.stderr
    tamanos_cli = tamanos_de_salida(r.stdout)

    graph = Graph.from_json(EXAMPLE)
    solver = VertexCoverSolver(graph)

    esperados = [
        len(solver.solve("greedy_fast")["cover"]),
        len(solver.solve("matching")["cover"]),
        len(solver.solve("ilp")["cover"]),
        len(solver.solve("bruteforce")["cover"]),
    ]

    assert tamanos_cli == esperados, (
        f"El CLI reportó {tamanos_cli} pero el núcleo calcula {esperados}"
    )


# ----------------------------------------------------------------------
# 3. Manejo de entradas inválidas
# ----------------------------------------------------------------------
def test_cli_archivo_inexistente_falla_con_mensaje():
    r = ejecutar_cli("demo.py", "--instance", "no/existe/instancia.json")
    assert r.returncode != 0
    assert "No se encontró" in (r.stderr + r.stdout)


def test_cli_sin_entrada_falla():
    r = ejecutar_cli("demo.py")
    assert r.returncode != 0
    assert "Debes indicar" in (r.stderr + r.stdout)


# ----------------------------------------------------------------------
# 4. Reproducibilidad con semilla
# ----------------------------------------------------------------------
def test_cli_semilla_reproducible():
    args = ("demo.py", "--random", "20", "0.3", "--seed", "42", "--algorithm", "greedy_fast")
    r1 = ejecutar_cli(*args)
    r2 = ejecutar_cli(*args)

    assert r1.returncode == 0 and r2.returncode == 0
    assert tamanos_de_salida(r1.stdout) == tamanos_de_salida(r2.stdout)
    assert "|V| (Routers) = 20" in r1.stdout


# ----------------------------------------------------------------------
# 5. Integración con una red REAL de Internet (escala)
# ----------------------------------------------------------------------
def test_cli_red_real_snap_as733():
    r = ejecutar_cli(
        "demo.py", "--instance", str(SNAP_AS733), "--algorithm", "greedy_fast", timeout=300
    )
    assert r.returncode == 0, r.stderr
    assert "|V| (Routers) = 6,474" in r.stdout
    assert "|E| (Enlaces) = 12,572" in r.stdout

    # Regresión: el greedy determinista debe seguir dando exactamente 1055 routers
    assert tamanos_de_salida(r.stdout) == [1055]
    assert "SÍ" in r.stdout


# ----------------------------------------------------------------------
# 6. El script de trazabilidad del Avance 8 pasa todas sus comprobaciones
# ----------------------------------------------------------------------
def test_traza_modelo_verifica_correspondencia():
    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    r = subprocess.run(
        [PYTHON, str(TRAZA)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        env=entorno,
    )
    assert r.returncode == 0, f"La traza falló:\n{r.stdout}\n{r.stderr}"
    assert "17/17 comprobaciones de correspondencia aprobadas" in r.stdout


# ----------------------------------------------------------------------
# 7. Pipeline interno: Graph -> solve -> verify
# ----------------------------------------------------------------------
def test_pipeline_completo_en_proceso():
    graph = Graph.from_json(EXAMPLE)
    solver = VertexCoverSolver(graph)

    resultado = solver.solve("greedy_fast")

    # Contrato del diccionario de resultados
    for clave in (
        "algorithm", "cover", "size", "time_ms",
        "memory_peak_kb", "is_valid", "status",
        "num_vertices", "num_edges",
    ):
        assert clave in resultado, f"Falta la clave '{clave}' en el resultado"

    assert resultado["size"] == 3
    assert resultado["is_valid"] is True
    assert resultado["num_vertices"] == 6
    assert resultado["num_edges"] == 6
    assert is_vertex_cover(graph, resultado["cover"])
    assert approximation_ratio(resultado["size"], 3) == pytest.approx(1.0)
    assert resultado["time_ms"] >= 0.0


# ----------------------------------------------------------------------
# 8. Exportación JSON recargable (round-trip sin pérdida)
# ----------------------------------------------------------------------
def test_exportacion_json_es_recargable(tmp_path):
    original = Graph.from_json(EXAMPLE)
    destino = tmp_path / "reexportada.json"

    original.save_json(destino, name="roundtrip", description="prueba de integración")
    recargada = Graph.from_json(destino)

    assert recargada.num_vertices() == original.num_vertices()
    assert recargada.num_edges() == original.num_edges()
    assert recargada.canonical_edges() == original.canonical_edges()
    assert set(recargada.vertices) == set(original.vertices)
