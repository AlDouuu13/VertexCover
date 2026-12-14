# Avance 9 — Validación, técnica avanzada y contribución técnica

> Revisión técnica: véase [la auditoría de los avances](auditoria_avances_1_9.md). Las tablas de tiempos de esta entrega corresponden a la ejecución histórica. La evidencia vigente se encuentra en la pestaña **Avances 8–10**, en el [informe experimental](../experiments/results/avance10/avance10.md) y en [la consolidación de los Avances 8 y 9](avances8_9.tex).

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet
**Curso:** Algoritmos Avanzados — UNSAAC
**Grupo:** 1
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla
**Repositorio:** https://github.com/AlDouuu13/VertexCover

---

## 0. Qué entrega este avance

El Avance 9 exige cerrar el proyecto con **evidencia de validación** y con la
**justificación técnica de la técnica avanzada** que distingue al grupo. Este
documento entrega:

1. La **estrategia de validación** y la **matriz de las 47 pruebas**.
2. Los **resultados reales** de la ejecución final.
3. La **técnica avanzada central**: 2-aproximación por matching maximal. Branch & Bound proporciona una referencia exacta cuando completa la búsqueda.
4. La **técnica secundaria**: heap perezoso para el greedy.
5. La **contribución técnica por integrante** con evidencia en commits.
6. Un **banco de preguntas** de fundamentos, especialización y modelamiento
   con respuestas breves, para la exposición.

---

## 1. Estrategia de validación

Se usa una pirámide de tres niveles. Cada nivel responde a una pregunta
distinta y ninguno reemplaza a otro.

```
                 ┌───────────────────────┐
                 │   INTEGRACIÓN (9)     │  ¿Funciona el sistema completo?
                 │  subprocess + CLI     │  archivo -> grafo -> solver -> salida
                 ├───────────────────────┤
                 │   SISTEMA / ESCALA    │  ¿Aguanta redes reales de Internet?
                 │  SNAP 6 474 y 26 475  │  tiempo, memoria, validez
                 ├───────────────────────┤
                 │   UNITARIAS (38)      │  ¿Cada función hace lo que promete?
                 │  graph · solver · ILP │  básicos, límite, adversos
                 └───────────────────────┘
```

| Nivel | Pregunta que responde | Herramienta | Cantidad |
|---|---|---|---|
| Unitarias | ¿La función aislada es correcta? | `pytest` | 38 |
| Integración | ¿Los módulos se conectan bien? | `pytest` + `subprocess` | 9 |
| Sistema | ¿Funciona sobre datos reales? | CLI sobre SNAP/CAIDA | incluido arriba |

**Total: 47 pruebas, todas en verde.**

---

## 2. Matriz de validación

### 2.1 Pruebas unitarias (38)

#### `tests/test_graph.py` — 7 pruebas (estructura del grafo)

| Prueba | Categoría | Qué valida |
|---|---|---|
| `test_add_edge_updates_both_adjacency_lists` | básico | Simetría de la lista de adyacencia |
| `test_no_self_loops` | límite | Rechazo de auto-ciclos |
| `test_num_vertices_and_edges` | básico | Conteo de \(V\) y \(E\) |
| `test_isolated_vertex_has_degree_zero` | límite | Vértice aislado con grado 0 |
| `test_from_json_loads_known_instance` | básico | Carga de JSON |
| `test_random_graph_respects_vertex_count` | básico | Generador Erdős–Rényi |
| `test_barabasi_albert_requires_valid_m` | adverso | Parámetro \(m\) inválido |

#### `tests/test_solver.py` — 20 pruebas (algoritmos)

| Prueba | Categoría | Qué valida |
|---|---|---|
| `test_example_small_coincide_con_solucion_manual` | básico | Solución manual = código |
| `test_triangulo_optimo_es_dos` | básico | \(K_3\) → \(|C^*| = 2\) |
| `test_grafo_sin_aristas_devuelve_cobertura_vacia` | límite | \(E = \emptyset\) → \(C = \emptyset\) |
| `test_una_sola_arista` | límite | \(|E| = 1\) → \(|C^*| = 1\) |
| `test_vertices_aislados_no_aparecen_en_la_cobertura` | límite | No se eligen vértices de grado 0 |
| `test_grafo_completo_optimo_es_n_menos_uno` | básico | \(K_n\) → \(|C^*| = n-1\) |
| `test_componentes_desconectadas` | adverso | Suma de óptimos por componente |
| `test_fuerza_bruta_rechaza_instancias_demasiado_grandes` | límite | Protección \(V > 20\) |
| `test_grafo_estrella_greedy_optimo_matching_subobtimo` | adverso | Greedy acierta, matching falla |
| `test_matching_maximal_nunca_supera_el_doble_del_optimo` ×10 semillas | adverso | Garantía \(|C| \le 2|C^*|\) |
| `test_sin_aristas_sin_cobertura_pendiente` | límite | Estado vacío consistente |

#### `tests/test_entrega2.py` — 11 pruebas (ILP, optimización, escala)

| Prueba | Categoría | Qué valida |
|---|---|---|
| `test_ilp_example_small_optimo` | básico | ILP alcanza el óptimo |
| `test_ilp_coincide_con_fuerza_bruta_en_rango_comun` ×5 semillas | básico | ILP = fuerza bruta |
| `test_greedy_optimizado_coincide_en_tamano_con_legacy` | básico | Optimización sin pérdida |
| `test_greedy_optimizado_escala_a_grafos_medianos` | escala | Grafos medianos en tiempo razonable |
| `test_carga_y_resolucion_snap_as733` | escala | Red real de 6 474 sistemas autónomos |
| `test_top_degree_subgraph` | básico | Subgrafo por grado |
| `test_ego_subgraph` | básico | Vecindario de radio 1 |

### 2.2 Pruebas de integración (9) — **nuevas en este avance**

Archivo: `tests/test_integracion.py`

| Prueba | Qué valida |
|---|---|
| `test_cli_instancia_didactica_ejecuta_los_cuatro_algoritmos` | Flujo completo, 4 algoritmos, tamaños 3/4/3/3 |
| `test_cli_coincide_con_el_nucleo` | La salida del CLI = ejecución directa del núcleo |
| `test_cli_archivo_inexistente_falla_con_mensaje` | Error controlado (exit ≠ 0) |
| `test_cli_sin_entrada_falla` | Validación de argumentos |
| `test_cli_semilla_reproducible` | Misma semilla → mismos resultados |
| `test_cli_red_real_snap_as733` | Regresión sobre red real: exactamente 1 055 IDS |
| `test_traza_modelo_verifica_correspondencia` | El script del Avance 8 da 17/17 |
| `test_pipeline_completo_en_proceso` | Contrato del diccionario de resultados |
| `test_exportacion_json_es_recargable` | Round-trip JSON sin pérdida |

**Qué aporta la integración frente a las unitarias:** las unitarias prueban
funciones; la integración prueba el **contrato del sistema** (códigos de
salida, formato de la salida, manejo de errores, reproducibilidad y
coherencia entre el CLI y el núcleo). Es lo que un usuario final percibe.

---

## 3. Resultados de la ejecución final

```bash
$ pytest tests/ -q
47 passed, 7 warnings in 4.57s
```

| Métrica | Valor |
|---|---|
| Pruebas totales | 47 |
| Aprobadas | 47 (100 %) |
| Fallidas | 0 |
| Tiempo de suite | ~4.6 s |
| Advertencias | 7 (`PULP_CBC_CMD` deprecado; no afecta resultados) |

### 3.1 Escalabilidad medida (`experiments/results/scalability_comparison.csv`)

| \(n\) | \(|E|\) | Greedy | Tiempo | Matching | Tiempo | Ratio matching | ILP (óptimo) |
|---|---|---|---|---|---|---|---|
| 10 | 8 | 4 | 0.13 ms | 8 | 0.22 ms | 2.00× | 4 |
| 20 | 36 | 12 | 0.12 ms | 18 | 0.13 ms | 1.50× | 12 |
| 50 | 247 | 36 | 0.42 ms | 46 | 0.77 ms | 1.31× | 35 |
| 200 | 3 946 | 178 | 3.40 ms | 198 | 14.34 ms | 1.11× | — |
| 500 | 24 857 | 476 | 16.71 ms | 498 | 96.03 ms | 1.05× | — |

Lectura: en grafos densos el matching se acerca al óptimo, pero su tiempo
crece más rápido. El greedy domina en tiempo; el ILP solo es viable hasta
\(n \approx 50\).

### 3.2 Redes reales (`experiments/results/real_networks_comparison.csv`)

| Red | Routers | Enlaces | Greedy | % | Tiempo | Matching | % | Ratio |
|---|---|---|---|---|---|---|---|---|
| `example_small` | 6 | 6 | 3 | 50.0 % | 0.04 ms | 4 | 66.7 % | 1.33× |
| `network_backbone_18` | 18 | 32 | 7 | 38.9 % | 0.10 ms | 14 | 77.8 % | 2.00× |
| SNAP AS-733 Oregon | 6 474 | 12 572 | 1 055 | 16.3 % | 23.9 ms | 1 904 | 29.4 % | 1.81× |
| SNAP CAIDA BGP | 26 475 | 53 381 | 3 695 | 14.0 % | 164.9 ms | 6 948 | 26.2 % | 1.88× |

Lectura: en una red real de 26 475 sistemas autónomos, el greedy instala IDS en el
**14 %** de los routers y vigila el **100 %** de los enlaces en **165 ms**.
Es la evidencia de que el enfoque escala.

---

## 4. Técnica avanzada central y referencia exacta

El matching maximal selecciona aristas sin extremos compartidos. Si selecciona k aristas, toda cobertura necesita al menos k vértices distintos. El algoritmo instala un IDS en ambos extremos de cada arista seleccionada y devuelve 2k vértices. Si quedara un enlace sin cubrir, ambos extremos estarían libres y se podría ampliar el matching, lo que contradice su maximalidad. En consecuencia, cubre todos los enlaces y devuelve como máximo dos veces OPT.

### Referencia exacta mediante Branch & Bound

### 4.1 Qué requisito atiende

El proyecto debía incorporar **al menos una técnica avanzada** que mejorara
la calidad de la solución o el tiempo frente a la fuerza bruta. La técnica
elegida ataca directamente la debilidad de los exactos: la explosión
combinatoria.

### 4.2 Idea

La fuerza bruta prueba **todos** los subconjuntos de \(V\): \(2^{|V|}\). El
Branch & Bound recorre un árbol de decisiones, pero **poda** las ramas que no
pueden mejorar la mejor solución conocida (\(best\)). Para podar necesita una
**cota inferior** del costo de completar cada rama. La cota usada es el tamaño
de un **matching maximal**.

```
1. best <- greedy_optimizado(G)          # solución inicial (cota superior)
2. M    <- matching_maximal(G)           # cota inferior global: |M| <= |C*|
3. branch(G, C = {})                     # búsqueda con poda
4. devolver best
```

```
branch(grafo_activo, cobertura_actual):
    si no quedan aristas:
        si |cobertura_actual| < |best|: best <- cobertura_actual
        return
    lb <- |cobertura_actual| + matching_lower_bound(grafo_activo)
    si lb >= |best|: return                      # PODA
    v <- vértice de mayor grado en grafo_activo
    branch(grafo_activo - v,          cobertura_actual ∪ {v})   # incluir v
    branch(grafo_activo - N[v],       cobertura_actual ∪ N(v))  # excluir v
```

Correspondencia en código:

| Paso | Código |
|---|---|
| Solución inicial | `best_cover = self.greedy_degree_vertex_cover_optimized()` (`solver.py:170`) |
| Cota inferior | `matching_lower_bound()` (`solver.py:174-185`) |
| Poda | `if lb >= best_size: return` (`solver.py:201-202`) |
| Rama "incluir" | `branch(new_adj1, current_cover \| {v})` (`solver.py:213`) |
| Rama "excluir" | `branch(new_adj2, current_cover \| neighbors)` (`solver.py:223`) |

### 4.3 Por qué la cota es válida (demostración)

**Lema 1 (cota inferior).** Sea \(M\) un matching (aristas disjuntas). Ningún
vértice puede cubrir dos aristas de \(M\), porque las aristas de un matching no
comparten extremos. Por lo tanto, toda cobertura necesita al menos un vértice
distinto por cada arista de \(M\):

\[
|C^*| \ge |M|
\]

**Lema 2 (2-aproximación).** Si \(M\) es **maximal** (no se le puede añadir
otra arista), entonces el conjunto de los \(2|M|\) extremos de \(M\) es una
cobertura: si existiera una arista sin cubrir, sus dos extremos estarían libres
y podría añadirse a \(M\), contradiciendo la maximalidad. Entonces:

\[
|C_{\text{matching}}| = 2|M| \le 2|C^*|
\]

Estas dos propiedades son las que el código explota: la primera para **podar**,
la segunda para **garantizar** la calidad del matching. Ambas están cubiertas
por pruebas (`test_matching_maximal_nunca_supera_el_doble_del_optimo`, 10
semillas).

### 4.4 Resultados medidos (semilla 7)

| \(n\) | \(|E|\) | Greedy | B&B | Tiempo B&B | ¿Mejora? |
|---|---|---|---|---|---|
| 20 | 47 | 12 | **12** | 1.0 ms | empata |
| 30 | 102 | 20 | **19** | 2.3 ms | −1 (5 %) |
| 50 | 267 | 38 | **36** | 56.7 ms | −2 (5.3 %) |
| 6 474 | 12 572 | 1 055 | no viable | — | — |
| 26 475 | 53 381 | 3 695 | no viable | — | — |

Lectura: el B&B **recupera el óptimo** donde el greedy se queda corto, y lo
hace en milisegundos en grafos pequeños/medianos. A partir de cierto tamaño el
árbol crece de forma exponencial y el límite de tiempo (`time_limit=30 s`) lo
corta.

### 4.5 Limitaciones

| Limitación | Efecto | Manejo |
|---|---|---|
| Peor caso exponencial | No escala a miles de nodos | Se usa solo hasta \(n \approx 80\) |
| `time_limit=30 s` | Puede devolver una solución no óptima | El `status` lo indica; la cota de matching permite medir la brecha |
| Depende del greedy inicial | Una mala cota superior poda menos | El greedy es determinista y de buena calidad |
| Sin memoización | Repite subproblemas | Trabajo futuro: branch & reduce / kernelización |

### 4.6 Cuándo aplicarla

- Cuando se necesita el **óptimo** y el grafo es pequeño o mediano.
- Cuando el greedy da una solución a un 1–5 % del óptimo y se quiere cerrar
  esa brecha.
- **No** cuando la red tiene miles de nodos: ahí manda el greedy.

---

## 5. Técnica secundaria: heap perezoso en el greedy

El greedy "ingenuo" recalcula todos los grados en cada iteración:
\(O(V \cdot (V+E))\). La versión optimizada mantiene un **max-heap** con
entradas \((-\deg(v), \text{nombre}, v)\) y aplica **borrado perezoso**: al
extraer un vértice, compara el grado almacenado con el grado actual
(`solver.py:92`); si no coincide, descarta esa entrada obsoleta y continúa.

| Versión | Complejidad | Código |
|---|---|---|
| Legacy | \(O(V \cdot (V+E))\) | `solver.py:43` |
| Optimizada | \(O((V+E)\log V)\) | `solver.py:71` |

La prueba `test_greedy_optimizado_coincide_en_tamano_con_legacy` garantiza que
la optimización **no cambia el resultado**, solo el tiempo.

---

## 6. Contribución técnica por integrante

Referencias declaradas en la entrega previa. La copia de trabajo carece de historial Git para verificarlas.

| Integrante | Contribución técnica | Evidencia |
|---|---|---|
| **Diego Alonso Quispe Castilla** | Optimización del greedy a \(O((V+E)\log V)\) con heap perezoso y solver exacto Branch & Bound con cota de matching maximal | commit `7b493d2` — `src/solver.py:71-229` |
| **Steffano Ricardo Caballero Zegarra** | Incorporación de datasets reales de Internet (SNAP AS-733, CAIDA BGP) y suite de 38 pruebas automatizadas | commits `cdc96f2`, `0ec1e69` — `data/instances/real/`, `tests/` |
| **Adriel Alfredo Llactahuamani Ayala** | Batería experimental de escalabilidad, comparativa de redes reales y generación de gráficos científicos | commit `4d2b0e6` — `experiments/compare_entrega2.py`, `experiments/results/` |
| **Albert Erik Morocco Amanca** | Interfaz gráfica interactiva con canvas, zoom/pan y soporte para grafos masivos; informe formal de la Entrega 2 | commits `e90c6d6`, `9af2b79` — `src/gui_app.py`, `docs/informe_entrega2.pdf` |
| **Grupo (Avance 8-9)** | Modelo computacional formalizado, script de trazabilidad modelo↔código, 9 pruebas de integración y documento de validación | `docs/avance8_modelo_computacional.md`, `scripts/traza_modelo.py`, `tests/test_integracion.py`, `docs/avance9_validacion.md` |

---

## 7. Banco de preguntas para la exposición

### 7.1 Fundamentos

**¿Por qué Vertex Cover y no Set Cover?**
Porque el dominio es una red: cada enlace tiene exactamente dos extremos. Eso
lo convierte en un caso particular de Set Cover con conjuntos de tamaño 2, lo
que permite cotas y algoritmos específicos (matching) mucho más eficientes.

**¿Cuál es la diferencia entre cobertura mínima y cobertura minimal?**
*Mínima* es de cardinalidad mínima global (\(C^*\)); *minimal* es aquella a la
que no se le puede quitar ningún vértice sin dejar de cubrir. El greedy produce
una cobertura minimal, que no siempre es mínima. Ejemplo: en el grafo estrella,
el centro es mínimo (1); las hojas forman una cobertura minimal de tamaño \(k\).

**¿Por qué el problema es NP-duro?**
Es uno de los 21 problemas NP-completos de Karp (1972). Contiene a Clique por
complemento: \(C\) es cobertura de \(G\) si y solo si \(V \setminus C\) es
clique en \(\bar{G}\).

### 7.2 Especialización

**¿Por qué el matching da garantía 2 y no otra?**
Porque un matching maximal tiene a lo sumo \(2|M|\) extremos y esos extremos
forman cobertura; y como \(|M| \le |C^*|\), se obtiene
\(|C_{\text{matching}}| \le 2|C^*|\). La constante 2 es ajustada: hay familias
de grafos donde la alcanza.

**¿Qué diferencia hay entre fuerza bruta y Branch & Bound?**
Ambos son exactos, pero la fuerza bruta enumera los \(2^{|V|}\) subconjuntos
sin podar. El B&B usa una cota inferior para descartar ramas completas, por lo
que en la práctica explora una fracción del árbol.

**¿Por qué el heap es "perezoso"?**
Porque no actualiza los grados de todos los vecinos al eliminar un vértice
(sería costoso). En su lugar deja entradas obsoletas y las descarta al
extraerlas, comparando el grado guardado con el real (`solver.py:92`).

### 7.3 Modelamiento

**¿Qué supuestos del modelo podrían no cumplirse en la realidad?**
Que la red sea no dirigida (BGP es dirigido), que no haya pesos (un enlace
troncal importa más que uno de acceso) y que no exista presupuesto (en la
práctica los IDS cuestan distinto según el router).

**¿Cómo se manejaría un grafo dirigido?**
Se colapsan los arcos \((u,v)\) y \((v,u)\) en una arista no dirigida, como ya
hace `from_edge_list`. Si la vigilancia fuera asimétrica, habría que pasar a un
modelo de cobertura dirigida.

**¿Cómo se extendería a cobertura ponderada?**
Cambiando la objetivo por \(\min \sum c_v x_v\); las restricciones no cambian.
El ILP lo soporta directamente; el greedy tendría que ordenar por
\(c_v / \deg(v)\) en lugar de por grado.

---

## 8. Limitaciones y trabajo futuro

| Limitación | Impacto | Trabajo futuro |
|---|---|---|
| Exactos limitados a \(n \le 20\) (fuerza bruta) | No aplicables a redes reales | Kernelización y branch & reduce |
| B&B sin memoización | Repite subproblemas | Programación dinámica sobre treewidth |
| Modelo no ponderado | No refleja costos reales | Cobertura ponderada |
| Modelo no dirigido | Pierde asimetría de BGP | Cobertura dirigida |
| Sin presupuesto | No hay trade-off costo/cobertura | Cobertura con restricción de costo |
| `PULP_CBC_CMD` deprecado | Aviso en cada ejecución | Migrar a `COIN_CMD` (`pip install pulp[cbc]`) |

---

## 9. Cómo reproducir la validación

```bash
# Suite completa (47 pruebas)
pytest tests/ -q

# Solo integración
pytest tests/test_integracion.py -q

# Trazabilidad del modelo (17 checks)
python scripts/traza_modelo.py

# Experimentos de escalabilidad y redes reales (regenera CSV y PNG)
python experiments/compare_entrega2.py

# Demostración por CLI
python demo.py --instance data/instances/example_small.json --algorithm all
python demo.py --instance data/instances/real/as20000102.txt --algorithm greedy_fast

# Interfaz gráfica
python demo.py --gui
```

---

## 10. Conclusión

El proyecto queda **validado en tres niveles**: unidad (38), integración (9) y
sistema (redes reales de hasta 26 475 sistemas autónomos). La búsqueda exacta por Branch &
Bound con cota de matching maximal está **demostrada, medida y acotada**: es
exacta y rápida en grafos pequeños/medianos, y se desactiva donde deja de ser
viable. Cada integrante tiene una contribución técnica identificable y
verificable en el historial del repositorio.
