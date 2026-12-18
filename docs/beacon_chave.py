#!/usr/bin/env python3
"""Soft-keying (and PTT) of the 2 W module as a separate small board: schematic, terminal-strip build and a
perfboard layout (component side and solder side). For a Nano + Si5351 already built on their own board.

    python3 docs/beacon_chave.py docs/beacon-chave.svg

The perfboard layout is data (parts, nets, solder traces) and `check()` verifies it: every net joined, no two
nets on one hole. Labels in Portuguese.
"""
import html
import sys

COLS, ROWS = 22, 10                        # holes used (pitch 2.54 mm)
ROW_NAMES = "ABCDEFGHIJ"

# ref: (kind, pins {name: (col, row)}, value, label)
PARTS = {
    "JN": ("pads", {"D6": (0, 1), "D7": (0, 5), "GND": (0, 7)}, "do Nano", ""),
    "J4": ("pads", {"PTT": (0, 4), "GND": (0, 8)}, "PTT", "fase 2b"),
    "R2": ("res", {"1": (2, 1), "2": (6, 1)}, "4,7 kΩ", ""),
    "Q1": ("to92v", {"C": (7, 0), "B": (7, 1), "E": (7, 2)}, "2N2222", ""),
    "R3": ("res", {"1": (8, 0), "2": (12, 0)}, "10 kΩ", ""),
    "R4": ("res", {"1": (13, 1), "2": (17, 1)}, "4,7 kΩ", ""),
    "C1": ("cap", {"1": (11, 3), "2": (11, 6)}, "220 nF", "224"),
    "Q2": ("to220", {"G": (12, 4), "D": (13, 4), "S": (14, 4)}, "IRF9540N", ""),
    "C5": ("cap", {"1": (15, 4), "2": (15, 5)}, "100 nF", "104"),
    "C4": ("elec", {"+": (19, 4), "-": (19, 6)}, "1000 µF", "≥ 35 V"),
    "J1": ("terminal", {"+": (21, 3), "-": (21, 5)}, "entrada", "19,5 V"),
    "C6": ("cap", {"1": (14, 6), "2": (14, 7)}, "100 nF", "104"),
    "J3": ("terminalh", {"+": (13, 8), "-": (15, 8)}, "saída", "módulo 2 W"),
    "R5": ("res", {"1": (2, 5), "2": (6, 5)}, "4,7 kΩ", ""),
    "Q3": ("to92v", {"C": (7, 4), "B": (7, 5), "E": (7, 6)}, "2N2222", ""),
}

NETS = {
    "KEY": ["JN.D6", "R2.1"],
    "Q1B": ["R2.2", "Q1.B"],
    "Q1C": ["Q1.C", "R3.1"],
    "GATE": ["R3.2", "R4.1", "C1.1", "Q2.G"],
    "+VIN": ["R4.2", "Q2.S", "C5.1", "C4.+", "J1.+"],
    "+VSW": ["Q2.D", "C1.2", "C6.1", "J3.+"],
    "GND": ["JN.GND", "J4.GND", "Q1.E", "Q3.E", "C5.2", "C4.-", "J1.-", "C6.2", "J3.-"],
    "PTTIN": ["JN.D7", "R5.1"],
    "Q3B": ["R5.2", "Q3.B"],
    "PTT": ["Q3.C", "J4.PTT"],
}

# Solder side: tinned wire / solder bridges along these hole paths (each step straight).
TRACES = {
    "KEY": [[(0, 1), (2, 1)]],
    "Q1B": [[(6, 1), (7, 1)]],
    "Q1C": [[(7, 0), (8, 0)]],
    "GATE": [[(12, 0), (12, 4)], [(12, 1), (13, 1)], [(11, 3), (12, 3)]],
    "+VIN": [[(14, 4), (14, 3), (21, 3)], [(17, 1), (17, 3)], [(15, 4), (15, 3)], [(19, 4), (19, 3)]],
    "+VSW": [[(13, 4), (13, 8)], [(11, 6), (14, 6)]],
    "GND": [[(0, 7), (0, 9), (21, 9)], [(7, 2), (8, 2), (8, 9)], [(7, 6), (7, 9)], [(15, 5), (15, 9)],
            [(14, 7), (15, 7)], [(19, 6), (19, 9)], [(21, 5), (21, 9)]],
    "PTTIN": [[(0, 5), (2, 5)]],
    "Q3B": [[(6, 5), (7, 5)]],
    "PTT": [[(7, 4), (0, 4)]],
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
    owner, pins_at, parent = {}, {}, {}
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
        if len({find(pin_xy(m)) for m in members}) != 1:
            errors.append(f"net {net} is not fully joined")
    for xy, p in pins_at.items():
        if xy not in owner:
            errors.append(f"{p} is not connected")
    return errors


# ------------------------------------------------------------------------------------------ drawing
W, H = 1500, 2070
P = 26                                     # px per hole on the perfboard views
BLK, GREY, RED, ORANGE, GREEN, PURPLE, BLUE = "#222", "#55606e", "#d62728", "#b85c00", "#2f7d4f", "#7a4ea3", "#1f5fa8"
NET_COLOR = {"GND": "#222222", "+VIN": RED, "+VSW": "#a8322d", "GATE": GREEN, "KEY": ORANGE, "PTTIN": PURPLE,
             "PTT": PURPLE}
RES_BANDS = {"4,7 kΩ": ["#f2d21b", "#8b3fc4", "#d62728", "#c8a23a"],
             "10 kΩ": ["#7b4a1e", "#111", "#ff8c00", "#c8a23a"]}
o = []
A = o.append


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK, halo=True):
    fw = ' font-weight="bold"' if bold else ''
    hl = ' stroke="#ffffff" stroke-width="3.5" paint-order="stroke"' if halo else ''
    A(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw}{hl}>'
      f'{html.escape(s, quote=False)}</text>')


def line(d, color=BLK, w=2, dash=""):
    if not isinstance(d, str):
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in d)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round" '
      f'stroke-linejoin="round"{da}/>')


def dot(x, y, color=BLK):
    A(f'<circle cx="{x}" cy="{y}" r="3.6" fill="{color}"/>')


def panel(x, y, w, h, title, sub=""):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#fafbfc" stroke="#c9ced6" stroke-width="1.5"/>')
    text(x + 20, y + 28, title, 15.5, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


# ---------------------------------------------------------------- schematic symbols
def res_h(x1, x2, y, label, sub=""):
    m, L = (x1 + x2) / 2, 44
    d = f"M{x1} {y} L{m - L / 2} {y} "
    for i in range(6):
        d += f"L{m - L / 2 + (i + 0.5) * L / 6} {y + (-7 if i % 2 == 0 else 7)} "
    d += f"L{m + L / 2} {y} L{x2} {y}"
    line(d)
    text(m, y - 13, label, 11.5, "middle", True)
    if sub:
        text(m, y + 22, sub, 10.5, "middle", False, GREY)


def res_v(x, y1, y2, label, anchor="end"):
    m, L = (y1 + y2) / 2, 44
    d = f"M{x} {y1} L{x} {m - L / 2} "
    for i in range(6):
        d += f"L{x + (-7 if i % 2 == 0 else 7)} {m - L / 2 + (i + 0.5) * L / 6} "
    d += f"L{x} {m + L / 2} L{x} {y2}"
    line(d)
    text(x + (-14 if anchor == "end" else 14), m + 4, label, 11.5, anchor, True)


def cap_v(x, y1, y2, label, anchor="start", polar=False):
    m = (y1 + y2) / 2
    line(f"M{x} {y1} L{x} {m - 4} M{x - 11} {m - 4} L{x + 11} {m - 4} M{x - 11} {m + 4} L{x + 11} {m + 4} "
         f"M{x} {m + 4} L{x} {y2}")
    if polar:
        text(x - 14, m - 6, "+", 12, "middle", True)
    text(x + (16 if anchor == "start" else -16), m + 4, label, 11.5, anchor, True)


def ground(x, y):
    line(f"M{x - 10} {y} L{x + 10} {y} M{x - 6} {y + 5} L{x + 6} {y + 5} M{x - 2} {y + 10} L{x + 2} {y + 10}")


def npn(x, y, label):
    """Base at (x-24, y); collector up at (x, y-30); emitter down at (x, y+30)."""
    A(f'<circle cx="{x - 4}" cy="{y}" r="22" fill="none" stroke="{BLK}" stroke-width="1.6"/>')
    line(f"M{x - 24} {y} L{x - 14} {y}")
    line(f"M{x - 14} {y - 12} L{x - 14} {y + 12}", BLK, 3)
    line(f"M{x - 14} {y - 5} L{x} {y - 16} L{x} {y - 30}")
    line(f"M{x - 14} {y + 5} L{x} {y + 16} L{x} {y + 30}")
    A(f'<path d="M{x} {y + 16} l-8 -1 l4 -6 z" fill="{BLK}"/>')
    text(x + 24, y + 4, label, 11.5, "start", True)


def pmos(x, y, label):
    """Gate at (x-34, y); source up at (x, y-34); drain down at (x, y+34)."""
    A(f'<circle cx="{x - 6}" cy="{y}" r="26" fill="none" stroke="{BLK}" stroke-width="1.6"/>')
    line(f"M{x - 34} {y} L{x - 20} {y} M{x - 20} {y - 12} L{x - 20} {y + 12}")
    line(f"M{x - 14} {y - 14} L{x - 14} {y + 14}", BLK, 3)
    line(f"M{x - 14} {y - 10} L{x} {y - 10} L{x} {y - 34} M{x - 14} {y + 10} L{x} {y + 10} L{x} {y + 34}")
    line(f"M{x - 14} {y} L{x} {y} L{x} {y - 10}")
    A(f'<path d="M{x - 6} {y} l-6 -4 l0 8 z" fill="{BLK}" transform="rotate(180 {x - 9} {y})"/>')
    text(x + 26, y - 2, label, 11.5, "start", True)
    text(x + 26, y + 12, "P-MOSFET", 10.5, "start", False, GREY)
    text(x + 8, y - 22, "S", 10, "start", False, GREY)
    text(x + 8, y + 28, "D", 10, "start", False, GREY)
    text(x - 40, y - 6, "G", 10, "end", False, GREY)


def schematic():
    panel(30, 85, 860, 520, "1. Esquema", "o Nano liga D6 (KEY) e D7 (PTT); a placa chaveia os 19,5 V do módulo de 2 W "
          "devagar, sem cliques")
    vy = 160                                     # +VIN rail
    line(f"M70 {vy} L860 {vy}", RED, 2.5)
    text(70, vy - 10, "+19,5 V entrada (J1 +, do carregador)", 12, "start", True, RED)
    # input capacitors
    for x, lab, pol in ((720, "C4 1000 µF ≥ 35 V", True), (800, "", False)):
        dot(x, vy)
        cap_v(x, vy, vy + 90, lab, "end" if pol else "start", pol)
        ground(x, vy + 90)
    text(816, vy + 49, "C5 104", 11.5, "start", True)
    # Q2
    qx, qy = 520, 270
    dot(qx, vy)
    line(f"M{qx} {vy} L{qx} {qy - 34}")
    pmos(qx, qy, "Q2 IRF9540N")
    out_y = 420
    line(f"M{qx} {qy + 34} L{qx} {out_y} L860 {out_y}", "#a8322d", 2.5)
    dot(qx, out_y)
    text(860, out_y - 10, "+V chaveado → J3 + (módulo 2 W)", 12, "end", True, "#a8322d")
    dot(820, out_y)
    cap_v(820, out_y, out_y + 50, "C6 104", "start")
    ground(820, out_y + 50)
    # gate node
    gx = qx - 34
    nx = 380
    line(f"M{gx} {qy} L{nx} {qy}")
    dot(nx, qy)
    res_v(nx, vy, qy, "R4 4,7 kΩ")
    dot(nx, vy)
    cx_ = 440
    dot(cx_, qy)
    cap_v(cx_, qy, out_y, "C1", "start")
    text(cx_ + 16, (qy + out_y) / 2 + 19, "220 nF", 10.5, "start", False, GREY)
    line(f"M{cx_} {out_y} L{qx} {out_y}")
    dot(cx_, out_y)
    res_v(nx, qy, qy + 100, "R3 10 kΩ")
    q1x, q1y = nx, qy + 130
    npn(q1x, q1y, "Q1 2N2222")
    ground(q1x, q1y + 30)
    res_h(170, q1x - 24, q1y, "R2 4,7 kΩ")
    line(f"M110 {q1y} L170 {q1y}")
    text(70, q1y + 4, "D6", 12.5, "start", True, ORANGE)
    text(70, q1y + 20, "KEY", 10.5, "start", True, ORANGE)
    # PTT
    py = 530
    q3x = nx
    npn(q3x, py, "Q3 2N2222")
    ground(q3x, py + 30)
    res_h(170, q3x - 24, py, "R5 4,7 kΩ")
    line(f"M110 {py} L170 {py}")
    text(70, py + 4, "D7", 12.5, "start", True, PURPLE)
    text(70, py + 20, "PTT", 10.5, "start", True, PURPLE)
    line(f"M{q3x} {py - 30} L{q3x} {py - 44} L600 {py - 44}", PURPLE, 2)
    text(608, py - 40, "J4 PTT → linear (fase 2b, opcional)", 11.5, "start", True, PURPLE)
    text(608, py - 25, "fecha para o terra quando D7 = alto", 10.5, "start", False, GREY)
    text(70, 590, "GND do Nano, da fonte e do módulo: todos juntos (J1 −, J3 −, JN GND).", 11.5, "start", False, GREY)


def notes_panel():
    panel(910, 85, 560, 520, "Como funciona e por quê")
    rows = [
        ("D6 alto → Q1 conduz → o gate do Q2 desce devagar:", False),
        ("C1 (entre dreno e gate) segura a tensão e faz uma", False),
        ("rampa de alguns ms. A alimentação do módulo sobe e", False),
        ("desce suave, então a portadora não dá cliques.", False),
        ("", False),
        ("Vgs ≈ −6 V com 19,5 V (R4/R3): Q2 conduz bem e", False),
        ("fica longe do limite de ±20 V do IRF9540N.", False),
        ("", False),
        ("C4 1000 µF fica na ENTRADA (antes do Q2): ele dá a", True),
        ("corrente do pico de partida, e o carregador não sente", False),
        ("o degrau. Na saída, só o C6 104 (perto do módulo).", False),
        ("", False),
        ("Q2 só dissipa nas rampas: não precisa de dissipador.", False),
        ("", False),
        ("Ligações com a placa do Nano + Si5351 (3 fios):", True),
        ("D6 → JN D6 · D7 → JN D7 · GND → JN GND", False),
        ("O 7805 continua ligado direto na fonte, antes desta placa.", False),
        ("O PTT (Q3, R5, J4) é só para a fase 2b; pode deixar", False),
        ("de fora agora.", False),
    ]
    for i, (s, b) in enumerate(rows):
        text(930, 140 + i * 22, s, 12.5, "start", b)


# ---------------------------------------------------------------- terminal strip
def strip():
    panel(30, 625, 1440, 600, "2. Montagem em ponte de terminais (barra de 9 terminais para solda) — vista de frente",
          "só há solda nos terminais: nenhuma perna cruza outra · transistores na ponta de cima, resistores e "
          "capacitores na ponta de baixo do mesmo terminal")
    x0, sp, by = 150, 140, 925                  # first lug x, lug pitch, top of the strip base
    xs = [x0 + i * sp for i in range(9)]
    top, bot = by - 26, by + 52                 # tips of the upper and lower tags
    # (name, colour, outside wire)
    lugs = [("GND fonte", BLK, "← − fonte e − módulo"), ("+19,5 V", RED, "← + fonte"),
            ("+V saída", "#a8322d", "→ + módulo 2 W"), ("GATE", GREEN, ""), ("Q1 C", GREY, ""),
            ("Q1 B", GREY, ""), ("GND Nano", BLK, "← GND do Nano"), ("Q3 B", GREY, ""),
            ("PTT", PURPLE, "→ PTT do linear")]
    A(f'<rect x="{x0 - 60}" y="{by + 4}" width="{xs[-1] - x0 + 120}" height="34" rx="4" fill="#5a4632" '
      f'stroke="#2b2015"/>')
    for i, x in enumerate(xs):
        A(f'<rect x="{x - 7}" y="{by - 30}" width="14" height="{bot - by + 34}" rx="3" fill="#d9dde1" stroke="#666"/>')
        A(f'<circle cx="{x}" cy="{by - 20}" r="4" fill="#fafbfc" stroke="#666"/>')
        A(f'<circle cx="{x}" cy="{bot - 8}" r="4" fill="#fafbfc" stroke="#666"/>')
        text(x, by + 26, str(i + 1), 13, "middle", True, "#ffffff", False)

    def lead(pts, w=2):
        line(pts, "#8a8a8a", w)

    def arc_part(a, b, depth, ref, value, kind, polar=False):
        """Two-lead part under the strip between lugs a and b (0-based), leads curving down from the tag tips."""
        xa, xb = xs[a], xs[b]
        mx, yb = (xa + xb) / 2, bot + depth
        half = 26 if kind == "elec" else 22
        line(f"M{xa} {bot} Q{xa} {yb} {mx - half} {yb}", "#8a8a8a", 2)
        line(f"M{xb} {bot} Q{xb} {yb} {mx + half} {yb}", "#8a8a8a", 2)
        if kind == "res":
            A(f'<rect x="{mx - 22}" y="{yb - 7}" width="44" height="14" rx="5" fill="#e6d3a8" stroke="#8a7350"/>')
            for i, col in enumerate(RES_BANDS[value]):
                A(f'<rect x="{mx - 15 + i * 8 + (4 if i == 3 else 0)}" y="{yb - 7}" width="4" height="14" fill="{col}"/>')
            text(mx, yb + 24, f"{ref} {value}", 11, "middle", True)
        elif kind == "cap":
            A(f'<ellipse cx="{mx}" cy="{yb}" rx="14" ry="10" fill="#e9a23b" stroke="#8a5a12"/>')
            text(mx, yb + 4, value, 9, "middle", True, "#3b2507", False)
            text(mx, yb + 25, ref, 11, "middle", True)
        else:
            A(f'<rect x="{mx - 26}" y="{yb - 14}" width="52" height="28" rx="6" fill="#1f3a93" stroke="#0d1d4a"/>')
            A(f'<rect x="{mx - 26}" y="{yb - 14}" width="10" height="28" fill="#c9d2e8"/>')
            text(mx - 18, yb + 4, "−", 12, "middle", True, "#1f3a93", False)
            text(mx + 4, yb + 4, "1000µ", 9.5, "middle", True, "#ffffff", False)
            text(mx + 34, yb + 5, "+", 14, "start", True, RED)
            text(mx, yb + 30, f"{ref} 1000 µF (+ no terminal 2)", 11, "middle", True)

    def hang_res(a, ref, value, wire, color):
        x = xs[a]
        lead([(x, bot), (x, bot + 40)])
        A(f'<rect x="{x - 7}" y="{bot + 40}" width="14" height="44" rx="5" fill="#e6d3a8" stroke="#8a7350"/>')
        for i, col in enumerate(RES_BANDS[value]):
            A(f'<rect x="{x - 7}" y="{bot + 47 + i * 8 + (4 if i == 3 else 0)}" width="14" height="4" fill="{col}"/>')
        lead([(x, bot + 84), (x, bot + 104)])
        A(f'<rect x="{x - 5}" y="{bot + 100}" width="10" height="22" rx="2" fill="#444"/>')
        line([(x, bot + 122), (x, bot + 150)], color, 3.5)
        text(x + 14, bot + 64, f"{ref} {value}", 11, "start", True)
        text(x + 14, bot + 114, "emenda com", 10, "start", False, GREY)
        text(x + 14, bot + 127, "espaguete termo", 10, "start", False, GREY)
        text(x + 14, bot + 148, wire, 11, "start", True, color)

    def to92(a, ref, flat_front):
        xa, xb, xc = xs[a], xs[a + 1], xs[a + 2]
        yb = top - 60
        names = ("E", "B", "C") if flat_front else ("C", "B", "E")
        for k, (x, n) in enumerate(((xa, names[0]), (xb, names[1]), (xc, names[2]))):
            lead([(xb - 12 + k * 12, yb), (x, top)])
            text(x + (10 if k < 2 else -10), top - 8, n, 10, "start" if k < 2 else "end", True)
        if flat_front:
            A(f'<path d="M{xb - 24} {yb} L{xb + 24} {yb} L{xb + 24} {yb - 30} L{xb - 24} {yb - 30} Z" '
              f'fill="#2b2b2b" stroke="#000"/>')
            text(xb, yb - 11, "chato", 9, "middle", False, "#dddddd", False)
            side = "lado chato p/ frente"
        else:
            A(f'<path d="M{xb - 24} {yb} L{xb + 24} {yb} L{xb + 24} {yb - 22} A 24 16 0 0 0 {xb - 24} {yb - 22} Z" '
              f'fill="#2b2b2b" stroke="#000"/>')
            text(xb, yb - 9, "redondo", 9, "middle", False, "#dddddd", False)
            side = "lado chato p/ trás"
        text(xb, yb - 52, f"{ref} 2N2222", 11.5, "middle", True)
        text(xb, yb - 39, side, 10, "middle", False, GREY)

    def to220(a):
        xa, xb, xc = xs[a], xs[a + 1], xs[a + 2]
        yb = top - 70
        for k, (x, n) in enumerate(((xa, "S"), (xb, "D"), (xc, "G"))):
            lead([(xb - 16 + k * 16, yb), (x, top)], 2.5)
            text(x + (10 if k < 2 else -10), top - 8, n, 10, "start" if k < 2 else "end", True)
        A(f'<rect x="{xb - 30}" y="{yb - 46}" width="60" height="46" rx="2" fill="#2b2b2b" stroke="#000"/>')
        A(f'<rect x="{xb - 30}" y="{yb - 70}" width="60" height="24" rx="3" fill="#bfc5cc" stroke="#666"/>')
        A(f'<circle cx="{xb}" cy="{yb - 58}" r="6" fill="#fafbfc" stroke="#666"/>')
        text(xb, yb - 20, "costas", 9.5, "middle", False, "#dddddd", False)
        text(xb, yb - 92, "Q2 IRF9540N", 11.5, "middle", True)
        text(xb, yb - 79, "letras p/ trás (S D G)", 10, "middle", False, GREY)

    # top side: transistors
    to220(1)
    to92(4, "Q1", False)
    to92(6, "Q3", True)
    # GND link on top: insulated wire from lug 1 over Q2 and Q1 down to lug 7 (between Q1 and Q3)
    jy = top - 205
    line([(xs[0], top), (xs[0], jy), (xs[6], jy), (xs[6], top)], "#1f5fa8", 4.5)
    text((xs[0] + xs[6]) / 2, jy + 20, "fio isolado (azul): terminal 1 ↔ terminal 7 — os dois são o GND", 11.5,
         "middle", True, BLUE)
    # bottom side: passives (nested, no crossings) and the two base resistors hanging down
    arc_part(0, 1, 34, "C5", "104", "cap")
    arc_part(0, 1, 92, "C4", "", "elec")
    arc_part(2, 3, 34, "C1", "224", "cap")
    arc_part(1, 3, 110, "R4", "4,7 kΩ", "res")
    arc_part(3, 4, 34, "R3", "10 kΩ", "res")
    hang_res(5, "R2", "4,7 kΩ", "fio do D6", ORANGE)
    hang_res(7, "R5", "4,7 kΩ", "fio do D7", PURPLE)
    # lug names and outside wires (no lines: only where to solder each wire)
    ty = bot + 185
    for i, (name, col, wire) in enumerate(lugs):
        text(xs[i], ty, f"{i + 1}  {name}", 11.5, "middle", True, col)
        if wire:
            text(xs[i], ty + 16, wire, 10.5, "middle", False, col)
    text(60, ty + 44, "Os fios de fora soldam no terminal indicado (pela ponta de baixo ou de cima, onde houver lugar). "
         "C6 (104) vai soldado direto nos bornes + e − do módulo de 2 W.", 11.5, "start", False, GREY)
    text(60, ty + 62, "Sem PTT agora? Deixe de fora Q3, R5 e o terminal 9 (o terminal 7 continua: é o GND do Nano "
         "e do Q1).", 11.5, "start", False, GREY)


# ---------------------------------------------------------------- perfboard
class View:
    def __init__(self, ox, oy, mirror):
        self.ox, self.oy, self.mirror = ox, oy, mirror

    def xy(self, c, r):
        cc = (COLS - 1 - c) if self.mirror else c
        return self.ox + cc * P + P / 2, self.oy + r * P + P / 2


def rect_cells(v, c1, r1, c2, r2, fill, stroke, rx=4, dash=""):
    x1, y1 = v.xy(c1, r1)
    x2, y2 = v.xy(c2, r2)
    x, y = min(x1, x2) - P / 2, min(y1, y2) - P / 2
    w, h = abs(x2 - x1) + P, abs(y2 - y1) + P
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
      f'stroke="{stroke}" stroke-width="1.6"{da}/>')
    return x, y, w, h


def board(v, title, sub, letters_left=True, letters_right=True):
    bw, bh = COLS * P, ROWS * P
    text(v.ox, v.oy - 44, title, 15, "start", True)
    text(v.ox, v.oy - 26, sub, 11.5, "start", False, GREY)
    A(f'<rect x="{v.ox - 8}" y="{v.oy - 8}" width="{bw + 16}" height="{bh + 16}" rx="6" '
      f'fill="{"#c9a46a" if not v.mirror else "#b8915a"}" stroke="#7d6235" stroke-width="1.5"/>')
    for c in range(COLS):
        x, _ = v.xy(c, 0)
        text(x, v.oy - 11, str(c + 1), 9, "middle", False, GREY, False)
    for r in range(ROWS):
        _, y = v.xy(0, r)
        if letters_left:
            text(v.ox - 14, y + 4, ROW_NAMES[r], 10, "end", False, GREY, False)
        if letters_right:
            text(v.ox + bw + 14, y + 4, ROW_NAMES[r], 10, "start", False, GREY, False)
    for c in range(COLS):
        for r in range(ROWS):
            x, y = v.xy(c, r)
            if v.mirror:
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8.5" fill="#d9a15f" stroke="#a8743a" stroke-width="0.6"/>')
            A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="#3b2b17"/>')


def board_top(v):
    for ref, (kind, pins, value, label) in PARTS.items():
        pts = list(pins.values())
        if kind == "pads":
            for name, (c, r) in pins.items():
                x, y = v.xy(c, r)
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#e8c26a" stroke="#7a5b12"/>')
                lab = name if ref == "JN" else ("PTT" if name == "PTT" else "GND")
                text(x - 26, y + 4, f"{lab}", 11, "end", True, ORANGE if name == "D6" else
                     PURPLE if name in ("D7", "PTT") else BLK)
            continue
        if kind in ("terminal", "terminalh"):
            (c1, r1), (c2, r2) = pts
            if kind == "terminal":
                rect_cells(v, c1 - 0.4, r1, c2 + 1.4, r2, "#2a7fc0", "#14507e", 3)
            else:
                rect_cells(v, c1, r1 - 0.4, c2, r2 + 1.4, "#2a7fc0", "#14507e", 3)
            for name, (c, r) in pins.items():
                x, y = v.xy(c, r)
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#e8c26a" stroke="#7a5b12"/>')
                text(x + (16 if kind == "terminal" else 0), y + (5 if kind == "terminal" else 26),
                     "+" if name == "+" else "−", 13, "middle", True, "#ffffff", False)
            gx, gy = v.xy(c1, r1)
            if kind == "terminal":
                text(gx + 50, gy + 18, f"{ref} {value}", 11.5, "start", True, "#8a1c1c")
                text(gx + 50, gy + 32, label, 10.5, "start", False, GREY)
            else:
                text(gx - 16, gy + 20, f"{ref} {value}", 11.5, "end", True, "#8a1c1c")
                text(gx - 16, gy + 34, label, 10.5, "end", False, GREY)
            continue
        if kind == "res":
            (x1, y1), (x2, y2) = v.xy(*pts[0]), v.xy(*pts[1])
            line([(x1, y1), (x2, y2)], "#8a8a8a", 2)
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            A(f'<rect x="{mx - 24}" y="{my - 7}" width="48" height="14" rx="5" fill="#e6d3a8" stroke="#8a7350"/>')
            for i, col in enumerate(RES_BANDS[value]):
                A(f'<rect x="{mx - 16 + i * 8 + (4 if i == 3 else 0)}" y="{my - 7}" width="4" height="14" fill="{col}"/>')
            text(mx, my - 12, f"{ref} {value}", 10.5, "middle", True)
            continue
        if kind == "cap":
            (x1, y1), (x2, y2) = v.xy(*pts[0]), v.xy(*pts[1])
            line([(x1, y1), (x2, y2)], "#8a8a8a", 2)
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            A(f'<ellipse cx="{mx}" cy="{my}" rx="10" ry="13" fill="#e9a23b" stroke="#8a5a12"/>')
            text(mx, my + 3.5, label, 8, "middle", True, "#3b2507", False)
            dx, anc = (-14, "end") if ref in ("C1", "C6") else (14, "start")
            text(mx + dx, my + 4, ref, 10.5, anc, True)
            continue
        if kind == "elec":
            (x1, y1), (x2, y2) = v.xy(*pts[0]), v.xy(*pts[1])
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            A(f'<circle cx="{mx}" cy="{my}" r="{P * 1.3}" fill="#1f3a93" stroke="#0d1d4a" opacity="0.92"/>')
            A(f'<path d="M{mx - P * 1.3} {my} A {P * 1.3} {P * 1.3} 0 0 0 {mx + P * 1.3} {my} Z" '
              f'fill="#c9d2e8" opacity="0.55"/>')
            for name, (c, r) in pins.items():
                x, y = v.xy(c, r)
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#cfcfcf"/>')
                text(x + 9, y + 4, name if name == "+" else "−", 12, "start", True, "#ffffff", False)
            text(mx, my + P * 1.3 + 14, "C4 1000 µF", 10.5, "middle", True)
            continue
        if kind == "to92v":
            x1, y1 = v.xy(*pts[0])
            _, y2 = v.xy(*pts[-1])
            A(f'<path d="M{x1 + 8} {y1 - 13} L{x1 + 8} {y2 + 13} A 34 30 0 0 1 {x1 + 8} {y1 - 13} Z" '
              f'fill="#2b2b2b" stroke="#000"/>')
            for name, (c, r) in pins.items():
                x, y = v.xy(c, r)
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#cfcfcf"/>')
                text(x + 15, y + 4, name, 10, "start", True)
            xe, ye = v.xy(*pts[-1])
            text(xe - 14, ye + 4, ref, 11, "end", True)
            continue
        if kind == "to220":
            x1, y1 = v.xy(*pts[0])
            x3, _ = v.xy(*pts[-1])
            A(f'<rect x="{x1 - 14}" y="{y1 - 7}" width="{x3 - x1 + 28}" height="13" fill="#2b2b2b" stroke="#000"/>')
            A(f'<rect x="{x1 - 14}" y="{y1 + 6}" width="{x3 - x1 + 28}" height="6" fill="#bfc5cc" stroke="#666"/>')
            for name, (c, r) in pins.items():
                x, y = v.xy(c, r)
                A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#cfcfcf"/>')
                text(x, y - 12, name, 10, "middle", True)
            text((x1 + x3) / 2, y1 + 28, "Q2 IRF9540N", 10.5, "middle", True)
            continue


def board_bottom(v):
    for net, paths in TRACES.items():
        col = NET_COLOR.get(net, "#4d5866")
        for path in paths:
            pts = [v.xy(c, r) for c, r in path]
            line(pts, "#cfd3d6", 10)
            line(pts, col, 3.4)
    for ref, (kind, pins, value, label) in PARTS.items():
        for name, (c, r) in pins.items():
            x, y = v.xy(c, r)
            A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="#9aa0a6" stroke="#555"/>')
    for c, r, s in ((0, 1, "D6"), (0, 5, "D7"), (0, 7, "GND"), (0, 4, "PTT"), (0, 8, "GND"), (21, 3, "+19,5"),
                    (21, 5, "−"), (13, 8, "+V"), (15, 8, "−")):
        x, y = v.xy(c, r)
        if c == 0:
            text(x + 14 if v.mirror else x - 14, y + 4, s, 10.5, "start" if v.mirror else "end", True, "#8a1c1c")
        elif r == 8:
            text(x, y + 26, s, 10.5, "middle", True, "#8a1c1c")
        else:
            text(x - 14 if v.mirror else x + 14, y + 4, s, 10.5, "end" if v.mirror else "start", True, "#8a1c1c")


def perfboard():
    panel(30, 1245, 1440, 470, "3. Montagem em placa universal ilhada (≈ 6 × 3 cm, 22 × 10 furos)",
          "à esquerda o lado dos componentes; à direita o lado da solda, espelhado (coluna 1 fica à direita)")
    top = View(110, 1360, False)
    board(top, "Lado dos componentes", "coluna 1 à esquerda", letters_left=False)
    board_top(top)
    bot = View(800, 1360, True)
    board(bot, "Lado da solda (espelhado)", "trilhas de fio estanhado; cada cor é uma ligação", letters_right=False)
    board_bottom(bot)
    text(60, 1670, "Trilhas: fio de cobre estanhado 0,5 mm deitado sobre as ilhas, ou ponte de solda entre ilhas "
         "vizinhas. Cores diferentes nunca se tocam. Os transistores TO-92 ficam com o lado chato para a direita.",
         11.5, "start", False, GREY)
    text(60, 1688, "A placa foi conferida contra o esquema pelo script (cada ligação fechada, nenhum curto).", 11.5,
         "start", False, GREY)


def bom():
    panel(30, 1735, 700, 310, "4. Material desta placa")
    rows = [
        "• Q1, Q3  2N2222A ou PN2222A (TO-92). Confira E-B-C no datasheet.",
        "• Q2  IRF9540N (TO-220), sem dissipador",
        "• R2, R4, R5  4,7 kΩ (amarelo · violeta · vermelho)",
        "• R3  10 kΩ (marrom · preto · laranja)",
        "• C1  220 nF (224), cerâmico ou poliéster ≥ 50 V",
        "• C4  1000 µF ≥ 35 V eletrolítico (cuidado com a polaridade)",
        "• C5, C6  100 nF (104)",
        "• Barra de 9 terminais para solda + fio isolado, ou placa ilhada ≈ 6 × 3 cm",
        "• J1, J3  borne KRE 2 vias (na placa) · fios para o Nano",
        "• Sem PTT agora: deixe de fora Q3, R5 e J4.",
    ]
    for i, s in enumerate(rows):
        text(50, 1790 + i * 24, s, 12.5)
    panel(750, 1735, 720, 310, "5. Teste antes de ligar o módulo")
    rows = [
        ("1. Sem o módulo, ligue os 19,5 V em J1 e o GND do Nano.", False),
        ("2. D6 em 0 V (ou fio solto): J3 + deve ficar perto de 0 V.", False),
        ("3. D6 em 5 V (fio do 5V do Nano): J3 + sobe para ~19,5 V.", False),
        ("4. Com o sketch rodando: a tensão em J3 + acompanha a", False),
        ("   portadora (o multímetro mostra ~19 V a maior parte do tempo).", False),
        ("5. Só então ligue o módulo de 2 W, com carga fantasma de 50 Ω", False),
        ("   na saída do filtro. Nunca ligue o módulo sem carga.", True),
        ("Regra do sketch: sem hora válida ou fora da janela, D6 fica", False),
        ("baixo e o módulo fica sem alimentação.", False),
    ]
    for i, (s, b) in enumerate(rows):
        text(770, 1790 + i * 24, s, 12.5, "start", b, RED if b else BLK)


def main(path):
    errs = check()
    if errs:
        raise SystemExit("layout errors:\n" + "\n".join(errs))
    A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
      'font-family="Arial, Helvetica, sans-serif" font-size="13">')
    A('<title>Chaveamento suave do beacon</title>')
    A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    text(W / 2, 38, "Beacon 6 m PU7NOW/B — chaveamento suave (+ PTT) em placa separada", 22, "middle", True)
    text(W / 2, 62, "para quem já tem o Nano + Si5351 montados: esta plaquinha liga a alimentação do módulo de 2 W "
         "em rampa, comandada pelo D6", 13, "middle", False, GREY)
    schematic()
    notes_panel()
    strip()
    perfboard()
    bom()
    A('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
