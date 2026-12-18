#!/usr/bin/env python3
"""Enclosure of the 6 m beacon: board, 2 W module and 7805 inside one metal box.

    python3 docs/beacon_caixa.py docs/beacon-caixa.svg

Positions of J1, J2, J3, J6, J7 and the Nano come from docs/beacon_pcb.py (hole pitch 2.54 mm).
Labels in Portuguese.
"""
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beacon_pcb  # noqa: E402

W, H = 1700, 1330
BLK, GREY, RED, ORANGE, GREEN, BLUE, PURPLE = "#222", "#55606e", "#d62728", "#e07b00", "#2f7d4f", "#1f5fa8", "#6d3fc0"
o = []
A = o.append

BOX_W, BOX_D, BOX_H = 220, 130, 60          # inside, mm
BOARD = (8, 15, 150, 100)                    # x, y, w, h in mm (board 15 x 10 cm)
HOLE0 = (3.0, 3.0)                           # first hole from the board corner, mm
MODULE = (168, 18, 42, 46)                   # 2 W module on the floor
S = 3.0                                      # px per mm (top view)
OX, OY = 110, 175


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    halo = "none" if color == "#ffffff" or color.startswith("#f") else "#ffffff"
    fw = ' font-weight="bold"' if bold else ''
    A(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw} '
      f'stroke="{halo}" stroke-width="4" paint-order="stroke">{html.escape(s, quote=False)}</text>')


def line(d, color=BLK, w=2, dash=""):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round" '
      f'stroke-linejoin="round"{da}/>')


def rect(x, y, w, h, fill, stroke=BLK, sw=1.5, rx=3, dash=""):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" '
      f'stroke-width="{sw}"{da}/>')


def panel(x, y, w, h, title, sub=""):
    rect(x, y, w, h, "#fafbfc", "#c9ced6", 1.5, 8)
    text(x + 20, y + 28, title, 15, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


def m(x, y):
    """mm inside the box -> px."""
    return OX + x * S, OY + y * S


def hole_mm(ref, pin):
    c, r = beacon_pcb.PARTS[ref][1][pin]
    return BOARD[0] + HOLE0[0] + c * 2.54, BOARD[1] + HOLE0[1] + r * 2.54


def dim(x1, y1, x2, y2, label):
    line(f"M{x1} {y1} L{x2} {y2}", GREY, 1.2)
    for x, y in ((x1, y1), (x2, y2)):
        if y1 == y2:
            line(f"M{x} {y - 6} L{x} {y + 6}", GREY, 1.2)
        else:
            line(f"M{x - 6} {y} L{x + 6} {y}", GREY, 1.2)
    if y1 == y2:
        text((x1 + x2) / 2, y1 - 7, label, 12, "middle", True, GREY)
    else:
        text(x1 + 10, (y1 + y2) / 2 + 4, label, 12, "start", True, GREY)


def wire(pts, color, w=3, dash=""):
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    line(d, color, w, dash)


A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="Arial, Helvetica, sans-serif" font-size="14">')
A('<title>Caixa do beacon 6 m</title>')
A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(W / 2, 38, "Beacon 6 m PU7NOW/B — montagem na caixa metálica", 22, "middle", True)
text(W / 2, 62, "placa, módulo de 2 W e 7805 numa caixa só · o filtro passa-baixa fica na caixinha dele "
     "(beacon-filtro.png), à parte, ligada por coaxial curto", 13, "middle", False, GREY)

# ============================================================ 1. top view
panel(30, 85, 1640, 600, "1. Vista de cima (tampa aberta)",
      f"caixa metálica, medidas por dentro ≈ {BOX_W / 10:.0f} × {BOX_D / 10:.0f} × {BOX_H / 10:.0f} cm · "
      "escala aproximada 1:1 em mm")
x0, y0 = m(0, 0)
x1, y1 = m(BOX_W, BOX_D)
rect(x0 - 8, y0 - 8, x1 - x0 + 16, y1 - y0 + 16, "#b9c0c8", "#6b7580", 2, 6)
rect(x0, y0, x1 - x0, y1 - y0, "#e9edf1", "#6b7580", 1.5, 2)
dim(x0, y1 + 34, x1, y1 + 34, f"{BOX_W} mm (por dentro)")
line(f"M1240 {y0} L1240 {y1}", GREY, 1.2)
for yy in (y0, y1):
    line(f"M1234 {yy} L1246 {yy}", GREY, 1.2)
text(1233, (y0 + y1) / 2 + 4, f"{BOX_D} mm", 12, "end", True, GREY)

# board
bx, by, bw, bh = BOARD
px, py = m(bx, by)
rect(px, py, bw * S, bh * S, "#c9a36b", "#8a6a3a", 1.5, 4)
text(px + bw * S / 2, py + bh * S - 10, "placa universal 15 × 10 cm", 12, "middle", True, "#5a3f17")
for hx, hy in ((bx + 4, by + 4), (bx + bw - 4, by + 4), (bx + 4, by + bh - 4), (bx + bw - 4, by + bh - 4)):
    cx, cy = m(hx, hy)
    A(f'<circle cx="{cx}" cy="{cy}" r="7" fill="#9aa3ab" stroke="#555"/><circle cx="{cx}" cy="{cy}" r="2.5" fill="#333"/>')
cx, cy = m(bx + bw - 4, by + 4)
text(cx - 12, cy + 24, "espaçador M3", 11, "end", True, GREY)

# Nano and its USB
n0 = hole_mm("U1", "T0")
n1 = hole_mm("U1", "B14")
nx, ny = m(n0[0] - 3, n0[1] - 3)
nx2, ny2 = m(n1[0] + 3, n1[1] + 3)
rect(nx, ny, nx2 - nx, ny2 - ny, "#1d4f8a", "#0e2c4f", 1.5, 4)
text((nx + nx2) / 2, (ny + ny2) / 2 + 4, "Arduino Nano", 12.5, "middle", True, "#ffffff")
ux, uy = m(bx + 1, (n0[1] + n1[1]) / 2)
rect(x0 - 10, uy - 14, (nx - x0) + 12, 28, "#b8bcc2", "#555", 1.2, 3)
text(x0 - 16, uy - 22, "furo p/ o USB", 12, "end", True, BLUE)
text(x0 - 16, uy - 6, "≈ 12 × 9 mm", 11, "end", False, GREY)
text(x0 - 16, uy + 10, "(programar e", 11, "end", False, GREY)
text(x0 - 16, uy + 24, "monitor serial)", 11, "end", False, GREY)

# Si5351 in the free area
sx, sy = m(bx + 6, by + 40)
rect(sx, sy, 24 * S, 20 * S, "#2a5d8f", "#173a5c", 1.2, 3)
text(sx + 12 * S, sy + 10 * S + 4, "Si5351", 11.5, "middle", True, "#ffffff")
text(sx + 12 * S, sy + 20 * S + 14, "na área livre, com espaçadores", 10.5, "middle", False, GREY)


def pad(ref, pin, label, color):
    hx, hy = hole_mm(ref, pin)
    cx, cy = m(hx, hy)
    A(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{color}" stroke="#333"/>')
    return cx, cy


j1p = pad("J1", "+", "J1+", RED)
j1n = pad("J1", "-", "J1-", BLK)
j2p = pad("J2", "IN+", "78+", RED)
j2n = pad("J2", "IN-", "78-", BLK)
j7p = pad("J7", "OUT+", "5V", ORANGE)
j7n = pad("J7", "OUT-", "-", BLK)
j3p = pad("J3", "+", "+V", RED)
j3n = pad("J3", "-", "-", BLK)
j6r = pad("J6", "RF", "RF", BLUE)
text(j1p[0] - 10, j1p[1] - 8, "J1 19,5 V", 11.5, "end", True, RED)
text(j2p[0] - 10, j2p[1] + 4, "J2", 11.5, "end", True, RED)
text(j7p[0] - 8, j7p[1] - 9, "J7 5 V", 11.5, "end", True, ORANGE)
text(j3p[0] - 10, j3p[1] - 8, "J3 +V módulo", 11.5, "end", True, RED)
text(j6r[0] - 10, j6r[1] + 4, "J6 RF", 11.5, "end", True, BLUE)

# 2 W module
mx, my, mw, mh = MODULE
qx, qy = m(mx, my)
rect(qx, qy, mw * S, mh * S, "#7a3b2e", "#3d1c15", 1.5, 4)
text(qx + mw * S / 2, qy + 26, "Módulo 2 W", 12.5, "middle", True, "#ffffff")
text(qx + mw * S / 2, qy + 44, "parafusado no fundo", 10.5, "middle", False, "#f3dcd6")
text(qx + mw * S / 2, qy + 58, "(o fundo é o dissipador)", 10.5, "middle", False, "#f3dcd6")
min_x, min_y = m(mx, my + 34)
mout_x, mout_y = m(mx + mw, my + 12)
mvp_x, mvp_y = m(mx + 12, my + mh)
mvn_x, mvn_y = m(mx + 28, my + mh)
for cx, cy, col in ((min_x, min_y, BLUE), (mout_x, mout_y, BLUE), (mvp_x, mvp_y, RED), (mvn_x, mvn_y, BLK)):
    A(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{col}" stroke="#fff"/>')

# right wall: power jack, RF out
pjx, pjy = m(BOX_W, 80)
rect(pjx - 4, pjy - 14, 26, 28, "#333", "#000", 1.2, 4)
text(pjx + 30, pjy - 2, "entrada 19,5 V", 12, "start", True, RED)
text(pjx + 30, pjy + 14, "(P4 de painel ou prensa-cabo)", 11, "start", False, GREY)
rfx, rfy = m(BOX_W, my + 12)
rect(rfx - 4, rfy - 14, 26, 28, "#c9ced6", "#555", 1.2, 4)
A(f'<circle cx="{rfx + 9}" cy="{rfy}" r="6" fill="#fff" stroke="#555"/>')
# 6 m low-pass filter in its own box, bolted outside the right wall
FW, FH = 100, 50                                     # mm
fx0, fy0 = x1 + 110, rfy - FH * S / 2
rect(fx0, fy0, FW * S, FH * S, "#d7dce1", "#6b7580", 2, 4)
rect(fx0 + 6, fy0 + 6, FW * S - 12, FH * S - 12, "#eef1f4", "#9aa3ab", 1, 2)
text(fx0 + FW * S / 2, fy0 - 10, "Filtro passa-baixa 6 m (caixinha ≈ 10 × 5 × 3 cm)", 12.5, "middle", True, GREEN)
# filter input connector and the short coax from the main box
rect(fx0 - 22, rfy - 14, 24, 28, "#c9ced6", "#555", 1.2, 4)
A(f'<circle cx="{fx0 - 10}" cy="{rfy}" r="6" fill="#fff" stroke="#555"/>')
cx_a, cx_b = rfx + 22, fx0 - 22
line(f"M{cx_a} {rfy} C{cx_a + 40} {rfy + 70} {cx_b - 40} {rfy + 70} {cx_b} {rfy}", "#1b2a3a", 7)
line(f"M{cx_a} {rfy} C{cx_a + 40} {rfy + 70} {cx_b - 40} {rfy + 70} {cx_b} {rfy}", BLUE, 3)
text((cx_a + cx_b) / 2, rfy + 78, "RG-58 curto", 11.5, "middle", True, BLUE)
text((cx_a + cx_b) / 2, rfy + 93, "(10–30 cm)", 11, "middle", False, GREY)
text((cx_a + cx_b) / 2, rfy + 108, "BNC nas pontas", 11, "middle", False, GREY)
# simplified ladder C1 L2 C3 L4 C5 L6 C7
gy = fy0 + FH * S - 40
xs_ = [fx0 + 50 + i * 65 for i in range(4)]
line(f"M{fx0} {rfy} L{xs_[0]} {rfy}", BLUE, 2.5)
for i, xc in enumerate(xs_):
    line(f"M{xc} {rfy} L{xc} {rfy + 16}", BLK, 1.5)
    line(f"M{xc - 9} {rfy + 16} L{xc + 9} {rfy + 16}", BLK, 2.5)
    line(f"M{xc - 9} {rfy + 22} L{xc + 9} {rfy + 22}", BLK, 2.5)
    line(f"M{xc} {rfy + 22} L{xc} {gy}", BLK, 1.5)
    text(xc + 11, rfy + 24, ["C1", "C3", "C5", "C7"][i], 10, "start", True)
    if i < 3:
        xa, xb = xc, xs_[i + 1]
        d = f"M{xa} {rfy}"
        n = 5
        step = (xb - xa - 10) / n
        d += f" L{xa + 5} {rfy}"
        for k in range(n):
            d += f" a{step / 2} {step / 2} 0 0 1 {step} 0"
        d += f" L{xb} {rfy}"
        line(d, "#c87533", 2)
        text((xa + xb) / 2, rfy - 14, ["L2", "L4", "L6"][i], 10, "middle", True, "#c87533")
line(f"M{xs_[0] - 10} {gy} L{xs_[-1] + 10} {gy}", BLK, 1.5)
text(xs_[-1] + 14, gy + 4, "GND", 9.5, "start", True)
oxr = fx0 + FW * S
line(f"M{xs_[-1]} {rfy} L{oxr} {rfy}", BLUE, 2.5)
rect(oxr - 2, rfy - 14, 24, 28, "#c9ced6", "#555", 1.2, 4)
A(f'<circle cx="{oxr + 10}" cy="{rfy}" r="6" fill="#fff" stroke="#555"/>')
text(oxr - 4, fy0 + FH * S + 18, "saída: BNC ou SO-239", 11.5, "end", True, BLUE)
text(oxr - 4, fy0 + FH * S + 34, "→ cabo da antena", 11, "end", False, GREY)

# 7805 on the right wall
vx, vy = m(BOX_W, 100)
rect(vx - 10, vy - 22, 10, 44, "#b8bcc2", "#555", 1.2, 1)
rect(vx - 26, vy - 18, 16, 36, "#2b2b2b", "#000", 1, 2)
for k, (dy, col) in enumerate(((-11, RED), (0, BLK), (11, ORANGE))):
    line(f"M{vx - 26} {vy + dy} L{vx - 52} {vy + dy}", "#9aa0a6", 3)
text(vx + 12, vy - 6, "7805 parafusado na parede", 12, "start", True)
text(vx + 12, vy + 10, "(a parede é o dissipador)", 11, "start", False, GREY)
text(vx + 12, vy + 26, "detalhe no painel 3", 11, "start", False, GREY)
cap_x = vx - 60
A(f'<ellipse cx="{cap_x}" cy="{vy - 6}" rx="7" ry="5" fill="#e9a23b" stroke="#8a5a12"/>')
A(f'<ellipse cx="{cap_x}" cy="{vy + 6}" rx="7" ry="5" fill="#e9a23b" stroke="#8a5a12"/>')

# 1000 uF at the module supply
cpx, cpy = m(mx + 10, my + mh + 14)
A(f'<circle cx="{cpx}" cy="{cpy}" r="11" fill="#1f3a93" stroke="#0d1d4a"/>')
text(cpx + 16, cpy + 4, "1000 µF + 104", 11, "start", True, "#1f3a93")

# wires
wire([(pjx - 4, pjy - 5), (pjx - 30, pjy - 5), (pjx - 30, m(0, 4)[1]), (j1p[0] + 20, m(0, 4)[1]), (j1p[0] + 20, j1p[1]), j1p], RED)
wire([(pjx - 4, pjy + 5), (pjx - 22, pjy + 5), (pjx - 22, m(0, 7)[1]), (j1n[0] + 30, m(0, 7)[1]), (j1n[0] + 30, j1n[1]), j1n], BLK)
wire([j2p, (j2p[0] + 40, j2p[1]), (vx - 52, vy - 40), (vx - 52, vy - 11)], RED)
wire([j2n, (j2n[0] + 30, j2n[1]), (vx - 70, vy - 30), (vx - 70, vy), (vx - 52, vy)], BLK)
wire([(vx - 52, vy + 11), (vx - 52, vy + 40), (j7p[0], vy + 40), j7p], ORANGE)
wire([j3p, (cpx - 30, j3p[1]), (cpx - 30, mvp_y + 6), (mvp_x, mvp_y + 6), (mvp_x, mvp_y)], RED)
wire([j3n, (cpx - 40, j3n[1]), (cpx - 40, mvn_y + 26), (mvn_x, mvn_y + 26), (mvn_x, mvn_y)], BLK)
wire([j6r, (j6r[0] + 25, j6r[1]), (min_x - 20, min_y), (min_x, min_y)], BLUE, 5)
wire([(mout_x, mout_y), (rfx - 4, rfy)], BLUE, 5)
text((j6r[0] + min_x) / 2 + 10, j6r[1] - 10, "coaxial fino", 11, "middle", True, BLUE)

# legend under the box
ly = y1 + 70
for i, (col, s) in enumerate(((RED, "19,5 V"), (ORANGE, "5 V do 7805"), (BLK, "GND"), (BLUE, "RF (coaxial)"))):
    line(f"M{x0 + i * 170} {ly} L{x0 + i * 170 + 30} {ly}", col, 4)
    text(x0 + i * 170 + 38, ly + 5, s, 12)

# notes at the right of panel 1
nx0 = 1320
notes = [
    ("Arrumação", True),
    ("• Placa nos 4 espaçadores M3 de 10 mm.", False),
    ("• USB do Nano virado para a parede", False),
    ("  esquerda, com um furo para o cabo.", False),
    ("• Módulo de 2 W direto no fundo (com", False),
    ("  pasta térmica): o fundo tira o calor.", False),
    ("• 7805 na parede direita, perto de J2.", False),
    ("• Fios de alimentação curtos e trançados", False),
    ("  (vermelho com preto).", False),
    ("• RF só por coaxial: J6 → módulo →", False),
    ("  conector de painel → filtro.", False),
    ("• Si5351 longe do módulo de 2 W.", False),
    ("• Filtro na caixinha dele, à parte, ligado", False),
    ("  por RG-58 curto (só sai RF filtrada).", False),
]
for i, (s, b) in enumerate(notes):
    text(nx0, OY + 10 + i * 20, s, 14 if b else 12, "start", b)

# ============================================================ 2. standoff
panel(30, 705, 650, 360, "2. Fixação da placa (vista de lado)", "4 espaçadores M3 × 10 mm (sextavados) nos cantos")
fx, fy = 120, 960
rect(fx - 40, fy, 480, 14, "#b9c0c8", "#6b7580", 1.5, 2)
text(fx + 450, fy + 34, "fundo da caixa", 12, "end", True, GREY)
for sxx in (fx + 40, fx + 340):
    rect(sxx - 9, fy + 14, 18, 10, "#888", "#444", 1, 2)
    rect(sxx - 3, fy - 2, 6, 18, "#999", "#444", 1, 1)
    rect(sxx - 9, fy - 72, 18, 70, "#c9ced6", "#555", 1.2, 2)
    rect(sxx - 9, fy - 90, 18, 8, "#888", "#444", 1, 2)
    rect(sxx - 3, fy - 84, 6, 14, "#999", "#444", 1, 1)
rect(fx - 10, fy - 82, 400, 10, "#c9a36b", "#8a6a3a", 1.2, 2)
text(fx + 190, fy - 58, "placa universal (1,6 mm)", 12, "middle", True, "#5a3f17")
text(fx + 60, fy - 30, "espaçador", 11.5, "start", True)
text(fx + 60, fy - 15, "M3 × 10 mm", 11, "start", False, GREY)
text(fx + 60, fy + 46, "parafuso M3 × 6 por baixo", 11.5, "start", True)
text(fx + 360, fy - 112, "parafuso M3 × 6 por cima", 11.5, "middle", True)
# ground lug
text(fx - 30, fy - 180, "Terra: ponha um terminal olhal M3 sob o parafuso de cima do espaçador perto de J1,", 12)
text(fx - 30, fy - 162, "ligado ao GND da placa: é o único ponto onde o GND toca a caixa.", 12)
text(fx - 30, fy + 74, "Sem espaçador? Pés de borracha + fita dupla-face não servem: a placa precisa ficar firme", 11.5, "start",
     False, GREY)
text(fx - 30, fy + 90, "e as soldas não podem encostar no fundo metálico (curto!).", 11.5, "start", True, RED)

# ============================================================ 3. 7805 detail
panel(700, 705, 970, 360, "3. 7805 na parede (vista de dentro da caixa)", "a aba do 7805 é o GND: pode encostar direto na "
      "caixa, sem isolante")
wx, wy = 760, 790
rect(wx, wy, 40, 250, "#b9c0c8", "#6b7580", 1.5, 2)
text(wx + 20, wy + 270, "parede", 12, "middle", True, GREY)
tx, ty = wx + 40, wy + 60
rect(tx, ty, 14, 110, "#b8bcc2", "#555", 1.2, 2)
A(f'<circle cx="{tx + 7}" cy="{ty + 20}" r="5" fill="#fff" stroke="#555"/>')
rect(tx + 14, ty + 30, 60, 80, "#2b2b2b", "#000", 1, 3)
text(tx + 44, ty + 75, "7805", 12, "middle", True, "#fff")
text(tx - 40, ty + 16, "parafuso", 11, "end", True)
text(tx - 40, ty + 30, "M3 + porca", 11, "end", False, GREY)
text(tx - 40, ty + 50, "pasta térmica", 11, "end", False, GREY)
legs = [("IN", ty + 45, RED, "de J2 78+ (19,5 V)"), ("GND", ty + 70, BLK, "de J2 78− e J7 −"),
        ("OUT", ty + 95, ORANGE, "para J7 5 V → pino 5V")]
for name, ly_, col, s in legs:
    line(f"M{tx + 74} {ly_} L{tx + 190} {ly_}", "#9aa0a6", 4)
    text(tx + 100, ly_ - 6, name, 11.5, "start", True)
    wire([(tx + 190, ly_), (tx + 320, ly_)], col, 3)
    text(tx + 330, ly_ + 4, s, 12, "start", True, col)
for cy_, lab in (((ty + 45 + ty + 70) / 2, "104"), ((ty + 70 + ty + 95) / 2, "104")):
    A(f'<ellipse cx="{tx + 160}" cy="{cy_}" rx="13" ry="9" fill="#e9a23b" stroke="#8a5a12"/>')
    text(tx + 160, cy_ + 4, lab, 9.5, "middle", True)
text(tx + 60, ty + 150, "104 entre IN e GND e entre GND e OUT,", 12, "start", True)
text(tx + 60, ty + 166, "soldados direto nas pernas, rente ao corpo.", 12)
text(tx + 60, ty + 190, "O 7805 aquece ~1 W: a parede metálica basta.", 12)
text(tx + 60, ty + 206, "Caixa plástica? Use um dissipador de clip.", 12, "start", False, GREY)

# ============================================================ 4. box and parts
panel(30, 1085, 1640, 225, "4. Caixa e ferragens", "")
rows = [
    "• Caixa metálica (alumínio ou aço) com tampa, por dentro pelo menos 22 × 13 × 6 cm. Ex.: caixa de alumínio para projetos 22 × 15 × 7 cm.",
    "  Se for maior, tudo bem; a placa pode ser cortada para 12 × 10 cm se a caixa for menor (a parte direita da placa está livre).",
    "• Espaçadores sextavados M3 × 10 mm: 4 (placa) + 2 a 4 (Si5351). Parafusos M3 × 6 mm: ~16. Porcas M3, 1 terminal olhal M3.",
    "• Furação: 4 furos de 3,2 mm no fundo (placa), 4 para o módulo, 1 na parede (7805), furo do USB, entrada da fonte e conector de RF.",
    "• Entrada da fonte: P4 fêmea de painel (com o adaptador da ponta azul da HP) ou prensa-cabo PG7 passando o cabo da HP cortado.",
    "• Filtro 6 m: caixinha própria (~10 × 5 × 3 cm, beacon-filtro.png), à parte, ligada por RG-58 curto (10–30 cm) com BNC macho nas duas pontas.",
    "• Pasta térmica para o 7805 e o módulo de 2 W. Ilhós de borracha nos furos por onde passam fios.",
]
for i, s in enumerate(rows):
    text(50, 1140 + i * 22, s, 12.5)

A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
