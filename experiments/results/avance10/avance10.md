# Avance 10 · Evaluación experimental de Vertex Cover

## Pregunta y método

¿Cuántos vértices selecciona cada alternativa y cuánto tarda? Se ejecutaron 201 mediciones en 24 instancias. Se repitió cada par tres veces, alternando el orden con semilla 2026. Se compararon ER con p=0.15 y BA con m=3, con semillas 17, 42 y 91. La tabla resume las medianas por instancia. La figura temporal toma después la mediana entre semillas.

## Calidad

En la mini-red, matching seleccionó 4 vértices frente a OPT=3. En la trampa, el greedy por grado seleccionó 16 frente a OPT=12. Esta instancia muestra el efecto del desempate. En ambas familias el verificador independiente comprueba cada enlace. Las referencias pequeñas se contrastan con enumeración.

## Escala y complejidad

En el grafo CAIDA de sistemas autónomos, greedy seleccionó 3695 vértices en 234.1389 ms de mediana y matching seleccionó 6948 en 367.5798 ms. El matching ordena las aristas antes del recorrido: O(V + E log(E+1)). El heap de greedy tiene coste O((V+E) log V). A igual V, ER a densidad constante y BA con grado de incorporación fijo tienen distintas cantidades de aristas. La medición incluye asignaciones y comparaciones de Python; estas afectarán los tiempos incluso con cotas asintóticas parecidas.

## Contraste por densidad

Al pasar de 64 a 256 vértices, la mediana entre semillas del matching evolucionó así. ER: de 1.813 a 41.857 ms. BA: de 1.109 a 5.418 ms. En ER, el número esperado de enlaces crece cuadráticamente con V a p fijo. En BA crece linealmente con V a m fijo. Estos puntos describen el coste en las instancias ensayadas; tres tamaños no permiten estimar de forma fiable un exponente asintótico.

## Límites y amenazas

La medición usa reloj de pared y tracemalloc durante el algoritmo; excluye carga, verificación y comparación posterior con fuerza bruta. El pico registra asignaciones de Python y omite memoria nativa de HiGHS. La carga de Windows, el caché, el calentamiento y la frecuencia del procesador no se controlaron. Tres repeticiones en un equipo limitan la generalización. En grandes instancias falta OPT: una razón vacía significa referencia desconocida. Los grafos SNAP/BGP representan sistemas autónomos; ubicar un equipo físico requiere topología de routers. El modelo supone igual coste de instalación y enlaces estáticos.

## Reproducción

Desde la raíz: python -m experiments.run_experiments. mediciones.csv contiene las observaciones, resumen.csv las medianas y entorno.json las versiones, el motor y las huellas de los archivos de entrada. Las cardinalidades son reproducibles con los mismos datos; los tiempos dependen del equipo.

| Instancia | Algoritmo | V | E | IDS | OPT | Razón | ms |
|---|---|---|---|---|---|---|---|
| as-caida20071105 | greedy_fast | 26475 | 53381 | 3695 | — | — | 234.1389 |
| as-caida20071105 | matching | 26475 | 53381 | 6948 | — | — | 367.5798 |
| as20000102 | greedy_fast | 6474 | 12572 | 1055 | — | — | 38.0113 |
| as20000102 | matching | 6474 | 12572 | 1904 | — | — | 78.2209 |
| ciclo_c6 | bruteforce | 6 | 6 | 3 | 3 | 1.000 | 0.0839 |
| ciclo_c6 | greedy_fast | 6 | 6 | 3 | 3 | 1.000 | 0.0247 |
| ciclo_c6 | ilp | 6 | 6 | 3 | 3 | 1.000 | 0.086 |
| ciclo_c6 | matching | 6 | 6 | 6 | 3 | 2.000 | 0.0264 |
| example_small | bruteforce | 6 | 6 | 3 | 3 | 1.000 | 0.1408 |
| example_small | greedy_fast | 6 | 6 | 3 | 3 | 1.000 | 0.046 |
| example_small | ilp | 6 | 6 | 3 | 3 | 1.000 | 0.1664 |
| example_small | matching | 6 | 6 | 4 | 3 | 1.333 | 0.0449 |
| network_backbone_18 | bruteforce | 18 | 32 | 7 | 7 | 1.000 | 134.0937 |
| network_backbone_18 | greedy_fast | 18 | 32 | 7 | 7 | 1.000 | 0.1172 |
| network_backbone_18 | ilp | 18 | 32 | 7 | 7 | 1.000 | 0.4532 |
| network_backbone_18 | matching | 18 | 32 | 14 | 7 | 2.000 | 0.2229 |
| trampa_greedy | greedy_fast | 28 | 20 | 16 | 12 | 1.333 | 0.1073 |
| trampa_greedy | ilp | 28 | 20 | 12 | 12 | 1.000 | 1.7254 |
| trampa_greedy | matching | 28 | 20 | 24 | 12 | 2.000 | 0.0815 |

![calidad](calidad.png)

![tiempos](tiempos.png)
