"""Verificaciones reproducibles desde la interfaz de escritorio."""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "experiments/results"
COMMANDS = {
    8: ("scripts/traza_modelo.py",),
    9: ("scripts/validar_avance9.py",),
    10: ("-m", "experiments.run_experiments"),
}


class VerificacionAvances(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=10)
        self.messages = queue.Queue()
        self.running = False
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.buttons = []
        for stage, name in [(8, "8 · Modelo"), (9, "9 · Pruebas"), (10, "10 · Experimentos")]:
            button = ttk.Button(bar, text=name, command=lambda n=stage: self.run(n))
            button.pack(side="left", padx=2)
            self.buttons.append(button)
        report = ttk.Button(bar, text="Leer informe", command=self.show_report)
        report.pack(side="left", padx=2)
        self.buttons.append(report)
        figures = ttk.Frame(self)
        figures.pack(fill="x", pady=(4, 0))
        for title, file in (("Gráfico de calidad", "calidad.png"), ("Gráfico de tiempos", "tiempos.png")):
            button = ttk.Button(figures, text=title, command=lambda f=file, t=title: self.show_figure(f, t))
            button.pack(side="left", padx=2)
            self.buttons.append(button)
        self.status = ttk.Label(self, text="Elige un avance para ejecutarlo con el Python de esta ventana.")
        self.status.pack(anchor="w", pady=6)
        self.output = ScrolledText(self, wrap="word", font=("Consolas", 10))
        self.output.pack(fill="both", expand=True)
        self.output.configure(state="disabled")

    def display(self, text, reset=False):
        self.output.configure(state="normal")
        if reset:
            self.output.delete("1.0", "end")
        self.output.insert("end", text)
        self.output.see("end")
        self.output.configure(state="disabled")

    def show_report(self):
        path = OUTPUT / "avance10/avance10.md"
        if path.exists():
            self.display(path.read_text(encoding="utf-8"), reset=True)
            self.output.see("1.0")
            self.status.configure(text=str(path))
        else:
            self.status.configure(text="Ejecuta 10 · Experimentos para generar el informe.")

    def show_figure(self, file, title):
        path = OUTPUT / "avance10" / file
        if not path.is_file():
            self.status.configure(text="Ejecuta 10 · Experimentos para generar los gráficos.")
            return
        window = tk.Toplevel(self)
        window.title(title)
        picture = tk.PhotoImage(master=window, file=str(path))
        if picture.width() > window.winfo_screenwidth() - 80:
            picture = picture.subsample(2)
        label = ttk.Label(window, image=picture)
        label.image = picture
        label.pack()

    def run(self, stage):
        if self.running:
            return
        self.running = True
        for button in self.buttons:
            button.state(["disabled"])
        self.display(f"Python: {sys.executable}\n", reset=True)
        self.status.configure(text=f"Ejecutando Avance {stage}…")
        threading.Thread(target=self.worker, args=(stage,), daemon=True).start()
        self.after(100, self.poll)

    def worker(self, stage):
        command = [sys.executable, "-u", *COMMANDS[stage]]
        log = OUTPUT / f"verificacion_avance{stage}.txt"
        try:
            OUTPUT.mkdir(parents=True, exist_ok=True)
            with log.open("w", encoding="utf-8") as stream, subprocess.Popen(
                command, cwd=ROOT, env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            ) as proc:
                stream.write(f"Python: {sys.executable}\nComando: python {' '.join(COMMANDS[stage])}\n")
                for line in proc.stdout:
                    stream.write(line)
                    self.messages.put(("line", line))
                code = proc.wait()
                stream.write(f"Código de salida: {code}\n")
            status = "Verificado" if code == 0 else f"Falló (código {code})"
            self.messages.put(("done", f"{status} · {log.name}"))
        except OSError as exc:
            self.messages.put(("done", f"Error de ejecución: {exc}"))

    def poll(self):
        while not self.messages.empty():
            kind, text = self.messages.get()
            if kind == "line":
                self.display(text)
            else:
                self.running = False
                self.status.configure(text=text)
                for button in self.buttons:
                    button.state(["!disabled"])
        if self.running:
            self.after(100, self.poll)
