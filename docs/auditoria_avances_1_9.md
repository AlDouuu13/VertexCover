# Auditoría técnica del Grupo 1

**11 de diciembre de 2026.** Alcance: código de los Avances 1 a 9, CLI, pruebas, generadores, fuentes de documentación y supuestos de los experimentos existentes. Las referencias siguientes apuntan a las funciones o archivos corregidos. Los CSV históricos requieren una nueva corrida antes de usarlos como evidencia final.

| Hallazgo | Ubicación | Corrección o comprobación |
|---|---|---|
| El límite temporal de Branch & Bound permitía devolver la cobertura inicial como óptima sin completar la búsqueda. El ILP tampoco comprobaba el estado antes de certificar el resultado. | `src/solver.py:190`, `src/solver.py:231` | Reloj monotónico, error explícito por tiempo y comprobación de `solve().status.name` en HiGHS. La batería de escala deja las razones sin valor cuando falta referencia certificada. |
| La selección de CBC ignoraba qué motor estaba disponible. Un manejador general ocultaba errores de API y de ejecución. | `requirements.txt:27`, `src/solver.py:231`, `scripts/traza_modelo.py:94` | PuLP 4.2, HiGHS mediante highspy y variables creadas en el problema, con nombres numéricos únicos. El respaldo resuelve por B&B si falta el motor. La traza identifica el motor y verifica la asignación binaria, restricciones y objetivo. |
| La referencia exhaustiva se omitía, entre otros casos, al pedir solamente matching en el CLI o al experimentar con n=20. | `demo.py:41`, `src/solver.py:302`, `experiments/compare_entrega2.py:61` | La interfaz común verifica la cobertura y calcula el óptimo por enumeración hasta 20 vértices, fuera del tiempo registrado del algoritmo. Controla la concordancia del exacto y la garantía del matching. |
| El importador JSON creaba vértices no declarados. Admitía etiquetas ambiguas y pares mal formados. El orden por representación textual fallaba con el entero 1 y la cadena "1". | `src/graph.py:80`, `src/graph.py:162` | Validación de esquema y extremos, etiquetas enteras o texto no vacío, orden total por texto y tipo. La API de construcción incremental sigue admitiendo añadir una arista nueva. |
| El verificador aceptaba elementos ajenos a V. El porcentaje de enlaces cubiertos usaba una muestra truncada de diez enlaces como si fuera el total. | `src/verify.py:23`, `src/verify.py:60` | Comprobación de pertenencia y cómputo completo del porcentaje. La muestra mostrada sigue limitada a diez enlaces. |
| El generador preferencial podía elegir dos veces el mismo vecino y añadir menos de m enlaces. | `src/graph.py:248` | Muestreo ponderado hasta obtener m vecinos distintos. Las mediciones antiguas con este generador necesitan regeneración. |
| Se describía como lineal el tiempo total del matching. | `src/solver.py:111`, `src/graph.py:80`, tabla de algoritmos del README | La pasada de selección cuesta O(E). Enumerar las adyacencias y ordenar las aristas cuesta O(V + E log(E+1)) con etiquetas de coste de comparación acotado. El término V incluye los vértices aislados. |
| Las pruebas de escala podían fallar por carga de máquina. La suite carecía del C6 desordenado y del contraejemplo 16/12. | `tests/test_entrega2.py`, `tests/test_auditoria.py:21`, `tests/test_auditoria.py:31` | Se comprueba la corrección a escala sin imponer tiempos absolutos. El nuevo contraejemplo contiene cuatro copias de un camino de cinco vértices más una arista independiente. Doce aristas disjuntas y una cobertura de doce vértices certifican OPT. |
| Se interpretaban nodos de SNAP como routers físicos. | `data/instances/real/as20000102.txt:2`, `data/instances/real/as-caida20071105.txt:2`, README | La unidad observada es un sistema autónomo. El problema de routers se puede ensayar sobre estos grafos como abstracción. Los datos no identifican la ubicación física de un IDS. |
| El Avance 9 identificaba Branch & Bound como técnica central. | `docs/avance9_validacion.md`, sección 4 | Se identifica la 2-aproximación y se distingue su garantía de la función del buscador exacto. |

## Reproducción

Desde la raíz del proyecto, con PowerShell y Python 3.12 o posterior:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -c "import pulp, highspy; assert pulp.HiGHS().available()"
.\.venv\Scripts\python -m pytest -q
$env:PYTHONHASHSEED = '0'
.\.venv\Scripts\python -m pytest -q
$env:PYTHONHASHSEED = '12345'
.\.venv\Scripts\python -m pytest -q
Remove-Item Env:PYTHONHASHSEED
.\.venv\Scripts\python scripts/traza_modelo.py
.\.venv\Scripts\python demo.py --instance data/instances/real/as-caida20071105.txt --algorithm all
```

La suite inicial dio **46 aprobadas y una fallida** en las tres condiciones. La traza abortaba al importar PuLP. Las ejecuciones posteriores, la versión efectiva de Python, el motor utilizado y la salida a escala se registran en [auditoria_pruebas.txt](auditoria_pruebas.txt). El test del C6 compara los conjuntos seleccionados en procesos nuevos, además de comprobar su tamaño y validez.

## Límites de la auditoría

**Actualización posterior a la auditoría inicial.** Se verificó una instalación desde `requirements.txt` en un entorno virtual nuevo con Python 3.14.7 y distribuciones locales. Se instalaron PuLP 4.2.0 y highspy 1.16.1. `pip check` confirmó las dependencias y `pulp.HiGHS().available()` devolvió verdadero. En el entorno del proyecto la pestaña de verificación obtuvo 17/17 con HiGHS. Los resultados vigentes se guardan en `experiments/results/verificacion_avance8.txt`, `verificacion_avance9.txt` y `avance10/`. Los límites de la ejecución inicial se conservan a continuación como registro histórico.

- El entorno virtual limpio no pudo resolver las dependencias desde el índice. Con las distribuciones locales se encontró PuLP 4.2.0, pero faltó highspy. En el Python instalado, el control de aplicaciones de Windows bloqueó la extensión nativa de PuLP. Se verificó la ruta exacta por B&B y enumeración. La instalación completa y una corrida cuyo motor indique HiGHS quedan pendientes.
- La carpeta de trabajo carece de historial Git y la conexión del entorno a GitHub falló en la resolución del nombre. Las referencias a commits e integrantes en las entregas anteriores requieren contraste con el clon actualizado del grupo. Las modificaciones de esta auditoría están en los archivos de trabajo.
- Los PDF históricos y sus cifras corresponden a entregas previas. Los cambios de documentación están en las fuentes. Quedan pendientes la edición consolidada, la regeneración de figuras e informes y la revisión visual del documento final.
- No se localizaron en la carpeta de trabajo ni en la búsqueda de archivos adjuntos los tres materiales de continuidad: estado_proyecto.md, avance10.md y avance10_entrega2.zip. El caso 16/12 es una construcción reproducible de esta auditoría. Su identidad con la instancia del borrador queda sin comprobar.
