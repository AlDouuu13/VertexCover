```markdown
# Manual de usuario — Vertex Cover IDS Placement

**Proyecto:** Cobertura de Vértices aplicada a la ubicación de IDS en redes de Internet  
**Curso:** Algoritmos Avanzados — UNSAAC  
**Grupo:** 1  
**Integrantes:** Steffano Ricardo Caballero Zegarra · Adriel Alfredo Llactahuamani Ayala · Albert Erik Morocco Amanca · Diego Alonso Quispe Castilla  
**Repositorio:** https://github.com/AlDouuu13/VertexCover  
**Entrega:** Final

---

## 1. ¿Qué hace este sistema?

Dado un grafo que representa una red de routers (vértices) y enlaces (aristas), el sistema selecciona el **mínimo conjunto de routers donde instalar IDS** de modo que **todo enlace quede monitoreado por al menos un extremo**. Es el problema de **Cobertura de Vértices (Vertex Cover)**.

El sistema ofrece:

- Una **interfaz gráfica** interactiva con 5 pestañas para explorar redes reales y sintéticas.
- Una **CLI** para ejecución rápida y scripting.
- **5 algoritmos**: greedy optimizado, greedy legacy, matching maximal, ILP exacto y fuerza bruta.
- **Validación automática** de cada cobertura (`verify.is_vertex_cover`).
- **Exportación** de soluciones (JSON) y comparativas (CSV).
- **Pestaña de Verificación** formal de la solución activa.
- **Ejecución de pytest** desde la propia GUI.

---

## 2. Requisitos

- **Python 3.10+** (probado en 3.14.6/3.14.7).
- **Tkinter** (incluido en Python estándar en Windows/macOS; en Linux puede requerir `python3-tk`).
- Dependencias opcionales (recomendadas):
  - `pulp` — para el solver ILP exacto (`pulp>=2.8,<4`).
  - `matplotlib` — para gráficos de experimentos.
  - `networkx` — para layout de grafos en la GUI.
  - `numpy` — para gráficos.
  - `pytest` — para la suite de 65 pruebas.

**Instalación:**

```bash
git clone https://github.com/AlDouuu13/VertexCover
cd VertexCover
pip install -r requirements.txt
```

---

## 3. Inicio rápido (3 minutos)

### 3.1 Lanzar la interfaz gráfica

```bash
python gui.py
```

o equivalentemente:

```bash
python demo.py --gui
```

La ventana principal muestra:

- **Barra lateral izquierda**: carga de instancias, modos de vista, algoritmos, inspector y exportación.
- **Pestañas centrales**: Topología Interactiva, Comparativa de Algoritmos, Análisis Estructural & Métricas, Resultados / Routers IDS y Verificación.
- **Barra de estado inferior**: progreso y mensajes.

### 3.2 Cargar una instancia

En la barra lateral, sección **"📁 Cargar Instancia de Red"**:

1. **Instancias preconfiguradas** (desplegable):
   - `example_small` — mini-red didáctica (6 routers).
   - `network_backbone_18` — red backbone Barabási–Albert (18 routers).
   - `SNAP AS-733 Oregon` — red real de 6 474 sistemas autónomos.
   - `SNAP CAIDA BGP` — red real de 26 475 sistemas autónomos.
2. **Examinar archivo** — carga cualquier `.json` o `.txt` (formato edgelist).

Al cargar, las tarjetas KPI de la cabecera muestran `|V|` y `|E|`.

### 3.3 Ejecutar un algoritmo

En la sección **"⚡ Ejecución de Algoritmos"**:

- **Greedy por Grado (Optimizado)** — rápido, buena calidad.
- **2-Aprox. Matching Maximal** — garantía ≤ 2× óptimo.
- **Exacto ILP (PuLP / CBC)** — óptimo, hasta ~500 routers.
- **Exacto Fuerza Bruta** — óptimo, solo ≤ 20 routers.
- **Comparar Todos los Algoritmos** — ejecuta la batería completa y abre la pestaña Comparativa.

La cobertura se dibuja en el canvas: routers con IDS en **verde**, enlaces cubiertos en **gris azulado**, no cubiertos en **rojo coral**.

### 3.4 Ver resultados

- **Pestaña Comparativa**: tabla con tamaño, % de red, tiempo, memoria, validez y ratio vs óptimo; gráfico de barras comparativo.
- **Pestaña Métricas**: reporte estructural de la red (grado promedio, hubs, densidad) y estadísticas de cobertura.
- **Pestaña Resultados / Routers IDS**: lista ordenada por grado de los routers seleccionados, resaltado en canvas, copiar lista y exportar `.txt`.
- **Pestaña Verificación**: veredicto formal de la solución seleccionada.
- **Barra de estado**: mensaje con el resultado de la última ejecución.

### 3.5 Exportar

En la sección **"💾 Exportar Resultados"**:

- **Exportar Solución (.json)** — guarda la cobertura activa con metadatos.
- **Exportar Comparativa (.csv)** — guarda la tabla de algoritmos ejecutados.

---

## 4. Uso de la interfaz gráfica

### 4.1 Modos de renderizado visual

Para redes grandes, el canvas ofrece 3 modos (sección **"🔍 Modo de Renderizado Visual"**):

| Modo | Cuándo usarlo | Qué muestra |
|---|---|---|
| **Backbone Hubs** | Redes > 500 nodos | Top N routers por grado (slider 15–250) |
| **Vecindario / Ego-Net** | Explorar un router | Router seleccionado + vecinos de radio 1 |
| **Grafo Completo** | Redes pequeñas/medianas | Todos los nodos (puede ralentizar) |

### 4.2 Navegación del canvas

- **Zoom**: rueda del ratón, o botones 🔍+ / 🔍−.
- **Pan**: arrastrar con botón izquierdo.
- **Centrar**: botón 🎯 Centrar.
- **Seleccionar router**: clic sobre un nodo → aparece en el **Inspector** (grado, estado IDS, vecinos).
- **Hover**: resaltado púrpura.
- **Buscar router**: campo “Buscar router” + botón “Ir” → centra la vista en el nodo si está visible.

### 4.3 Pestaña "Resultados / Routers IDS"

Permite seleccionar cualquiera de las soluciones ejecutadas (Greedy, Matching, ILP, F. Bruta) y muestra:

- Resumen: `|C|`, porcentaje de la red, tiempo y validez.
- Tabla ordenada por grado descendente con `#`, router y grado.
- Botones:
  - **🎯 Resaltar en Canvas** — vuelve a Topología con esa cobertura pintada.
  - **📄 Copiar lista** — copia los IDs al portapapeles.
  - **💾 Exportar .txt** — guarda la lista de routers.

### 4.4 Pestaña "Verificación"

Permite seleccionar una solución y comprobar formalmente con `verify.is_vertex_cover` y `verify.coverage_statistics` que cubre el 100% de las aristas. Muestra:

- Veredicto grande: **✅ COBERTURA VÁLIDA (100% de enlaces)** o **❌ COBERTURA INCOMPLETA**.
- Reporte con `|V|`, `|E|`, `|C|`, porcentaje de red, porcentaje de enlaces cubiertos y validez.
- Si hay fallo, una muestra de aristas sin cubrir.
- Botón **📄 Copiar reporte** para pegar en el informe o la defensa.

### 4.5 Ejecutar pytest desde la GUI

En la pestaña **Análisis Estructural & Métricas**, el botón **▶ Ejecutar pytest (65 tests)** lanza:

```bash
python -m pytest tests/ -v -W ignore::DeprecationWarning
```

en un hilo y vuelca la salida completa (incluyendo `65 passed in Xs`) en un panel inferior, sin bloquear la interfaz.

### 4.6 Pestaña "Avances 8–10" (si `gui_avances.py` está integrada)

Botones que ejecutan las verificaciones y muestran la salida en vivo:

- **8 · Modelo** — `scripts/traza_modelo.py` (17 comprobaciones).
- **9 · Pruebas** — `scripts/validar_avance9.py` (65 tests × 3 seeds).
- **10 · Experimentos** — `python -m experiments.run_experiments`.
- **Leer informe** — abre `avance10.md`.
- **Gráfico de calidad** / **Gráfico de tiempos** — muestra `calidad.png` y `tiempos.png`.

---

## 5. Uso de la CLI (`demo.py`)

### 5.1 Sintaxis

```bash
python demo.py [--gui] [--instance ARCHIVO | --random N P | --barabasi N M] [--seed S] [--algorithm ALG]
```

### 5.2 Ejemplos

**Instancia didáctica, todos los algoritmos:**

```bash
python demo.py --instance data/instances/example_small.json --algorithm all
```

Salida esperada:

```
|V| (Routers) = 6   |E| (Enlaces) = 6
[Greedy Optimizado ...] Routers IDS seleccionados (|C|): 3 (50.00% de la red)
[Matching maximal ...] Routers IDS seleccionados (|C|): 4 (66.67% de la red)
[Exacto ILP ...] Routers IDS seleccionados (|C|): 3 (50.00% de la red)
[Exacto fuerza bruta ...] Routers IDS seleccionados (|C|): 3 (50.00% de la red)
Ratios de aproximación frente al óptimo:
  ...: 1.000x (Solución Óptima, |C*|=3)
  ...: 1.333x
```

**Red real SNAP AS-733:**

```bash
python demo.py --instance data/instances/real/as20000102.txt --algorithm greedy_fast
```

**Grafo aleatorio reproducible:**

```bash
python demo.py --random 100 0.1 --seed 42 --algorithm greedy_fast
```

**Red Barabási–Albert:**

```bash
python demo.py --barabasi 200 3 --seed 42 --algorithm all
```

**Interfaz gráfica:**

```bash
python demo.py --gui
```

### 5.3 Algoritmos disponibles

| Clave | Nombre | Complejidad | Cuándo usarlo |
|---|---|---|---|
| `greedy_fast` | Greedy Optimizado | $O((V+E)\log V)$ | Redes grandes, uso general |
| `greedy` | Greedy Legacy | $O(V\cdot E)$ | Referencia histórica |
| `matching` | Matching Maximal | $O(V+E)$ | Garantía ≤ 2× óptimo |
| `ilp` | Exacto ILP / B&B | ILP / exponencial podado | Óptimo, hasta ~500 nodos |
| `exact` | Fuerza Bruta | $O(2^V\cdot E)$ | Óptimo, ≤ 20 nodos |
| `all` | Todos | — | Comparativa completa |

---

## 6. Interpretación de resultados

### 6.1 Tamaño de la cobertura (`|C|`)

Número de routers donde se instala un IDS. **Menor es mejor** (menos costo), siempre que la cobertura sea válida.

### 6.2 Porcentaje de red

`|C| / |V| × 100%`. Indica qué fracción de routers requiere IDS. En redes reales:

- **SNAP AS-733**: greedy ≈ 16 %, matching ≈ 29 %.
- **SNAP CAIDA BGP**: greedy ≈ 14 %, matching ≈ 26 %.

### 6.3 Ratio de aproximación

`|C| / |C*|` (cuando se conoce el óptimo, `|V| ≤ 20` o ILP):

- `1.000x` = óptimo.
- `≤ 2.000x` = garantía del matching.
- Greedy no tiene garantía teórica; puede dar `1.0x` o más.

### 6.4 Validez

`✅ SÍ (100%)` significa que el verificador independiente `is_vertex_cover` confirmó que **todos los enlaces están cubiertos**.

### 6.5 Tiempo y memoria

- **Tiempo**: reloj de pared en ms.
- **Memoria pico**: `tracemalloc` en KB.

---

## 7. Preguntas frecuentes

**¿Por qué el matching da más routers que el greedy?**  
El matching tiene **garantía teórica** ≤ 2× óptimo, pero en la práctica puede ser peor que el greedy. En `network_backbone_18`, matching da 14 vs greedy 7 (el doble). El greedy no tiene garantía, pero suele ser mejor en redes reales.

**¿Por qué el ILP tarda ~1 s en `n=10` pero solo ~2 ms en `n=15`?**  
Es el **calentamiento** de CBC en la primera invocación (importación, inicialización). No es un bug. En ejecuciones sucesivas es rápido.

**¿Por qué el grafo CAIDA tiene 53 381 aristas y no 106 762?**  
El archivo original tiene relaciones **dirigidas** (customer/provider/peer). `Graph.from_edge_list` colapsa arcos `(u,v)` y `(v,u)` en una arista no dirigida, reduciendo el conteo a la mitad aproximadamente.

**¿Puedo usar mis propios datos?**  
Sí. Formato JSON (ver `example_small.json`) o edgelist (`.txt` con dos columnas por línea, `#` para comentarios).

**¿Qué pasa si `pulp` no está instalado?**  
El ILP usa automáticamente el solver **Branch & Bound** interno, que también es exacto. El sistema nunca falla por dependencia opcional ausente.

**¿Por qué se fija `pulp>=2.8,<4`?**  
PuLP 4.x cambió `LpVariable` por `prob.add_variable` y dejó de incluir CBC en Windows. El proyecto usa `pulp>=2.8,<4` para mantener CBC y la API clásica; si PuLP no está, cae a Branch & Bound propio.

**¿Cómo se comprueba la solución en la GUI?**  
En la pestaña **Verificación** se aplica `verify.is_vertex_cover` y `verify.coverage_statistics` a la solución seleccionada, mostrando un veredicto formal y, si faltara, las aristas sin cubrir.

**¿Cómo sé que los resultados son reproducibles?**  
- Todos los generadores aceptan `seed`.
- `canonical_edges()` y `label_key()` garantizan orden determinístico.
- `validar_avance9.py` ejecuta la suite con 3 seeds de `PYTHONHASHSEED` y da 65/65 en las tres.
- `entorno.json` registra SHA-256 de cada archivo de datos.

**¿Cómo cito el proyecto?**

```
Caballero Zegarra, S. R.; Llactahuamani Ayala, A. A.; Morocco Amanca, A. E.;
Quispe Castilla, D. A. (2026). Vertex Cover IDS Placement.
Algoritmos Avanzados, UNSAAC. https://github.com/AlDouuu13/VertexCover
```

---

## 8. Solución de problemas

| Problema | Causa | Solución |
|---|---|---|
| `ModuleNotFoundError: src` | Ejecutar desde otro directorio | `cd` a la raíz del repo |
| GUI no abre | Falta Tkinter | Linux: `sudo apt install python3-tk` |
| `FileNotFoundError: data/...` | CWD incorrecto | Lanzar desde la raíz |
| Canvas lento con 26k nodos | Modo "Grafo Completo" | Cambiar a "Backbone Hubs" |
| ILP lento en primera ejecución | Calentamiento de CBC | Esperar; siguientes son rápidas |
| `TimeoutError` en B&B | Grafo muy grande | Usar greedy o matching |
| `pulp` no instalado | Dependencia opcional | `pip install "pulp>=2.8,<4"` o ignorar (fallback B&B) |
| `LpVariable(...)` lanza `TypeError` | PuLP 4.x instalado | `pip install "pulp>=2.8,<4"` |

---

## 9. Capturas de pantalla

*(Insertar aquí capturas de:)*

1. Ventana principal con `example_small` cargado (Topología).
2. Pestaña Comparativa con los 4 algoritmos.
3. Pestaña Métricas con reporte estructural y salida `65 passed`.
4. Canvas con `SNAP AS-733` en modo Backbone Hubs.
5. Pestaña Resultados / Routers IDS con lista ordenada por grado.
6. Pestaña Verificación con veredicto `✅ COBERTURA VÁLIDA`.
7. CLI ejecutando `--algorithm all`.

---

## 10. Contacto y soporte

- **Repositorio:** https://github.com/AlDouuu13/VertexCover
- **Issues:** abrir issue en el repositorio.
- **Docente:** Héctor Eduardo Ugarte Rojas (UNSAAC).

---

**Fin del manual de usuario.**
```