#!/usr/bin/env python3
"""Enclosure of the 6 m beacon: Arduino Uno + Si5351, soft-keying terminal strip, 2 W module and 7805 in one
metal box; the 6 m filter in its own small box.

    python3 docs/beacon_caixa.py docs/beacon-caixa.svg

Labels in Portuguese.
"""
import html
import sys


W, H = 1700, 1330
BLK, GREY, RED, ORANGE, GREEN, BLUE, PURPLE = "#222", "#55606e", "#d62728", "#e07b00", "#2f7d4f", "#1f5fa8", "#6d3fc0"
o = []
A = o.append

BOX_W, BOX_D, BOX_H = 220, 130, 60          # inside, mm
MODULE = (150, 24, 50, 50)                   # 2 W module (50 x 50 x 15 mm, finned heatsink down) on the floor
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
text(W / 2, 62, "Arduino Uno + Si5351, ponte do chaveamento, módulo de 2 W e 7805 numa caixa só · o filtro passa-baixa fica na caixinha dele "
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

# Arduino Uno (68.6 x 53.3 mm), USB-B and its own DC jack on the left edge
UX, UY, UW, UH = 6, 16, 68.6, 53.3
ux0, uy0 = m(UX, UY)
rect(ux0, uy0, UW * S, UH * S, "#1d5f8a", "#0e2c4f", 1.5, 6)
text(ux0 + UW * S / 2, uy0 + UH * S / 2 - 4, "Arduino Uno", 14, "middle", True, "#ffffff")
text(ux0 + UW * S / 2, uy0 + UH * S / 2 + 14, "espaçadores de nylon M3", 10.5, "middle", False, "#ffffff")
for hx, hy in ((14, 2.5), (15.3, 50.8), (66.1, 7.6), (66.1, 35.5)):
    cx, cy = m(UX + hx, UY + hy)
    A(f'<circle cx="{cx}" cy="{cy}" r="6" fill="#e8e8e8" stroke="#555"/><circle cx="{cx}" cy="{cy}" r="2.2" fill="#333"/>')
# USB-B through the left wall, the Uno DC jack is not used
usx, usy = m(0, UY + 38)
rect(usx - 10, usy - 18, (m(UX + 16, 0)[0] - usx) + 10, 36, "#b8bcc2", "#555", 1.2, 3)
djx, djy = m(UX - 1, UY + 9)
rect(djx, djy - 14, 14 * S, 28, "#333", "#000", 1, 3)
text(djx + 4, djy + 30, "P4 do Uno: não usar", 10, "start", True, "#ffffff")
text(x0 - 16, usy - 22, "furo p/ o USB", 12, "end", True, BLUE)
text(x0 - 16, usy - 6, "≈ 13 × 12 mm", 11, "end", False, GREY)
text(x0 - 16, usy + 10, "(programar e", 11, "end", False, GREY)
text(x0 - 16, usy + 24, "monitor serial)", 11, "end", False, GREY)
# Uno pins used
d7 = m(UX + 45, UY + 2.5)
d6 = m(UX + 47.5, UY + 2.5)
ugt = m(UX + 27, UY + 2.5)
u5v = m(UX + 33, UY + UH - 2.5)
ugb = m(UX + 36.5, UY + UH - 2.5)
ua4 = m(UX + 56, UY + UH - 2.5)
ua5 = m(UX + 58.5, UY + UH - 2.5)
for px_, py_ in (d7, d6, ugt, u5v, ugb, ua4, ua5):
    A(f'<rect x="{px_ - 4}" y="{py_ - 4}" width="8" height="8" fill="#e8c26a" stroke="#333"/>')
for (xa_, ya_), (xb_, _), lab, dy in ((d7, d6, "D7 D6", 17), (ugt, ugt, "GND", 17), (u5v, ugb, "5V GND", -10),
                                       (ua4, ua5, "A4 A5", -10)):
    text((xa_ + xb_) / 2, ya_ + dy, lab, 10, "middle", True, "#ffffff")

# Si5351 module (about 25 x 23 mm) on two nylon standoffs, SMA on CLK0
SX, SY, SW, SH = 12, 82, 25, 23
sx0, sy0 = m(SX, SY)
rect(sx0, sy0, SW * S, SH * S, "#5b2a86", "#2e1447", 1.5, 4)
text(sx0 + SW * S / 2, sy0 + SH * S / 2 + 4, "Si5351", 12, "middle", True, "#ffffff")
for hx, hy in ((3, 3), (3, SH - 3)):
    cx, cy = m(SX + hx, SY + hy)
    A(f'<circle cx="{cx}" cy="{cy}" r="5" fill="#e8e8e8" stroke="#555"/>')
sma = m(SX + SW + 3, SY + 7)
rect(sma[0] - 9, sma[1] - 8, 24, 16, "#d4a017", "#7a5b12", 1, 2)
text(sma[0] + 3, sma[1] - 14, "CLK0", 10, "middle", True, BLUE)
si_pins = m(SX + 2, SY + SH - 4)

# SMA 10 dB attenuator in the coax to the module
ATX = 52
atx0, aty0 = m(ATX, SY + 7)
rect(atx0, aty0 - 10, 16 * S, 20, "#c9ced6", "#555", 1.2, 4)
text(atx0 + 8 * S, aty0 + 4, "10 dB", 10.5, "middle", True)
text(atx0 + 8 * S, aty0 + 26, "atenuador SMA", 10.5, "middle", True, BLUE)

# terminal strip (9 lugs) on the floor, lug 1 on the right
LUG = {k: m(150 - (k - 1) * 10, 108) for k in range(1, 10)}
sx1, sy1 = m(62, 102)
sx2, _ = m(158, 106)
rect(sx1, sy1, sx2 - sx1, 12 * S, "#5a4632", "#2b2015", 1.2, 3)
for k, (lx, ly) in LUG.items():
    rect(lx - 4, ly - 12, 8, 24, "#d9dde1", "#666", 1, 2)
    text(lx, ly + 34, str(k), 11, "middle", True)
text((sx1 + sx2) / 2, sy1 + 12 * S + 44, "ponte de 9 terminais (beacon-chave.png) · frente virada p/ o Uno", 11.5,
     "middle", True, "#5a3f17")
for k in (1, 9):
    pass

# 2 W module
mx, my, mw, mh = MODULE
qx, qy = m(mx, my)
rect(qx, qy, mw * S, mh * S, "#7a3b2e", "#3d1c15", 1.5, 4)
text(qx + mw * S / 2, qy + 44, "Módulo 2 W", 12.5, "middle", True, "#ffffff")
text(qx + mw * S / 2, qy + 62, "5 × 5 × 1,5 cm", 10.5, "middle", False, "#f3dcd6")
text(qx + mw * S / 2, qy + 76, "aletas para baixo,", 10.5, "middle", False, "#f3dcd6")
text(qx + mw * S / 2, qy + 90, "sobre os furos de ventilação", 10.5, "middle", False, "#f3dcd6")
# two aluminium clamps holding the heatsink base to the floor (top and bottom edges, away from the parts)
for cy_ in (my - 2, my + mh - 2):
    bx, by = m(mx + 8, cy_)
    rect(bx, by, 34 * S, 4 * S, "#b9c0c8", "#6b7580", 1.2, 1)
text(qx + mw * S / 2, m(0, my + mh + 2)[1] + 14, "2 presilhas de alumínio na base do dissipador", 10.5, "middle", True, GREY)
min_x, min_y = m(mx, my + 37)
mout_x, mout_y = m(mx + mw, my + 37)
mvp_x, mvp_y = m(mx + 31, my)
mvn_x, mvn_y = m(mx + 36, my)
for cx, cy, col in ((min_x, min_y, BLUE), (mout_x, mout_y, BLUE), (mvp_x, mvp_y, RED), (mvn_x, mvn_y, BLK)):
    A(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{col}" stroke="#fff"/>')
text(mvp_x - 4, mvp_y + 20, "+", 12, "middle", True, "#ffffff")
text(mvn_x + 4, mvn_y + 20, "−", 12, "middle", True, "#ffffff")

# right wall: power jack, RF out
pjx, pjy = m(BOX_W, 86)
rect(pjx - 4, pjy - 14, 26, 28, "#333", "#000", 1.2, 4)
text(pjx + 30, pjy - 2, "entrada 19,5 V", 12, "start", True, RED)
text(pjx + 30, pjy + 14, "(P4 de painel ou prensa-cabo)", 11, "start", False, GREY)
rfx, rfy = m(BOX_W, my + 8)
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

# C6 104 right at the module supply terminals
c6x, c6y = (mvp_x + mvn_x) / 2 + 40, mvp_y - 22
A(f'<ellipse cx="{c6x}" cy="{c6y}" rx="9" ry="7" fill="#e9a23b" stroke="#8a5a12"/>')
line(f"M{mvp_x} {mvp_y} L{mvp_x} {c6y + 10} L{c6x - 8} {c6y} M{mvn_x} {mvn_y} L{c6x + 8} {c6y}", "#8a8a8a", 1.5)
text(c6x + 14, c6y + 4, "C6 104", 10.5, "start", True)

# wires
L = LUG
jp, jn = (pjx - 4, pjy - 6), (pjx - 4, pjy + 6)
wire([jp, (pjx - 40, jp[1]), (pjx - 40, L[2][1] - 40), (L[2][0], L[2][1] - 40), (L[2][0], L[2][1] - 12)], RED)
wire([jn, (pjx - 30, jn[1]), (pjx - 30, L[1][1] - 30), (L[1][0], L[1][1] - 30), (L[1][0], L[1][1] - 12)], BLK)
wire([(pjx - 40, jp[1] + 2), (pjx - 40, vy - 30), (vx - 52, vy - 30), (vx - 52, vy - 11)], RED)
wire([(vx - 52, vy), (vx - 64, vy), (vx - 64, L[1][1] + 50), (L[1][0] + 4, L[1][1] + 50), (L[1][0] + 4, L[1][1] + 12)], BLK)
top_r, top_b = m(0, my - 12)[1], m(0, my - 7)[1]
xb = m(mx - 12, 0)[0]
wire([(L[3][0], L[3][1] - 12), (L[3][0], top_r), (mvp_x, top_r), (mvp_x, mvp_y)], RED)
wire([(L[1][0] - 4, L[1][1] - 12), (L[1][0] - 4, L[1][1] - 26), (xb, L[1][1] - 26), (xb, top_b), (mvn_x, top_b),
      (mvn_x, mvn_y)], BLK)
wire([(vx - 52, vy + 11), (vx - 52, vy + 30), (u5v[0], vy + 30), u5v], ORANGE)
wire([(vx - 64, L[1][1] + 50), (ugb[0], L[1][1] + 50), ugb], BLK)
xr = m(UX + UW + 3, 0)[0]
wire([d6, (d6[0], uy0 - 10), (xr + 8, uy0 - 10), (xr + 8, L[6][1] - 50), (L[6][0], L[6][1] - 50), (L[6][0], L[6][1] - 12)], GREEN, 2.5)
wire([d7, (d7[0], uy0 - 18), (xr, uy0 - 18), (xr, L[8][1] - 58), (L[8][0], L[8][1] - 58), (L[8][0], L[8][1] - 12)], PURPLE, 2.5)
wire([ugt, (ugt[0], uy0 - 26), (xr - 8, uy0 - 26), (xr - 8, L[7][1] - 66), (L[7][0], L[7][1] - 66), (L[7][0], L[7][1] - 12)], BLK, 2.5)
wire([(si_pins[0], sy0 - 2), (si_pins[0], uy0 + UH * S + 30), (ua4[0], uy0 + UH * S + 30), ua4], GREY, 2, "5 3")
# RF: Si5351 SMA -> 10 dB attenuator -> module RF in
wire([(sma[0] + 15, sma[1]), (atx0, aty0)], BLUE, 5)
xc = m(mx - 32, 0)[0]
wire([(atx0 + 16 * S, aty0), (xc, aty0), (xc, min_y), (min_x, min_y)], BLUE, 5)
xo = m(mx + mw + 10, 0)[0]
wire([(mout_x, mout_y), (xo, mout_y), (xo, rfy), (rfx - 4, rfy)], BLUE, 5)
text(xc - 6, (aty0 + min_y) / 2, "coaxial fino (SMA)", 11, "end", True, BLUE)

# legend under the box
ly = y1 + 70
for i, (col, s) in enumerate(((RED, "19,5 V"), (ORANGE, "5 V do 7805"), (BLK, "GND"), (BLUE, "RF (coaxial)"),
                               (GREEN, "D6 → R2 (term. 6)"), (PURPLE, "D7 → R5 (term. 8)"))):
    line(f"M{x0 + i * 140} {ly} L{x0 + i * 140 + 26} {ly}", col, 4)
    text(x0 + i * 140 + 32, ly + 5, s, 11.5)

# notes at the right of panel 1
nx0 = 1320
notes = [
    ("Arrumação", True),
    ("• Arduino Uno em 3 ou 4 espaçadores de", False),
    ("  nylon M3 × 10 mm; USB para a parede", False),
    ("  esquerda, com furo para o cabo.", False),
    ("• O P4 do Uno não é usado: os 5 V vêm", False),
    ("  do 7805 no pino 5V.", False),
    ("• Si5351 em 2 espaçadores de nylon, fios", False),
    ("  Dupont curtos: VIN→5V, GND, SDA→A4, SCL→A5.", False),
    ("• Ponte de 9 terminais no fundo, presa", False),
    ("  com espaçadores (terminais longe do fundo).", False),
    ("• Módulo de 2 W com o dissipador de aletas", False),
    ("  para baixo, preso por 2 presilhas; furos de", False),
    ("  ventilação no fundo e na tampa, por cima.", False),
    ("• 7805 e entrada da fonte na parede direita.", False),
    ("• RF só por coaxial: Si5351 → 10 dB →", False),
    ("  módulo → conector de painel → filtro.", False),
    ("• Filtro na caixinha dele, à parte, ligado", False),
    ("  por RG-58 curto (só sai RF filtrada).", False),
    ("• Para programar pelo USB, desligue a", False),
    ("  fonte de 19,5 V.", False),
]
for i, (s, b) in enumerate(notes):
    text(nx0, OY + 10 + i * 20, s, 14 if b else 12, "start", b)

# ============================================================ 2. standoff
panel(30, 705, 650, 360, "2. Fixação do Uno, do Si5351 e da ponte (vista de lado)", "espaçadores de nylon M3 × 10 mm; as soldas nunca encostam no fundo")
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
text(fx + 190, fy - 58, "Arduino Uno (ou Si5351, ou a ponte)", 12, "middle", True, "#5a3f17")
text(fx + 60, fy - 30, "espaçador", 11.5, "start", True)
text(fx + 60, fy - 15, "M3 × 10 mm", 11, "start", False, GREY)
text(fx + 60, fy + 46, "parafuso M3 × 6 por baixo", 11.5, "start", True)
text(fx + 360, fy - 112, "parafuso M3 × 6 por cima", 11.5, "middle", True)
# ground lug
text(fx - 30, fy - 180, "Terra: o GND toca a caixa só pela aba do 7805 (e pelo corpo dos conectores). Por isso os", 12)
text(fx - 30, fy - 162, "espaçadores são de nylon: os furos do Uno não podem fazer um segundo ponto de terra.", 12)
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
legs = [("IN", ty + 45, RED, "← + da entrada de 19,5 V"), ("GND", ty + 70, BLK, "← − da fonte · → GND do Uno"),
        ("OUT", ty + 95, ORANGE, "→ pino 5V do Uno")]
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
    "  Se for maior, tudo bem: o desenho é só a arrumação mínima.",
    "• Espaçadores de nylon M3 × 10 mm: 4 (Uno) + 2 (Si5351) + 2 (ponte). Parafusos M3 × 6 mm: ~20. Porcas M3. Atenuador SMA 10 dB (≥ 1 W).",
    "• Furação: 8 furos de 3,2 mm no fundo (Uno, Si5351, ponte), 4 para as presilhas do módulo, ~12 de 5 mm de ventilação embaixo dele (e na tampa, por cima), 1 na parede (7805), furo do USB-B, entrada da fonte e conector de RF.",
    "• Entrada da fonte: P4 fêmea de painel (com o adaptador da ponta azul da HP) ou prensa-cabo PG7 passando o cabo da HP cortado.",
    "• Filtro 6 m: caixinha própria (~10 × 5 × 3 cm, beacon-filtro.png), à parte, ligada por RG-58 curto (10–30 cm) com BNC macho nas duas pontas.",
    "• Pasta térmica para o 7805. Pés de borracha ≥ 10 mm (o ar entra por baixo do módulo). Ilhós de borracha nos furos por onde passam fios.",
]
for i, s in enumerate(rows):
    text(50, 1140 + i * 22, s, 12.5)

A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
