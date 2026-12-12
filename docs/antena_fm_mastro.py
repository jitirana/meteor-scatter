#!/usr/bin/env python3
"""Draw how the FM dipole's 3/4" PVC boom joins a 2" PVC mast.

    python3 docs/antena_fm_mastro.py docs/antena-fm-mastro.svg

Labels in Portuguese.
"""
import sys

W, H = 1400, 1060
RED, BLK, GREY, BLUE, GREEN = "#d62728", "#222", "#55606e", "#1f5fa8", "#2f7d4f"
PVC, PVC_D = "#e6e9ed", "#9aa3ad"
o = []
A = o.append
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="Arial, Helvetica, sans-serif" font-size="14">')
A('<title>Dipolo FM no mastro</title>')
A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    fw = ' font-weight="bold"' if bold else ''
    halo = '' if color == "#ffffff" else ' stroke="#ffffff" stroke-width="4" paint-order="stroke"'
    A(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw}{halo}>{s}</text>')


def panel(x, y, w, h, title, sub="", fill="#fafbfc", stroke="#c9ced6"):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    text(x + 20, y + 28, title, 15, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


def line(d, color=BLK, w=2.5, dash=""):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linejoin="round" '
      f'stroke-linecap="round"{da}/>')


def rect(x, y, w, h, fill=PVC, stroke=PVC_D, rx=2, sw=1.5):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def tie(x, y, vertical=False):
    """Black zip tie across a tube."""
    if vertical:
        rect(x - 3, y - 13, 6, 26, "#111", "#111", 1)
    else:
        rect(x - 13, y - 3, 26, 6, "#111", "#111", 1)


def label(x, y, tx, ty, s, anchor="start", bold=True, sub=""):
    line(f"M{x} {y} L{tx} {ty}", GREY, 1)
    A(f'<circle cx="{x}" cy="{y}" r="3" fill="{GREY}"/>')
    dy = -4 if sub else 4
    text(tx + (4 if anchor == "start" else -4), ty + dy, s, 12.5, anchor, bold)
    if sub:
        text(tx + (4 if anchor == "start" else -4), ty + 12, sub, 11.5, anchor, False, GREY)


text(W / 2, 40, "Dipolo FM: tubo de ¾\" (25 mm) da antena no mastro de PVC de 2\" (60 mm)", 21, "middle", True)
text(W / 2, 64, "Tudo em PVC soldável marrom. O tê fica no centro do dipolo; a caixinha com a ligação do cabo "
     "fica em cima do tê; o RG-6 desce pelo mastro.", 13, "middle", False, GREY)

# ===================== front view =====================
panel(30, 85, 800, 960, "1. Vista de frente", "fora de escala na vertical; medidas da antena em escala")
cx = 430
s = 0.30                                    # px per mm along the boom
by = 330                                    # boom centre line
half = 800 * s                              # 80 cm each side
# boom halves
rect(cx - half, by - 8, half - 22, 16)
rect(cx + 22, by - 8, half - 22, 16)
for x in (cx - half - 6, cx + half - 2):    # end caps
    rect(x, by - 10, 8, 20, "#d4d9de", PVC_D, 2)
# tee: run + branch
rect(cx - 26, by - 12, 52, 24, "#d4d9de", "#7f8c99", 4)
rect(cx - 13, by + 12, 26, 28, "#d4d9de", "#7f8c99", 3)
# reducer 25 -> 60 mm
A(f'<path d="M{cx-14} {by+40} L{cx+14} {by+40} L{cx+24} {by+80} L{cx-24} {by+80} Z" '
  f'fill="#d4d9de" stroke="#7f8c99" stroke-width="1.5"/>')
rect(cx - 24, by + 80, 48, 14, "#d4d9de", "#7f8c99", 2)
# mast
my0, my1 = by + 94, 1000
rect(cx - 20, my0, 40, my1 - my0)
# junction box on top of the tee
rect(cx - 30, by - 60, 60, 44, "#ffffff", BLK, 5, 2)
A(f'<circle cx="{cx-12}" cy="{by-38}" r="4" fill="{BLK}"/><circle cx="{cx+12}" cy="{by-38}" r="4" fill="{BLK}"/>')
tie(cx - 18, by - 16, True)
tie(cx + 18, by - 16, True)
# dipole wires on top of the boom
arm = 720 * s
line(f"M{cx-12} {by-38} H{cx-34} V{by-10} H{cx-34-arm+12}", RED, 3)
line(f"M{cx+12} {by-38} H{cx+34} V{by-10} H{cx+34+arm-12}", RED, 3)
for k in (0.33, 0.66):
    tie(cx - 34 - (arm - 12) * k, by - 4, True)
    tie(cx + 34 + (arm - 12) * k, by - 4, True)
tie(cx - 34 - arm + 22, by - 4, True)
tie(cx + 34 + arm - 22, by - 4, True)
# coax: out of the box at the back, down beside the tee and reducer, choke, down the mast
cxo = cx + 34
line(f"M{cx+30} {by-28} H{cxo} V{by+150}", "#111", 6)
for k in range(6):
    A(f'<ellipse cx="{cxo+2}" cy="{by+165+k*10}" rx="30" ry="9" fill="none" stroke="#111" stroke-width="5"/>')
line(f"M{cxo} {by+220} V{my1-10}", "#111", 6)
for y in range(by + 260, my1 - 30, 90):
    tie(cx + 6, y)
# mast fixings
rect(cx - 70, 700, 140, 16, "#c9b38a", "#8a6d1a", 3)
text(cx - 76, 712, "abraçadeira / suporte na parede", 12, "end", True)
rect(cx - 70, 900, 140, 16, "#c9b38a", "#8a6d1a", 3)
text(cx - 76, 912, "2º ponto de fixação", 12, "end", True)
# dimensions
y_dim = by - 120
line(f"M{cx-half-2} {y_dim} H{cx+half+2}", BLUE, 1.2)
line(f"M{cx-half-2} {y_dim-6} V{y_dim+6} M{cx+half+2} {y_dim-6} V{y_dim+6} M{cx} {y_dim-6} V{y_dim+6}", BLUE, 1.2)
text(cx - half / 2, y_dim - 7, "80 cm", 12.5, "middle", True, BLUE)
text(cx + half / 2, y_dim - 7, "80 cm", 12.5, "middle", True, BLUE)
y_arm = by + 40
line(f"M{cx-34} {y_arm} H{cx-34-arm+12}", RED, 1.2, "4 3")
text(cx - 34 - (arm - 12) / 2, y_arm + 16, "fio 72 cm", 12, "middle", True, RED)
line(f"M{cx+34} {y_arm} H{cx+34+arm-12}", RED, 1.2, "4 3")
text(cx + 34 + (arm - 12) / 2, y_arm + 16, "fio 72 cm", 12, "middle", True, RED)
# labels
label(cx - half + 2, by + 10, 70, by + 90, "tampão 25 mm", "start", True, "nas duas pontas")
label(cx - 26, by, cx - 140, by + 130, "tê soldável 25 mm", "end", True, "o tubo da antena atravessa")
label(cx - 18, by + 60, cx - 140, by + 185, "bucha de redução", "end", True, "60 × 25 mm (ou 60×50 + 50×25)")
label(cx - 20, by + 330, cx - 140, by + 300, "mastro PVC 2\" (60 mm)", "end", True, "até ~4 m acima da 1ª fixação")
label(cxo + 30, by + 185, cxo + 90, by + 185, "choke: 6 voltas do RG-6", "start", True, "Ø ~10 cm, presas com abraçadeira")
label(cxo, by + 400, cxo + 90, by + 400, "RG-6 preso ao mastro", "start", True, "abraçadeira preta a cada ~1 m")
label(cx + 30, by - 50, cx + 120, by - 90, "caixinha de passagem", "start", True, "malha num braço, vivo no outro")

# ===================== exploded detail =====================
panel(850, 85, 520, 470, "2. As peças do centro, separadas")
ex = 1000
pieces = [
    (120, "caixinha de passagem", "~5 × 5 cm, presa no tê com 2 abraçadeiras"),
    (200, "tê soldável 25 mm (¾\")", "os dois tubos de 80 cm entram nas laterais"),
    (290, "bucha de redução soldável", "60 × 25 mm; se não achar: 60×50 + 50×25"),
    (390, "mastro PVC soldável 60 mm (2\")", "ou cano galvanizado de 1\""),
]
rect(ex - 30, 85 + 100, 60, 40, "#ffffff", BLK, 5, 2)
rect(ex - 26, 85 + 185, 52, 24, "#d4d9de", "#7f8c99", 4)
rect(ex - 13, 85 + 209, 26, 18, "#d4d9de", "#7f8c99", 3)
rect(ex - 70, 85 + 191, 40, 12)
rect(ex + 30, 85 + 191, 40, 12)
A(f'<path d="M{ex-14} {85+265} L{ex+14} {85+265} L{ex+24} {85+300} L{ex-24} {85+300} Z" '
  f'fill="#d4d9de" stroke="#7f8c99" stroke-width="1.5"/>')
rect(ex - 24, 85 + 300, 48, 12, "#d4d9de", "#7f8c99", 2)
rect(ex - 20, 85 + 350, 40, 100)
for i, (yy, a, b) in enumerate(pieces):
    line(f"M{ex} {85 + yy + (20 if i == 0 else 0)} V{85 + yy + 40}", GREY, 1, "3 3") if i < 3 else None
    text(ex + 90, 85 + yy + 18, a, 13, "start", True)
    text(ex + 90, 85 + yy + 35, b, 11.5, "start", False, GREY)
text(ex, 85 + 465, "", 1)

# ===================== tips and parts =====================
panel(850, 575, 520, 470, "3. Material e dicas", fill="#eef7ee", stroke="#9cc5a6")
tips = [
    ("b", "Material (PVC soldável marrom):"),
    ("", "tubo 25 mm: 1,6 m (dois pedaços de 80 cm)"),
    ("", "tê 25 mm, 2 tampões 25 mm, bucha de redução 60×25"),
    ("", "mastro 60 mm no comprimento que precisar"),
    ("", "caixinha de passagem pequena + 2 bornes de sindal"),
    ("", "abraçadeiras de nylon PRETAS, cola de PVC, silicone"),
    ("", ""),
    ("b", "Dicas:"),
    ("", "Cole a bucha no mastro e o tê na bucha. Os tubos"),
    ("", "da antena podem só encaixar no tê (fácil de tirar)."),
    ("", "Antes de subir, gire o mastro até o fio ficar"),
    ("", "Leste-Oeste; depois aperte as fixações."),
    ("", "Furo pequeno no fundo da caixinha para a água sair;"),
    ("", "vede com silicone os furos por onde passam os fios."),
    ("", "O fio corre por cima do tubo; os 72 cm contam"),
    ("", "da saída da caixinha até a ponta."),
    ("", "Mastro preso em 2 pontos (ou estaiado com corda)."),
]
for i, (k, s_) in enumerate(tips):
    text(870, 630 + i * 23, s_, 12.5, "start", k == "b")
A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
