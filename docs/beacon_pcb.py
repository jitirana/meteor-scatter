#!/usr/bin/env python3
"""Perfboard layout of the 6 m beacon: component side and solder side, with a parts list.

    python3 docs/beacon_pcb.py docs/beacon-pcb.svg

The layout is data (parts, nets, solder traces) and `check()` verifies it: every net joined, no two nets
on one hole. Labels in Portuguese.
"""
import html
import sys

COLS, ROWS = 40, 26                       # holes used (pitch 2.54 mm)
ROW_NAMES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

NANO_TOP = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2", "GND", "RST", "RX0", "TX1"]
NANO_BOT = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]


def _nano():
    pins = {}
    for i, n in enumerate(NANO_TOP):
        pins[f"T{i}"] = (1 + i, 1)
    for i, n in enumerate(NANO_BOT):
        pins[f"B{i}"] = (1 + i, 7)
    return pins


# ref: (kind, pins {name: (col, row)}, value, label)
PARTS = {
    "U1": ("nano", _nano(), "Arduino Nano", ""),
    "H2": ("header", {"SDA": (8, 9), "SCL": (9, 9), "VCC": (10, 9), "GND": (11, 9)}, "DS3231", "opcional"),
    "H1": ("header", {"SDA": (8, 11), "SCL": (9, 11), "VCC": (10, 11), "GND": (11, 11)}, "Si5351", ""),
    "J2": ("pads", {"IN+": (36, 6), "IN-": (36, 8)}, "LM2596 entrada", ""),
    "J7": ("pads", {"OUT-": (14, 10), "OUT+": (15, 10)}, "LM2596 saída 9 V", ""),
    "J1": ("terminal", {"+": (37, 2), "-": (37, 4)}, "19–24 V", "fonte"),
    "J3": ("terminal", {"+": (37, 15), "-": (37, 17)}, "+V módulo 2 W", ""),
    "J4": ("pads", {"PTT": (18, 9), "GND": (20, 12)}, "PTT", "fase 2b"),
    "J5": ("pads", {"RF": (26, 19), "GND": (26, 21)}, "CLK0", "coaxial do Si5351"),
    "J6": ("pads", {"RF": (37, 19), "GND": (37, 21)}, "RF saída", "coaxial p/ módulo 2 W"),
    "R2": ("res", {"1": (20, 6), "2": (24, 6)}, "4,7 kΩ", ""),
    "R3": ("res", {"1": (26, 5), "2": (30, 5)}, "10 kΩ", ""),
    "R4": ("res", {"1": (30, 8), "2": (34, 8)}, "4,7 kΩ", ""),
    "R5": ("res", {"1": (16, 10), "2": (20, 10)}, "4,7 kΩ", ""),
    "R6": ("res", {"1": (30, 19), "2": (30, 23)}, "100 Ω", ""),
    "R7": ("res", {"1": (31, 19), "2": (35, 19)}, "68 Ω", ""),
    "R8": ("res", {"1": (36, 19), "2": (36, 23)}, "100 Ω", ""),
    "C1": ("cap", {"1": (29, 14), "2": (31, 14)}, "220 nF", "224"),
    "C3": ("cap", {"1": (27, 19), "2": (29, 19)}, "100 nF", "104"),
    "Q1": ("to92v", {"C": (25, 5), "B": (25, 6), "E": (25, 7)}, "2N2222", ""),
    "Q3": ("to92v", {"C": (21, 9), "B": (21, 10), "E": (21, 11)}, "2N2222", ""),
    "Q2": ("to220", {"G": (30, 12), "D": (31, 12), "S": (32, 12)}, "IRF9540N", ""),
}

NETS = {
    "GND": ["U1.B13", "H1.GND", "H2.GND", "J1.-", "J2.IN-", "J7.OUT-", "J3.-", "J4.GND", "J5.GND", "J6.GND",
            "Q1.E", "Q3.E", "R6.2", "R8.2"],
    "+24V": ["J1.+", "J2.IN+", "Q2.S", "R4.2"],
    "+9V": ["J7.OUT+", "U1.B14"],
    "+5V": ["U1.B11", "H1.VCC", "H2.VCC"],
    "SDA": ["U1.B7", "H1.SDA", "H2.SDA"],
    "SCL": ["U1.B8", "H1.SCL", "H2.SCL"],
    "KEY": ["U1.T6", "R2.1"],
    "Q1B": ["R2.2", "Q1.B"],
    "Q1C": ["R3.1", "Q1.C"],
    "GATE": ["R3.2", "R4.1", "Q2.G", "C1.1"],
    "+VSW": ["Q2.D", "C1.2", "J3.+"],
    "PTTIN": ["U1.T5", "R5.1"],
    "Q3B": ["R5.2", "Q3.B"],
    "PTT": ["Q3.C", "J4.PTT"],
    "RFIN": ["J5.RF", "C3.1"],
    "ATTA": ["C3.2", "R6.1", "R7.1"],
    "ATTB": ["R7.2", "R8.1", "J6.RF"],
}

# Solder side: tinned wire / solder bridges along these hole paths (each step straight).
TRACES = {
    "GND": [[(14, 7), (14, 9), (11, 9), (11, 24)], [(14, 9), (14, 10)], [(11, 24), (38, 24), (38, 4), (37, 4)],
            [(36, 8), (38, 8)], [(37, 17), (38, 17)], [(37, 21), (38, 21)], [(20, 12), (20, 24)],
            [(21, 11), (21, 24)], [(25, 7), (25, 24)], [(26, 21), (26, 24)], [(30, 23), (30, 24)],
            [(36, 23), (36, 24)]],
    "+24V": [[(37, 2), (34, 2), (34, 12), (32, 12)], [(34, 6), (36, 6)]],
    "+9V": [[(15, 7), (15, 10)]],
    "+5V": [[(12, 7), (12, 8), (10, 8), (10, 11)]],
    "SDA": [[(8, 7), (8, 11)]],
    "SCL": [[(9, 7), (9, 11)]],
    "KEY": [[(7, 1), (7, 3), (17, 3), (17, 6), (20, 6)]],
    "Q1B": [[(24, 6), (25, 6)]],
    "Q1C": [[(25, 5), (26, 5)]],
    "GATE": [[(30, 5), (30, 13), (29, 13), (29, 14)]],
    "+VSW": [[(31, 12), (31, 15), (37, 15)]],
    "PTTIN": [[(6, 1), (6, 5), (16, 5), (16, 10)]],
    "Q3B": [[(20, 10), (21, 10)]],
    "PTT": [[(21, 9), (18, 9)]],
    "RFIN": [[(26, 19), (27, 19)]],
    "ATTA": [[(29, 19), (31, 19)]],
    "ATTB": [[(35, 19), (37, 19)]],
}


def pin_xy(ref_pin):
    ref, name = ref_pin.split(".")
    return PARTS[ref][1][name]


def path_holes(path):
    holes = [path[0]]
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        if x1 != x2 and y1 != y2:
            raise ValueError(f"diagonal step {(x1, y1)} -> {(x2, y2)}")
        n = max(abs(x2 - x1), abs(y2 - y1))
        sx, sy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        holes += [(x1 + sx * k, y1 + sy * k) for k in range(1, n + 1)]
    return holes


def check():
    """Return a list of problems (empty = layout matches the netlist)."""
    errors = []
    owner = {}
    pins_at = {}
    for ref, (_, pins, _, _) in PARTS.items():
        for name, xy in pins.items():
            if xy in pins_at:
                errors.append(f"{ref}.{name} and {pins_at[xy]} share hole {xy}")
            pins_at[xy] = f"{ref}.{name}"
            if not (0 <= xy[0] < COLS and 0 <= xy[1] < ROWS):
                errors.append(f"{ref}.{name} off the board")
    for net, members in NETS.items():
        for m in members:
            xy = pin_xy(m)
            if owner.get(xy, net) != net:
                errors.append(f"{m} in {net} and {owner[xy]}")
            owner[xy] = net
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for net, paths in TRACES.items():
        for path in paths:
            holes = path_holes(path)
            for h in holes:
                if not (0 <= h[0] < COLS and 0 <= h[1] < ROWS):
                    errors.append(f"{net} trace off the board at {h}")
                if owner.get(h, net) != net:
                    errors.append(f"{net} trace touches {owner[h]} at {h} ({pins_at.get(h, 'hole')})")
                owner.setdefault(h, net)
            for a, b in zip(holes, holes[1:]):
                parent[find(a)] = find(b)
    for net, members in NETS.items():
        roots = {find(pin_xy(m)) for m in members}
        if len(roots) != 1:
            errors.append(f"net {net} is not fully joined ({len(roots)} pieces)")
    for xy, p in pins_at.items():
        if xy in owner:
            continue
        ref = p.split(".")[0]
        if PARTS[ref][0] != "nano":
            errors.append(f"{p} is not connected")
    return errors


# ------------------------------------------------------------------------------------------ drawing
P = 21                                   # px per hole
W, H = 1460, 1720
NET_COLOR = {"GND": "#222222", "+24V": "#d62728", "+9V": "#e377c2", "+5V": "#ff7f0e", "SDA": "#1f5fa8",
             "SCL": "#c9a400", "KEY": "#b85c00", "PTTIN": "#7a4ea3", "PTT": "#7a4ea3", "+VSW": "#a8322d",
             "GATE": "#2f7d4f"}
GREY, BLK = "#55606e", "#222"
o = []
A = o.append


def text(x, y, s, size=12, anchor="start", bold=False, color=BLK, halo=True):
    fw = ' font-weight="bold"' if bold else ''
    hl = ' stroke="#ffffff" stroke-width="3.5" paint-order="stroke"' if halo else ''
    A(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw}{hl}>'
      f'{html.escape(s, quote=False)}</text>')


class View:
    def __init__(self, ox, oy, mirror):
        self.ox, self.oy, self.mirror = ox, oy, mirror

    def xy(self, c, r):
        cc = (COLS - 1 - c) if self.mirror else c
        return self.ox + cc * P + P / 2, self.oy + r * P + P / 2


def draw_board(v, title, sub):
    bw, bh = COLS * P, ROWS * P
    text(v.ox, v.oy - 46, title, 17, "start", True)
    text(v.ox, v.oy - 27, sub, 12, "start", False, GREY)
    A(f'<rect x="{v.ox - 8}" y="{v.oy - 8}" width="{bw + 16}" height="{bh + 16}" rx="6" '
      f'fill="{"#c9a46a" if not v.mirror else "#b8915a"}" stroke="#7d6235" stroke-width="1.5"/>')
    for c in range(COLS):
        x, _ = v.xy(c, 0)
        text(x, v.oy - 11, str(c + 1), 8.5, "middle", False, GREY, False)
    for r in range(ROWS):
        _, y = v.xy(0, r)
        text(v.ox - 12, y + 3, ROW_NAMES[r], 9, "end", False, GREY, False)
        text(v.ox + bw + 12, y + 3, ROW_NAMES[r], 9, "start", False, GREY, False)
    for c in range(COLS):
        for r in range(ROWS):
            x, y = v.xy(c, r)
            if v.mirror:
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#d9a15f" stroke="#a8743a" stroke-width="0.6"/>')
            A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.3" fill="#3b2b17"/>')


def line(pts, color, w, dash="", op=1.0):
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round" '
      f'stroke-linejoin="round" opacity="{op}"{da}/>')


def rect_cells(v, c1, r1, c2, r2, fill, stroke, rx=4, dash="", op=1.0):
    x1, y1 = v.xy(c1, r1)
    x2, y2 = v.xy(c2, r2)
    x, y = min(x1, x2) - P / 2, min(y1, y2) - P / 2
    w, h = abs(x2 - x1) + P, abs(y2 - y1) + P
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
      f'stroke="{stroke}" stroke-width="1.6" opacity="{op}"{da}/>')
    return x, y, w, h


# pad parts: (pin-name side, group label offset in holes from the first pin, anchor)
PAD_STYLE = {"J1": ("r", -1.2, 0.9, "end"), "J3": ("r", -1.2, 0.9, "end"), "J2": ("l", 0.3, 3.4, "end"),
             "J7": ("b", 0.5, 2.3, "middle"), "J4": ("l", -0.3, -1.0, "middle"), "J5": ("r", -0.2, 3.0, "middle"),
             "J6": ("l", -0.6, 4.6, "middle")}
SHORT = {"OUT-": "−", "OUT+": "+", "IN+": "+", "IN-": "−", "GND": "−"}

RES_BANDS = {"4,7 kΩ": ["#f2d21b", "#8b3fc4", "#d62728", "#c8a23a"],
             "10 kΩ": ["#7b4a1e", "#111", "#ff8c00", "#c8a23a"],
             "100 Ω": ["#7b4a1e", "#111", "#7b4a1e", "#c8a23a"],
             "68 Ω": ["#1f5fa8", "#8a8a8a", "#111", "#c8a23a"]}


def draw_top(v):
    used_nano = {"T5": "D7", "T6": "D6", "B7": "A4", "B8": "A5", "B11": "5V", "B13": "GND", "B14": "VIN"}
    for ref, (kind, pins, value, label) in PARTS.items():
        pts = list(pins.values())
        if kind == "nano":
            x, y, w, h = rect_cells(v, 0, 0, 15, 8, "#1d4f8a", "#0e2c4f", 6)
            rect_cells(v, -1, 3, 0, 5, "#b9c2cc", "#556", 2)               # USB
            text(x + w / 2, y + h / 2 - 2, "ARDUINO NANO", 14, "middle", True, "#ffffff", False)
            text(x + w / 2, y + h / 2 + 14, "em barra de pinos fêmea · USB p/ fora", 10.5, "middle", False,
                 "#dfe8f1", False)
            text(v.xy(-1, 4)[0] - 4, v.xy(-1, 4)[1] + 30, "USB", 10, "middle", True)
            for name, (c, r) in pins.items():
                px, py = v.xy(c, r)
                use = name in used_nano
                A(f'<rect x="{px - 6}" y="{py - 6}" width="12" height="12" fill="{"#e8c26a" if use else "#3a3a3a"}"/>')
                lab = (NANO_TOP if name[0] == "T" else NANO_BOT)[int(name[1:])]
                dy = 18 if name[0] == "T" else -11
                text(px, py + dy, lab, 8.5 if not use else 9.5, "middle", use, "#ffe9a8" if use else "#bcd0e6",
                     False)
            continue
        if kind == "header":
            (c1, r1), (c2, r2) = pts[0], pts[-1]
            rect_cells(v, c1, r1, c2, r2, "#222", "#000", 2)
            for name, (c, r) in pins.items():
                px, py = v.xy(c, r)
                A(f'<rect x="{px - 3}" y="{py - 3}" width="6" height="6" fill="#e8c26a"/>')
                text(px, py + 20, name, 9, "middle", True)
            x0, _ = v.xy(c1, r1)
            text(x0 - 16, v.xy(c1, r1)[1] + 4, f"{ref} {value}", 11, "end", True)
            if label:
                text(x0 - 16, v.xy(c1, r1)[1] + 17, label, 9.5, "end", False, GREY)
            continue
        if kind in ("pads", "terminal"):
            side, gdx, gdy, ganchor = PAD_STYLE[ref]
            if kind == "terminal":
                (c1, r1), (c2, r2) = pts[0], pts[-1]
                rect_cells(v, c1, r1 - 0.4, c2 + 1.5, r2 + 0.4, "#2a7fc0", "#14507e", 3)
            for name, (c, r) in pins.items():
                px, py = v.xy(c, r)
                A(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6" fill="#e8c26a" stroke="#7a5b12"/>')
                dx, dy, anc = {"r": (9, 4, "start"), "l": (-9, 4, "end"), "b": (0, 19, "middle"),
                               "t": (0, -10, "middle")}[side]
                text(px + dx, py + dy, SHORT.get(name, name), 10, anc, True, "#ffffff" if kind == "terminal" else BLK,
                     kind != "terminal")
            gx, gy = v.xy(pts[0][0] + gdx, pts[0][1] + gdy)
            text(gx, gy, f"{ref} {value}", 11, ganchor, True, "#8a1c1c")
            if label:
                text(gx, gy + 13, label, 9.5, ganchor, False, GREY)
            continue
        if kind == "res":
            (c1, r1), (c2, r2) = pts
            (x1, y1), (x2, y2) = v.xy(c1, r1), v.xy(c2, r2)
            line([(x1, y1), (x2, y2)], "#8a8a8a", 2)
            horiz = r1 == r2
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            L, T = 40, 13
            if horiz:
                A(f'<rect x="{mx - L / 2}" y="{my - T / 2}" width="{L}" height="{T}" rx="5" fill="#e6d3a8" stroke="#8a7350"/>')
                for i, col in enumerate(RES_BANDS[value]):
                    A(f'<rect x="{mx - 14 + i * 8 + (4 if i == 3 else 0)}" y="{my - T / 2}" width="4" height="{T}" fill="{col}"/>')
                text(mx, my + (22 if ref == "R5" else -11), f"{ref} {value}", 10.5, "middle", True)
            else:
                A(f'<rect x="{mx - T / 2}" y="{my - L / 2}" width="{T}" height="{L}" rx="5" fill="#e6d3a8" stroke="#8a7350"/>')
                for i, col in enumerate(RES_BANDS[value]):
                    A(f'<rect x="{mx - T / 2}" y="{my - 14 + i * 8 + (4 if i == 3 else 0)}" width="{T}" height="4" fill="{col}"/>')
                lx, anc = (mx - 12, "end") if ref == "R8" else (mx + 12, "start")
                text(lx, my - 2, ref, 10.5, anc, True)
                text(lx, my + 11, value, 10.5, anc, True)
            for x_, y_ in ((x1, y1), (x2, y2)):
                A(f'<circle cx="{x_:.1f}" cy="{y_:.1f}" r="3" fill="#8a8a8a"/>')
            continue
        if kind == "cap":
            (c1, r1), (c2, r2) = pts
            (x1, y1), (x2, y2) = v.xy(c1, r1), v.xy(c2, r2)
            line([(x1, y1), (x2, y2)], "#8a8a8a", 2)
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            A(f'<ellipse cx="{mx}" cy="{my}" rx="13" ry="9" fill="#e9a23b" stroke="#8a5a12"/>')
            text(mx, my + 3.5, label, 8.5, "middle", True, "#3b2507", False)
            text(mx, my - 13, f"{ref} {value}", 10.5, "middle", True)
            continue
        if kind == "to92v":
            (c1, r1), (c2, r2) = pts[0], pts[-1]
            x1, y1 = v.xy(c1, r1)
            _, y2 = v.xy(c2, r2)
            cx = x1
            A(f'<path d="M{cx - 7} {y1 - 12} L{cx - 7} {y2 + 12} A 30 26 0 0 0 {cx - 7} {y1 - 12} Z" '
              f'fill="#2b2b2b" stroke="#000"/>')
            for name, (c, r) in pins.items():
                px, py = v.xy(c, r)
                A(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="#cfcfcf"/>')
                text(px - 12, py + 4, name, 9.5, "end", True)
            text(cx + 22, y1 + 8, ref, 11, "start", True)
            text(cx + 22, y1 + 21, value, 9.5, "start", False, GREY)
            text(cx + 22, y1 + 33, "lado chato p/ esquerda", 8.5, "start", False, GREY)
            continue
        if kind == "to220":
            (c1, r1), (c3, _) = pts[0], pts[-1]
            x1, y1 = v.xy(c1, r1)
            x3, _ = v.xy(c3, r1)
            A(f'<rect x="{x1 - 12}" y="{y1 - 6}" width="{x3 - x1 + 24}" height="11" fill="#2b2b2b" stroke="#000"/>')
            A(f'<rect x="{x1 - 12}" y="{y1 + 5}" width="{x3 - x1 + 24}" height="5" fill="#bfc5cc" stroke="#666"/>')
            for name, (c, r) in pins.items():
                px, py = v.xy(c, r)
                A(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="#cfcfcf"/>')
                text(px, py - 11, name, 9.5, "middle", True)
            text(x3 + 18, y1 - 2, f"{ref} {value}", 11, "start", True)
            text(x3 + 18, y1 + 11, "em pé; letras p/ cima,", 9, "start", False, GREY)
            text(x3 + 18, y1 + 22, "parte metálica p/ baixo", 9, "start", False, GREY)
            continue


def free_area(v):
    x, y, w, h = rect_cells(v, 0, 13, 9, 23, "none", "#2f7d4f", 6, "7 5")
    text(x + w / 2, y + h / 2 - 6, "área livre", 12, "middle", True, "#2f7d4f")
    text(x + w / 2, y + h / 2 + 9, "Si5351 com espaçadores", 10, "middle", False, "#2f7d4f")


def draw_bottom(v):
    for net, paths in TRACES.items():
        col = NET_COLOR.get(net, "#4d5866")
        for path in paths:
            pts = [v.xy(c, r) for c, r in path]
            line(pts, "#cfd3d6", 9)                 # tinned wire / solder
            line(pts, col, 3.2)
    for ref, (kind, pins, value, label) in PARTS.items():
        for name, (c, r) in pins.items():
            x, y = v.xy(c, r)
            A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#9aa0a6" stroke="#555" stroke-width="1"/>')
    # outlines of the parts (seen through the board) for orientation
    for ref, (kind, pins, value, label) in PARTS.items():
        pts = list(pins.values())
        cs = [p[0] for p in pts]
        rs = [p[1] for p in pts]
        if kind == "nano":
            rect_cells(v, 0, 0, 15, 8, "none", "#1d4f8a", 6, "6 4")
            text(v.xy(8, 4)[0], v.xy(8, 4)[1] + 4, "Nano (por cima)", 12, "middle", True, "#1d4f8a")
            for name, (c, r) in pins.items():
                lab = (NANO_TOP if name[0] == "T" else NANO_BOT)[int(name[1:])]
                if lab in ("D6", "D7", "A4", "A5", "5V", "VIN") or (lab == "GND" and name[0] == "B"):
                    px, py = v.xy(c, r)
                    text(px, py + (-11 if name[0] == "T" else 20), lab, 9.5, "middle", True, "#1d4f8a")
            continue
        c1, c2, r1, r2 = min(cs), max(cs), min(rs), max(rs)
        rect_cells(v, c1, r1, c2, r2, "none", "#556070", 5, "4 3", 0.9)
        x1, _ = v.xy(c1, r1)
        x2, _ = v.xy(c2, r1)
        _, y1 = v.xy(c1, r1)
        text((x1 + x2) / 2, y1 - 12, ref, 10, "middle", True, "#334")
    for (c, r, s) in ((37, 2, "+24"), (37, 4, "−"), (37, 15, "+V"), (37, 17, "−"), (36, 6, "LM+"),
                      (36, 8, "LM−"), (15, 10, "9V"), (14, 10, "−"), (26, 19, "CLK0"), (37, 19, "RF"),
                      (18, 9, "PTT")):
        x, y = v.xy(c, r)
        text(x + (14 if v.mirror else -14), y + 4, s, 9.5, "start" if v.mirror else "end", True, "#8a1c1c")


def legend(x, y):
    rows = [
        ("Lista de material", None, True),
        ("Placa universal ilhada (ilhas separadas), passo 2,54 mm,", None, False),
        ("fenolite ou fibra de vidro, 10 × 15 cm (usa 40 × 26 furos ≈ 10 × 7 cm;", None, False),
        ("a sobra fixa o Si5351, o DS3231 e o LM2596).", None, False),
        ("", None, False),
        ("R2, R4, R5  4,7 kΩ  amarelo · violeta · vermelho · ouro", "4,7 kΩ", False),
        ("R3          10 kΩ  marrom · preto · laranja · ouro", "10 kΩ", False),
        ("R6, R8      100 Ω  marrom · preto · marrom · ouro", "100 Ω", False),
        ("R7           68 Ω  azul · cinza · preto · ouro", "68 Ω", False),
        ("  (resistores 1/4 W; filme metálico de 5 faixas: ver texto)", None, False),
        ("C1  220 nF  cerâmico/poliéster, marcado 224 (≥ 50 V)", "cap", False),
        ("C3  100 nF  cerâmico, marcado 104", "cap", False),
        ("Q1, Q3  2N2222A (TO-92)   Q2  IRF9540N (TO-220)", None, False),
        ("U1  barra fêmea 2 × 15 p/ o Nano", None, False),
        ("H1, H2  barra macho 4 pinos (cabos Dupont)", None, False),
        ("J1, J3  borne KRE 2 vias passo 5,08 mm", None, False),
        ("Fio de cobre estanhado 0,5 mm p/ as trilhas", None, False),
    ]
    for i, (s, key, bold) in enumerate(rows):
        yy = y + i * 19
        if key in RES_BANDS:
            for j, col in enumerate(RES_BANDS[key]):
                A(f'<rect x="{x + j * 7}" y="{yy - 10}" width="6" height="12" fill="{col}" stroke="#555" stroke-width="0.5"/>')
            text(x + 34, yy, s, 11.5, "start", False, BLK, False)
        elif key == "cap":
            A(f'<ellipse cx="{x + 12}" cy="{yy - 4}" rx="11" ry="7" fill="#e9a23b" stroke="#8a5a12"/>')
            text(x + 34, yy, s, 11.5, "start", False, BLK, False)
        else:
            text(x, yy, s, 15 if bold else 11.5, "start", bold, BLK, False)


def connections(x, y):
    rows = [
        ("Ligações para fora da placa", True),
        ("J1 +/−      fonte 19–24 V (carregador de notebook)", False),
        ("J2 LM+/LM−  entrada do LM2596 (IN+ / IN−)", False),
        ("J7 9V/−     saída do LM2596 (OUT+ / OUT−) → ajuste 9 V", False),
        ("            ANTES de encaixar o Nano", False),
        ("H1          Si5351: VIN · GND · SCL · SDA (Dupont)", False),
        ("H2          DS3231: VCC · GND · SCL · SDA (opcional)", False),
        ("J5 CLK0/GND coaxial fino curto do CLK0 do Si5351", False),
        ("J6 RF/GND   coaxial p/ entrada RF do módulo 2 W", False),
        ("J3 +V/−     alimentação do módulo 2 W (chaveada)", False),
        ("J4 PTT/GND  só na fase 2b (linear); agora livre", False),
        ("", False),
        ("Saída do módulo 2 W → filtro passa-baixa (caixa", False),
        ("metálica separada) → antena. Ver beacon-filtro.png.", False),
    ]
    for i, (s, bold) in enumerate(rows):
        text(x, y + i * 19, s, 15 if bold else 11.5, "start", bold, BLK, False)


def notes(x, y):
    rows = [
        ("Como montar", True),
        ("1. Lado dos componentes: encaixe cada peça na posição (coluna 1–40, linha A–Z). Atenção: na vista de baixo", False),
        ("   a placa está espelhada (coluna 1 à direita); confira sempre pelos números das bordas.", False),
        ("2. Lado da solda: solde as pernas e faça as trilhas com fio estanhado deitado sobre as ilhas (ou pontes de", False),
        ("   solda entre ilhas vizinhas). Cada cor é uma ligação; trilhas de cores diferentes nunca se tocam.", False),
        ("3. Antes de encaixar o Nano: ligue a fonte, ajuste o LM2596 para 9 V em J7 e confira 0 V entre J3 + e −.", False),
        ("4. Os nomes dos pinos estão escritos nas placas do Nano, do Si5351 e do DS3231: ligue pelos nomes.", False),
        ("   2N2222A (TO-92, E-B-C de frente): lado chato p/ a esquerda, E embaixo. IRF9540N de frente: G-D-S.", False),
        ("   Há 2N2222 com outra ordem de pinos: confira no datasheet do que você comprar.", False),
        ("5. Área livre (colunas 1–10, linhas N–X): dá para fixar o Si5351 com espaçadores, perto de J5.", False),
        ("6. Teste com USB (sem a fonte): LED D13 pisca a ID. Depois fonte + carga fantasma de 50 Ω na saída do filtro.", False),
    ]
    for i, (s, bold) in enumerate(rows):
        text(x, y + i * 19, s, 15 if bold else 12, "start", bold, BLK, False)


def main(path):
    errs = check()
    if errs:
        raise SystemExit("layout errors:\n" + "\n".join(errs))
    A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
      'font-family="Arial, Helvetica, sans-serif" font-size="13">')
    A('<title>Placa do beacon 6 m</title>')
    A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    text(W / 2, 36, "Beacon 6 m PU7NOW/B — montagem em placa universal", 22, "middle", True)
    text(W / 2, 59, "Nano · Si5351 · DS3231 · LM2596 · atenuador 10 dB · chaveamento suave · PTT   "
         "(o filtro passa-baixa fica numa caixa metálica à parte)", 13, "middle", False, GREY)
    top = View(60, 140, False)
    draw_board(top, "Vista por cima (lado dos componentes)", "coluna 1 à esquerda · linhas A–Z")
    draw_top(top)
    free_area(top)
    bot = View(60, 860, True)
    draw_board(bot, "Vista por baixo (lado da solda) — espelhada", "vire a placa da esquerda para a direita: "
               "a coluna 1 fica à direita")
    draw_bottom(bot)
    legend(960, 150)
    connections(960, 520)
    notes(60, 1500)
    A('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
