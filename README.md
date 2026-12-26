```markdown
# Vertex Cover IDS Placement

Ubicación óptima de sistemas de detección de intrusos (IDS) en una red, modelada
como el problema clásico de **Cobertura de Vértices (Vertex Cover)**.

> **Proyecto Semestral — Algoritmos Avanzados — UNSAAC (2026-2)**  
> **Grupo 1 — Línea:** Cobertura de vértices y comparación de estrategias de aproximación  
> **Docente:** Héctor Eduardo Ugarte Rojas  
> **Atributo del Graduado:** AG_C06 – Aprendizaje a lo largo de la vida  

## Problema

Cada enlace físico de una red debe tener al menos uno de sus dos extremos (routers)
monitoreado por un IDS/firewall. Se busca el conjunto mínimo de routers a monitorear
tal que **toda** conexión quede cubierta ($u \in C \lor v \in C, \forall (u, v) \in E$).

## Estado del proyecto

- [x] **Avance 1** — Formulación y delimitación del problema (`docs/avance1.pdf`)
- [x] **Avance 2** — Diseño algorítmico y plan de validación (`docs/avance2.pdf`)
- [x] **Avance 3** — Prototipo mínimo ejecutable (`demo.py`)
- [x] **Entrega 2** — Implementación funcional completa, Greedy optimizado $O((V+E)\log V)$, solución exacta escalable ILP/Branch&Bound, integración de instancias reales masivas de Internet (Stanford SNAP), Interfaz Gráfica de Usuario (GUI) interactiva y pruebas automatizadas.
- [x] **Avance 8** — Modelo computacional formal y correspondencia verificable modelo ↔ código (`docs/avance8_modelo_computacional.md`, `scripts/traza_modelo.py` con 17 comprobaciones automáticas).
- [x] **Avance 9** — Validación en tres niveles (unitaria, integración y sistema), técnica avanzada demostrada y contribución técnica por integrante (`docs/avance9_validacion.md`, `tests/test_integracion.py`).
- [x] **Avance 10** — Experimentos formales y figuras (`experiments/run_experiments.py`).
- [x] **Entrega Final** — Sistema consolidado, GUI con 5 pestañas, 65 pruebas automatizadas, verificación formal en GUI, documentación final y defensa individual.

Ver `docs/bitacora.md` para el registro detallado de las sesiones de aprendizaje autónomo.

## Estructura del repositorio

```
VertexCover-main/
├── src/
│   ├── graph.py        # Estructura Graph, generadores sintéticos, parseo SNAP e I/O
│   ├── solver.py       # VertexCoverSolver: Greedy optimizado, Matching maximal, Exacto ILP/B&B y Fuerza Bruta
│   ├── verify.py       # Validación formal de cobertura, estadísticas y ratios de aproximación
│   ├── gui_app.py      # Interfaz Gráfica interactiva (5 pestañas, Canvas con Zoom/Pan, threading)
│   └── gui_avances.py  # Panel de verificaciones de Avances 8–10
├── tests/
│   ├── test_graph.py        # 7 pruebas unitarias de la estructura de grafo
│   ├── test_solver.py       # 20 pruebas de algoritmos (básicos, límite y adversarios)
│   ├── test_entrega2.py     # 11 pruebas de Entrega 2 (ILP, Greedy fast, datasets reales SNAP y subgrafos)
│   ├── test_integracion.py  # 9 pruebas de integración end-to-end (CLI, errores, reproducibilidad, SNAP)
│   └── test_auditoria.py    # 13 pruebas de auditoría y casos de referencia
├── scripts/
│   ├── traza_modelo.py      # Trazabilidad modelo matemático ↔ código (17 comprobaciones, Avance 8)
│   └── validar_avance9.py   # Determinismo con PYTHONHASHSEED (Avance 9)
├── data/instances/
│   ├── example_small.json        # Instancia didáctica (6 routers, Avance 1)
│   ├── network_backbone_18.json  # Red backbone sintética (18 routers, Avance 3)
│   ├── ciclo_c6.json             # Ciclo C6
│   ├── trampa_greedy.json        # Instancia adversaria para greedy
│   └── real/                     # Datasets de gran escala de Internet (Stanford SNAP)
│       ├── as20000102.txt        # SNAP AS-733 Oregon (6,474 routers, 12,572 enlaces)
│       └── as-caida20071105.txt  # SNAP CAIDA BGP Backbone (26,475 routers, 53,381 enlaces)
├── experiments/
│   ├── compare.py              # Experimento comparativo preliminar
│   ├── compare_entrega2.py     # Batería experimental de escalabilidad y redes reales
│   ├── run_experiments.py      # Experimentos formales (Avance 10)
│   └── results/                # Salidas CSV, MD, TEX y gráficos científicos generados
├── docs/
│   ├── AA_2026_II_Caballero_Castilla_Llactahuamani_Morocco_Proyecto02.tex
│   ├── informe_entrega2.md
│   ├── avance8_modelo_computacional.md
│   ├── avance9_validacion.md
│   ├── manual_tecnico.md
│   ├── manual_usuario.md
│   ├── guion_predefensa.md
│   └── bitacora.md
├── gui.py                      # Punto de entrada para la Interfaz Gráfica Interactiva
├── demo.py                     # CLI ejecutable con soporte de instancias reales y modo --gui
├── pytest.ini                  # Silencia DeprecationWarning de PuLP en la suite
└── requirements.txt            # Dependencias del proyecto
```

## Instalación

```bash
python -m venv venv
# En Windows:
venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

> **Nota sobre PuLP:** `requirements.txt` fija `pulp>=2.8,<4` porque PuLP 4.x cambió la API de variables (`prob.add_variable`) y dejó de empaquetar CBC en Windows. Si PuLP no está disponible o falla, el sistema usa automáticamente el Branch & Bound propio.

## Uso Rápido

### 1. Interfaz Gráfica Interactiva (GUI)

```bash
python gui.py
# o alternativamente:
python demo.py --gui
```

La ventana principal tiene **5 pestañas**:

1. **Topología Interactiva** — zoom/pan, modos *Backbone Hubs* / *Ego-Network* / *Grafo Completo*, búsqueda de router y selector de solución en canvas.
2. **Comparativa de Algoritmos** — tabla con tiempo, memoria, validez y ratio vs óptimo; gráfico de barras.
3. **Análisis Estructural & Métricas** — reporte de grados, hubs, densidad y cobertura; botón **▶ Ejecutar pytest (65 tests)** con salida en vivo.
4. **Resultados / Routers IDS** — lista ordenada por grado de los routers seleccionados, resaltado en canvas y exportación `.txt`.
5. **Verificación** — veredicto formal con `verify.is_vertex_cover` / `coverage_statistics` y muestra de aristas sin cubrir si las hay.

### 2. Ejecutar la Suite de Pruebas Automatizadas (65 pruebas)

```bash
pytest tests/ -v
```

### 3. Verificar la Trazabilidad Modelo ↔ Código (Avance 8)

```bash
python scripts/traza_modelo.py
# Veredicto esperado: 17/17 comprobaciones de correspondencia aprobadas
```

### 4. Ejecutar la Batería Experimental y Generar Gráficos

```bash
python experiments/compare_entrega2.py
python -m experiments.run_experiments
```

### 5. Demostración CLI sobre Instancias Didácticas y Reales

```bash
# Instancia didáctica de 6 routers
python demo.py --instance data/instances/example_small.json --algorithm all

# Red Real de Internet Stanford SNAP (6,474 routers)
python demo.py --instance data/instances/real/as20000102.txt --algorithm all

# Red Masiva CAIDA BGP (26,475 routers)
python demo.py --instance data/instances/real/as-caida20071105.txt --algorithm greedy_fast
```

## Algoritmos Implementados

| Algoritmo | Implementación | Garantía | Complejidad Temporal | Complejidad Espacial |
|---|---|---|---|---|
| **Greedy por Grado Optimizado** | `src/solver.py::greedy_degree_vertex_cover_optimized` | Heurística voraz (supera al matching en redes reales) | $O((V+E)\log V)$ | $O(V+E)$ |
| **Matching Maximal** | `src/solver.py::maximal_matching_vertex_cover` | $\le 2 \times |C^*|$ (Garantía formal) | $O(V+E)$ | $O(V+E)$ |
| **Exacto ILP / Branch & Bound** | `src/solver.py::exact_vertex_cover_ilp` | Óptimo estricto ($|C^*|$) | Podado por cota inferior de matching | $O(V+E)$ |
| **Exacto Fuerza Bruta** | `src/solver.py::exact_vertex_cover_bruteforce` | Óptimo estricto ($|C^*|$) | $O(2^V \cdot E)$ (Solo $|V| \le 20$) | $O(V)$ |

## Integrantes del Grupo

| Integrante | Rol Principal |
|---|---|
| **Steffano Ricardo Caballero Zegarra** | Análisis de complejidad, integración de datasets reales Stanford SNAP y suite de pruebas |
| **Adriel Alfredo Llactahuamani Ayala** | Optimización de estructuras de datos (Heap $O((V+E)\log V)$) y batería experimental |
| **Albert Erik Morocco Amanca**         | Diseño y desarrollo de la Interfaz Gráfica interactiva y soporte de escala masiva |
| **Diego Alonso Quispe Castilla**       | Formulación matemática, diseño de ILP y Branch & Bound con cotas de matching |

## Licencia / Uso Académico

Proyecto desarrollado con fines educativos para la asignatura de Algoritmos Avanzados,
Universidad Nacional de San Antonio Abad del Cusco (UNSAAC). No destinado a uso en producción comercial.
```