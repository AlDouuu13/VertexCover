# Informe final — Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet
**Curso:** Algoritmos Avanzados — UNSAAC
**Grupo:** 1
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla
**Docente:** Héctor Eduardo Ugarte Rojas
**Repositorio:** https://github.com/AlDouuu13/VertexCover
**Entrega:** 3 (Avance 11)

---

## Resumen

Este informe consolida el proyecto de **Cobertura de Vértices (Vertex Cover)**
aplicado a la ubicación de Sistemas de Detección de Intrusos (IDS) en redes de
routers. El sistema implementa cinco algoritmos (greedy legacy, greedy
optimizado con heap, matching maximal 2-aproximado, ILP exacto y fuerza bruta),
los valida con 65 pruebas automatizadas y los evalúa sobre instancias
didácticas, sintéticas y redes reales de Internet (SNAP AS-733 y CAIDA BGP,
hasta 26 475 sistemas autónomos). Los resultados muestran que el greedy
optimizado escala a redes masivas (344 ms para 26 475 nodos) con coberturas
cercanas al 14 % de los routers, mientras que el matching garantiza ≤ 2× el
óptimo y el B&B con cota de matching resuelve exactamente instancias medianas.
La reproducibilidad está garantizada por determinismo (canonical_edges,
label_key), 3 seeds de PYTHONHASHSEED, y un `entorno.json` con SHA-256 de cada
archivo de datos.

**Palabras clave:** Vertex Cover, NP-duro, 2-aproximación, matching maximal,
Branch & Bound, ILP, redes de Internet, IDS, reproducibilidad.

---

## 1. Introducción

### 1.1 Motivación

La seguridad de redes requiere monitorear enlaces para detectar intrusiones.
Instalar un IDS en cada router es costoso; instalar en un subconjunto óptimo que
cubra todos los enlaces es el problema de **Cobertura de Vértices**.

### 1.2 Problema

Dado un grafo no dirigido G = (V, E), encontrar C ⊆ V de cardinalidad mínima
tal que toda arista tenga al menos un extremo en C.

### 1.3 Objetivos

- **General:** resolver Vertex Cover sobre redes de Internet y evaluar el
  trade-off calidad/tiempo.
- **Específicos:**
  1. Implementar 5 algoritmos con garantías conocidas.
  2. Validar corrección con 65 pruebas (básicas, límite, adversas, escala).
  3. Evaluar sobre redes reales (SNAP, CAIDA).
  4. Documentar modelo, técnica avanzada y reproducibilidad.
  5. Demostrar trazabilidad modelo↔código.

### 1.4 Contribuciones

- Sistema completo (GUI + CLI + scripts) reproducible.
- Trazabilidad modelo↔código con 17 comprobaciones automáticas.
- Determinismo verificado con 3 seeds de PYTHONHASHSEED.
- 201 mediciones con entorno sellado (SHA-256).
- Discusión honesta de limitaciones y amenazas a la validez.

---

## 2. Modelo computacional

### 2.1 Entradas

- Grafo G = (V, E) no dirigido, simple, no ponderado.
- V: routers. E: enlaces.
- Formatos: JSON (`{"vertices": [...], "edges": [...]}`) o edgelist SNAP.

### 2.2 Salidas

- C ⊆ V: conjunto de routers con IDS.
- |C|: cardinalidad.
- Validez: `is_vertex_cover(G, C)`.

### 2.3 Formulación ILP

```
min  Σ_{v∈V} x_v
s.a. x_u + x_v ≥ 1    ∀ (u,v) ∈ E
     x_v ∈ {0,1}       ∀ v ∈ V
```

### 2.4 Supuestos

- Red no dirigida (BGP real es dirigido; se colapsa).
- Enlaces no ponderados (todos importan igual).
- Costo uniforme de instalación.
- Topología estática.

### 2.5 Correspondencia modelo↔código

| Modelo | Código | Verificación |
|---|---|---|
| V | `Graph._adj` | `test_add_edge_updates_both_adjacency_lists` |
| E | `Graph.canonical_edges()` | `test_num_vertices_and_edges` |
| x_v ∈ {0,1} | `prob.add_variable(..., cat="Binary")` | `test_ilp_example_small_optimo` |
| min Σ x_v | `prob += pulp.lpSum(...)` | `test_ilp_example_small_optimo` |
| x_u+x_v ≥ 1 | `prob += variables[u] + variables[v] >= 1` | `traza_modelo.py` |
| C = {v : x_v=1} | `if x.value() > 0.5` | `test_ilp_example_small_optimo` |
| C válida | `is_vertex_cover()` | `test_casos_con_referencia` |

**Evidencia:** `scripts/traza_modelo.py` → 17/17 comprobaciones aprobadas.

---

## 3. Algoritmos

### 3.1 Greedy por grado (legacy)

Complejidad O(V·E). En cada paso elige el vértice de mayor grado residual.

**Ventaja:** simple. **Desventaja:** sin garantía de aproximación.

### 3.2 Greedy optimizado con heap perezoso

Complejidad O((V+E) log V). Mantiene un max-heap de grados; al extraer un
vértice, si el grado cambió, lo reinserta (actualización perezosa).

**Ventaja:** rápido, escala a 26k nodos. **Desventaja:** sin garantía.

### 3.3 Matching maximal (2-aproximación)

Complejidad O(V + E log E). Recorre aristas canónicas y añade ambos extremos
si están libres.

**Garantía:** |C| ≤ 2|C*| (demostrada en §4 de `avance9_validacion.md`).

### 3.4 ILP exacto (HiGHS)

Resuelve la formulación ILP. Fallback a B&B si HiGHS no está disponible.

**Ventaja:** óptimo certificado. **Desventaja:** no escala > ~500 nodos.

### 3.5 Branch & Bound con cota de matching

Complejidad exponencial podada. Cota inferior: |M| ≤ |C*|. Ramifica por el
vértice de mayor grado.

**Ventaja:** exacto, rápido en instancias medianas. **Desventaja:** no escala
a miles de nodos.

### 3.6 Fuerza bruta

Complejidad O(2^V · E). Solo para |V| ≤ 20. Referencia de validación.

### 3.7 Tabla comparativa

| Algoritmo | Complejidad | Garantía | Escala | Uso |
|---|---|---|---|---|
| Greedy legacy | O(V·E) | Ninguna | Alta | Referencia |
| Greedy optimizado | O((V+E) log V) | Ninguna | Muy alta | Producción |
| Matching maximal | O(V + E log E) | ≤ 2× OPT | Alta | Garantía |
| B&B | Exp. podado | Óptimo | Media | Exacto mediano |
| ILP (HiGHS) | ILP | Óptimo | Media | Exacto certificado |
| Fuerza bruta | O(2^V·E) | Óptimo | ≤ 20 | Referencia |

---

## 4. Validación

### 4.1 Pirámide de pruebas

| Nivel | Cantidad | Herramienta |
|---|---|---|
| Unitarias | 38+ | pytest |
| Integración | 9 | pytest + subprocess |
| Sistema | incluido | CLI sobre SNAP/CAIDA |
| **Total** | **65** | pytest |

### 4.2 Categorías

- **Básicas:** example_small, K3, K_n, JSON.
- **Límite:** grafo vacío, una arista, aislados, componentes desconectadas.
- **Adversarias:** estrella, trampa_greedy, 10 semillas de matching ≤ 2·OPT.
- **Escala:** G(300), SNAP AS-733 (6 474 nodos).
- **Integración:** CLI en subproceso, 4 algoritmos, tamaños 3/4/3/3.
- **Determinismo:** 65 tests × 3 seeds de PYTHONHASHSEED.

### 4.3 Resultados

```
$ pytest tests/ -q
65 passed in ~9.4s

$ python scripts/validar_avance9.py
PYTHONHASHSEED=predeterminada · 65 passed
PYTHONHASHSEED=0 · 65 passed
PYTHONHASHSEED=12345 · 65 passed
```

### 4.4 Trazabilidad modelo↔código

```
$ python scripts/traza_modelo.py
VEREDICTO: 17/17 comprobaciones de correspondencia aprobadas
```

---

## 5. Experimentos

### 5.1 Metodología (Avance 10)

- **Instancias:** 24 (4 didácticas/sintéticas + 18 ER/BA + 2 AS reales).
- **Repeticiones:** 3 por par (instancia, algoritmo).
- **Semillas:** 17, 42, 91 (ER y BA); 2026 (barajado de orden).
- **Medición:** `time.perf_counter` + `tracemalloc`.
- **Entorno sellado:** `entorno.json` con SHA-256, versiones, motor.

### 5.2 Calidad

| Instancia | Greedy | Matching | OPT | Ratio G | Ratio M |
|---|---|---|---|---|---|
| example_small | 3 | 4 | 3 | 1.000 | 1.333 |
| network_backbone_18 | 7 | 14 | 7 | 1.000 | 2.000 |
| ciclo_c6 | 3 | 6 | 3 | 1.000 | 2.000 |
| trampa_greedy | 16 | 24 | 12 | 1.333 | 2.000 |

**Lectura:** el matching alcanza la cota 2× en 3 de 4 instancias; el greedy
falla en `trampa_greedy` (16 vs 12). El matching tiene garantía; el greedy no.

### 5.3 Escalabilidad (sintético)

| n | \|E\| | Greedy (ms) | Matching (ms) | ILP (ms) |
|---|---|---|---|---|
| 10 | 8 | 0.10 | 0.06 | 1127.6* |
| 20 | 36 | 0.15 | 0.24 | 14.7 |
| 50 | 247 | 0.70 | 2.83 | 206.1 |
| 200 | 3946 | 4.49 | 39.28 | — |
| 500 | 24857 | 29.32 | 299.07 | — |

*Calentamiento de HiGHS en primera invocación.

**Lectura:** greedy domina en tiempo (10× más rápido que matching a n=500).
Ambos escalan polinomialmente. ILP explota después de n=50.

### 5.4 Redes reales

| Red | \|V\| | \|E\| | Greedy | % | Tiempo | Matching | % | Ratio |
|---|---|---|---|---|---|---|---|---|
| example_small | 6 | 6 | 3 | 50.0 | 0.05 | 4 | 66.7 | 1.33 |
| network_backbone_18 | 18 | 32 | 7 | 38.9 | 0.13 | 14 | 77.8 | 2.00 |
| SNAP AS-733 | 6474 | 12572 | 1055 | 16.3 | 50.71 | 1904 | 29.4 | 1.81 |
| SNAP CAIDA BGP | 26475 | 53381 | 3695 | 14.0 | 344.15 | 6948 | 26.2 | 1.88 |

**Lectura:** en CAIDA (26 475 AS), greedy instala IDS en 14% de routers y
cubre 100% de enlaces en 344 ms. Evidencia de escalabilidad a Internet real.

### 5.5 Contraste teoría vs medición

- **Teoría:** greedy O((V+E)logV), matching O(V+E log E). A n=500, matching
  debería ser ~log E ≈ 10× más lento. **Medición:** 299/29.3 ≈ 10.2×. ✅
- **Teoría:** ER a p fijo tiene |E| ~ V²; BA a m fijo tiene |E| ~ V. **Medición:**
  ER matching crece de 1.81 a 41.86 ms (64→256); BA de 1.11 a 5.42 ms. ✅
- **Anomalía:** ILP en n=10 tarda 1127 ms (calentamiento). Documentado.

### 5.6 Limitaciones y amenazas a la validez

- **Medición:** reloj de pared, un solo equipo Windows, 3 repeticiones.
- **Memoria:** `tracemalloc` mide asignaciones Python, no nativas de HiGHS.
- **Modelo:** no dirigido, no ponderado, sin presupuesto.
- **Datos:** AS ≠ routers físicos; BGP es dirigido.
- **Generalización:** 3 repeticiones en un equipo limitan inferencia.

---

## 6. Reproducibilidad

### 6.1 Determinismo

- `canonical_edges()` ordena aristas por `label_key`.
- `label_key(v) = (str(v), type(v).__name__)` resuelve int vs str.
- 65 tests × 3 seeds de PYTHONHASHSEED (None, 0, 12345) → todos pasan.
- `summarize()` verifica que las 3 repeticiones den el mismo tamaño.

### 6.2 Entorno sellado

`entorno.json` registra:
- Fecha UTC, Python, plataforma, motor (HiGHS/B&B).
- Versiones de PuLP, highspy, matplotlib, networkx, numpy, pytest.
- **SHA-256 de cada archivo de datos**.

### 6.3 Comandos

```bash
pytest tests/ -q
python scripts/validar_avance9.py
python scripts/traza_modelo.py
python -m experiments.run_experiments
python demo.py --instance data/instances/example_small.json --algorithm all
python demo.py --gui
```

---

## 7. Discusión

### 7.1 Calidad vs tiempo

El greedy es 10× más rápido que el matching a n=500, pero sin garantía. En
redes reales, greedy da mejores coberturas (14% vs 26% en CAIDA). El matching
es útil cuando se necesita una garantía formal, no cuando se busca la mejor
cobertura práctica.

### 7.2 Exactos vs aproximados

El B&B con cota de matching resuelve exactamente instancias ≤ ~80 nodos en
milisegundos. Para redes reales (26k), solo aproximados son viables.

### 7.3 Técnica avanzada

El B&B con cota de matching es la técnica avanzada central: combina la garantía
del matching (cota inferior) con la poda del B&B, logrando exactitud donde la
fuerza bruta explota.

---

## 8. Conclusiones

### 8.1 Cumplimiento de objetivos

- ✅ 5 algoritmos implementados y validados.
- ✅ 65 pruebas (básicas, límite, adversas, escala, integración).
- ✅ Redes reales hasta 26 475 AS.
- ✅ Modelo, técnica y reproducibilidad documentados.
- ✅ Trazabilidad modelo↔código (17/17).

### 8.2 Aportes

- Sistema completo reproducible (GUI + CLI + scripts).
- Determinismo verificado empíricamente (3 seeds).
- 201 mediciones con entorno sellado (SHA-256).
- Discusión honesta de limitaciones.

### 8.3 Trabajo futuro

- Cobertura ponderada (min Σ c_v x_v).
- Cobertura dirigida (BGP asimétrico).
- Restricción de presupuesto.
- Kernelización y branch & reduce para B&B.
- Programación dinámica sobre treewidth.
- Medición en múltiples equipos (Linux, macOS).

---

## 9. Referencias

1. Karp, R. M. (1972). *Reducibility among combinatorial problems*. In
   *Complexity of Computer Computations*, pp. 85–103. Springer.
2. Vazirani, V. V. (2001). *Approximation Algorithms*. Springer.
3. Garey, M. R., & Johnson, D. S. (1979). *Computers and Intractability: A
   Guide to the Theory of NP-Completeness*. W. H. Freeman.
4. CAIDA AS Relationships Dataset.
   https://www.caida.org/catalog/datasets/as-relationships/
5. SNAP Stanford Large Network Dataset Collection.
   https://snap.stanford.edu/data/
6. PuLP: A Linear Programming Toolkit for Python.
   https://coin-or.github.io/pulp/
7. HiGHS: High performance software for linear optimization.
   https://highs.dev/

---

## Apéndices

### Apéndice A — Estructura del repositorio

```
VertexCover-main/
├── src/                    # Núcleo (graph, solver, verify, gui)
├── scripts/                # Trazabilidad y determinismo
├── experiments/            # Comparativas y experimentos formales
│   └── results/            # CSV, PNG, reportes, logs
├── tests/                  # 65 pruebas
├── data/instances/         # Didácticas, sintéticas, reales
├── docs/                   # Informes, manuales, avances
├── demo.py                 # CLI
├── gui.py                  # Lanzador GUI
└── requirements.txt
```

### Apéndice B — Evidencias ejecutables

| Evidencia | Archivo | Comando |
|---|---|---|
| Tests | `verificacion_avance9.txt` | `python scripts/validar_avance9.py` |
| Trazabilidad | `verificacion_avance8.txt` | `python scripts/traza_modelo.py` |
| Experimentos | `verificacion_avance10.txt` | `python -m experiments.run_experiments` |
| Entorno | `entorno.json` | `cat experiments/results/avance10/entorno.json` |

### Apéndice C — Contribuciones

Ver `docs/matriz_contribuciones.md`.

---

**Fin del informe final.**