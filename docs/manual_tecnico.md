```markdown
# Manual técnico — Vertex Cover IDS Placement

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet  
**Curso:** Algoritmos Avanzados — UNSAAC  
**Grupo:** 1  
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla  
**Repositorio:** https://github.com/AlDouuu13/VertexCover  
**Entrega:** Final

---

## 1. Propósito y alcance

Este manual describe la arquitectura interna, los contratos de cada módulo, las convenciones de diseño y los procedimientos de reproducción del sistema **Vertex Cover IDS Placement**. Está dirigido a quien deba mantener, extender o auditar el código.

El sistema resuelve el problema de **Cobertura de Vértices (Vertex Cover)** sobre una red modelada como grafo no dirigido, con la aplicación de ubicar el mínimo conjunto de routers donde instalar Sistemas de Detección de Intrusos (IDS) de modo que **todo enlace quede monitoreado por al menos un extremo**.

---

## 2. Arquitectura de módulos

```
VertexCover-main/
├── src/
│   ├── graph.py        # Estructura de grafo, I/O, generadores sintéticos
│   ├── solver.py       # 5 algoritmos de Vertex Cover + instrumentación
│   ├── verify.py       # Validación de coberturas y métricas
│   ├── gui_app.py      # Interfaz gráfica interactiva (Tkinter/Canvas, 5 pestañas)
│   └── gui_avances.py  # Pestaña "Avances 8–10" que ejecuta verificaciones
├── scripts/
│   ├── traza_modelo.py      # Trazabilidad modelo↔código (Avance 8)
│   └── validar_avance9.py   # Determinismo con PYTHONHASHSEED (Avance 9)
├── experiments/
│   ├── compare.py           # Comparación preliminar
│   ├── compare_entrega2.py  # Escalabilidad + redes reales (Entrega 2)
│   └── run_experiments.py   # Experimentos formales (Avance 10)
├── tests/                   # 65 pruebas automatizadas
├── data/instances/          # Instancias didácticas, sintéticas y reales
├── demo.py                  # CLI de demostración
├── gui.py                   # Lanzador de la GUI
└── pytest.ini               # Filtro de warnings de PuLP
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
- `gui_app.py` depende de `graph.py`, `solver.py`, `verify.py` y, opcionalmente, `gui_avances.py`.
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
| `num_edges` | `-> int` | `|E| = Σ grados / 2`. |
| `density` | `-> float` | `2|E| / (|V|(|V|-1))`, 0 si `|V| ≤ 1`. |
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
| `barabasi_albert` | `(n, m, seed=None)` (classmethod) | Preferential attachment. Total de aristas: `m + (n-m)*m`. |

#### Orden determinístico

Toda operación que dependa de orden usa `label_key(v)` / `str(v)` con desempate por tipo/repr para evitar `TypeError` entre `int` y `str`.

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
| `exact_vertex_cover_ilp(time_limit=60)` | ILP | Usa PuLP/CBC si está; si no, fallback a B&B. Devuelve `(cover, status)`. |
| `solve(algorithm="greedy_fast", **kwargs)` | — | Interfaz unificada. Devuelve dict con contrato. |

#### Contrato del dict devuelto por `solve()`

```python
{
    "algorithm": str,          # nombre del algoritmo
    "cover": set,              # conjunto de vértices
    "size": int,               # |cover|
    "time_ms": float,          # tiempo de pared en ms
    "memory_peak_kb": float,   # pico de tracemalloc en KB
    "is_valid": bool,          # verificado con is_vertex_cover
    "status": str,             # "OK" | "Optimal"
    "num_vertices": int,
    "num_edges": int,
}
```

**Garantías:**

- Si `is_valid=False` → lanza `RuntimeError` (nunca devuelve cobertura inválida).
- Si `algorithm == "matching"` y `|V| ≤ 20`: verifica `size ≤ 2·optimal_size` si se conoce el óptimo.
- `greedy_degree_vertex_cover_optimized` y `greedy_degree_vertex_cover` coinciden en tamaño para los mismos grafos.

---

### 3.3 `src/verify.py`

| Función | Complejidad | Contrato |
|---|---|---|
| `is_vertex_cover(graph, cover)` | O(V+E) | True si cubre todas las aristas. No materializa aristas. |
| `uncovered_edges(graph, cover, max_sample=None)` | O(V+E) | Aristas no cubiertas. `max_sample` corta temprano. |
| `approximation_ratio(cover_size, optimal_size)` | O(1) | `cover_size / optimal_size`, 1.0 si ambos 0, ∞ si opt=0 y cover>0. |
| `coverage_statistics(graph, cover)` | O(V+E) | Dict con `is_valid`, `total_vertices`, `total_edges`, `cover_size`, `vertex_coverage_fraction`, `edge_coverage_pct`, `uncovered_sample[:10]`. |

> **Nota:** `coverage_statistics` calcula `edge_coverage_pct` con el conteo **real** de aristas sin cubrir (no con el tamaño del sample truncado a 10).

---

### 3.4 `src/gui_app.py` y `src/gui_avances.py`

- `InteractiveGraphCanvas`: canvas Tkinter con zoom, pan, selección, hover y layout spring (networkx con fallback puro).
- `VertexCoverGUI`: ventana principal con **5 pestañas**:
  1. Topología Interactiva
  2. Comparativa de Algoritmos
  3. Análisis Estructural & Métricas
  4. Resultados / Routers IDS
  5. Verificación
- `VerificacionAvances`: ejecuta `scripts/traza_modelo.py`, `scripts/validar_avance9.py` y `python -m experiments.run_experiments` en subproceso, con salida en vivo y log en `experiments/results/`.

**Ejecución asíncrona:** todas las operaciones costosas se lanzan en `threading.Thread` y los resultados se aplican con `root.after(0, ...)`.

**Integración de pytest:** en la pestaña de Métricas, `_run_pytest_in_gui()` ejecuta `python -m pytest tests/ -v -W ignore::DeprecationWarning` en un hilo y vuelca la salida en un `ScrolledText`.

**Verificación formal en GUI:** la pestaña Verificación consume `is_vertex_cover` y `coverage_statistics` de `verify.py` y muestra un veredicto formal de la solución seleccionada.

---

## 4. Convenciones de diseño

### 4.1 Determinismo

- **`canonical_edges()`** es la única fuente de orden de aristas. Cualquier iteración sobre E debe usarla.
- **`label_key()`** (o `str(v)` con desempate por tipo/repr) es la única fuente de orden de vértices.
- **No usar `set` en bucles que afecten al resultado** sin ordenar antes.
- El heap del greedy optimizado usa tuplas de 5 campos `(-grado, str(v), type(v).__name__, repr(v), v)` para ser comparable incluso con tipos mixtos (`1` vs `"1"`).
- Los tests `test_c6_mismos_vertices_con_dos_semillas_de_hash` y `validar_avance9.py` verifican esto con `PYTHONHASHSEED ∈ {None, 0, 12345}`.

### 4.2 Reproducibilidad

- Todos los generadores aceptan `seed`.
- Los experimentos usan semillas fijas y repeticiones con barajado (`random.Random(2026)`).
- `run_experiments.py` escribe `entorno.json` con SHA-256 de cada archivo de datos.

### 4.3 Errores

- `ValueError` para entradas inválidas (JSON roto, auto-ciclos, etiquetas inválidas, aristas que referencian vértices no declarados).
- `TimeoutError` para B&B/ILP que agotan tiempo.
- `RuntimeError` para resultados internamente inconsistentes.

---

## 5. Instalación

```bash
python --version   # >= 3.10 (probado en 3.14.6/3.14.7)
pip install -r requirements.txt
```

`requirements.txt` incluye:

- `pulp>=2.8,<4` (ILP con CBC; fallback a B&B si falta).
- `matplotlib>=3.8` (gráficos).
- `networkx>=3.2` (layout, opcional).
- `numpy>=1.26` (gráficos).
- `pytest>=7.4` (65 tests).

**Fallbacks:**

- Si `pulp` no está o falla (p. ej. PuLP 4.x sin CBC), ILP usa Branch & Bound propio.
- Si `networkx` no está, la GUI usa layout puro.
- El sistema **nunca falla por dependencia opcional ausente**.

---

## 6. Reproducción de la evidencia

### 6.1 Tests

```bash
pytest tests/ -v
pytest tests/test_integracion.py -v
pytest tests/test_auditoria.py -v
```

Desde la GUI: botón **▶ Ejecutar pytest (65 tests)**, equivalente a:

```bash
python -m pytest tests/ -v -W ignore::DeprecationWarning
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
python gui.py
```

---

## 7. Instancias de datos

| Archivo | Tipo | `|V|` | `|E|` | Uso |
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
| `x_v ∈ {0,1}` | `prob.add_variable(..., cat="Binary")` / `LpVariable(cat="Binary")` | `test_ilp_example_small_optimo` |
| `min Σ x_v` | `prob += pulp.lpSum(...)` | `test_ilp_example_small_optimo` |
| `x_u + x_v ≥ 1` | `prob += variables[u] + variables[v] >= 1` | `test_traza_modelo_verifica_correspondencia` |
| `C = {v : x_v=1}` | `if var.varValue > 0.5` | `test_ilp_example_small_optimo` |
| C válida | `is_vertex_cover()` | `test_casos_con_referencia` |
| `|C| ≤ 2|C*|` | `maximal_matching_vertex_cover()` | `test_matching_maximal_nunca_supera_el_doble_del_optimo` |
| `|M| ≤ |C*|` | `matching_lower_bound()` | `test_trampa_greedy` |
| Poda B&B | `if lb >= best_size: return` | `test_tiempo_agotado_no_certifica_optimo` |
| Verificación formal en GUI | `VertexCoverGUI._run_verification()` | `test_validacion_y_porcentaje` |
| pytest integrado en GUI | `VertexCoverGUI._run_pytest_in_gui()` | `test_integracion.py` |
| Determinismo con tipos mixtos | `label_key()` + heap de 5 campos | `test_c6_mismos_vertices_con_dos_semillas_de_hash` |
| Rechazo de JSON inválido | `Graph.from_json()` + `demo.py` | `test_cli_rechaza_instancia` |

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
| ILP lento en n=10 (≈1 s) | Calentamiento de CBC | Es esperado; ignorar primer punto |
| `pulp` no instalado | Dependencia opcional | ILP usa B&B automáticamente |
| `TimeoutError` en B&B | Grafo muy grande | Usar greedy o matching |
| `LpVariable(...)` lanza `TypeError` | PuLP 4.x instalado | `pip install "pulp>=2.8,<4"` |
| `No solver available` | PuLP 4.x sin CBC | Fallback automático a B&B; fijar `pulp<4` |
| `prob.constraints` es método | PuLP 4.x | Ya manejado en `traza_modelo.py` |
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
```