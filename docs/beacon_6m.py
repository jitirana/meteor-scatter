#!/usr/bin/env python3
"""Draw the 6 m beacon PU7NOW/B: block chain, soft keying + PTT, 6 m low-pass filter.

    python3 docs/beacon_6m.py docs/beacon-6m.svg

Labels in Portuguese.
"""
import html
import math
import sys

W, H = 1400, 1180
RED, BLK, GREY, BLUE, GREEN, ORANGE = "#d62728", "#222", "#55606e", "#1f5fa8", "#2f7d4f", "#b85c00"
o = []
A = o.append
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="Arial, Helvetica, sans-serif" font-size="14">')
A('<title>Beacon 6 m PU7NOW/B</title>')
A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    fw = ' font-weight="bold"' if bold else ''
    A(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw} '
      f'stroke="#ffffff" stroke-width="4" paint-order="stroke">{html.escape(s, quote=False)}</text>')


def panel(x, y, w, h, title, sub="", fill="#fafbfc", stroke="#c9ced6"):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    text(x + 20, y + 28, title, 15, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


def line(d, color=BLK, w=2, dash=""):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linejoin="round" '
      f'stroke-linecap="round"{da}/>')


def dot(x, y, color=BLK):
    A(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{color}"/>')


def box(x, y, w, h, title, lines=(), fill="#eef3fa", stroke=BLUE):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>')
    text(x + w / 2, y + 22, title, 13.5, "middle", True)
    for i, s in enumerate(lines):
        text(x + w / 2, y + 41 + i * 16, s, 11.5, "middle", False, GREY)


def arrow(x1, y1, x2, y2, color=BLK, label="", w=2.2):
    line(f"M{x1} {y1} L{x2} {y2}", color, w)
    ang = math.atan2(y2 - y1, x2 - x1)
    p = [(x2, y2), (x2 - 10 * math.cos(ang - 0.4), y2 - 10 * math.sin(ang - 0.4)),
         (x2 - 10 * math.cos(ang + 0.4), y2 - 10 * math.sin(ang + 0.4))]
    A(f'<path d="M{p[0][0]} {p[0][1]} L{p[1][0]} {p[1][1]} L{p[2][0]} {p[2][1]} Z" fill="{color}"/>')
    if label:
        text((x1 + x2) / 2, min(y1, y2) - 6, label, 11, "middle", False, color)


def resistor_h(x, y, length, label, sub=""):
    """Horizontal resistor centred on the wire from x to x+length."""
    z = 34
    a = x + (length - z) / 2
    pts = [f"L{a} {y}"]
    for i in range(6):
        pts.append(f"L{a + (i + 0.5) * z / 6} {y + (-6 if i % 2 == 0 else 6)}")
    pts.append(f"L{a + z} {y} L{x + length} {y}")
    line(f"M{x} {y} " + " ".join(pts))
    text(x + length / 2, y - 11, label, 11.5, "middle", True)
    if sub:
        text(x + length / 2, y + 22, sub, 10.5, "middle", False, GREY)


def resistor_v(x, y, length, label, anchor="start"):
    z = 34
    a = y + (length - z) / 2
    pts = [f"L{x} {a}"]
    for i in range(6):
        pts.append(f"L{x + (-6 if i % 2 == 0 else 6)} {a + (i + 0.5) * z / 6}")
    pts.append(f"L{x} {a + z} L{x} {y + length}")
    line(f"M{x} {y} " + " ".join(pts))
    text(x + (12 if anchor == "start" else -12), y + length / 2 + 4, label, 11.5, anchor, True)


def cap_v(x, y, length, label, anchor="start"):
    m = y + length / 2
    line(f"M{x} {y} L{x} {m - 4} M{x - 11} {m - 4} L{x + 11} {m - 4} M{x - 11} {m + 4} L{x + 11} {m + 4} "
         f"M{x} {m + 4} L{x} {y + length}")
    text(x + (16 if anchor == "start" else -16), m + 4, label, 11.5, anchor, True)


def ground(x, y):
    line(f"M{x} {y} L{x} {y + 8} M{x - 10} {y + 8} L{x + 10} {y + 8} M{x - 6} {y + 12} L{x + 6} {y + 12} "
         f"M{x - 2} {y + 16} L{x + 2} {y + 16}")


def inductor_h(x, y, length, label, sub=""):
    n = 4
    z = 48
    a = x + (length - z) / 2
    d = f"M{x} {y} L{a} {y} "
    for i in range(n):
        d += f"A{z / n / 2} {z / n / 2} 0 0 1 {a + (i + 1) * z / n} {y} "
    d += f"L{x + length} {y}"
    line(d)
    text(x + length / 2, y - 16, label, 11.5, "middle", True)
    if sub:
        text(x + length / 2, y + 20, sub, 10.5, "middle", False, GREY)


text(W / 2, 40, "Beacon 6 m PU7NOW/B — 50,067 MHz (depois 50,069) — CW, até 100 W na saída", 21, "middle", True)
text(W / 2, 64, "Nano + relógio DS3231 dão a hora e a identificação; o Si5351 gera a portadora; o chaveamento suave evita "
     "cliques; o filtro tira as harmônicas (a 2ª cai em 100 MHz, no FM).", 13, "middle", False, GREY)

# ===================== 1. chain =====================
panel(30, 85, 1340, 300, "1. Cadeia do transmissor", "fase 2a: até o módulo de 2 W (sem linear)   ·   "
      "fase 2b: com amplificador linear comprado (PTT)")
y0 = 160
box(50, y0, 150, 82, "Relógio DS3231", ["I2C: A4/A5 (0x68)", "ou GPS, ou nenhum", "(TIME_SOURCE)"], "#f4f6f8", GREY)
box(250, y0, 160, 82, "Arduino Nano", ["ID + horário", "D6 KEY · D7 PTT", "A4/A5 → Si5351"], "#f4f6f8", GREY)
box(460, y0, 140, 82, "Si5351", ["CLK0 50,067 MHz", "onda quadrada"])
box(645, y0, 120, 82, "Atenuador", ["10 dB (π)", "100/68/100 Ω"])
box(810, y0, 150, 82, "Módulo 2 W", ["1–930 MHz", "entrada ≤ 0 dBm", "15–30 V chaveado"])
box(1005, y0, 140, 82, "Filtro PB 6 m", ["7 polos", "corte ~58 MHz"], "#eef7ee", GREEN)
box(1190, y0, 160, 82, "Antena 6 m", ["delta loop (PU2OKE)", "antena-delta.png"], "#f4f6f8", GREY)
for x1, x2 in ((200, 250), (410, 460), (600, 645), (765, 810), (960, 1005), (1145, 1190)):
    arrow(x1, y0 + 41, x2, y0 + 41)
text(1167, y0 + 33, "RG-58", 10.5, "middle", False, GREY)
# keying stage under the module
box(810, 285, 150, 70, "Chaveamento suave", ["P-MOSFET + RC", "subida/descida 4–8 ms"], "#fff4e8", ORANGE)
arrow(885, 285, 885, y0 + 82, ORANGE)
line(f"M330 {y0 + 82} L330 320 L810 320", ORANGE, 2)
A(f'<path d="M810 320 l-10 -5 l0 10 Z" fill="{ORANGE}"/>')
text(560, 314, "D6 KEY (alto = portadora)", 11.5, "middle", False, ORANGE)
# linear option
box(1005, 285, 345, 70, "Fase 2b: linear de 6 m comprado", ["entre o filtro e a antena; PTT pelo D7",
                                                           "ex.: Xiegu XPA125B (entrada ≤ 5 W, 6 m ≈ 80–90 W)"],
    "#f7f0fb", "#7a4ea3")
line(f"M370 {y0 + 82} L370 372 L1177 372 L1177 355", "#7a4ea3", 2, "6 4")
text(760, 367, "D7 PTT (alto = TX) → transistor → PTT do linear", 11.5, "middle", False, "#7a4ea3")

# ===================== 2. soft keying =====================
panel(30, 405, 660, 505, "2. Chaveamento suave + PTT", "liga a alimentação do módulo de 2 W em rampa (sem cliques)")
VY = 488                                                   # +V rail
line(f"M70 {VY} L560 {VY}", RED, 2.5)
text(70, VY - 8, "+V do módulo (15–30 V, ex. 24 V)", 12, "start", True, RED)
# P-MOSFET source at the rail, drain down to the module
qx, qy = 420, 520
line(f"M{qx} {VY} L{qx} {qy - 20}")                       # source
A(f'<circle cx="{qx - 4}" cy="{qy}" r="30" fill="none" stroke="{BLK}" stroke-width="1.8"/>')
line(f"M{qx - 16} {qy - 18} L{qx - 16} {qy + 18}", BLK, 3)  # channel
line(f"M{qx - 24} {qy - 14} L{qx - 24} {qy + 14}")         # gate plate
line(f"M{qx - 16} {qy - 12} L{qx} {qy - 12} L{qx} {qy - 20}")
line(f"M{qx - 16} {qy + 12} L{qx} {qy + 12} L{qx} {qy + 40}")
text(qx + 32, qy - 4, "Q2  IRF9540N", 12, "start", True)
text(qx + 32, qy + 12, "(P-MOSFET)", 11, "start", False, GREY)
text(qx + 6, qy - 24, "S", 10.5, "start", False, GREY)
text(qx + 6, qy + 36, "D", 10.5, "start", False, GREY)
# drain -> module
line(f"M{qx} {qy + 40} L{qx} 590 L600 590")
arrow(600, 590, 640, 590)
text(640, 580, "+V para o módulo 2 W", 11.5, "end", True)
dot(qx, 590)
# gate node
gx = qx - 24
gy = qy
line(f"M{gx} {gy} L300 {gy}")
dot(300, gy)
resistor_v(300, VY, gy - VY, "R4 4,7 kΩ", "end")          # gate-source pull-up
dot(300, VY)
# Miller cap drain-gate
cap_v(345, gy, 590 - gy, "C1 220 nF", "start")
dot(345, gy)
line(f"M345 590 L{qx} 590")
dot(345, 590)
# R3 gate -> Q1 collector
resistor_v(300, gy, 90, "R3 10 kΩ", "end")
q1x, q1y = 300, gy + 90
# Q1 NPN
A(f'<circle cx="{q1x}" cy="{q1y + 30}" r="24" fill="none" stroke="{BLK}" stroke-width="1.8"/>')
line(f"M{q1x} {q1y} L{q1x} {q1y + 12} L{q1x - 10} {q1y + 22}")
line(f"M{q1x - 12} {q1y + 18} L{q1x - 12} {q1y + 42}", BLK, 3)
line(f"M{q1x - 10} {q1y + 38} L{q1x} {q1y + 48} L{q1x} {q1y + 62}")
ground(q1x, q1y + 62)
text(q1x + 30, q1y + 34, "Q1 2N2222", 12, "start", True)
resistor_h(150, q1y + 30, 138, "R2 4,7 kΩ")
line(f"M138 {q1y + 30} L150 {q1y + 30}")
line(f"M{q1x - 12} {q1y + 30} L288 {q1y + 30}")
text(70, q1y + 34, "D6 KEY", 12.5, "start", True, ORANGE)
# PTT transistor
py = 820
text(70, py + 4, "D7 PTT", 12.5, "start", True, "#7a4ea3")
resistor_h(130, py, 138, "R5 4,7 kΩ")
A(f'<circle cx="{300}" cy="{py}" r="24" fill="none" stroke="{BLK}" stroke-width="1.8"/>')
line(f"M268 {py} L288 {py}")
line(f"M288 {py - 12} L288 {py + 12}", BLK, 3)
line(f"M290 {py - 6} L300 {py - 16} L300 {py - 40} L470 {py - 40}")
line(f"M290 {py + 6} L300 {py + 16} L300 {py + 30}")
ground(300, py + 30)
text(330, py + 4, "Q3 2N2222", 12, "start", True)
arrow(470, py - 40, 520, py - 40, "#7a4ea3")
text(528, py - 36, "PTT do linear", 12, "start", True, "#7a4ea3")
text(528, py - 20, "(fecha para o terra)", 10.5, "start", False, GREY)
notes = [
    "Q1 conduz → Q2 liga devagar: C1 (drain-gate) faz a rampa.",
    "Rampas ~4 ms (sobe) e ~8 ms (desce) com 24 V; confira no SDR",
    "(sem cliques = sem 'respingo' largo nas bordas dos traços).",
    "Vgs fica em −7,7 V com 24 V (limite do IRF9540N: ±20 V).",
]
for i, s_ in enumerate(notes):
    text(70, 702 + i * 17, s_, 11, "start", False, GREY)

# ===================== 3. low-pass filter =====================
panel(710, 405, 660, 505, "3. Filtro passa-baixa 6 m (7 polos, Chebyshev 0,1 dB, 50 Ω)",
      "entre o módulo de 2 W e a antena (ou a entrada do linear)")
fy = 560
gy2 = 700
line(f"M740 {gy2} L1340 {gy2}", BLK, 2)
text(740, fy - 10, "entrada", 11.5, "start", True)
text(1340, fy - 10, "saída", 11.5, "end", True)
# C1, C3, C5, C7 shunt; L2, L4, L6 series
shunts = [(785, "C1", "60 pF"), (925, "C3", "120 pF"), (1065, "C5", "120 pF"), (1205, "C7", "60 pF")]
series = [(785, 925, "L2", "195 nH"), (925, 1065, "L4", "215 nH"), (1065, 1205, "L6", "195 nH")]
line(f"M740 {fy} L785 {fy}")
for x1, x2, n, v in series:
    inductor_h(x1, fy, x2 - x1, f"{n} {v}")
line(f"M1205 {fy} L1340 {fy}")
for x, n, v in shunts:
    dot(x, fy)
    cap_v(x, fy, gy2 - fy, f"{n} {v}")
text(1040, 735, "Cerâmicos classe 1 (NP0, SL, N750), ≥ 500 V, ex. 121K 2KV. C1/C7 = 2 × 120 pF em série (60 pF).",
     11.5, "middle", False, GREY)
rows = [
    ("b", "Bobinas: fio esmaltado 1 mm, 6 espiras, forma de 8 mm (broca), sem núcleo"),
    ("", "L2 e L6 (195 nH): espiras afastadas → comprimento ~11 mm"),
    ("", "L4 (215 nH): comprimento ~9 mm"),
    ("", "Ajuste fino: esticar a bobina diminui a indutância; apertar aumenta."),
    ("", "Com NanoVNA: perda < 0,5 dB em 50,07 MHz, > 40 dB em 100 MHz."),
    ("b", "Por que é obrigatório: o Si5351 gera onda quadrada; a 2ª harmônica"),
    ("", "(100,13 MHz) cai na faixa FM — inclusive no nosso receptor de meteoros."),
]
for i, (k, s_) in enumerate(rows):
    text(735, 770 + i * 19, s_, 12, "start", k == "b")

# ===================== 4. notes =====================
panel(30, 930, 1340, 225, "4. Montagem e cuidados", fill="#eef7ee", stroke="#9cc5a6")
tips = [
    "Licença PU7NOW (classe C, beacon): 6 m, CW, até 100 W na saída do TX. Segmento de beacons 50,060–50,080 MHz.",
    "ID automática a cada 2 min (UTC): \"VVV DE PU7NOW/B HI03LJ\" a 12 WPM (~25 s), depois portadora contínua.",
    "Horário: 00–08 h local por padrão (WINDOW_START_H / WINDOW_END_H no sketch). Sem hora válida não transmite.",
    "Si5351 em CLK0_DRIVE 0 (2 mA) + atenuador de 10 dB: a entrada do módulo fica abaixo de 0 dBm. Suba o drive só medindo.",
    "Teste primeiro numa carga fantasma de 50 Ω (TIME_NONE transmite assim que liga). Meça a frequência e calibre XTAL_HZ.",
    "O beacon e o receptor de FM (fmwatch) na mesma casa: escolha um canal FM longe de 100,13 MHz e afaste as antenas.",
    "Linear comprado: rode bem abaixo do máximo (portadora contínua aquece); ventilação; fonte de 13,8 V com folga.",
]
for i, s_ in enumerate(tips):
    text(50, 980 + i * 23, "• " + s_, 12.5)
A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
