# Manual técnico — Vertex Cover IDS Placement

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet
**Curso:** Algoritmos Avanzados — UNSAAC
**Grupo:** 1
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla
**Repositorio:** https://github.com/AlDouuu13/VertexCover
**Entrega:** 3 (Avance 11)

---

## 1. Propósito y alcance

Este manual describe la arquitectura interna, los contratos de cada módulo, las
convenciones de diseño y los procedimientos de reproducción del sistema
**Vertex Cover IDS Placement**. Está dirigido a quien deba mantener, extender o
auditar el código.

El sistema resuelve el problema de **Cobertura de Vértices (Vertex Cover)** sobre
una red modelada como grafo no dirigido, con la aplicación de ubicar el mínimo
conjunto de routers donde instalar Sistemas de Detección de Intrusos (IDS) de
modo que **todo enlace quede monitoreado por al menos un extremo**.

---

## 2. Arquitectura de módulos

```
VertexCover-main/
├── src/
│   ├── graph.py        # Estructura de grafo, I/O, generadores sintéticos
│   ├── solver.py       # 5 algoritmos de Vertex Cover + instrumentación
│   ├── verify.py       # Validación de coberturas y métricas
│   ├── gui_app.py      # Interfaz gráfica interactiva (Tkinter/Canvas)
│   └── gui_avances.py  # Pestaña "Avances 8–10" que ejecuta verificaciones
├── scripts/
│   ├── traza_modelo.py      # Trazabilidad modelo↔código (Avance 8)
│   └── validar_avance9.py   # Determinismo con PYTHONHASHSEED (Avance 9)
├── experiments/
│   ├── compare.py           # Comparación preliminar (Avance 2)
│   ├── compare_entrega2.py  # Escalabilidad + redes reales (Entrega 2)
│   └── run_experiments.py   # Experimentos formales (Avance 10)
├── tests/                   # 65 pruebas automatizadas
├── data/instances/          # Instancias didácticas, sintéticas y reales
├── demo.py                  # CLI de demostración
└── gui.py                   # Lanzador de la GUI
```

### Dependencias entre módulos

```
graph.py  ←── solver.py ──→ verify.py
   ↑              ↑
   └── gui_app.py ┘
   ↑
scripts/, experiments/, tests/ (usan todo)
```

- `graph.py` no depende de nadie (capa base).
- `solver.py` depende de `graph.py` y `verify.py`.
- `verify.py` depende de `graph.py`.
- `gui_app.py` depende de `graph.py`, `solver.py`, `verify.py`, `gui_avances.py`.
- Los scripts/experimentos/tests orquestan las capas anteriores.

---

## 3. Contratos de los módulos

### 3.1 `src/graph.py`

#### Clase `Graph`

Representación interna: `dict[Hashable, set]` (lista de adyacencia).

| Método | Firma | Contrato |
|---|---|---|
| `__init__` | `(vertices=(), edges=())` | Construye el grafo. Rechaza auto-ciclos con `ValueError`. |
| `add_vertex` | `(v) -> None` | Idempotente. |
| `add_edge` | `(u, v) -> None` | Rechaza `u == v`. Añade en ambas direcciones. |
| `remove_edge` | `(u, v) -> None` | Idempotente (`discard`). |
| `vertices` | `-> set` | Copia del conjunto de vértices. |
| `canonical_edges` | `-> list[tuple]` | Aristas ordenadas por `label_key`. **Determinístico.** |
| `neighbors` | `(v) -> set` | Copia de vecinos. |
| `degree` | `(v) -> int` | Grado de `v` (0 si no existe). |
| `num_vertices` | `-> int` | Cardinalidad de V. |
| `num_edges` | `-> int` | |E| = Σ grados / 2. |
| `density` | `-> float` | 2|E| / (|V|(|V|-1)), 0 si |V|≤1. |
| `is_edge` | `(u, v) -> bool` | True si la arista existe. |
| `copy` | `-> Graph` | Copia profunda de la adyacencia. |
| `subgraph` | `(subset) -> Graph` | Subgrafo inducido. |
| `top_degree_subgraph` | `(top_k=100) -> Graph` | Subgrafo de los k vértices de mayor grado. |
| `ego_subgraph` | `(center, radius=1) -> Graph` | Vecindario BFS de radio k. |
| `from_json` | `(path) -> Graph` (classmethod) | Carga y valida JSON. Lanza `ValueError` con detalle. |
| `from_edge_list` | `(path, delimiter=None, comment_char="#", max_edges=None)` | Carga SNAP/edgelist. Ignora comentarios y columnas extra. |
| `to_dict` | `(name, description) -> dict` | Serialización canónica. |
| `save_json` | `(path, name, description) -> None` | Escritura determinística. |
| `random_graph` | `(n, p, seed=None)` (static) | Erdős–Rényi G(n,p). |
| `barabasi_albert` | `(n, m, seed=None)` (static) | Preferential attachment. |

#### Función `label_key(v)`

```python
def label_key(v):
    return str(v), type(v).__name__
```

Orden total determinístico entre etiquetas int y str, incluso `1` vs `"1"`.
**Toda operación que dependa de orden debe usar esta función.**

---

### 3.2 `src/solver.py`

#### Clase `VertexCoverSolver`

| Método | Complejidad | Contrato |
|---|---|---|
| `greedy_degree_vertex_cover()` | O(V·E) | Greedy clásico por grado. Baseline. |
| `greedy_degree_vertex_cover_optimized()` | O((V+E) log V) | Heap con actualización perezosa. Determinístico. |
| `maximal_matching_vertex_cover()` | O(V + E log E) | 2-aproximación determinística. |
| `exact_vertex_cover_bruteforce(max_vertices=20)` | O(2^V · E) | Óptimo exhaustivo. `ValueError` si V > max_vertices. |
| `exact_vertex_cover_branch_and_bound(time_limit=30.0)` | exp. podado | Óptimo con cota de matching. `TimeoutError` si agota tiempo. |
| `exact_vertex_cover_ilp(time_limit=60)` | ILP | Usa HiGHS si está; si no, fallback a B&B. Devuelve `(cover, status)`. |
| `solve(algorithm="greedy_fast", **kwargs)` | — | Interfaz unificada. Devuelve dict con contrato (ver §3.4). |

#### Contrato del dict devuelto por `solve()`

```python
{
    "algorithm": str,          # nombre del algoritmo
    "cover": set,              # conjunto de vértices
    "size": int,               # |cover|
    "time_ms": float,          # tiempo de pared en ms
    "memory_peak_kb": float,   # pico de tracemalloc en KB
    "is_valid": bool,          # verificado con is_vertex_cover
    "status": str,             # "OK" | "Optimal" (ILP)
    "optimal_size": int|None,  # |C*| si |V|≤20, si no None
    "num_vertices": int,
    "num_edges": int,
}
```

**Garantías:**
- Si `is_valid=False` → lanza `RuntimeError` (nunca devuelve cobertura inválida).
- Si `|V| ≤ 20`: `optimal_size` no es None y se verifica contra fuerza bruta.
- Si `algorithm == "matching"` y `|V| ≤ 20`: verifica `size ≤ 2·optimal_size`.

---

### 3.3 `src/verify.py`

| Función | Complejidad | Contrato |
|---|---|---|
| `is_vertex_cover(graph, cover)` | O(V+E) | True si cubre todas las aristas. No materializa aristas. |
| `uncovered_edges(graph, cover, max_sample=None)` | O(V+E) | Aristas no cubiertas. `max_sample` corta temprano. |
| `approximation_ratio(cover_size, optimal_size)` | O(1) | `cover_size / optimal_size`, 1.0 si ambos 0, ∞ si opt=0 y cover>0. |
| `coverage_statistics(graph, cover)` | O(V+E) | Dict con is_valid, total_vertices, total_edges, cover_size, vertex_coverage_fraction, edge_coverage_pct, uncovered_sample[:10]. |

---

### 3.4 `src/gui_app.py` y `src/gui_avances.py`

- `InteractiveGraphCanvas`: canvas Tkinter con zoom, pan, selección, hover, layout spring (networkx con fallback puro).
- `VertexCoverGUI`: ventana principal. Pestañas: Topología, Comparativa, Métricas, Avances 8–10.
- `VerificacionAvances`: ejecuta `scripts/traza_modelo.py`, `scripts/validar_avance9.py` y `python -m experiments.run_experiments` en subproceso, con salida en vivo y log en `experiments/results/`.

**Ejecución asíncrona:** todas las operaciones costosas se lanzan en `threading.Thread` y los resultados se aplican con `root.after(0, ...)`.

---

## 4. Convenciones de diseño

### 4.1 Determinismo

- **`canonical_edges()`** es la única fuente de orden de aristas. Cualquier iteración sobre E debe usarla.
- **`label_key()`** es la única fuente de orden de vértices.
- **No usar `set` en bucles que afecten al resultado** sin ordenar antes.
- Los tests `test_c6_mismos_vertices_con_dos_semillas_de_hash` y `validar_avance9.py` verifican esto con `PYTHONHASHSEED ∈ {None, 0, 12345}`.

### 4.2 Reproducibilidad

- Todos los generadores aceptan `seed`.
- Los experimentos usan semillas fijas y repeticiones con barajado (`random.Random(2026)`).
- `run_experiments.py` escribe `entorno.json` con SHA-256 de cada archivo de datos.

### 4.3 Errores

- `ValueError` para entradas inválidas (JSON roto, auto-ciclos, etiquetas inválidas).
- `TimeoutError` para B&B/ILP que agotan tiempo.
- `RuntimeError` para resultados internamente inconsistentes (nunca debería ocurrir).

---

## 5. Instalación

```bash
# Requisitos
python --version   # >= 3.10 (probado en 3.14.7)
pip install -r requirements.txt
```

`requirements.txt` incluye:
- `pulp` (ILP, opcional pero recomendado)
- `matplotlib` (gráficos)
- `networkx` (layout, opcional)
- `numpy` (gráficos)
- `pytest` (tests)

**Fallbacks:** si `pulp` no está, ILP usa B&B. Si `networkx` no está, la GUI usa layout puro. El sistema **nunca falla por dependencia opcional ausente**.

---

## 6. Reproducción de la evidencia

### 6.1 Tests

```bash
# Suite completa (65 pruebas)
pytest tests/ -q

# Con verificación de determinismo (3 seeds)
python scripts/validar_avance9.py

# Solo integración
pytest tests/test_integracion.py -q

# Solo auditoría
pytest tests/test_auditoria.py -q
```

### 6.2 Trazabilidad modelo↔código (Avance 8)

```bash
python scripts/traza_modelo.py
# Esperado: "VEREDICTO: 17/17 comprobaciones de correspondencia aprobadas"
```

### 6.3 Experimentos (Avance 10)

```bash
python -m experiments.run_experiments
# Genera en experiments/results/avance10/:
#   mediciones.csv, resumen.csv, entorno.json,
#   calidad.png, tiempos.png, avance10.md, avance10.tex
```

### 6.4 Comparativas históricas

```bash
python experiments/compare.py            # Avance 2
python experiments/compare_entrega2.py   # Entrega 2
```

### 6.5 CLI y GUI

```bash
python demo.py --instance data/instances/example_small.json --algorithm all
python demo.py --instance data/instances/real/as20000102.txt --algorithm greedy_fast
python demo.py --random 100 0.1 --seed 42
python demo.py --barabasi 100 3 --seed 42
python demo.py --gui
```

---

## 7. Instancias de datos

| Archivo | Tipo | |V| | |E| | Uso |
|---|---|---|---|---|---|
| `example_small.json` | didáctica | 6 | 6 | Traza manual Avance 1 |
| `network_backbone_18.json` | sintética BA | 18 | 32 | Backbone |
| `ciclo_c6.json` | sintética | 6 | 6 | Matching alcanza 2·OPT |
| `trampa_greedy.json` | adversaria | 28 | 20 | Greedy falla (16 vs 12) |
| `real/as20000102.txt` | SNAP AS-733 | 6 474 | 12 572 | Red real |
| `real/as-caida20071105.txt` | SNAP CAIDA | 26 475 | 53 381 | Red real masiva |

**SHA-256** registrado en `entorno.json` para reproducibilidad.

---

## 8. Matriz de trazabilidad (modelo ↔ código ↔ test)

| Componente del modelo | Implementación | Test que lo cubre |
|---|---|---|
| V (routers) | `Graph._adj` | `test_add_edge_updates_both_adjacency_lists` |
| E (enlaces) | `Graph.canonical_edges()` | `test_num_vertices_and_edges` |
| x_v ∈ {0,1} | `prob.add_variable(..., cat="Binary")` | `test_ilp_example_small_optimo` |
| min Σ x_v | `prob += pulp.lpSum(...)` | `test_ilp_example_small_optimo` |
| x_u + x_v ≥ 1 | `prob += variables[u] + variables[v] >= 1` | `test_traza_modelo_verifica_correspondencia` |
| C = {v : x_v=1} | `if x.value() > 0.5` | `test_ilp_example_small_optimo` |
| C válida | `is_vertex_cover()` | `test_casos_con_referencia` |
| |C| ≤ 2|C*| | `maximal_matching_vertex_cover()` | `test_matching_maximal_nunca_supera_el_doble_del_optimo` |
| |M| ≤ |C*| | `matching_lower_bound()` | `test_trampa_greedy` |
| Poda B&B | `if lb >= best_size: return` | `test_tiempo_agotado_no_certifica_optimo` |

---

## 9. Mantenimiento y extensión

### Añadir un algoritmo nuevo

1. Implementarlo en `VertexCoverSolver` siguiendo el contrato de `solve()`.
2. Añadir el caso en `solve()`.
3. Añadir test en `test_solver.py` o `test_entrega2.py` con caso básico, límite y adversario.
4. Verificar `is_vertex_cover` en el test.
5. Si aplica, añadir a `run_experiments.py` y regenerar `avance10.md`.

### Añadir una instancia

1. Colocarla en `data/instances/` (JSON) o `data/instances/real/` (txt).
2. Si es JSON, validar con `Graph.from_json`.
3. Añadir al `preset_combo` de `gui_app.py` si debe aparecer en la GUI.
4. Regenerar `entorno.json` (se hace automáticamente al correr `run_experiments.py`).

### Añadir una métrica

1. Implementarla en `verify.py`.
2. Exponerla en `coverage_statistics()` si aplica.
3. Consumirla en `gui_app.py::_update_metrics_tab()`.
4. Añadir test.

---

## 10. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ModuleNotFoundError: src` | Ejecutar desde otro directorio | `cd` a la raíz del repo |
| `FileNotFoundError: data/instances/...` | CWD incorrecto (GUI) | Lanzar desde la raíz |
| ILP lento en n=10 (≈1 s) | Calentamiento de HiGHS | Es esperado; hacer warm-up o ignorar primer punto |
| `pulp` no instalado | Dependencia opcional | ILP usa B&B automáticamente |
| `TimeoutError` en B&B | Grafo muy grande | Usar greedy o matching |
| Tests fallan con hash distinto | Falta determinismo | Revisar `canonical_edges` y `label_key` |

---

## 11. Referencias

- Karp, R. M. (1972). *Reducibility among combinatorial problems*.
- Vazirani, V. V. (2001). *Approximation Algorithms*. Springer.
- CAIDA AS Relationships Dataset: https://www.caida.org/catalog/datasets/as-relationships/
- SNAP Stanford: https://snap.stanford.edu/data/
- PuLP: https://coin-or.github.io/pulp/

---

**Fin del manual técnico.**