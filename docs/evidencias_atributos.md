# Evidencias de atributos — Vertex Cover IDS Placement

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet
**Curso:** Algoritmos Avanzados — UNSAAC
**Grupo:** 1
**Entrega:** 3 (Avance 11)

---

## 1. Propósito

Este documento mapea cada **indicador de logro** (AG-C06, AG-C07) a su
**evidencia concreta y ejecutable** en el repositorio. Cada fila responde:
*¿qué se pide?, ¿dónde está?, ¿cómo se verifica?*

---

## 2. AG-C07 — Indicadores de validación y modelo

### AG-C7.1 — Validación final de algoritmos e integración

**Descripción:** el sistema demuestra que los algoritmos son correctos en casos
básicos, límite, adversos y de escala, y que los módulos se integran
correctamente de punta a punta.

**Evidencia:**

| Tipo | Archivo | Contenido |
|---|---|---|
| Tests unitarios | `tests/test_graph.py` | 7 pruebas de estructura |
| Tests unitarios | `tests/test_solver.py` | 20 pruebas (básicos, límite, adversarios) |
| Tests unitarios | `tests/test_entrega2.py` | 11 pruebas (ILP, escala, subgrafos) |
| Tests unitarios | `tests/test_auditoria.py` | 12+ pruebas (referencias, trampa, rechazos, determinismo) |
| Tests de integración | `tests/test_integracion.py` | 9 pruebas de sistema (CLI en subproceso) |
| Determinismo | `scripts/validar_avance9.py` | 65 tests × 3 seeds de `PYTHONHASHSEED` |
| Log | `experiments/results/verificacion_avance9.txt` | `65 passed` en las 3 ejecuciones |

**Cómo verificar:**
```bash
pytest tests/ -q
python scripts/validar_avance9.py
```

**Resultado esperado:** 65 passed, 3 veces.

---

### AG-C7.2 — Dominio especializado y técnica avanzada

**Descripción:** el grupo explica la técnica avanzada central, demuestra su
funcionamiento, y señala requisitos, limitaciones y situaciones de aplicación.
Cada integrante identifica una contribución propia y responde una pregunta.

**Evidencia:**

| Tipo | Archivo | Contenido |
|---|---|---|
| Documento | `docs/avance9_validacion.md` §4 | Técnica central: B&B con cota de matching |
| Documento | `docs/avance9_validacion.md` §4.3 | Demostración formal (Lemas 1 y 2) |
| Documento | `docs/avance9_validacion.md` §4.5-4.6 | Limitaciones y cuándo aplicarla |
| Documento | `docs/avance9_validacion.md` §5 | Técnica secundaria: heap perezoso |
| Documento | `docs/avance9_validacion.md` §6 | Contribución por integrante |
| Documento | `docs/avance9_validacion.md` §7 | Banco de preguntas (fundamentos, especialización, modelamiento) |
| Código | `src/solver.py:170-229` | Implementación del B&B |
| Test | `tests/test_solver.py::test_matching_maximal_nunca_supera_el_doble_del_optimo` | Garantía 2-aproximación |
| Traza | `verificacion_avance8.txt` §6 | Traza paso a paso del greedy |

**Cómo verificar:**
```bash
# Leer el documento
cat docs/avance9_validacion.md

# Ejecutar la traza del modelo
python scripts/traza_modelo.py

# Verificar la garantía del matching
pytest tests/test_solver.py -q
```

---

### AG-C7.3 — Modelo computacional

**Descripción:** el grupo explica el modelo matemático del problema
(entradas, salidas, variables, restricciones, supuestos, función objetivo o
propiedad de corrección) y su correspondencia con el código, usando una
instancia pequeña reproducible.

**Evidencia:**

| Tipo | Archivo | Contenido |
|---|---|---|
| Documento | `avances8_9.tex` §"Avance 8" | Modelo formal: min Σx_v s.a. x_u+x_v≥1, x_v∈{0,1} |
| Documento | `docs/avance8_modelo_computacional.md` | Modelo computacional detallado |
| Script | `scripts/traza_modelo.py` | 17 comprobaciones modelo↔código |
| Log | `experiments/results/verificacion_avance8.txt` | `17/17 comprobaciones aprobadas` |
| Instancia | `data/instances/example_small.json` | Mini-red de 6 routers |
| Código | `src/solver.py::exact_vertex_cover_ilp` | Variables binarias, restricciones, objetivo |
| Código | `src/verify.py::is_vertex_cover` | Propiedad de corrección |

**Cómo verificar:**
```bash
python scripts/traza_modelo.py
# Esperado: "VEREDICTO: 17/17 comprobaciones de correspondencia aprobadas"
```

**Correspondencia modelo↔código (resumen):**

| Modelo | Código |
|---|---|
| V (routers) | `Graph._adj` |
| E (enlaces) | `Graph.canonical_edges()` |
| x_v ∈ {0,1} | `prob.add_variable(..., cat="Binary")` |
| min Σ x_v | `prob += pulp.lpSum(...)` |
| x_u+x_v ≥ 1 | `prob += variables[u] + variables[v] >= 1` |
| C = {v : x_v=1} | `if x.value() > 0.5` |
| C válida | `is_vertex_cover()` |
| |M| ≤ |C*| | `matching_lower_bound()` |
| Poda B&B | `if lb >= best_size: return` |

---

## 3. AG-C06 — Indicadores de experimentos y comunicación

### AG-C06.03 — Experimentos definitivos y discusión técnica

**Descripción:** el grupo presenta resultados experimentales definitivos
mediante tablas y gráficos reproducibles, compara alternativas, contrasta con
el análisis de complejidad, explica diferencias teoría/medición e identifica
limitaciones y amenazas a la validez.

**Evidencia:**

| Tipo | Archivo | Contenido |
|---|---|---|
| Script | `experiments/run_experiments.py` | 201 mediciones, 24 instancias, 3 repeticiones |
| Datos crudos | `experiments/results/avance10/mediciones.csv` | 201 filas |
| Resumen | `experiments/results/avance10/resumen.csv` | Medianas por instancia/algoritmo |
| Entorno | `experiments/results/avance10/entorno.json` | SHA-256, versiones, motor |
| Reporte | `experiments/results/avance10/avance10.md` | 6 secciones + tabla + figuras |
| Reporte LaTeX | `experiments/results/avance10/avance10.tex` | Versión compilable |
| Figura | `experiments/results/avance10/calidad.png` | Ratio vs OPT por instancia |
| Figura | `experiments/results/avance10/tiempos.png` | Tiempo vs V (ER y BA) |
| Log | `experiments/results/verificacion_avance10.txt` | 201 mediciones verificadas |
| Comparativa histórica | `experiments/results/real_networks_comparison.csv` | 4 datasets |
| Escalabilidad | `experiments/results/scalability_comparison.csv` | n=10 a 500 |
| Figura | `experiments/results/fig_real_networks_ids.png` | % IDS en redes reales |
| Figura | `experiments/results/fig_scalability_time.png` | Tiempo vs n (log) |

**Cómo verificar:**
```bash
python -m experiments.run_experiments
# Esperado: "201 mediciones verificadas. Motor: Branch & Bound."
# Genera en experiments/results/avance10/
```

**Discusión técnica (secciones de `avance10.md`):**
- Pregunta y método.
- Calidad (matching vs greedy vs OPT).
- Escala y complejidad (O((V+E)logV) vs O(V+E log E)).
- Contraste por densidad (ER cuadrático vs BA lineal).
- Límites y amenazas (reloj de pared, tracemalloc, un solo equipo, etc.).
- Reproducción.

---

### AG-C06 (otros indicadores)

*(Completar según la rúbrica específica del curso. Ejemplos típicos:)*

- **AG-C06.01 — Comunicación oral:** guion de predefensa (`docs/guion_predefensa.md`).
- **AG-C06.02 — Comunicación escrita:** informe final (`docs/informe_final.md`) + manuales.
- **AG-C06.04 — Trabajo en equipo:** matriz de contribuciones (`docs/matriz_contribuciones.md`).

---

## 4. Matriz de trazabilidad completa

| Indicador | Evidencia principal | Archivo | Comando de verificación |
|---|---|---|---|
| AG-C7.1 | 65 tests × 3 seeds | `verificacion_avance9.txt` | `python scripts/validar_avance9.py` |
| AG-C7.2 | Técnica B&B documentada + banco de preguntas | `avance9_validacion.md` §4-§7 | `cat docs/avance9_validacion.md` |
| AG-C7.3 | Trazabilidad modelo↔código 17/17 | `verificacion_avance8.txt` | `python scripts/traza_modelo.py` |
| AG-C06.03 | 201 mediciones + entorno sellado | `mediciones.csv`, `entorno.json` | `python -m experiments.run_experiments` |
| AG-C06.01 | Guion de predefensa | `guion_predefensa.md` | `cat docs/guion_predefensa.md` |
| AG-C06.02 | Informe final + manuales | `informe_final.md`, `manual_*.md` | `cat docs/informe_final.md` |
| AG-C06.04 | Matriz de contribuciones | `matriz_contribuciones.md` | `cat docs/matriz_contribuciones.md` |

---

## 5. Checklist de verificación final

Antes de la entrega, ejecutar en orden:

- [ ] `pytest tests/ -q` → 65 passed.
- [ ] `python scripts/validar_avance9.py` → 65 passed × 3.
- [ ] `python scripts/traza_modelo.py` → 17/17.
- [ ] `python -m experiments.run_experiments` → 201 mediciones.
- [ ] `python demo.py --instance data/instances/example_small.json --algorithm all` → 3/4/3/3.
- [ ] `python demo.py --gui` → GUI abre y carga presets.
- [ ] Todos los documentos de `docs/` existen.
- [ ] Commits de `matriz_contribuciones.md` verificados.

---

**Fin del documento de evidencias.**