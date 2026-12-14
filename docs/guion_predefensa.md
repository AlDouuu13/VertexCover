# Guion de predefensa — Vertex Cover IDS Placement

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet
**Curso:** Algoritmos Avanzados — UNSAAC
**Grupo:** 1
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla
**Duración objetivo:** 12–15 minutos + 5 min de preguntas

---

## 1. Estructura de la demostración

| # | Bloque | Duración | Responsable sugerido | Qué se muestra |
|---|---|---|---|---|
| 1 | Apertura y problema | 1 min | Cualquiera | Diapositiva 1: motivación IDS/Vertex Cover |
| 2 | Modelo computacional | 2 min | Quispe o grupo | `python scripts/traza_modelo.py` en vivo |
| 3 | Algoritmos y calidad | 2 min | Quispe | `calidad.png` + `demo.py --algorithm all` |
| 4 | Escalabilidad | 2 min | Llactahuamani | `tiempos.png` + `scalability_comparison.csv` |
| 5 | Redes reales | 2 min | Caballero | `real_networks_comparison.csv` + GUI con CAIDA |
| 6 | Reproducibilidad | 1 min | Llactahuamani | `validar_avance9.py` + `entorno.json` |
| 7 | GUI y manual | 1 min | Morocco | GUI: carga, ejecución, exportación |
| 8 | Limitaciones y cierre | 1 min | Cualquiera | `avance10.md` §Límites + conclusiones |
| 9 | Preguntas | 5 min | Todos | Banco §4 de este guion |

---

## 2. Guion detallado

### Bloque 1 — Apertura (1 min)

**Mensaje clave:** *"Queremos instalar el mínimo número de IDS en una red de
routers para monitorear todos los enlaces. Es Vertex Cover, NP-duro, y lo
resolvemos con aproximación, exactos y experimentos sobre redes reales de
Internet."*

**Apoyo visual:** Diapositiva con:
- Definición: C ⊆ V cubre E si ∀(u,v)∈E, u∈C o v∈C.
- Aplicación: IDS en routers.
- Pregunta: ¿cuántos IDS y dónde?

---

### Bloque 2 — Modelo computacional (2 min) — **Momento fuerte**

**Demostración en vivo:**

```bash
python scripts/traza_modelo.py
```

**Mientras corre, narrar:**
- *"El modelo es: min Σx_v sujeto a x_u+x_v ≥ 1 para toda arista, x_v ∈ {0,1}."*
- *"La traza mapea cada componente a su implementación: V→Graph._adj, E→canonical_edges, variables→PuLP, etc."*
- *"Al final verifica dualidad: V\C es conjunto independiente."*

**Resultado esperado en pantalla:** `VEREDICTO: 17/17 comprobaciones aprobadas`.

**Frase de cierre:** *"El modelo está verificado contra el código, no solo en el papel."*

---

### Bloque 3 — Algoritmos y calidad (2 min)

**Mostrar `calidad.png`** (gráfico de barras ratio vs OPT).

**Narrar:**
- *"Comparamos 5 algoritmos: greedy legacy, greedy optimizado, matching, ILP y fuerza bruta."*
- *"En `example_small`, greedy da 3 (óptimo), matching da 4 (ratio 1.33)."*
- *"En `trampa_greedy`, diseñada para engañar al greedy, greedy da 16 vs OPT=12, mientras ILP da 12. Esto muestra que el greedy no tiene garantía."*
- *"El matching siempre está ≤ 2× OPT, como garantiza la teoría."*

**Demostración CLI:**

```bash
python demo.py --instance data/instances/trampa_greedy.json --algorithm all
```

**Resultado:** greedy=16, matching=24, ilp=12. Ratios: 1.333x, 2.000x, 1.000x.

---

### Bloque 4 — Escalabilidad (2 min)

**Mostrar `tiempos.png`** (log-log, ER y BA).

**Narrar:**
- *"En grafos aleatorios ER, el matching es 10× más lento que el greedy a n=256."*
- *"El greedy O((V+E)logV) domina en tiempo; el matching O(V+E log E) tiene garantía pero paga el costo."*
- *"ILP explota después de n=50; fuerza bruta después de n=20."*

**Mostrar `scalability_comparison.csv`** (tabla):
- n=500: greedy 29.3 ms, matching 299 ms.
- ILP: no viable > 60.

---

### Bloque 5 — Redes reales (2 min)

**Mostrar `real_networks_comparison.csv`** + `fig_real_networks_ids.png`.

**Narrar:**
- *"En SNAP AS-733 (6 474 AS), greedy instala IDS en 16.3% de routers en 50 ms."*
- *"En CAIDA (26 475 AS), greedy instala en 14.0% en 344 ms."*
- *"Es la evidencia de que el enfoque escala a Internet real."*

**Demostración GUI (30 s):**
- Abrir `python gui.py`.
- Cargar preset "SNAP CAIDA BGP".
- Cambiar a modo "Backbone Hubs" (60 routers).
- Ejecutar greedy.
- Mostrar routers con IDS en verde.

---

### Bloque 6 — Reproducibilidad (1 min)

**Ejecutar:**

```bash
python scripts/validar_avance9.py
```

**Narrar:**
- *"Ejecutamos 65 tests con 3 seeds de PYTHONHASHSEED: predeterminada, 0 y 12345. Todos pasan."*
- *"Esto garantiza que no hay dependencia del hash de Python."*

**Mostrar `entorno.json`:** SHA-256 de cada archivo de datos, versiones, motor.

---

### Bloque 7 — GUI y manual (1 min)

**Mostrar GUI:**
- Carga de instancia (preset y archivo).
- Ejecución de algoritmo.
- Exportación JSON/CSV.
- Pestaña Avances 8–10 (verificaciones integradas).

**Mencionar:** manual de usuario (`docs/manual_usuario.md`) y técnico (`docs/manual_tecnico.md`).

---

### Bloque 8 — Limitaciones y cierre (1 min)

**Narrar (basado en `avance10.md` §Límites):**
- *"Medición en un solo equipo Windows; no controlamos caché ni frecuencia."*
- *"AS ≠ routers físicos; ubicar un IDS requiere topología de routers."*
- *"Modelo no ponderado, no dirigido, sin presupuesto."*
- *"Trabajo futuro: cobertura ponderada, dirigida, con restricción de costo."*

**Cierre:** *"El sistema está validado en 3 niveles, reproducible con SHA-256, y escala a 26 475 nodos. Gracias."*

---

### Bloque 9 — Preguntas (5 min)

Ver §4 de este guion (banco de preguntas y respuestas).

---

## 3. Plan B (si falla algo)

| Falla | Plan B |
|---|---|
| GUI no abre | Usar CLI `demo.py --instance ... --algorithm all` |
| `pulp` no instalado | El ILP usa B&B automáticamente; mencionarlo |
| Script tarda mucho | Saltar bloque 6 (reproducibilidad), mostrar log ya generado |
| Proyector no funciona | Tener PDFs de `calidad.png`, `tiempos.png`, `avance10.md` |
| Pregunta no sabida | "Lo revisamos y respondemos por escrito" (no inventar) |

---

## 4. Banco de preguntas y respuestas

### 4.1 Fundamentos

**P: ¿Por qué Vertex Cover y no Set Cover?**
R: Porque el dominio es una red: cada enlace tiene exactamente dos extremos.
Eso lo convierte en un caso particular de Set Cover con conjuntos de tamaño 2,
lo que permite cotas y algoritmos específicos (matching) mucho más eficientes.

**P: ¿Cuál es la diferencia entre cobertura mínima y minimal?**
R: *Mínima* es de cardinalidad mínima global (C*); *minimal* es aquella a la
que no se le puede quitar ningún vértice sin dejar de cubrir. El greedy produce
una cobertura minimal, que no siempre es mínima. Ejemplo: en el grafo estrella,
el centro es mínimo (1); las hojas forman una cobertura minimal de tamaño k.

**P: ¿Por qué el problema es NP-duro?**
R: Es uno de los 21 problemas NP-completos de Karp (1972). Contiene a Clique
por complemento: C es cobertura de G si y solo si V\C es clique en Ḡ.

**P: ¿Qué significa que el matching sea 2-aproximado?**
R: Que el tamaño de la cobertura que produce es a lo sumo el doble del óptimo:
|C_matching| ≤ 2|C*|. La constante 2 es ajustada: hay familias de grafos donde
la alcanza (ej. K_n con n par).

---

### 4.2 Especialización

**P: ¿Por qué el matching da garantía 2 y no otra?**
R: Porque un matching maximal tiene a lo sumo 2|M| extremos y esos extremos
forman cobertura; y como |M| ≤ |C*|, se obtiene |C_matching| ≤ 2|C*|. La
constante 2 es ajustada.

**P: ¿Qué diferencia hay entre fuerza bruta y Branch & Bound?**
R: Ambos son exactos, pero la fuerza bruta enumera los 2^|V| subconjuntos sin
podar. El B&B usa una cota inferior (matching) para descartar ramas completas,
por lo que en la práctica explora una fracción del árbol.

**P: ¿Por qué el heap es "perezoso"?**
R: Porque no actualiza los grados de todos los vecinos al eliminar un vértice
(sería costoso). En su lugar deja entradas obsoletas y las descarta al
extraerlas, comparando el grado guardado con el real.

**P: ¿Por qué el ILP tarda 1 s en n=10 pero 2 ms en n=15?**
R: Es el calentamiento de HiGHS en la primera invocación (importación,
inicialización). No es un bug; en ejecuciones sucesivas es rápido.

**P: ¿Cómo se mantiene fluida la GUI con 26 475 nodos?**
R: Con 3 modos de vista: Backbone Hubs (top N por grado), Ego-Net (vecindario
local) y Full (solo para redes pequeñas). Además, la ejecución de algoritmos
es asíncrona (threading), y el layout usa networkx con fallback puro.

**P: ¿Por qué se repite cada experimento 3 veces y se baraja el orden?**
R: Para mitigar sesgos de caché, calentamiento y frecuencia del procesador. El
barajado con semilla 2026 evita que el orden de algoritmos favorezca a uno.
Además, `summarize()` verifica que las 3 repeticiones den el mismo tamaño, lo
que confirma determinismo.

---

### 4.3 Modelamiento

**P: ¿Qué supuestos del modelo podrían no cumplirse en la realidad?**
R: Que la red sea no dirigida (BGP es dirigido), que no haya pesos (un enlace
troncal importa más que uno de acceso) y que no exista presupuesto (en la
práctica los IDS cuestan distinto según el router).

**P: ¿Cómo se manejaría un grafo dirigido?**
R: Se colapsan los arcos (u,v) y (v,u) en una arista no dirigida, como ya hace
`from_edge_list`. Si la vigilancia fuera asimétrica, habría que pasar a un
modelo de cobertura dirigida.

**P: ¿Cómo se extendería a cobertura ponderada?**
R: Cambiando el objetivo por min Σ c_v x_v; las restricciones no cambian. El
ILP lo soporta directamente; el greedy tendría que ordenar por c_v/deg(v) en
lugar de por grado.

**P: ¿Por qué CAIDA tiene 53 381 aristas no dirigidas si el archivo declara 106 762?**
R: El archivo original tiene relaciones dirigidas (customer/provider/peer).
`from_edge_list` colapsa (u,v) y (v,u) en una arista no dirigida, reduciendo el
conteo a la mitad aproximadamente.

**P: ¿Cómo se valida que una cobertura es correcta?**
R: Con `is_vertex_cover(graph, cover)`, que recorre todas las adyacencias en
O(V+E) y verifica que toda arista tenga al menos un extremo en C. Se ejecuta
automáticamente en `solve()` y en todos los tests.

---

## 5. Asignación de preguntas por integrante

| Integrante | Pregunta asignada | Bloque |
|---|---|---|
| **Quispe** | ¿Por qué el heap perezoso es correcto y mantiene el resultado del greedy legacy? | 4.2 |
| **Caballero** | ¿Por qué CAIDA tiene 53 381 aristas no dirigidas si el archivo declara 106 762? | 4.3 |
| **Llactahuamani** | ¿Por qué se repite 3 veces y se baraja el orden? | 4.2 |
| **Morocco** | ¿Cómo se mantiene fluida la GUI con 26 475 nodos? | 4.2 |

---

## 6. Checklist previo a la predefensa

- [ ] Proyector y laptop probados.
- [ ] Repositorio clonado y dependencias instaladas.
- [ ] `pytest tests/ -q` → 65 passed.
- [ ] `python scripts/traza_modelo.py` → 17/17.
- [ ] `python scripts/validar_avance9.py` → 65 × 3.
- [ ] `python -m experiments.run_experiments` → 201 mediciones (o logs ya generados).
- [ ] GUI abre y carga CAIDA.
- [ ] PDFs de `calidad.png` y `tiempos.png` como respaldo.
- [ ] Cada integrante sabe su pregunta asignada.
- [ ] Cronómetro: 12–15 min.

---

**Fin del guion de predefensa.**