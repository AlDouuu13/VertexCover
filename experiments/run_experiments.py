"""Experimentos del Avance 10. Ejecutar desde la raíz con python -m experiments.run_experiments."""
import csv
import hashlib
import json
import platform
import random
from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from src.graph import Graph
from src.solver import VertexCoverSolver
from src.verify import approximation_ratio, is_vertex_cover

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments/results/avance10"
REPETITIONS = 3
SEEDS = (17, 42, 91)


def instances():
    data = ROOT / "data/instances"
    for name in ("example_small", "network_backbone_18", "ciclo_c6", "trampa_greedy"):
        yield name, "archivo", "", Graph.from_json(data / f"{name}.json")
    for n in (16, 64, 256):
        for seed in SEEDS:
            yield f"ER-{n}-{seed}", "ER", seed, Graph.random_graph(n, 0.15, seed)
            yield f"BA-{n}-{seed}", "BA", seed, Graph.barabasi_albert(n, 3, seed)
    for name in ("as20000102", "as-caida20071105"):
        yield name, "AS", "", Graph.from_edge_list(data / "real" / f"{name}.txt")


def measure():
    rng = random.Random(2026)
    for name, family, seed, graph in instances():
        solver = VertexCoverSolver(graph)
        n = graph.num_vertices()
        algorithms = ["greedy_fast", "matching"]
        optimum = None
        if n <= 20 or name == "trampa_greedy":
            exact, _ = solver.exact_vertex_cover_ilp()
            if not is_vertex_cover(graph, exact):
                raise ValueError(f"Referencia inválida en {name}")
            optimum = len(exact)
            algorithms.append("ilp")
        if n <= 20:
            algorithms.append("bruteforce")
        print(f"Procesando {name} ({n} vértices)", flush=True)
        for rep in range(1, REPETITIONS + 1):
            rng.shuffle(algorithms)
            for alg in algorithms:
                res = solver.solve(alg)
                if res["optimal_size"] is not None and res["optimal_size"] != optimum:
                    raise ValueError(f"Discrepancia entre referencias en {name}")
                size = res["size"]
                if optimum is not None and (size < optimum or alg == "matching" and size > 2 * optimum):
                    raise ValueError(f"Resultado incompatible con OPT en {name}")
                yield dict(instancia=name, familia=family, semilla=seed, n=n, m=graph.num_edges(),
                           algoritmo=alg, repeticion=rep, tamano=size, optimo=optimum,
                           razon=approximation_ratio(size, optimum) if optimum is not None else None,
                           valida=res["is_valid"], tiempo_ms=res["time_ms"], pico_kib=res["memory_peak_kb"])


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["instancia"], row["algoritmo"]].append(row)
    summary = []
    for key, group in sorted(groups.items()):
        if len(group) != REPETITIONS or len({r["tamano"] for r in group}) != 1:
            raise ValueError(f"Repeticiones inconsistentes en {key}")
        row = group[0]
        record = {k: row[k] for k in ("instancia", "familia", "n", "m", "algoritmo", "tamano", "optimo", "razon")}
        for metric in ("tiempo_ms", "pico_kib"):
            record[metric] = round(median(float(r[metric]) for r in group), 4)
        summary.append(record)
    return summary


def figures(folder, rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, family in zip(axes, ("ER", "BA")):
        for alg in ("greedy_fast", "matching"):
            points = defaultdict(list)
            for r in rows:
                if r["familia"] == family and r["algoritmo"] == alg:
                    points[int(r["n"])].append(float(r["tiempo_ms"]))
            sizes = sorted(points)
            ax.plot(sizes, [median(points[n]) for n in sizes], marker="o", label=alg)
        ax.set(title=family, xlabel="Vértices", yscale="log", xticks=sizes)
        ax.legend()
    axes[0].set_ylabel("Mediana del tiempo (ms, escala logarítmica)")
    fig.tight_layout()
    fig.savefig(folder / "tiempos.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    names = ("example_small", "network_backbone_18", "ciclo_c6", "trampa_greedy")
    for i, alg in enumerate(("greedy_fast", "matching")):
        ratios = [float(next(r["razon"] for r in rows if r["instancia"] == name and r["algoritmo"] == alg)) for name in names]
        ax.bar([x + (i - 0.5) * 0.36 for x in range(len(names))], ratios, 0.36, label=alg)
    ax.axhline(2, linestyle=":", color="gray", label="Cota del matching")
    ax.set_xticks(range(len(names)), names)
    ax.set_ylabel("Tamaño / óptimo certificado")
    ax.legend()
    fig.tight_layout()
    fig.savefig(folder / "calidad.png", dpi=160)
    plt.close(fig)


def report(folder, rows, env):
    def lookup(name, alg):
        return next(r for r in rows if r["instancia"] == name and r["algoritmo"] == alg)
    trap = lookup("trampa_greedy", "greedy_fast")
    small = lookup("example_small", "matching")
    as_g = lookup("as-caida20071105", "greedy_fast")
    as_m = lookup("as-caida20071105", "matching")
    growth = []
    for family in ("ER", "BA"):
        medians = []
        for n in (64, 256):
            medians.append(median(float(r["tiempo_ms"]) for r in rows
                                  if r["familia"] == family and int(r["n"]) == n and r["algoritmo"] == "matching"))
        growth.append(f"{family}: de {medians[0]:.3f} a {medians[1]:.3f} ms")
    sections = [
        ("Pregunta y método", f"¿Cuántos vértices selecciona cada alternativa y cuánto tarda? Se ejecutaron {env['corridas']} mediciones en {env['instancias']} instancias. Se repitió cada par tres veces, alternando el orden con semilla 2026. Se compararon ER con p=0.15 y BA con m=3, con semillas 17, 42 y 91. La tabla resume las medianas por instancia. La figura temporal toma después la mediana entre semillas."),
        ("Calidad", f"En la mini-red, matching seleccionó {small['tamano']} vértices frente a OPT={small['optimo']}. En la trampa, el greedy por grado seleccionó {trap['tamano']} frente a OPT={trap['optimo']}. Esta instancia muestra el efecto del desempate. En ambas familias el verificador independiente comprueba cada enlace. Las referencias pequeñas se contrastan con enumeración."),
        ("Escala y complejidad", f"En el grafo CAIDA de sistemas autónomos, greedy seleccionó {as_g['tamano']} vértices en {as_g['tiempo_ms']} ms de mediana y matching seleccionó {as_m['tamano']} en {as_m['tiempo_ms']} ms. El matching ordena las aristas antes del recorrido: O(V + E log(E+1)). El heap de greedy tiene coste O((V+E) log V). A igual V, ER a densidad constante y BA con grado de incorporación fijo tienen distintas cantidades de aristas. La medición incluye asignaciones y comparaciones de Python; estas afectarán los tiempos incluso con cotas asintóticas parecidas."),
        ("Límites y amenazas", "La medición usa reloj de pared y tracemalloc durante el algoritmo; excluye carga, verificación y comparación posterior con fuerza bruta. El pico registra asignaciones de Python y omite memoria nativa de HiGHS. La carga de Windows, el caché, el calentamiento y la frecuencia del procesador no se controlaron. Tres repeticiones en un equipo limitan la generalización. En grandes instancias falta OPT: una razón vacía significa referencia desconocida. Los grafos SNAP/BGP representan sistemas autónomos; ubicar un equipo físico requiere topología de routers. El modelo supone igual coste de instalación y enlaces estáticos."),
        ("Reproducción", "Desde la raíz: python -m experiments.run_experiments. mediciones.csv contiene las observaciones, resumen.csv las medianas y entorno.json las versiones, el motor y las huellas de los archivos de entrada. Las cardinalidades son reproducibles con los mismos datos; los tiempos dependen del equipo."),
    ]
    cols = ("instancia", "algoritmo", "n", "m", "tamano", "optimo", "razon", "tiempo_ms")
    sections.insert(3, ("Contraste por densidad",
        "Al pasar de 64 a 256 vértices, la mediana entre semillas del matching evolucionó así. "
        + ". ".join(growth) + ". En ER, el número esperado de enlaces crece cuadráticamente con V a p fijo. "
        "En BA crece linealmente con V a m fijo. Estos puntos describen el coste en las instancias ensayadas; "
        "tres tamaños no permiten estimar de forma fiable un exponente asintótico."))
    headers = ["Instancia", "Algoritmo", "V", "E", "IDS", "OPT", "Razón", "ms"]
    records = [[(f"{float(r[k]):.3f}" if k == "razon" and r[k] else r[k] or "—") for k in cols]
               for r in rows if r["familia"] in ("AS", "archivo")]
    md = ["# Avance 10 · Evaluación experimental de Vertex Cover", ""]
    tex = [r"\documentclass[10pt]{article}", r"\usepackage[T1]{fontenc}", r"\usepackage{graphicx,longtable,geometry}", r"\geometry{margin=18mm}", r"\begin{document}", r"\section*{Avance 10: Evaluación experimental de Vertex Cover}"]
    def escape(s):
        return s.replace("_", r"\_").replace("—", "---")
    for title, paragraph in sections:
        md.extend([f"## {title}", "", paragraph, ""])
        tex.extend([r"\subsection*{" + title + "}", escape(paragraph)])
    md += ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    md += ["| " + " | ".join(rec) + " |" for rec in records]
    tex += [r"\begin{longtable}{llrrrrrr}", " & ".join(headers) + r" \\ \hline"]
    tex += [" & ".join(map(escape, rec)) + r" \\" for rec in records]
    tex += [r"\end{longtable}"]
    for name in ("calidad", "tiempos"):
        md += ["", f"![{name}]({name}.png)"]
        tex.append(r"\includegraphics[width=0.9\linewidth]{" + name + ".png}")
    (folder / "avance10.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (folder / "avance10.tex").write_text("\n".join(tex + [r"\end{document}"]) + "\n", encoding="utf-8")


def main():
    try:
        import pulp
    except ImportError:
        pulp = None
    motor = "HiGHS" if pulp is not None and pulp.HiGHS().available() else "Branch & Bound"
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as temp:
        stage = Path(temp)
        write_csv(stage / "mediciones.csv", list(measure()))
        raw = read_csv(stage / "mediciones.csv")
        write_csv(stage / "resumen.csv", summarize(raw))
        rows = read_csv(stage / "resumen.csv")
        files = [p for p in (ROOT / "data/instances").rglob("*") if p.suffix in (".json", ".txt")]
        packages = {}
        for package in ("PuLP", "highspy", "matplotlib", "networkx", "numpy", "pytest"):
            try:
                packages[package] = version(package)
            except PackageNotFoundError:
                packages[package] = None
        env = dict(fecha_utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                   plataforma=platform.platform(), motor=motor, corridas=len(raw),
                   instancias=len({r["instancia"] for r in raw}),
                   paquetes=packages,
                   sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        (stage / "entorno.json").write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
        figures(stage, rows)
        report(stage, rows, env)
        for p in stage.iterdir():
            p.replace(OUT / p.name)
    print(f"{len(raw)} mediciones verificadas. Motor: {motor}. Informe: {OUT / 'avance10.md'}")


if __name__ == "__main__":
    main()
