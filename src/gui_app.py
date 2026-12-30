"""
gui_app.py
----------
Interfaz Gráfica de Usuario (GUI) interactiva para el sistema de optimización
de ubicación de Sistemas de Detección de Intrusos (IDS) mediante Cobertura
de Vértices (Vertex Cover).

Diseñada para soportar de manera fluida tanto instancias didácticas de prueba
como redes reales masivas de internet (ej. Stanford SNAP AS-733 y CAIDA BGP).

Características principales:
  1. Renderizado interactivo sobre Canvas con Zoom y Pan (arrastre) continuo.
  2. Soporte inteligente de escala:
     - Grafos pequeños: renderizado completo.
     - Redes grandes de internet: modo "Backbone Hubs" (subgrafo de routers principales),
       modo "Ego-Network" (vecindario local de router seleccionado), o métricas globales.
  3. Ejecución asíncrona (multithreading) para evitar bloqueos de la interfaz durante
     cálculos pesados.
  4. Comparativa multi-algoritmo (Greedy Optimizado, Matching Maximal, ILP con PuLP, Fuerza Bruta).
  5. Inspector interactivo de nodos al hacer clic y cálculo de métricas en tiempo real.
"""

from __future__ import annotations

import csv
import json
import math
import os
import threading
import time
import subprocess
import sys
from tkinter.scrolledtext import ScrolledText

from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .graph import Graph
from .solver import VertexCoverSolver
from .verify import is_vertex_cover, coverage_statistics


PALETTE = {
    # Fondos (gris azulado profundo, más suave que negro puro)
    "bg":             "#1e2029",
    "sidebar":        "#252836",
    "card":           "#2d3142",
    "canvas_bg":      "#181a22",
    "grid":           "#212433",
    "border":         "#383c54",

    # Textos (crema/azul pastel para no encandilar)
    "text":           "#d8dee9",
    "text_dim":       "#aeb8c9",
    "muted":          "#6c768f",

    # Acentos pastel (desaturados y suaves)
    "accent":         "#8fa8d8",  # azul lavanda suave
    "accent_hover":   "#a3c4d9",  # cian empolvado
    "success":        "#98c39a",  # verde salvia (IDS)
    "danger":         "#d98c8c",  # rojo coral suave (sin cubrir)
    "selected":       "#e0b08a",  # melocotón suave
    "hover":          "#b59cd4",  # lavanda suave

    # Nodos y enlaces
    "node":           "#85b8cb",  # cian desaturado
    "node_outline":   "#4a6b78",
    "edge_covered":   "#4c5468",  # gris azulado (ya no invisible)
    "edge_uncovered": "#d98c8c",  # coral suave
}


class InteractiveGraphCanvas(tk.Canvas):
    """
    Canvas de alto rendimiento para visualización y exploración de topologías de red.
    Soporta traslación (pan), escala (zoom), selección interactiva e inspección de routers.
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg=PALETTE["canvas_bg"], highlightthickness=0, **kwargs)
        self.node_positions: dict = {}  # {node: (x, y)} en coordenadas lógicas
        self.node_degrees: dict = {}
        self.cover_nodes: set = set()
        self.edges: list[tuple] = []
        self.selected_node = None
        self.hovered_node = None

        # Parámetros de transformación de vista
        self.scale_factor = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self._drag_start_x = 0
        self._drag_start_y = 0

        # Enlazar eventos de interacción de ratón
        self.bind("<ButtonPress-1>", self._on_mouse_press)
        self.bind("<B1-Motion>", self._on_mouse_drag)
        self.bind("<ButtonRelease-1>", self._on_mouse_release)
        self.bind("<Motion>", self._on_mouse_move)
        self.bind("<MouseWheel>", self._on_mouse_wheel)
        # Soporte para Linux/X11
        self.bind("<Button-4>", lambda event: self._zoom(1.15, event.x, event.y))
        self.bind("<Button-5>", lambda event: self._zoom(0.85, event.x, event.y))

        self.on_node_selected_callback = None
        self._drag_moved = False

    def set_data(self, graph: Graph, cover: set | None = None, positions: dict | None = None):
        """Carga los datos del grafo y calcula o asigna coordenadas."""
        self.cover_nodes = set(cover) if cover else set()
        self.edges = graph.canonical_edges()
        self.node_degrees = {v: graph.degree(v) for v in graph.vertices}

        if positions:
            self.node_positions = dict(positions)
        else:
            self.node_positions = self._compute_layout(graph)

        self.selected_node = None
        self.hovered_node = None
        self.reset_view()

    def update_cover(self, cover: set | None):
        """Actualiza solo la cobertura pintada, sin recalcular layout ni vista."""
        self.cover_nodes = set(cover) if cover else set()
        self.redraw()

    def set_positions(self, positions: dict):
        """Reutiliza posiciones cacheadas (evita recalcular layout)."""
        self.node_positions = dict(positions)

    def _compute_layout(self, graph: Graph) -> dict:
        """
        Calcula coordenadas (x, y) de los routers usando un layout de resortes
        o circular optimizado en Python puro para máxima portabilidad y velocidad.
        """
        nodes = sorted(graph.vertices, key=str)
        n = len(nodes)
        if n == 0:
            return {}
        if n == 1:
            return {nodes[0]: (0.0, 0.0)}

        # Para grafos medianos/grandes, intentar usar networkx si está disponible
        try:
            import networkx as nx
            G = nx.Graph()
            for v in nodes:
                G.add_node(v)
            for u, v in graph.canonical_edges():
                G.add_edge(u, v)

            if n <= 150:
                pos = nx.spring_layout(G, seed=42, iterations=50, k=2.0 / math.sqrt(n))
            else:
                pos = nx.spring_layout(G, seed=42, iterations=25, k=1.5 / math.sqrt(n))
            return {node: (float(coords[0]) * 350.0, float(coords[1]) * 350.0) for node, coords in pos.items()}
        except Exception:
            # Fallback robusto sin dependencias externas: Fruchterman-Reingold simplificado
            return self._fallback_spring_layout(nodes, graph.canonical_edges())

    def _fallback_spring_layout(self, nodes: list, edges: list[tuple], iterations: int = 40) -> dict:
        """Layout de resortes autónomo en Python puro para evitar dependencias."""
        n = len(nodes)
        node_idx = {node: i for i, node in enumerate(nodes)}
        # Posición inicial en círculo
        pos = {}
        for i, node in enumerate(nodes):
            angle = 2.0 * math.pi * i / n
            radius = 280.0
            pos[node] = [radius * math.cos(angle), radius * math.sin(angle)]

        if n > 120:
            return {k: (v[0], v[1]) for k, v in pos.items()}

        k_const = 300.0 / math.sqrt(max(1, n))
        temp = 80.0
        dt = temp / iterations

        for _ in range(iterations):
            disp = {node: [0.0, 0.0] for node in nodes}
            # Fuerzas repulsivas
            for i in range(n):
                u = nodes[i]
                for j in range(i + 1, n):
                    v = nodes[j]
                    dx = pos[u][0] - pos[v][0]
                    dy = pos[u][1] - pos[v][1]
                    dist = math.hypot(dx, dy) + 0.01
                    force = (k_const * k_const) / dist
                    fx = (dx / dist) * force
                    fy = (dy / dist) * force
                    disp[u][0] += fx
                    disp[u][1] += fy
                    disp[v][0] -= fx
                    disp[v][1] -= fy

            # Fuerzas atractivas por enlaces
            for u, v in edges:
                if u in pos and v in pos:
                    dx = pos[u][0] - pos[v][0]
                    dy = pos[u][1] - pos[v][1]
                    dist = math.hypot(dx, dy) + 0.01
                    force = (dist * dist) / k_const
                    fx = (dx / dist) * force
                    fy = (dy / dist) * force
                    disp[u][0] -= fx
                    disp[u][1] -= fy
                    disp[v][0] += fx
                    disp[v][1] += fy

            # Actualizar posiciones
            for node in nodes:
                d_len = math.hypot(disp[node][0], disp[node][1]) + 0.001
                step = min(d_len, temp)
                pos[node][0] += (disp[node][0] / d_len) * step
                pos[node][1] += (disp[node][1] / d_len) * step

            temp = max(1.0, temp - dt)

        return {k: (v[0], v[1]) for k, v in pos.items()}

    def reset_view(self):
        """Centra y escala el grafo para ajustarlo a las dimensiones del canvas."""
        w = max(400, self.winfo_width())
        h = max(300, self.winfo_height())
        if not self.node_positions:
            self.redraw()
            return

        xs = [coords[0] for coords in self.node_positions.values()]
        ys = [coords[1] for coords in self.node_positions.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max(20.0, max_x - min_x)
        span_y = max(20.0, max_y - min_y)

        margin = 60.0 if len(self.node_positions) > 30 else 90.0
        scale_x = (w - 2 * margin) / span_x
        scale_y = (h - 2 * margin) / span_y
        # Permitir más zoom en grafos pequeños para que no queden diminutos
        max_scale = 4.5 if len(self.node_positions) <= 30 else 2.5
        self.scale_factor = min(scale_x, scale_y, max_scale)

        mid_x = (min_x + max_x) / 2.0
        mid_y = (min_y + max_y) / 2.0
        self.offset_x = (w / 2.0) - (mid_x * self.scale_factor)
        self.offset_y = (h / 2.0) - (mid_y * self.scale_factor)

        self.redraw()

    def _world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        return (x * self.scale_factor + self.offset_x, y * self.scale_factor + self.offset_y)

    def _screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        return ((sx - self.offset_x) / self.scale_factor, (sy - self.offset_y) / self.scale_factor)

    def redraw(self):
        """Redibuja todos los elementos con paleta pastel oscuro y estados de IDS."""
        self.delete("all")

        w = self.winfo_width()
        h = self.winfo_height()

        # Paleta pastel oscuro sofisticada
        CANVAS_BG = "#181a22"
        GRID_COLOR = "#212433"
        EDGE_COVERED = "#4c5468"
        EDGE_UNCOVERED = "#d98c8c"
        NODE_IDS = "#98c39a"
        NODE_IDS_OUTLINE = "#6b8f6d"
        NODE_REGULAR = "#85b8cb"
        NODE_REGULAR_OUTLINE = "#4a6b78"
        NODE_SELECTED = "#e0b08a"
        NODE_HOVER = "#b59cd4"
        TEXT_MAIN = "#d8dee9"
        TEXT_MUTED = "#6c768f"
        TEXT_DARK = "#181a22"

        self.configure(bg=CANVAS_BG)

        # Cuadrícula de fondo sutil
        grid_step = int(60 * self.scale_factor)
        if 20 <= grid_step <= 200:
            ox = int(self.offset_x % grid_step)
            oy = int(self.offset_y % grid_step)
            for x in range(ox, w, grid_step):
                self.create_line(x, 0, x, h, fill=GRID_COLOR, width=1)
            for y in range(oy, h, grid_step):
                self.create_line(0, y, w, y, fill=GRID_COLOR, width=1)

        if not self.node_positions:
            self.create_text(
                w / 2, h / 2,
                text="No hay grafo cargado para visualizar.",
                fill=TEXT_MUTED, font=("Segoe UI", 12, "italic")
            )
            return

        # Dibujar aristas / enlaces de red
        for u, v in self.edges:
            if u in self.node_positions and v in self.node_positions:
                x1, y1 = self._world_to_screen(*self.node_positions[u])
                x2, y2 = self._world_to_screen(*self.node_positions[v])

                is_covered = (u in self.cover_nodes) or (v in self.cover_nodes)
                edge_color = EDGE_COVERED if is_covered else EDGE_UNCOVERED
                edge_width = 1.8 if is_covered else 2.5
                self.create_line(x1, y1, x2, y2, fill=edge_color, width=edge_width)

        # Dibujar routers / vértices
        n_nodes = len(self.node_positions)
        show_labels = (n_nodes <= 80) or (self.scale_factor > 1.2)

        for node, coords in self.node_positions.items():
            sx, sy = self._world_to_screen(*coords)
            is_ids = node in self.cover_nodes
            is_selected = (node == self.selected_node)
            is_hovered = (node == self.hovered_node)
            deg = self.node_degrees.get(node, 0)

            # Radio adaptativo según grado e importancia
            base_r = 7.0 if n_nodes > 100 else 11.0
            r = base_r + min(6.0, math.sqrt(deg) * 1.2)
            if is_selected:
                r += 3.0

            # Selección de color
            if is_selected:
                fill_color = NODE_SELECTED
                outline_color = "#ffffff"
            elif is_hovered:
                fill_color = NODE_HOVER
                outline_color = "#ffffff"
            elif is_ids:
                fill_color = NODE_IDS
                outline_color = NODE_IDS_OUTLINE
            else:
                fill_color = NODE_REGULAR
                outline_color = NODE_REGULAR_OUTLINE

            # Círculo del nodo
            self.create_oval(
                sx - r, sy - r, sx + r, sy + r,
                fill=fill_color, outline=outline_color, width=2,
                tags=("node", str(node))
            )

            # Etiqueta del router
            if show_labels:
                lbl = str(node)
                if len(lbl) > 7:
                    lbl = lbl[:6] + "…"

                # Tamaño adaptativo: más grande si hay pocos nodos
                font_size = 10 if n_nodes <= 40 else 9 if n_nodes <= 120 else 8
                font_weight = "bold"

                # Halo oscuro sutil detrás para separar del nodo y de las aristas
                self.create_text(
                    sx + 1, sy + 1,
                    text=lbl,
                    fill="#0d0f16",
                    font=("Segoe UI", font_size, font_weight),
                    tags=("node_label_shadow", str(node))
                )
                self.create_text(
                    sx, sy,
                    text=lbl,
                    fill="#11131a",  # texto oscuro casi negro (máximo contraste sobre pastel)
                    font=("Segoe UI", font_size, font_weight),
                    tags=("node_label", str(node))
                )

        # Leyenda en esquina inferior
        self._draw_legend(w, h)

    def _draw_legend(self, w: int, h: int):
        node_items = [
            ("#9ece6a", "#10b981", "Router con IDS (Cobertura)"),
            ("#2ac3de", "#1d3b53", "Router Regular (Monitoreado)"),
            ("#ff9e64", "#ffffff", "Router seleccionado"),
            ("#bb9af7", "#ffffff", "Router bajo cursor (hover)"),
        ]
        edge_items = [
            ("#4c566a", "Enlace cubierto"),
            ("#f7768e", "Enlace SIN cubrir"),
        ]

        lx = 15
        box_w = 250
        header_h = 26
        row_h = 18
        pad_bottom = 10
        box_h = header_h + len(node_items) * row_h + len(edge_items) * row_h + pad_bottom
        ly = max(10, h - box_h - 20)  # 20 px de margen inferior

        # Fondo del recuadro (ahora cubre todos los ítems)
        self.create_rectangle(lx, ly, lx + box_w, ly + box_h, fill="#1f2335", outline="#292e42", width=1)
        self.create_text(lx + 10, ly + 12, anchor="w", text="Leyenda", fill="#7aa2f7", font=("Segoe UI", 8, "bold"))

        y = ly + header_h
        for fill, outline, label in node_items:
            self.create_oval(lx + 12, y, lx + 24, y + 12, fill=fill, outline=outline, width=1.5)
            self.create_text(lx + 32, y + 6, anchor="w", text=label, fill="#c0caf5", font=("Segoe UI", 8))
            y += row_h

        for color, label in edge_items:
            self.create_line(lx + 10, y + 6, lx + 26, y + 6, fill=color, width=2.5)
            self.create_text(lx + 32, y + 6, anchor="w", text=label, fill="#c0caf5", font=("Segoe UI", 8))
            y += row_h

    # ---------- Eventos de Navegación e Inspección ----------
    def _on_mouse_press(self, event):
        self._drag_start_x = event.x
        self._drag_start_y = event.y
        self._drag_moved = False

    def _on_mouse_drag(self, event):
        dx = event.x - self._drag_start_x
        dy = event.y - self._drag_start_y
        if abs(dx) + abs(dy) > 2:
            self._drag_moved = True
        self.offset_x += dx
        self.offset_y += dy
        self._drag_start_x = event.x
        self._drag_start_y = event.y
        self.move("all", dx, dy)  # pan fluido sin recrear items

    def _on_mouse_release(self, event):
        if not self._drag_moved:
            node = self._find_node_at(event.x, event.y)
            if node is not None:
                self.selected_node = node
                self.redraw()
                if self.on_node_selected_callback:
                    self.on_node_selected_callback(node)
            else:
                if self.selected_node is not None:
                    self.selected_node = None
                    self.redraw()
                    if self.on_node_selected_callback:
                        self.on_node_selected_callback(None)
        else:
            self.redraw()  # redibuja grid/leyenda tras pan

    def _zoom(self, factor: float, center_x: float, center_y: float):
        new_scale = max(0.08, min(15.0, self.scale_factor * factor))
        if new_scale == self.scale_factor:
            return
        ratio = new_scale / self.scale_factor
        self.offset_x = center_x - ratio * (center_x - self.offset_x)
        self.offset_y = center_y - ratio * (center_y - self.offset_y)
        self.scale_factor = new_scale
        self.redraw()

    def _on_mouse_wheel(self, event):
        factor = 1.15 if event.delta > 0 else 0.85
        self._zoom(factor, event.x, event.y)

    def _on_mouse_move(self, event):
        node = self._find_node_at(event.x, event.y)
        if node != self.hovered_node:
            self.hovered_node = node
            self.redraw()

    def _find_node_at(self, sx: float, sy: float):
        n_nodes = len(self.node_positions)
        base_r = 7.0 if n_nodes > 100 else 11.0
        for node, coords in self.node_positions.items():
            nx, ny = self._world_to_screen(*coords)
            deg = self.node_degrees.get(node, 0)
            r = (base_r + min(6.0, math.sqrt(deg) * 1.2) + 4.0) * max(0.5, self.scale_factor)
            if (sx - nx) ** 2 + (sy - ny) ** 2 <= r * r:
                return node
        return None

    def _check_node_click(self, sx: float, sy: float):
        clicked = self._find_node_at(sx, sy)
        if clicked is not None:
            self.selected_node = clicked
            self.redraw()
            if self.on_node_selected_callback:
                self.on_node_selected_callback(clicked)


class VertexCoverGUI:
    """Ventana principal del sistema de optimización de IDS y Vertex Cover."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Vertex Cover — Optimizador de Redes (Entrega Final)")
        self.root.geometry("1280x780")
        self.root.minsize(1000, 640)
        try:
            self.root.state("zoomed")
        except Exception:
            pass
        self.root.configure(bg="#1a1b26")

        self.current_graph = Graph()
        self.current_graph_name = "Ninguna"
        self.active_cover = set()
        self.last_results: dict[str, dict] = {}
        self.is_busy = False
        self._slider_job = None
        self._load_token = 0
        self._run_token = 0
        self.show_alg_var = tk.StringVar(value="")
        self.search_var = tk.StringVar(value="")

        self._configure_styles()
        self._build_layout()
        self._load_preset_list()

        # Cargar por defecto la instancia de ejemplo
        self.root.after(100, lambda: self._load_preset("example_small"))

    def _configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Configuración de paleta dark cyber
        style.configure(".", background="#1a1b26", foreground="#c0caf5", font=("Segoe UI", 9))
        style.configure("TFrame", background="#1a1b26")
        style.configure("Card.TFrame", background="#24283b", relief="flat")
        style.configure("Sidebar.TFrame", background="#1f2335")

        style.configure("TLabel", background="#1a1b26", foreground="#c0caf5")
        style.configure("CardTitle.TLabel", background="#24283b", foreground="#7aa2f7", font=("Segoe UI", 10, "bold"))
        style.configure("CardText.TLabel", background="#24283b", foreground="#a9b1d6", font=("Segoe UI", 9))
        style.configure("Header.TLabel", background="#1a1b26", foreground="#7dcfff", font=("Segoe UI", 14, "bold"))

        style.configure("TButton", background="#3b4261", foreground="#c0caf5", borderwidth=0, padding=6, font=("Segoe UI", 9, "bold"))
        style.map("TButton", background=[("active", "#7aa2f7"), ("disabled", "#292e42")], foreground=[("active", "#1a1b26"), ("disabled", "#565f89")])

        style.configure("Primary.TButton", background="#7aa2f7", foreground="#1a1b26", padding=7, font=("Segoe UI", 9, "bold"))
        style.map("Primary.TButton", background=[("active", "#2ac3de")])

        style.configure("Success.TButton", background="#9ece6a", foreground="#1a1b26", padding=7, font=("Segoe UI", 9, "bold"))
        style.map("Success.TButton", background=[("active", "#73daca")])

        style.configure("TCombobox", fieldbackground="#1f2335", background="#3b4261", foreground="#c0caf5")
        style.configure("TNotebook", background="#1a1b26", tabmargins=[4, 4, 4, 0])
        style.configure("TNotebook.Tab", background="#24283b", foreground="#a9b1d6", padding=[14, 6], font=("Segoe UI", 9, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#7aa2f7")], foreground=[("selected", "#1a1b26")])

        style.configure("Treeview", background="#1f2335", foreground="#c0caf5", fieldbackground="#1f2335", rowheight=26)
        style.configure("Treeview.Heading", background="#292e42", foreground="#7aa2f7", font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#3d59a1")])

        style.configure("TCombobox",
                    fieldbackground="#1f2335",
                    background="#3b4261",
                    foreground="#c0caf5",
                    arrowcolor="#c0caf5",
                    selectbackground="#1f2335",
                    selectforeground="#c0caf5")
        
        style.map("TCombobox",
                  fieldbackground=[("readonly", "#1f2335"), ("disabled", "#1a1b26")],
                  foreground=[("readonly", "#c0caf5"), ("disabled", "#565f89")],
                  selectbackground=[("readonly", "#1f2335")],
                  selectforeground=[("readonly", "#c0caf5")],
                  background=[("active", "#7aa2f7"), ("readonly", "#3b4261")])

        # Lista desplegable del combobox (se dibuja como Tk Listbox aparte)
        self.root.option_add("*TCombobox*Listbox.background", "#1f2335")
        self.root.option_add("*TCombobox*Listbox.foreground", "#c0caf5")
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#7aa2f7")
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#1a1b26")
        self.root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 9))

        style.configure("Horizontal.TScale",
                background="#24283b",
                troughcolor="#1f2335",
                bordercolor="#292e42",
                lightcolor="#7aa2f7",
                darkcolor="#3b4261")
        style.map("Horizontal.TScale",
                  background=[("active", "#24283b")])

        style.configure("TRadiobutton",
                background="#24283b",
                foreground="#c0caf5",
                indicatorcolor="#1f2335",
                font=("Segoe UI", 9))
        style.map("TRadiobutton",
                  background=[("active", "#24283b")],
                  foreground=[("active", "#7aa2f7")],
                  indicatorcolor=[("selected", "#7aa2f7"), ("!selected", "#1f2335")])

        style.configure("Dark.TEntry",
                        fieldbackground="#252836",
                        background="#252836",
                        foreground="#e8dcc8",
                        insertcolor="#e8dcc8",
                        bordercolor="#383c54",
                        lightcolor="#383c54",
                        darkcolor="#383c54",
                        padding=4)
        style.map("Dark.TEntry",
                  fieldbackground=[("focus", "#2d3142"), ("!focus", "#252836")],
                  foreground=[("focus", "#ffffff"), ("!focus", "#e8dcc8")],
                  selectbackground=[("focus", "#8fa8d8")],
                  selectforeground=[("focus", "#181a22")],
                  insertcolor=[("focus", "#ffffff"), ("!focus", "#e8dcc8")])

        # También aplica el tema oscuro a los Entry del Combobox y al Combobox de búsqueda
        self.root.option_add("*TEntry*background", "#252836")
        self.root.option_add("*TEntry*foreground", "#e8dcc8")
        self.root.option_add("*TEntry*insertBackground", "#e8dcc8")

    def _build_layout(self):
        # 1. Cabecera superior (Header & KPI cards)
        header_frame = ttk.Frame(self.root, padding=12)
        header_frame.pack(fill="x", side="top")

        title_lbl = ttk.Label(header_frame, text="◆ Vertex Cover IDS Placement", style="Header.TLabel")
        title_lbl.pack(side="left", padx=5)

        subtitle_lbl = ttk.Label(
            header_frame,
            text="Optimizador de Ubicación de Sistemas de Detección de Intrusos en Redes | Entrega Final",
            foreground="#565f89", font=("Segoe UI", 9)
        )
        subtitle_lbl.pack(side="left", padx=10, pady=(4, 0))

        # KPI Cards (Resumen rápido en la cabecera)
        kpi_container = ttk.Frame(header_frame)
        kpi_container.pack(side="right")

        self.kpi_nodes = self._create_kpi_card(kpi_container, "Routers (|V|)", "0")
        self.kpi_edges = self._create_kpi_card(kpi_container, "Enlaces (|E|)", "0")
        self.kpi_ids = self._create_kpi_card(kpi_container, "IDS Activos (|C|)", "0", highlight=True)
        self.kpi_time = self._create_kpi_card(kpi_container, "Tiempo (ms)", "0.0")

        # 2. Barra de Estado Inferior (se empaqueta ANTES del contenedor expandible)
        self.status_bar = ttk.Frame(self.root, padding=(12, 6, 12, 8))
        self.status_bar.pack(fill="x", side="bottom")

        self.status_label = ttk.Label(self.status_bar, text="Listo.", foreground="#7aa2f7")
        self.status_label.pack(side="left", pady=2)

        self.progress_bar = ttk.Progressbar(self.status_bar, mode="indeterminate", length=180)

        # 3. Contenedor Principal (Panel Lateral + Área Central)
        main_container = ttk.Frame(self.root, padding=(12, 0, 12, 8))
        main_container.pack(fill="both", expand=True)

        # Barra lateral izquierda (Controles)
        sidebar = ttk.Frame(main_container, width=320, style="Sidebar.TFrame")
        sidebar.pack(side="left", fill="y", padx=(0, 10))
        sidebar.pack_propagate(False)

        self._build_sidebar(sidebar)

        # Área central (Notebook con Pestañas)
        self.notebook = ttk.Notebook(main_container)
        self.notebook.pack(side="right", fill="both", expand=True)

        # Tab 1: Topología de Red Interactiva
        tab_topology = ttk.Frame(self.notebook)
        self.notebook.add(tab_topology, text="🌐 Topología Interactiva")
        self._build_topology_tab(tab_topology)

        # Tab 2: Comparativa de Algoritmos
        tab_compare = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab_compare, text="⚖️ Comparativa de Algoritmos")
        self._build_compare_tab(tab_compare)

        # Tab 3: Métricas y Distribución
        tab_metrics = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab_metrics, text="📊 Análisis Estructural & Métricas")
        self._build_metrics_tab(tab_metrics)

        # Tab 4: Resultados / Routers IDS seleccionados
        tab_results = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab_results, text="📋 Resultados / Routers IDS")
        self._build_results_tab(tab_results)

        # Tab 5: Verificación formal
        tab_verify = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab_verify, text="🛡️ Verificación")
        self._build_verify_tab(tab_verify)

    def _create_kpi_card(self, parent, title: str, value: str, highlight: bool = False):
        card = ttk.Frame(parent, style="Card.TFrame", padding=(12, 4))
        card.pack(side="left", padx=4)
        t_lbl = ttk.Label(card, text=title, style="CardText.TLabel", font=("Segoe UI", 8))
        t_lbl.pack(anchor="w")
        v_color = "#9ece6a" if highlight else "#7dcfff"
        v_lbl = ttk.Label(card, text=value, foreground=v_color, background="#24283b", font=("Segoe UI", 12, "bold"))
        v_lbl.pack(anchor="w")
        return v_lbl

    def _build_sidebar(self, parent):
        # Contenedor con barra de desplazamiento vertical siempre visible
        scroll_canvas = tk.Canvas(
            parent, bg="#1f2335", highlightthickness=0, bd=0, height=560
        )
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=scroll_canvas.yview)
        scroll_content = ttk.Frame(scroll_canvas, style="Sidebar.TFrame", padding=10)

        scroll_content.bind(
            "<Configure>",
            lambda e: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))
        )
        window_id = scroll_canvas.create_window((0, 0), window=scroll_content, anchor="nw", width=292)
        scroll_canvas.configure(yscrollcommand=scrollbar.set)

        scroll_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Ajustar el ancho del contenido cuando cambie el tamaño de la barra lateral
        def _on_canvas_configure(event):
            scroll_canvas.itemconfigure(window_id, width=max(200, event.width - 4))

        scroll_canvas.bind("<Configure>", _on_canvas_configure)

        # Rueda del ratón sobre la sidebar (Windows/macOS y Linux)
        def _on_mousewheel(event):
            if event.delta:
                scroll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            elif getattr(event, "num", None) == 4:
                scroll_canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                scroll_canvas.yview_scroll(1, "units")

        parent.bind("<Enter>", lambda e: parent.bind_all("<MouseWheel>", _on_mousewheel))
        parent.bind("<Leave>", lambda e: parent.unbind_all("<MouseWheel>"))
        parent.bind_all("<Button-4>", _on_mousewheel)
        parent.bind_all("<Button-5>", _on_mousewheel)

        # Card 1: Cargar Instancia
        c1 = ttk.Frame(scroll_content, style="Card.TFrame", padding=10)
        c1.pack(fill="x", pady=6)
        ttk.Label(c1, text="📁 Cargar Instancia de Red", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 6))

        ttk.Label(c1, text="Instancias Preconfiguradas:", style="CardText.TLabel").pack(anchor="w")
        self.preset_combo = ttk.Combobox(c1, state="readonly")
        self.preset_combo.pack(fill="x", pady=(2, 6))
        self.preset_combo.bind("<<ComboboxSelected>>", self._on_preset_selected)

        btn_load_file = ttk.Button(c1, text="📂 Examinar Archivo (.json, .txt)...", command=self._open_file_dialog)
        btn_load_file.pack(fill="x", pady=2)

        # Card 2: Modo de Vista para Escala Real
        c2 = ttk.Frame(scroll_content, style="Card.TFrame", padding=10)
        c2.pack(fill="x", pady=6)
        ttk.Label(c2, text="🔍 Modo de Renderizado Visual", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Label(
            c2,
            text="Permite explorar redes gigantescas sin congelar la interfaz:",
            style="CardText.TLabel", wraplength=270
        ).pack(anchor="w", pady=(0, 6))

        self.view_mode_var = tk.StringVar(value="hubs")
        r_hubs = ttk.Radiobutton(c2, text="Backbone Hubs (Top N Routers)", value="hubs", variable=self.view_mode_var, command=self._update_graph_view)
        r_hubs.pack(anchor="w", pady=2)
        r_ego = ttk.Radiobutton(c2, text="Vecindario / Ego-Net (Router Seleccionado)", value="ego", variable=self.view_mode_var, command=self._update_graph_view)
        r_ego.pack(anchor="w", pady=2)
        r_full = ttk.Radiobutton(c2, text="Grafo Completo (Pequeño/Mediano)", value="full", variable=self.view_mode_var, command=self._update_graph_view)
        r_full.pack(anchor="w", pady=2)

        self.hubs_scale_frame = ttk.Frame(c2, style="Card.TFrame")
        self.hubs_scale_frame.pack(fill="x", pady=(6, 0))
        self.hubs_count_lbl = ttk.Label(self.hubs_scale_frame, text="Hubs visibles: 60 routers", style="CardText.TLabel")
        self.hubs_count_lbl.pack(anchor="w")
        self.hubs_slider = ttk.Scale(self.hubs_scale_frame, from_=15, to_=250, value=60, command=self._on_hubs_slider_change)
        self.hubs_slider.pack(fill="x")

        # Card 3: Algoritmos de Cobertura
        c3 = ttk.Frame(scroll_content, style="Card.TFrame", padding=10)
        c3.pack(fill="x", pady=6)
        ttk.Label(c3, text="⚡ Ejecución de Algoritmos", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 6))

        btn_greedy = ttk.Button(c3, text="▶ Greedy por Grado (Optimizado)", style="Primary.TButton", command=lambda: self._run_solver("greedy_fast"))
        btn_greedy.pack(fill="x", pady=3)

        btn_matching = ttk.Button(c3, text="▶ 2-Aprox. Matching Maximal", style="Primary.TButton", command=lambda: self._run_solver("matching"))
        btn_matching.pack(fill="x", pady=3)

        self.btn_ilp = ttk.Button(c3, text="▶ Exacto ILP (PuLP / CBC)", command=lambda: self._run_solver("ilp"))
        self.btn_ilp.pack(fill="x", pady=3)

        self.btn_bruteforce = ttk.Button(c3, text="▶ Exacto Fuerza Bruta (|V|≤20)", command=lambda: self._run_solver("bruteforce"))
        self.btn_bruteforce.pack(fill="x", pady=3)

        btn_all = ttk.Button(c3, text="⚖️ Comparar Todos los Algoritmos", style="Success.TButton", command=self._run_all_comparison)
        btn_all.pack(fill="x", pady=(8, 3))

        # Card 4: Inspector de Router
        c4 = ttk.Frame(scroll_content, style="Card.TFrame", padding=10)
        c4.pack(fill="x", pady=6)
        ttk.Label(c4, text="🔎 Inspector de Router", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))
        self.inspector_label = ttk.Label(
            c4,
            text="Haga clic en cualquier router del canvas para inspeccionar sus conexiones y estado IDS.",
            style="CardText.TLabel", wraplength=270
        )
        self.inspector_label.pack(anchor="w")

        # Card 5: Exportación
        c5 = ttk.Frame(scroll_content, style="Card.TFrame", padding=10)
        c5.pack(fill="x", pady=6)
        ttk.Label(c5, text="💾 Exportar Resultados", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))

        btn_exp_json = ttk.Button(c5, text="Exportar Solución (.json)", command=self._export_solution_json)
        btn_exp_json.pack(fill="x", pady=2)
        btn_exp_csv = ttk.Button(c5, text="Exportar Comparativa (.csv)", command=self._export_comparison_csv)
        btn_exp_csv.pack(fill="x", pady=2)

        # Forzar actualización del scrollregion al iniciar
        scroll_content.update_idletasks()
        scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))

    def _build_topology_tab(self, parent):
        top_ctrl = ttk.Frame(parent, padding=(8, 6))
        top_ctrl.pack(fill="x", side="top")

        ttk.Button(top_ctrl, text="🔍+", width=6,
                    command=lambda: self.canvas._zoom(1.25, self.canvas.winfo_width()/2, self.canvas.winfo_height()/2)).pack(side="left", padx=2)
        ttk.Button(top_ctrl, text="🔍-", width=6,
                    command=lambda: self.canvas._zoom(0.8, self.canvas.winfo_width()/2, self.canvas.winfo_height()/2)).pack(side="left", padx=2)
        ttk.Button(top_ctrl, text="🎯 Centrar", width=10,
                    command=lambda: self.canvas.reset_view()).pack(side="left", padx=2)

        ttk.Label(top_ctrl, text="Buscar router:").pack(side="left", padx=(12, 4))
        search_entry = ttk.Entry(top_ctrl, textvariable=self.search_var, width=14, style="Dark.TEntry")
        search_entry.pack(side="left")
        search_entry.bind("<Return>", lambda e: self._on_search_node())
        ttk.Button(top_ctrl, text="Ir", width=4, command=self._on_search_node).pack(side="left", padx=2)

        ttk.Label(top_ctrl, text="Solución en canvas:").pack(side="left", padx=(16, 4))
        self.show_alg_combo = ttk.Combobox(top_ctrl, textvariable=self.show_alg_var,
                                            state="readonly", width=18)
        self.show_alg_combo.pack(side="left")
        self.show_alg_combo.bind("<<ComboboxSelected>>", self._on_show_alg_changed)

        self.view_info_lbl = ttk.Label(top_ctrl, text="Visualizando: -", foreground="#7aa2f7")
        self.view_info_lbl.pack(side="right", padx=10)

        self.canvas = InteractiveGraphCanvas(parent)
        self.canvas.on_node_selected_callback = self._on_node_inspected
        self.canvas.bind("<Configure>", lambda e: self.canvas.redraw())
        self.canvas.pack(fill="both", expand=True)

    def _build_compare_tab(self, parent):
        ttk.Label(
            parent,
            text="Tabla Comparativa de Estrategias de Cobertura sobre la Red Activa",
            style="Header.TLabel"
        ).pack(anchor="w", pady=(0, 8))

        columns = ("alg", "size", "pct", "time", "mem", "valid", "ratio")
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill="x", pady=6)

        self.compare_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=10)
        ys = ttk.Scrollbar(tree_frame, orient="vertical", command=self.compare_tree.yview)
        xs = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.compare_tree.xview)
        self.compare_tree.configure(yscroll=ys.set, xscroll=xs.set)

        self.compare_tree.heading("alg", text="Algoritmo / Estrategia")
        self.compare_tree.heading("size", text="Routers IDS (|C|)")
        self.compare_tree.heading("pct", text="% Red")
        self.compare_tree.heading("time", text="Tiempo CPU (ms)")
        self.compare_tree.heading("mem", text="Memoria Pico (KB)")
        self.compare_tree.heading("valid", text="100% Enlaces Cubiertos")
        self.compare_tree.heading("ratio", text="Ratio vs Óptimo")

        self.compare_tree.column("alg", width=230, anchor="w")
        self.compare_tree.column("size", width=110, anchor="center")
        self.compare_tree.column("pct", width=80, anchor="center")
        self.compare_tree.column("time", width=110, anchor="center")
        self.compare_tree.column("mem", width=120, anchor="center")
        self.compare_tree.column("valid", width=140, anchor="center")
        self.compare_tree.column("ratio", width=100, anchor="center")

        self.compare_tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")

        self.compare_tree.bind("<Double-1>", self._on_compare_row_activated)

        ttk.Label(parent, text="Comparativa Visual de Cardinalidad (|C|):", style="CardTitle.TLabel").pack(anchor="w", pady=(12, 4))
        self.bar_canvas = tk.Canvas(parent, height=180, bg="#16161e", highlightthickness=0)
        self.bar_canvas.pack(fill="both", expand=True, pady=6)

    def _run_pytest_in_gui(self):
        if self.is_busy:
            return
        self._set_status("Ejecutando pytest (65 tests)...", busy=True)
        threading.Thread(target=self._worker_run_pytest, daemon=True).start()

    def _worker_run_pytest(self):
        try:
            cmd = [sys.executable, "-m", "pytest", "tests/", "-v", "-W", "ignore::DeprecationWarning"]
            proc = subprocess.run(
                cmd,
                cwd=Path.cwd(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300
            )
            output = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
            ok = proc.returncode == 0
            self.root.after(0, lambda: self._apply_pytest_result(output, ok))
        except Exception as exc:
            self.root.after(0, lambda: self._apply_pytest_result(f"Error ejecutando pytest:\n{exc}", False))

    def _apply_pytest_result(self, output: str, ok: bool):
        self.pytest_output.configure(state="normal")
        self.pytest_output.delete("1.0", "end")
        self.pytest_output.insert("1.0", output)
        self.pytest_output.see("end")
        self.pytest_output.configure(state="disabled")
        if ok:
            self._set_status("pytest: todos los tests pasaron ✅")
        else:
            self._set_status("pytest: algunos tests fallaron ❌")
            
    def _build_metrics_tab(self, parent):
        header = ttk.Frame(parent)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(
            header,
            text="Métricas Estructurales de la Red y Análisis de Eficiencia",
            style="Header.TLabel"
        ).pack(side="left")

        ttk.Button(
            header,
            text="▶ Ejecutar pytest (65 tests)",
            style="Success.TButton",
            command=self._run_pytest_in_gui
        ).pack(side="right")

        paned = ttk.PanedWindow(parent, orient="vertical")
        paned.pack(fill="both", expand=True)

        # Panel superior: reporte de métricas
        top_frame = ttk.Frame(paned)
        paned.add(top_frame, weight=1)
        self.metrics_text = tk.Text(
            top_frame, bg="#16161e", fg="#c0caf5", font=("Consolas", 10),
            relief="flat", padx=12, pady=12, height=14
        )
        self.metrics_text.pack(fill="both", expand=True)

        # Panel inferior: salida de pytest
        bottom_frame = ttk.Frame(paned)
        paned.add(bottom_frame, weight=1)
        self.pytest_output = ScrolledText(
            bottom_frame, bg="#16161e", fg="#c0caf5", font=("Consolas", 9),
            relief="flat", padx=10, pady=8, height=12
        )
        self.pytest_output.pack(fill="both", expand=True)
        self.pytest_output.configure(state="disabled")

    def _build_results_tab(self, parent):
        ttk.Label(
            parent,
            text="Routers Seleccionados para Instalación IDS por Estrategia",
            style="Header.TLabel"
        ).pack(anchor="w", pady=(0, 8))

        ctrl = ttk.Frame(parent)
        ctrl.pack(fill="x", pady=(0, 8))

        ttk.Label(ctrl, text="Algoritmo:").pack(side="left", padx=(0, 6))
        self.results_alg_var = tk.StringVar(value="")
        self.results_alg_combo = ttk.Combobox(
            ctrl, textvariable=self.results_alg_var, state="readonly", width=24
        )
        self.results_alg_combo.pack(side="left")
        self.results_alg_combo.bind("<<ComboboxSelected>>", self._on_results_alg_changed)

        ttk.Button(ctrl, text="🎯 Resaltar en Canvas", command=self._highlight_results_in_canvas).pack(side="left", padx=(12, 4))
        ttk.Button(ctrl, text="📄 Copiar lista", command=self._copy_results_list).pack(side="left", padx=4)
        ttk.Button(ctrl, text="💾 Exportar .txt", command=self._export_results_txt).pack(side="left", padx=4)

        self.results_summary_lbl = ttk.Label(parent, text="Ejecuta un algoritmo para ver los routers seleccionados.", foreground="#7aa2f7")
        self.results_summary_lbl.pack(anchor="w", pady=(0, 6))

        # Tabla: índice + router + grado + ¿es hub top?
        cols = ("idx", "router", "degree")
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)

        self.results_tree = ttk.Treeview(frame, columns=cols, show="headings")
        ys = ttk.Scrollbar(frame, orient="vertical", command=self.results_tree.yview)
        xs = ttk.Scrollbar(frame, orient="horizontal", command=self.results_tree.xview)
        self.results_tree.configure(yscroll=ys.set, xscroll=xs.set)

        self.results_tree.heading("idx", text="#")
        self.results_tree.heading("router", text="Router / Nodo (ID)")
        self.results_tree.heading("degree", text="Grado en red")

        self.results_tree.column("idx", width=70, anchor="center")
        self.results_tree.column("router", width=260, anchor="w")
        self.results_tree.column("degree", width=140, anchor="center")

        self.results_tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")

    def _build_verify_tab(self, parent):
        ttk.Label(
            parent,
            text="Verificación Formal de la Solución Activa (src/verify.py)",
            style="Header.TLabel"
        ).pack(anchor="w", pady=(0, 8))

        ctrl = ttk.Frame(parent)
        ctrl.pack(fill="x", pady=(0, 8))

        ttk.Label(ctrl, text="Solución a verificar:").pack(side="left", padx=(0, 6))
        self.verify_alg_var = tk.StringVar(value="")
        self.verify_alg_combo = ttk.Combobox(
            ctrl, textvariable=self.verify_alg_var, state="readonly", width=20
        )
        self.verify_alg_combo.pack(side="left")
        self.verify_alg_combo.bind("<<ComboboxSelected>>", self._on_verify_alg_changed)

        ttk.Button(ctrl, text="🔄 Re-verificar ahora", command=self._run_verification).pack(side="left", padx=(12, 4))
        ttk.Button(ctrl, text="📄 Copiar reporte", command=self._copy_verify_report).pack(side="left", padx=4)

        self.verify_verdict_lbl = ttk.Label(
            parent, text="—", font=("Segoe UI", 14, "bold"), foreground="#7aa2f7"
        )
        self.verify_verdict_lbl.pack(anchor="w", pady=(4, 8))

        self.verify_text = tk.Text(
            parent, bg="#16161e", fg="#c0caf5", font=("Consolas", 10),
            relief="flat", padx=12, pady=12
        )
        self.verify_text.pack(fill="both", expand=True)
        self.verify_text.configure(state="disabled")

    def _refresh_verify_tab(self, preserve_label: str | None = None):
        display = {
            "greedy_fast": "Greedy",
            "matching": "Matching",
            "ilp": "ILP",
            "bruteforce": "F. Bruta",
        }
        values = [display.get(a, a) for a in self.last_results.keys()]
        self._verify_alg_map = {display.get(a, a): a for a in self.last_results.keys()}
        self.verify_alg_combo["values"] = values
        if preserve_label and preserve_label in values:
            self.verify_alg_var.set(preserve_label)
        elif values and self.verify_alg_var.get() not in values:
            self.verify_alg_var.set(values[0])
        self._run_verification()

    def _on_verify_alg_changed(self, _event=None):
        label = self.verify_alg_var.get()
        alg = getattr(self, "_verify_alg_map", {}).get(label, label)
        if alg in self.last_results:
            self.show_alg_var.set(label)
            self._on_show_alg_changed()
        self._run_verification()

    def _run_verification(self):
        self.verify_text.configure(state="normal")
        self.verify_text.delete("1.0", "end")

        label = self.verify_alg_var.get()
        alg = getattr(self, "_verify_alg_map", {}).get(label, label)
        g = self.current_graph

        if alg not in self.last_results:
            self.verify_verdict_lbl.config(text="Sin solución para verificar", foreground="#7aa2f7")
            self.verify_text.insert("1.0", "Ejecuta un algoritmo en la pestaña Topología o Comparativa.\n")
            self.verify_text.configure(state="disabled")
            return

        cover = self.last_results[alg]["cover"]
        stats = coverage_statistics(g, cover)
        valido = stats["is_valid"]

        if valido:
            self.verify_verdict_lbl.config(text="✅ COBERTURA VÁLIDA (100% de enlaces)", foreground="#98c39a")
        else:
            self.verify_verdict_lbl.config(text="❌ COBERTURA INCOMPLETA", foreground="#d98c8c")

        lineas = [
            f"Instancia            : {self.current_graph_name}",
            f"Algoritmo            : {label}",
            f"|V| routers          : {g.num_vertices():,}",
            f"|E| enlaces          : {g.num_edges():,}",
            f"|C| routers con IDS  : {stats['cover_size']:,} "
            f"({stats['vertex_coverage_fraction']*100:.2f}% de la red)",
            f"Enlaces cubiertos    : {stats['edge_coverage_pct']:.2f}%",
            f"¿Cobertura válida?   : {'SÍ' if valido else 'NO'}",
            "",
        ]

        if valido:
            lineas.append("Todos los enlaces tienen al menos un extremo con IDS.")
            lineas.append("Comprobación realizada con verify.is_vertex_cover() en O(V+E).")
        else:
            muestras = stats.get("uncovered_sample", [])
            lineas.append(f"Enlaces SIN cubrir (muestra de {len(muestras)}):")
            for u, v in muestras:
                lineas.append(f"  - ({u}, {v})")

        # Comparar con óptimo si existe
        opt_size = None
        if "ilp" in self.last_results:
            opt_size = self.last_results["ilp"]["size"]
        elif "bruteforce" in self.last_results:
            opt_size = self.last_results["bruteforce"]["size"]
        if opt_size:
            ratio = stats["cover_size"] / opt_size if opt_size > 0 else 1.0
            lineas.append("")
            lineas.append(f"Óptimo conocido      : |C*| = {opt_size:,}")
            lineas.append(f"Ratio |C| / |C*|     : {ratio:.3f}x")

        self.verify_text.insert("1.0", "\n".join(lineas))
        self.verify_text.configure(state="disabled")

    def _copy_verify_report(self):
        text = self.verify_text.get("1.0", "end").strip()
        if not text:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._set_status("Reporte de verificación copiado al portapapeles.")

    def _refresh_results_tab(self):
        display = {
            "greedy_fast": "Greedy",
            "matching": "Matching",
            "ilp": "ILP",
            "bruteforce": "F. Bruta",
        }
        values = [display.get(a, a) for a in self.last_results.keys()]
        self._results_alg_map = {display.get(a, a): a for a in self.last_results.keys()}
        self.results_alg_combo["values"] = values

        if values:
            if self.results_alg_var.get() not in values:
                self.results_alg_var.set(values[0])
            self._on_results_alg_changed()
        else:
            self.results_alg_var.set("")
            for item in self.results_tree.get_children():
                self.results_tree.delete(item)
            self.results_summary_lbl.config(text="Ejecuta un algoritmo para ver los routers seleccionados.")

    def _on_results_alg_changed(self, _event=None):
        label = self.results_alg_var.get()
        alg = getattr(self, "_results_alg_map", {}).get(label, label)
        if alg not in self.last_results:
            return
        res = self.last_results[alg]
        cover = res["cover"]
        g = self.current_graph
        n_v = g.num_vertices()
        c_size = len(cover)
        pct = (c_size / n_v * 100.0) if n_v > 0 else 0.0

        self.results_summary_lbl.config(
            text=f"{label}: |C| = {c_size:,} routers ({pct:.1f}% de la red) · Tiempo: {res['time_ms']:.2f} ms · Válido: {res['is_valid']}"
        )

        for item in self.results_tree.get_children():
            self.results_tree.delete(item)

        ordered = sorted(cover, key=lambda v: (-g.degree(v), str(v)))
        for i, node in enumerate(ordered, start=1):
            deg = g.degree(node) if node in g.vertices else 0
            self.results_tree.insert("", "end", values=(i, str(node), deg))

    def _highlight_results_in_canvas(self):
        label = self.results_alg_var.get()
        alg = getattr(self, "_results_alg_map", {}).get(label, label)
        if alg not in self.last_results:
            return
        self.active_cover = self.last_results[alg]["cover"]
        sub_cover = self.active_cover.intersection(set(self.canvas.node_positions.keys()))
        self.canvas.update_cover(sub_cover)
        self.notebook.select(0)
        self._set_status(f"Resaltando en canvas la solución de {label} (|C|={len(self.active_cover):,}).")

    def _copy_results_list(self):
        label = self.results_alg_var.get()
        alg = getattr(self, "_results_alg_map", {}).get(label, label)
        if alg not in self.last_results:
            return
        cover = sorted(self.last_results[alg]["cover"], key=lambda v: (-self.current_graph.degree(v), str(v)))
        text = ", ".join(map(str, cover))
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._set_status(f"Lista de {len(cover):,} routers copiada al portapapeles.")

    def _export_results_txt(self):
        label = self.results_alg_var.get()
        alg = getattr(self, "_results_alg_map", {}).get(label, label)
        if alg not in self.last_results:
            messagebox.showinfo("Exportar", "No hay resultados para exportar.")
            return
        fpath = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Texto", "*.txt")])
        if not fpath:
            return
        cover = sorted(self.last_results[alg]["cover"], key=lambda v: (-self.current_graph.degree(v), str(v)))
        lines = [f"# Instancia: {self.current_graph_name}",
                 f"# Algoritmo: {label}",
                 f"# |C| = {len(cover)}",
                 ""]
        lines.extend(str(v) for v in cover)
        Path(fpath).write_text("\n".join(lines), encoding="utf-8")
        messagebox.showinfo("Exportado", f"Lista guardada en:\n{fpath}")

    # ---------- Gestión de Instancias ----------
    def _load_preset_list(self):
        presets = [
            ("example_small", "Mini-red didáctica (6 routers, Avance 1)"),
            ("network_backbone_18", "Red Backbone Barabási-Albert (18 routers, Avance 3)"),
            ("as_oregon_real", "Internet Real: SNAP AS-733 Oregon (6,474 routers)"),
            ("as_caida_real", "Internet Real: SNAP CAIDA BGP Core (26,475 routers)"),
        ]
        self.preset_map = {p[1]: p[0] for p in presets}
        self.preset_combo["values"] = [p[1] for p in presets]
        self.preset_combo.current(0)

    def _on_preset_selected(self, event):
        val = self.preset_combo.get()
        key = self.preset_map.get(val)
        if key:
            self._load_preset(key)

    def _load_preset(self, key: str):
        self._load_token += 1
        token = self._load_token
        self._set_status(f"Cargando instancia '{key}'...", busy=True)
        threading.Thread(target=self._worker_load_preset, args=(key, token), daemon=True).start()

    def _worker_load_preset(self, key: str, token: int):
        try:
            if key == "example_small":
                p = Path("data/instances/example_small.json")
                g = Graph.from_json(p)
                name = "example_small (6 routers)"
            elif key == "network_backbone_18":
                p = Path("data/instances/network_backbone_18.json")
                g = Graph.from_json(p)
                name = "network_backbone_18 (18 routers)"
            elif key == "as_oregon_real":
                p = Path("data/instances/real/as20000102.txt")
                if not p.exists():
                    p = Path("data/instances/real/as20000102.txt.gz")
                g = Graph.from_edge_list(p)
                name = "SNAP AS-733 Oregon (6,474 routers)"
            elif key == "as_caida_real":
                p = Path("data/instances/real/as-caida20071105.txt")
                g = Graph.from_edge_list(p)
                name = "SNAP CAIDA BGP (26,475 routers)"
            else:
                return
            if token != self._load_token:
                return
            self.root.after(0, lambda: self._apply_loaded_graph(g, name) if token == self._load_token else None)
        except Exception as e:
            if token != self._load_token:
                return
            self.root.after(0, lambda: messagebox.showerror("Error al cargar", f"No se pudo cargar la instancia: {e}"))
            self.root.after(0, lambda: self._set_status("Error al cargar instancia."))

    def _open_file_dialog(self):
        fpath = filedialog.askopenfilename(
            title="Seleccionar archivo de red",
            filetypes=[("Archivos soportados", "*.json *.txt *.edgelist"), ("JSON", "*.json"), ("Texto / Edgelist", "*.txt *.edgelist"), ("Todos", "*.*")]
        )
        if fpath:
            self._set_status(f"Cargando archivo: {os.path.basename(fpath)}...", busy=True)
            threading.Thread(target=self._worker_load_custom, args=(fpath,), daemon=True).start()

    def _worker_load_custom(self, fpath: str):
        try:
            p = Path(fpath)
            if p.suffix.lower() == ".json":
                g = Graph.from_json(p)
            else:
                g = Graph.from_edge_list(p)
            name = p.stem
            self.root.after(0, lambda: self._apply_loaded_graph(g, name))
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", f"No se pudo abrir el archivo:\n{e}"))
            self.root.after(0, lambda: self._set_status("Error de carga."))

    def _apply_loaded_graph(self, g: Graph, name: str):
        self.current_graph = g
        self.current_graph_name = name
        self.active_cover = set()
        self.last_results.clear()
        self.inspector_label.config(text="Haga clic en cualquier router del canvas para inspeccionar sus conexiones y estado IDS.")
        self.show_alg_var.set("")
        self.show_alg_combo["values"] = []

        n_v = g.num_vertices()
        n_e = g.num_edges()

        self.kpi_nodes.config(text=f"{n_v:,}")
        self.kpi_edges.config(text=f"{n_e:,}")
        self.kpi_ids.config(text="0")
        self.kpi_time.config(text="0.0")

        # Configuración inteligente de controles según tamaño
        if n_v > 500:
            self.view_mode_var.set("hubs")
            self.btn_ilp.config(state="disabled")
            self.btn_bruteforce.config(state="disabled")
        else:
            self.view_mode_var.set("full")
            self.btn_ilp.config(state="normal")
            if n_v <= 20:
                self.btn_bruteforce.config(state="normal")
            else:
                self.btn_bruteforce.config(state="disabled")

        self.root.update_idletasks()
        self._update_graph_view()
        self._update_metrics_tab()
        self._clear_compare_tab()
        self._set_status(f"Instancia '{name}' cargada exitosamente (|V|={n_v:,}, |E|={n_e:,}).")

        self.last_results.clear()
        self.results_alg_var.set("")
        self.results_alg_combo["values"] = []
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.results_summary_lbl.config(text="Ejecuta un algoritmo para ver los routers seleccionados.")

        self.verify_alg_var.set("")
        self.verify_alg_combo["values"] = []
        self.verify_verdict_lbl.config(text="—", foreground="#7aa2f7")
        self.verify_text.configure(state="normal")
        self.verify_text.delete("1.0", "end")
        self.verify_text.insert("1.0", "Ejecuta un algoritmo para verificar su cobertura.\n")
        self.verify_text.configure(state="disabled")

    def _on_hubs_slider_change(self, val):
        count = int(float(val))
        self.hubs_count_lbl.config(text=f"Hubs visibles: {count} routers")
        if self.view_mode_var.get() == "hubs":
            if self._slider_job:
                self.root.after_cancel(self._slider_job)
            self._slider_job = self.root.after(120, self._apply_hubs_slider)

    def _apply_hubs_slider(self):
        self._slider_job = None
        if self.view_mode_var.get() != "hubs":
            return
        g = self.current_graph
        if g.num_vertices() == 0:
            return

        top_k = int(float(self.hubs_slider.get()))
        sub_g = g.top_degree_subgraph(top_k=top_k)
        info_text = f"Backbone Hubs (Top {sub_g.num_vertices()} routers, {sub_g.num_edges()} enlaces)"
        self.view_info_lbl.config(text=info_text)

        sub_cover = self.active_cover.intersection(sub_g.vertices) if self.active_cover else set()
        self.canvas.set_data(sub_g, cover=sub_cover)

    def _update_graph_view(self, reset_view: bool = True):
        g = self.current_graph
        if g.num_vertices() == 0:
            self.canvas.set_data(Graph())
            return

        mode = self.view_mode_var.get()
        if mode == "full":
            if g.num_vertices() > 800:
                messagebox.showwarning(
                    "Grafo muy grande",
                    f"El grafo actual tiene {g.num_vertices():,} routers. Renderizarlo completo puede ralentizar la pantalla. Se recomienda usar 'Backbone Hubs'."
                )
            sub_g = g
            info_text = f"Grafo Completo ({sub_g.num_vertices():,} routers, {sub_g.num_edges():,} enlaces)"
        elif mode == "ego":
            center = self.canvas.selected_node
            if center is None or center not in g.vertices:
                center = max(g.vertices, key=lambda v: g.degree(v))
            sub_g = g.ego_subgraph(center, radius=1)
            info_text = f"Vecindario Local de Router {center} ({sub_g.num_vertices()} routers, {sub_g.num_edges()} enlaces)"
        else:
            top_k = int(float(self.hubs_slider.get()))
            sub_g = g.top_degree_subgraph(top_k=top_k)
            info_text = f"Backbone Hubs (Top {sub_g.num_vertices()} routers, {sub_g.num_edges()} enlaces)"

        self.view_info_lbl.config(text=info_text)
        sub_cover = self.active_cover.intersection(sub_g.vertices) if self.active_cover else set()
        self.canvas.set_data(sub_g, cover=sub_cover)

    # ---------- Ejecución Asíncrona de Algoritmos ----------
    def _run_solver(self, algorithm: str):
        if self.is_busy or self.current_graph.num_vertices() == 0:
            return
        alg_names = {
            "greedy_fast": "Greedy Optimizado O((V+E) log V)",
            "matching": "2-Aproximación por Matching Maximal O(V+E)",
            "ilp": "Exacto Óptimo ILP (PuLP Branch & Bound)",
            "bruteforce": "Exacto por Fuerza Bruta O(2^V)",
        }
        self._run_token += 1
        token = self._run_token
        self._set_status(f"Ejecutando {alg_names.get(algorithm, algorithm)}...", busy=True)
        threading.Thread(target=self._worker_run_solver, args=(algorithm, token), daemon=True).start()

    def _worker_run_solver(self, algorithm: str, token: int):
        try:
            solver = VertexCoverSolver(self.current_graph)
            res = solver.solve(algorithm=algorithm, time_limit=30, max_vertices=20)
            if token != self._run_token:
                return
            self.root.after(0, lambda: self._apply_solver_result(res) if token == self._run_token else None)
        except Exception as e:
            if token != self._run_token:
                return
            self.root.after(0, lambda: messagebox.showerror("Error en Algoritmo", str(e)))
            self.root.after(0, lambda: self._set_status("Error en ejecución."))

    def _apply_solver_result(self, res: dict):
        alg = res["algorithm"]
        cover = res["cover"]
        self.active_cover = cover
        self.last_results[alg] = res

        n_v = self.current_graph.num_vertices()
        c_size = len(cover)
        pct = (c_size / n_v * 100.0) if n_v > 0 else 0.0

        self.kpi_ids.config(text=f"{c_size:,} ({pct:.1f}%)")
        self.kpi_time.config(text=f"{res['time_ms']:.2f}")

        display = {
            "greedy_fast": "Greedy",
            "matching": "Matching",
            "ilp": "ILP",
            "bruteforce": "F. Bruta",
        }
        self._refresh_show_alg_combo()
        self.show_alg_var.set(display.get(alg, alg))

        sub_cover = self.active_cover.intersection(set(self.canvas.node_positions.keys()))
        self.canvas.update_cover(sub_cover)
        self._refresh_results_tab()
        self._refresh_verify_tab()
        self._update_compare_tab()
        self._update_metrics_tab()
        self.results_alg_var.set(display.get(alg, alg))
        self._on_results_alg_changed()

        self._set_status(
            f"Listo: {alg} finalizó en {res['time_ms']:.2f} ms con |C|={c_size:,} routers ({pct:.1f}% de red). Válido: {res['is_valid']}."
        )

    def _run_all_comparison(self):
        if self.is_busy or self.current_graph.num_vertices() == 0:
            return
        self._set_status("Ejecutando batería completa de algoritmos...", busy=True)
        threading.Thread(target=self._worker_run_all, daemon=True).start()

    def _worker_run_all(self):
        try:
            solver = VertexCoverSolver(self.current_graph)
            n_v = self.current_graph.num_vertices()
            results = {}

            # 1. Greedy Optimizado
            results["greedy_fast"] = solver.solve("greedy_fast")

            # 2. Matching Maximal
            results["matching"] = solver.solve("matching")

            # 3. ILP (si |V| <= 500)
            if n_v <= 500:
                try:
                    results["ilp"] = solver.solve("ilp", time_limit=25)
                except Exception:
                    pass

            # 4. Fuerza Bruta (si |V| <= 20)
            if n_v <= 20:
                try:
                    results["bruteforce"] = solver.solve("bruteforce")
                except Exception:
                    pass

            self.root.after(0, lambda: self._apply_all_results(results))
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
            self.root.after(0, lambda: self._set_status("Error en comparativa."))

    def _apply_all_results(self, results: dict):
        self.last_results.update(results)
        if "greedy_fast" in results:
            self.active_cover = results["greedy_fast"]["cover"]
            c_size = len(self.active_cover)
            n_v = self.current_graph.num_vertices()
            pct = (c_size / n_v * 100.0) if n_v > 0 else 0.0
            self.kpi_ids.config(text=f"{c_size:,} ({pct:.1f}%)")
            self.kpi_time.config(text=f"{results['greedy_fast']['time_ms']:.2f}")

        self._refresh_show_alg_combo()
        self.show_alg_var.set("Greedy" if "greedy_fast" in results else "")

        sub_cover = self.active_cover.intersection(set(self.canvas.node_positions.keys()))
        self.canvas.update_cover(sub_cover)
        self._refresh_results_tab()
        self._refresh_verify_tab()
        self._update_compare_tab()
        self._update_metrics_tab()
        self.notebook.select(1)
        self._set_status("Comparativa multi-algoritmo completada con éxito.")
    
    def _refresh_show_alg_combo(self):
        display = {
            "greedy_fast": "Greedy",
            "matching": "Matching",
            "ilp": "ILP",
            "bruteforce": "F. Bruta",
        }
        values = [display.get(a, a) for a in self.last_results.keys()]
        self._show_alg_map = {display.get(a, a): a for a in self.last_results.keys()}
        self.show_alg_combo["values"] = values

    def _on_show_alg_changed(self, _event=None):
        label = self.show_alg_var.get()
        alg = getattr(self, "_show_alg_map", {}).get(label, label)
        if alg not in self.last_results:
            return
        self.active_cover = self.last_results[alg]["cover"]
        c_size = len(self.active_cover)
        n_v = self.current_graph.num_vertices()
        pct = (c_size / n_v * 100.0) if n_v > 0 else 0.0
        self.kpi_ids.config(text=f"{c_size:,} ({pct:.1f}%)")
        self.kpi_time.config(text=f"{self.last_results[alg]['time_ms']:.2f}")
        sub_cover = self.active_cover.intersection(set(self.canvas.node_positions.keys()))
        self.canvas.update_cover(sub_cover)
        self._update_metrics_tab()
        self._refresh_verify_tab(preserve_label=label)
        self.view_info_lbl.config(text=f"{self.view_info_lbl.cget('text').split(' | ')[0]} | Mostrando: {label}")

    def _on_compare_row_activated(self, event):
        item = self.compare_tree.identify_row(event.y)
        if not item:
            return
        alg = item  # usamos iid=alg
        if alg not in self.last_results:
            return
        display = {
            "greedy_fast": "Greedy",
            "matching": "Matching",
            "ilp": "ILP",
            "bruteforce": "F. Bruta",
        }
        self.show_alg_var.set(display.get(alg, alg))
        self._on_show_alg_changed()
        self.notebook.select(0)

    def _on_search_node(self):
        text = self.search_var.get().strip()
        if not text or not self.canvas.node_positions:
            return
        target = None
        for node in self.canvas.node_positions:
            if str(node) == text:
                target = node
                break
        if target is None:
            messagebox.showinfo("Buscar router", f"El router '{text}' no está visible en la vista actual.\nPrueba modo Backbone Hubs o Ego-Network.")
            return
        self.canvas.selected_node = target
        # Centrar vista en el nodo
        wx, wy = self.canvas.node_positions[target]
        sx, sy = self.canvas._world_to_screen(wx, wy)
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        self.canvas.offset_x += (w / 2 - sx)
        self.canvas.offset_y += (h / 2 - sy)
        self.canvas.redraw()
        self._on_node_inspected(target)
    # ---------- Pestañas de Resultados y Gráficos ----------
    def _clear_compare_tab(self):
        for item in self.compare_tree.get_children():
            self.compare_tree.delete(item)
        self.bar_canvas.delete("all")

    def _update_compare_tab(self):
        self._clear_compare_tab()
        if not self.last_results:
            return

        # Determinar óptimo de referencia si existe
        opt_size = None
        if "ilp" in self.last_results:
            opt_size = self.last_results["ilp"]["size"]
        elif "bruteforce" in self.last_results:
            opt_size = self.last_results["bruteforce"]["size"]

        n_v = self.current_graph.num_vertices()
        display_names = {
            "greedy_fast": "Greedy Optimizado (Heap O((V+E)logV))",
            "matching": "Matching Maximal (2-Aprox O(V+E))",
            "ilp": "Exacto ILP (PuLP / Branch&Bound)",
            "bruteforce": "Exacto Fuerza Bruta (O(2^V))",
        }
        short_names = {
            "greedy_fast": "Greedy",
            "matching": "Matching",
            "ilp": "ILP",
            "bruteforce": "F. Bruta",
        }

        sizes = []
        labels = []
        colors = []

        for alg, res in self.last_results.items():
            name = display_names.get(alg, alg)
            size = res["size"]
            pct = f"{(size / n_v * 100.0):.1f}%" if n_v > 0 else "-"
            t_ms = f"{res['time_ms']:.2f} ms"
            mem = f"{res['memory_peak_kb']:.1f} KB"
            val = "✅ SÍ (100%)" if res["is_valid"] else "❌ NO"

            if opt_size and opt_size > 0:
                ratio = f"{(size / opt_size):.2f}x"
            elif alg == "matching":
                ratio = "≤ 2.0x (teórico)"
            elif alg in ("ilp", "bruteforce"):
                ratio = "Referencia"
            else:
                ratio = "—"

            self.compare_tree.insert("", "end", iid=alg, values=(name, f"{size:,}", pct, t_ms, mem, val, ratio))

            sizes.append(size)
            labels.append(short_names.get(alg, alg))
            if alg == "greedy_fast":
                colors.append("#7aa2f7")
            elif alg == "matching":
                colors.append("#bb9af7")
            else:
                colors.append("#9ece6a")

        # Filas informativas de algoritmos no ejecutados
        if n_v > 500 and "ilp" not in self.last_results:
            self.compare_tree.insert("", "end", iid="ilp_na", values=("Exacto ILP (PuLP / Branch&Bound)", "—", "—", "—", "—", "No aplicable (|V|>500)", "—"))
        if n_v > 20 and "bruteforce" not in self.last_results:
            self.compare_tree.insert("", "end", iid="bf_na", values=("Exacto Fuerza Bruta (O(2^V))", "—", "—", "—", "—", "No aplicable (|V|>20)", "—"))

        self._draw_bar_chart(sizes, labels, colors, n_v)

    def _draw_bar_chart(self, values: list[int], labels: list[str], colors: list[str], n_v: int = 0):
        """Dibuja barras comparativas directas en el bar_canvas."""
        self.bar_canvas.delete("all")
        if not values:
            return

        w = max(400, self.bar_canvas.winfo_width())
        h = max(150, self.bar_canvas.winfo_height())
        max_val = max(values) if max(values) > 0 else 1

        n_bars = len(values)
        bar_w = min(80.0, (w - 120.0) / (n_bars * 1.6))
        gap = bar_w * 0.6
        start_x = 60.0

        for i, (val, lbl, col) in enumerate(zip(values, labels, colors)):
            bx = start_x + i * (bar_w + gap)
            bar_h = (val / max_val) * (h - 70.0)
            by1 = h - 35.0
            by0 = by1 - bar_h

            self.bar_canvas.create_rectangle(bx, by0, bx + bar_w, by1, fill=col, outline="")
            pct = f" ({val / n_v * 100:.1f}%)" if n_v > 0 else ""
            self.bar_canvas.create_text(
                bx + bar_w / 2, by0 - 10,
                text=f"{val:,}{pct}",
                fill="#c0caf5", font=("Segoe UI", 9, "bold")
            )
            self.bar_canvas.create_text(
                bx + bar_w / 2, by1 + 15,
                text=lbl, fill="#a9b1d6", font=("Segoe UI", 8)
            )

    def _update_metrics_tab(self):
        g = self.current_graph
        n_v = g.num_vertices()
        n_e = g.num_edges()
        if n_v == 0:
            self.metrics_text.delete("1.0", "end")
            return

        deg_dist = [g.degree(v) for v in g.vertices]
        avg_deg = sum(deg_dist) / max(1, n_v)
        max_deg = max(deg_dist) if deg_dist else 0
        min_deg = min(deg_dist) if deg_dist else 0
        density = g.density()

        top_hubs = sorted(g.vertices, key=lambda v: g.degree(v), reverse=True)[:8]
        top_hubs_str = ", ".join(f"Router {v} (grado={g.degree(v)})" for v in top_hubs)

        report = []
        report.append("=" * 70)
        report.append(f" REPORTE DE ANÁLISIS ESTRUCTURAL DE RED: {self.current_graph_name}")
        report.append("=" * 70)
        report.append(f"• Total de Routers (|V|):            {n_v:,}")
        report.append(f"• Total de Enlaces de Red (|E|):      {n_e:,}")
        report.append(f"• Grado Promedio de Conexión:       {avg_deg:.2f} enlaces/router")
        report.append(f"• Grado Máximo (Hub Principal):     {max_deg} enlaces")
        report.append(f"• Grado Mínimo:                     {min_deg} enlaces")
        report.append(f"• Densidad de Topología:            {density:.6f} ({'Dispersa / Backbone Real' if density < 0.05 else 'Densa'})")
        report.append("")
        report.append("• Routers Concentradores (Hubs Críticos):")
        report.append(f"  {top_hubs_str}")
        report.append("")

        if self.active_cover:
            stats = coverage_statistics(g, self.active_cover)
            report.append("-" * 70)
            report.append(" COBERTURA IDS ACTIVA Y PROTECCIÓN DE ENLACES")
            report.append("-" * 70)
            report.append(f"• Routers con IDS Instalado (|C|):    {stats['cover_size']:,}")
            report.append(f"• Porcentaje de Red Protegida:      {stats['vertex_coverage_fraction']*100.0:.2f}% de la infraestructura")
            report.append(f"• Enlaces Físicos Monitoreados:     {stats['edge_coverage_pct']:.2f}%")
            report.append(f"• Validación Formal de Cobertura:   {'100% CUBIERTO (VÁLIDO)' if stats['is_valid'] else 'INCOMPLETO'}")
            report.append(f"• Reducción de Costo vs Full Mon.:  {100.0 - stats['vertex_coverage_fraction']*100.0:.2f}% de routers ahorrados")

        self.metrics_text.delete("1.0", "end")
        self.metrics_text.insert("1.0", "\n".join(report))

    def _on_node_inspected(self, node):
        g = self.current_graph
        if node not in g.vertices:
            return
        deg = g.degree(node)
        is_ids = node in self.active_cover
        neighbors = sorted(list(g.neighbors(node)), key=str)
        neigh_str = ", ".join(map(str, neighbors[:8]))
        if len(neighbors) > 8:
            neigh_str += f" ... (+{len(neighbors)-8} más)"

        info = (
            f"Router Seleccionado: {node}\n"
            f"• Grado (Enlaces directos): {deg}\n"
            f"• Estado IDS: {'🛡️ IDS INSTALADO' if is_ids else 'Monitoreado por router adyacente'}\n"
            f"• Routers Vecinos: {neigh_str}"
        )
        self.inspector_label.config(text=info)

    # ---------- Exportación ----------
    def _export_solution_json(self):
        if not self.active_cover:
            messagebox.showinfo("Exportar", "No hay una solución calculada para exportar.")
            return
        fpath = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if fpath:
            payload = {
                "instance": self.current_graph_name,
                "num_vertices": self.current_graph.num_vertices(),
                "num_edges": self.current_graph.num_edges(),
                "cover_size": len(self.active_cover),
                "cover_routers": sorted(list(self.active_cover), key=str),
            }
            Path(fpath).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            messagebox.showinfo("Exportado", f"Solución guardada en:\n{fpath}")

    def _export_comparison_csv(self):
        if not self.last_results:
            messagebox.showinfo("Exportar", "No hay resultados comparativos calculados.")
            return
        fpath = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if fpath:
            with open(fpath, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["instancia", "algoritmo", "routers_ids", "tiempo_ms", "memoria_kb", "valido"])
                for alg, res in self.last_results.items():
                    writer.writerow([self.current_graph_name, alg, res["size"], f"{res['time_ms']:.2f}", f"{res['memory_peak_kb']:.1f}", res["is_valid"]])
            messagebox.showinfo("Exportado", f"Tabla guardada en:\n{fpath}")

    def _set_status(self, text: str, busy: bool = False):
        self.status_label.config(text=text)
        self.is_busy = busy
        if busy:
            self.progress_bar.pack(side="right", padx=10)
            self.progress_bar.start(10)
        else:
            self.progress_bar.stop()
            self.progress_bar.pack_forget()


def launch_gui():
    root = tk.Tk()
    app = VertexCoverGUI(root)
    root.mainloop()


if __name__ == "__main__":
    launch_gui()
