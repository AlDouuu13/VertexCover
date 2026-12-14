# Avance 8 — Modelo computacional y correspondencia con el código

> Revisión técnica: véase [la auditoría de los avances](auditoria_avances_1_9.md). Las tablas de tiempos de esta entrega corresponden a la ejecución histórica. La evidencia vigente se encuentra en la pestaña **Avances 8–10**, en el [informe experimental](../experiments/results/avance10/avance10.md) y en [la consolidación de los Avances 8 y 9](avances8_9.tex).

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet
**Curso:** Algoritmos Avanzados — UNSAAC
**Grupo:** 1
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla
**Repositorio:** https://github.com/AlDouuu13/VertexCover

---

## 0. Qué entrega este avance

El Avance 8 exige demostrar que el **modelo matemático** del problema está
**efectivamente implementado**, es decir, que no existe una brecha entre lo que
se escribe en el papel y lo que ejecuta el programa.

Este documento entrega tres cosas:

1. El **modelo computacional formal** completo (entradas, salidas, variables,
   restricciones, supuestos, función objetivo y propiedad de corrección).
2. Una **tabla de correspondencia** símbolo del modelo ↔ línea de código.
3. Un **script ejecutable** (`scripts/traza_modelo.py`) que **verifica
   automáticamente** esa correspondencia sobre una instancia reproducible.
   Si el código y el modelo se separan, el script falla.

> Resultado actual: **17/17 comprobaciones aprobadas** (`exit code 0`).

---

## 1. Estado integrado del proyecto

El proyecto es un sistema completo, no un conjunto de scripts sueltos. Todos
los módulos se conectan en una única tubería:

```
  data/instances/*.json  ──┐
  data/instances/real/*.txt ─┤
                             ▼
                    ┌─────────────────┐
                    │   src/graph.py  │  Graph (lista de adyacencia)
                    └────────┬────────┘
                             ▼
                    ┌─────────────────┐
                    │  src/solver.py  │  5 algoritmos + instrumentación
                    └────────┬────────┘
                             ▼
                    ┌─────────────────┐
                    │  src/verify.py  │  validación O(V+E), ratio, estadísticas
                    └────────┬────────┘
                 ┌───────────┴────────────┐
                 ▼                        ▼
        ┌─────────────────┐      ┌─────────────────┐
        │    demo.py      │      │ src/gui_app.py  │
        │  CLI (terminal) │      │ GUI (tkinter)   │
        └─────────────────┘      └─────────────────┘
```

| Módulo | Responsabilidad | Líneas |
|---|---|---|
| `src/graph.py` | Estructura del grafo, E/S JSON y SNAP, generadores | 256 |
| `src/solver.py` | 5 algoritmos + métricas de tiempo/memoria | 340 |
| `src/verify.py` | Verificación de cobertura y métricas de calidad | 90 |
| `src/gui_app.py` | Interfaz gráfica interactiva (canvas, zoom, hilos) | 1 086 |
| `demo.py` | Interfaz de línea de comandos | 180 |
| `scripts/traza_modelo.py` | **Verificación modelo ↔ código (este avance)** | 380 |
| `tests/` | 47 pruebas unitarias + integración | 4 archivos |

Comandos de ejecución:

```bash
# CLI sobre la instancia didáctica
python demo.py --instance data/instances/example_small.json --algorithm all

# Traza del modelo (Avance 8)
python scripts/traza_modelo.py

# Interfaz gráfica
python demo.py --gui
```

---

## 2. Modelo computacional formal

### 2.1 Definición del problema

Dado un grafo no dirigido y no ponderado \(G = (V, E)\), se busca un
subconjunto \(C \subseteq V\) de cardinalidad mínima tal que **toda arista
tenga al menos un extremo en \(C\)**.

\[
C^* = \arg\min \{ |C| : C \subseteq V,\ \forall (u,v) \in E,\ u \in C \lor v \in C \}
\]

**Interpretación en el dominio:** \(V\) son los routers de una red de Internet
y \(E\) son los enlaces entre ellos. Un IDS instalado en un router vigila todos
sus enlaces; \(C\) es el conjunto mínimo de routers donde colocar IDS para
vigilar el 100 % de los enlaces.

### 2.2 Entradas

| Elemento | Tipo | Origen | Validación en código |
|---|---|---|---|
| \(V\) | conjunto de identificadores | `vertices` del JSON / 1.ª columna del archivo SNAP | `Graph.from_json` (`graph.py:161`), `Graph.from_edge_list` (`graph.py:169`) |
| \(E\) | conjunto de pares no ordenados | `edges` del JSON / columnas 1-2 del SNAP | `add_edge` (`graph.py:46`) |
| Auto-ciclos | prohibidos | — | `raise ValueError` (`graph.py:47-48`) |
| Aristas duplicadas | se colapsan | — | `set` de adyacencia (`graph.py:38`) |

### 2.3 Salidas

| Elemento | Tipo | Dónde se produce |
|---|---|---|
| \(C\) | subconjunto de \(V\) | valor de retorno de cada algoritmo |
| \(|C|\) | entero | `size` del diccionario de resultados |
| Tiempo | ms | `time_ms` (`solver.py:300`) |
| Memoria pico | KB | `memory_peak_kb` (`solver.py:281`) |
| Validez | booleano | `is_valid` (`solver.py:304`) |
| Estado | texto | `status` (`Óptimo` / `Aproximado`) |

### 2.4 Variables de decisión (formulación ILP)

\[
x_v = \begin{cases} 1 & \text{si se instala un IDS en el router } v \\ 0 & \text{en otro caso} \end{cases}
\qquad \forall v \in V
\]

### 2.5 Restricciones

Una por cada enlace. Garantizan que ningún enlace quede sin vigilar:

\[
x_u + x_v \ge 1 \qquad \forall (u,v) \in E
\]

### 2.6 Función objetivo

\[
\min \sum_{v \in V} x_v
\]

### 2.7 Supuestos del modelo y su validación

| Supuesto | Consecuencia | Dónde se garantiza |
|---|---|---|
| Grafo **no dirigido** | \((u,v)\) y \((v,u)\) son la misma arista | `add_edge` inserta en ambas listas (`graph.py:46-52`) |
| **Sin auto-ciclos** | un router no se enlaza consigo mismo | `raise ValueError` (`graph.py:47-48`) |
| **No ponderado** | todos los enlaces valen lo mismo | `_adj` es `dict[v, set]`, sin pesos (`graph.py:38`) |
| **Aristas simples** | no hay duplicados | `set` de adyacencia (`graph.py:38`) |
| Vértices aislados | no aportan a la cobertura | `degree() == 0` (`graph.py:95`) |

### 2.8 Propiedad de corrección

Una solución \(C\) es válida **si y solo si**:

\[
\forall (u,v) \in E:\ u \in C \ \lor\ v \in C
\]

Esta propiedad se comprueba en \(O(V+E)\) en `verify.is_vertex_cover`
(`verify.py:16-28`). Su **dual** también se verifica: el complemento
\(V \setminus C\) debe ser un **conjunto independiente** (sin aristas
internas). Ambas comprobaciones están en el script de traza.

### 2.9 Complejidad

| Algoritmo | Tiempo | Garantía |
|---|---|---|
| Greedy por grado | \(O(V + E \log V)\) | Aproximado, sin cota fija |
| Matching maximal | \(O(V + E log(E+1))\) | \(|C| \le 2\,|C^*|\) |
| Fuerza bruta | \(O(2^V \cdot E)\) | Óptimo (solo \(V \le 20\)) |
| Branch & Bound | Exponencial en el peor caso | Óptimo si termina |
| ILP (HiGHS) | Exponencial en el peor caso | Óptimo si termina |

---

## 3. Correspondencia modelo ↔ código

Esta es la tabla central del avance. **Cada símbolo del modelo tiene una línea
de código concreta**, y el script `scripts/traza_modelo.py` comprueba las
propiedades estructurales de esa correspondencia.

| # | Componente del modelo | Símbolo | Implementación | Archivo:línea |
|---|---|---|---|---|
| 1 | Conjunto de routers | \(V\) | `self._adj: dict[v, set]` | `src/graph.py:38` |
| 2 | Conjunto de enlaces | \(E\) | `canonical_edges()` | `src/graph.py:75-90` |
| 3 | Lectura de instancia JSON | — | `from_json()` | `src/graph.py:161-166` |
| 4 | Lectura de red SNAP | — | `from_edge_list()` | `src/graph.py:169-195` |
| 5 | Variable binaria | \(x_v \in \{0,1\}\) | `prob.add_variable(..., cat="Binary")` | `src/solver.py:249-251` |
| 6 | Función objetivo | \(\min \sum x_v\) | `prob += pulp.lpSum(x.values())` | `src/solver.py:252` |
| 7 | Restricción de cobertura | \(x_u + x_v \ge 1\) | `prob += x[u] + x[v] >= 1` | `src/solver.py:253-254` |
| 8 | Extracción de la solución | \(C = \{v : x_v = 1\}\) | `if var.varValue > 0.5` | `src/solver.py:258` |
| 9 | Propiedad de corrección | \(\forall (u,v): u \in C \lor v \in C\) | `is_vertex_cover()` | `src/verify.py:16-28` |
| 10 | Cota de 2-aproximación | \(|C| \le 2\,|C^*|\) | `maximal_matching_vertex_cover()` | `src/solver.py:108-126` |
| 11 | Cota inferior de optimalidad | \(|M| \le |C^*|\) | `matching_lower_bound()` | `src/solver.py:174-185` |
| 12 | Poda del Branch & Bound | \(\text{lb} \ge \text{best} \Rightarrow \text{cortar}\) | `if lb >= best_size: return` | `src/solver.py:201-202` |
| 13 | Métrica de calidad | \(|C| / |C^*|\) | `approximation_ratio()` | `src/verify.py:48-55` |
| 14 | Estructura de adyacencia | \(N(v)\) | `neighbors(v)` | `src/graph.py:92-93` |
| 15 | Grado de un router | \(\deg(v)\) | `degree(v)` | `src/graph.py:95-96` |

**Observación técnica sobre PuLP:** la librería normaliza `cat="Binary"` a
`cat="Integer"` con `lowBound=0` y `upBound=1`. El script de traza comprueba
exactamente esa representación, no el literal `"Binary"`, porque es lo que la
librería expone realmente.

---

## 4. Instancia reproducible paso a paso

Archivo: `data/instances/example_small.json` (6 routers, 6 enlaces).

```
V = {A, B, C, D, E, F}
E = { (A,B), (A,C), (A,D), (B,C), (D,E), (E,F) }
```

### 4.1 Formulación ILP concreta

\[
\min\ x_A + x_B + x_C + x_D + x_E + x_F
\]

sujeto a:

```
x_A + x_B >= 1     (enlace A-B)
x_A + x_C >= 1     (enlace A-C)
x_A + x_D >= 1     (enlace A-D)
x_B + x_C >= 1     (enlace B-C)
x_D + x_E >= 1     (enlace D-E)
x_E + x_F >= 1     (enlace E-F)
x_v en {0,1}  para v = A..F
```

### 4.2 Traza del greedy por grado

El algoritmo elige en cada paso el vértice de **mayor grado residual**
(desempate canónico por nombre), lo agrega a \(C\) y elimina sus aristas.

| Paso | Elegido | Grado residual | Aristas restantes |
|---|---|---|---|
| 1 | **A** | 3 | BC, DE, EF |
| 2 | **E** | 2 | BC |
| 3 | **B** | 1 (empate con C, gana "B") | — |

Resultado: \(C = \{A, B, E\}\), \(|C| = 3\).

### 4.3 Traza del matching maximal

Recorre las aristas canónicas `AB, AC, AD, BC, DE, EF`:

| Arista | ¿Ambos extremos libres? | Acción |
|---|---|---|
| A-B | sí | se toma → cubre A, B |
| A-C | no (A usado) | se omite |
| A-D | no (A usado) | se omite |
| B-C | no (B usado) | se omite |
| D-E | sí | se toma → cubre D, E |
| E-F | no (E usado) | se omite |

Resultado: \(C = \{A, B, D, E\}\), \(|C| = 4\). Garantía: \(4 \le 2 \cdot 3 = 6\).

### 4.4 Resultados de todos los algoritmos

| Algoritmo | \(|C|\) | ¿Óptimo? | Ratio |
|---|---|---|---|
| Greedy por grado | 3 | sí (en esta instancia) | 1.00× |
| Matching maximal | 4 | no | 1.33× |
| Branch & Bound | 3 | sí | 1.00× |
| Fuerza bruta | 3 | sí | 1.00× |
| ILP (HiGHS) | 3 | sí | 1.00× |

El óptimo real es \(|C^*| = 3\). El matching paga el precio de su garantía
teórica: es el más rápido, pero puede devolver hasta el doble del óptimo.

---

## 5. Verificación automática de la correspondencia

`scripts/traza_modelo.py` no es un documento: es un **programa que falla si el
modelo y el código dejan de coincidir**. Ejecuta 17 comprobaciones agrupadas
en 7 secciones.

### 5.1 Las 17 comprobaciones

| # | Sección | Comprobación | Qué demuestra |
|---|---|---|---|
| 1 | Entradas | El grafo cargado es coherente con el archivo | E/S correcta |
| 2 | Entradas | Grafo no dirigido: \((u,v) \Rightarrow (v,u)\) | Supuesto estructural |
| 3 | Variables | \(\lvert \text{variables} \rvert = \lvert V \rvert\) | Una variable por router |
| 4 | Variables | Todas binarias: entero con cotas \([0,1]\) | Dominio \(x_v \in \{0,1\}\) |
| 5 | Restricciones | \(\lvert \text{restricciones} \rvert = \lvert E \rvert\) | Una restricción por enlace |
| 6 | Restricciones | La objetivo es la suma de variables | \(\min \sum x_v\) |
| 7 | Resolución | \(\lvert C \rvert =\) valor objetivo | Consistencia solver ↔ solución |
| 8 | Resolución | `is_vertex_cover(C)` es verdadero | Propiedad de corrección |
| 9 | Corrección | \(C\) es cobertura de vértices | Definición del problema |
| 10 | Corrección | \(V \setminus C\) es conjunto independiente | Dualidad |
| 11 | Corrección | \(\lvert C \rvert + \lvert V \setminus C \rvert = \lvert V \rvert\) | Partición |
| 12 | Algoritmos | Traza manual del greedy = código | Algoritmo ↔ implementación |
| 13 | Algoritmos | El greedy produce cobertura válida | Corrección del greedy |
| 14 | Algoritmos | \(\lvert C_{\text{matching}} \rvert \le 2\lvert C^* \rvert\) | Garantía de aproximación |
| 15 | Algoritmos | El matching produce cobertura válida | Corrección del matching |
| 16 | Algoritmos | Fuerza bruta y B&B coinciden en tamaño | Consistencia entre exactos |
| 17 | Algoritmos | ILP = fuerza bruta = B&B en \(\lvert C^* \rvert\) | Consistencia global |

### 5.2 Salida esperada

```bash
$ python scripts/traza_modelo.py
...
==========================================================================
 VEREDICTO: 17/17 comprobaciones de correspondencia aprobadas
==========================================================================
```

El script devuelve `exit code 0` si todo pasa y `1` si algo falla, por lo que
puede usarse en integración continua. De hecho, la prueba
`tests/test_integracion.py::test_traza_modelo_verifica_correspondencia`
lo ejecuta como proceso externo y exige el veredicto 17/17.

---

## 6. Limitaciones del modelo

| Limitación | Por qué | Mitigación actual |
|---|---|---|
| Solo grafos **no dirigidos** | El problema de cobertura se define así; las redes SNAP vienen dirigidas | `from_edge_list` colapsa \((u,v)\) y \((v,u)\) en una sola arista |
| Solo grafos **no ponderados** | Un IDS cubre el enlace completo, sin importar su capacidad | Documentado como supuesto; extensión futura a cobertura ponderada |
| Sin **presupuesto** de IDS | El modelo minimiza cardinalidad, no costo | El tamaño \(|C|\) es la métrica de decisión |
| Exactitud **exponencial** | Vertex Cover es NP-duro | Heurísticas para redes grandes; exactos solo hasta \(V \le 20\) |
| ILP puede **agotar el tiempo** | HiGHS tiene `timeLimit=60` | Se informa el límite sin publicar un óptimo |
| B&B puede devolver **no óptimo** | `time_limit=30` | La cota de matching permite saber cuán lejos está del óptimo |

---

## 7. Cómo reproducir este avance

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Traza completa del modelo (17 comprobaciones)
python scripts/traza_modelo.py

# 3. Traza sobre otra instancia
python scripts/traza_modelo.py --instance data/instances/network_backbone_18.json

# 4. Verificar que la traza sigue pasando dentro de la suite
pytest tests/test_integracion.py -q

# 5. Suite completa (47 pruebas)
pytest tests/ -q
```

---

## 8. Conclusión del avance

El modelo del Avance 1 **no era solo teoría**: está implementado línea por
línea en el código, y ahora existe evidencia ejecutable de esa correspondencia.

- El modelo formal está en la sección 2.
- La correspondencia símbolo ↔ código está en la sección 3 (15 filas).
- La verificación automática está en `scripts/traza_modelo.py` (17 checks).
- La integración con la suite está en `tests/test_integracion.py`.

Cualquier cambio futuro que rompa la correspondencia (por ejemplo, olvidar una
restricción o cambiar el dominio de las variables) hace fallar el script y,
con él, la suite de integración.
