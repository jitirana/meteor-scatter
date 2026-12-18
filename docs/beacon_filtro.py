#!/usr/bin/env python3
"""Construction of the 6 m low-pass filter (7-pole Chebyshev, 50 ohm, fc ~58 MHz) in a small metal box.

    python3 docs/beacon_filtro.py docs/beacon-filtro.svg

Labels in Portuguese.
"""
import html
import sys

W, H = 1400, 1260
BLK, GREY, RED, GREEN, BLUE, COPPER = "#222", "#55606e", "#d62728", "#2f7d4f", "#1f5fa8", "#c87533"
o = []
A = o.append
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="Arial, Helvetica, sans-serif" font-size="14">')
A('<title>Filtro passa-baixa 6 m</title>')
A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    fw = ' font-weight="bold"' if bold else ''
    A(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw} '
      f'stroke="#ffffff" stroke-width="4" paint-order="stroke">{html.escape(s, quote=False)}</text>')


def line(d, color=BLK, w=2, dash=""):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round" '
      f'stroke-linejoin="round"{da}/>')


def panel(x, y, w, h, title, sub=""):
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#fafbfc" stroke="#c9ced6" stroke-width="1.5"/>')
    text(x + 20, y + 28, title, 15, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


def dim(x1, y1, x2, y2, label, off=0):
    line(f"M{x1} {y1} L{x2} {y2}", GREY, 1.2)
    for x, y in ((x1, y1), (x2, y2)):
        if y1 == y2:
            line(f"M{x} {y - 6} L{x} {y + 6}", GREY, 1.2)
        else:
            line(f"M{x - 6} {y} L{x + 6} {y}", GREY, 1.2)
    if y1 == y2:
        text((x1 + x2) / 2, y1 - 6 + off, label, 11.5, "middle", True, GREY)
    else:
        text(x1 + 10, (y1 + y2) / 2 + 4, label, 11.5, "start", True, GREY)


def coil_h(x, y, length, turns, r=12, color=COPPER, w=3.2):
    """Air coil seen from the side, axis horizontal from x to x+length."""
    pitch = length / turns
    for i in range(turns):
        cx = x + (i + 0.5) * pitch
        A(f'<ellipse cx="{cx}" cy="{y}" rx="{pitch / 2.2:.1f}" ry="{r}" fill="none" stroke="{color}" '
          f'stroke-width="{w}"/>')


def cap_v(x, y, length, label, sub="", anchor="start"):
    m = y + length / 2
    line(f"M{x} {y} L{x} {m - 4} M{x - 11} {m - 4} L{x + 11} {m - 4} M{x - 11} {m + 4} L{x + 11} {m + 4} "
         f"M{x} {m + 4} L{x} {y + length}")
    dx = 16 if anchor == "start" else -16
    text(x + dx, m + 1, label, 11.5, anchor, True)
    if sub:
        text(x + dx, m + 15, sub, 10.5, anchor, False, GREY)


def inductor(x, y, length, label, sub=""):
    n, z = 4, 48
    a = x + (length - z) / 2
    d = f"M{x} {y} L{a} {y} "
    for i in range(n):
        d += f"A{z / n / 2} {z / n / 2} 0 0 1 {a + (i + 1) * z / n} {y} "
    d += f"L{x + length} {y}"
    line(d)
    text(x + length / 2, y - 16, label, 11.5, "middle", True)
    if sub:
        text(x + length / 2, y + 20, sub, 10.5, "middle", False, GREY)


text(W / 2, 38, "Filtro passa-baixa 6 m — construção (7 polos, Chebyshev 0,1 dB, 50 Ω, corte ~58 MHz)", 21,
     "middle", True)
text(W / 2, 61, "Depois do módulo de 2 W (na fase 2b, antes do linear). Tira as harmônicas da onda quadrada do Si5351 "
     "(a 2ª cai em 100,13 MHz, na faixa FM).", 13, "middle", False, GREY)

# ============================================================ 1. schematic
panel(30, 85, 640, 330, "1. Esquema e valores", "capacitores do sinal ao terra; bobinas em série")
fy, gy = 200, 320
line(f"M60 {gy} L640 {gy}", BLK, 2)
text(60, fy - 12, "entrada", 11.5, "start", True)
text(640, fy - 12, "saída", 11.5, "end", True)
xs = [110, 250, 400, 550]
line(f"M60 {fy} L{xs[0]} {fy}")
for (x1, x2), (n, v, s) in zip(zip(xs, xs[1:]), [("L2", "195 nH", "6 esp."), ("L4", "215 nH", "6 esp."),
                                                ("L6", "195 nH", "6 esp.")]):
    inductor(x1, fy, x2 - x1, f"{n} {v}", s)
line(f"M{xs[-1]} {fy} L640 {fy}")
for x, (n, v, code) in zip(xs, [("C1", "60 pF", "2 × 121 em série"), ("C3", "120 pF", "código 121"),
                                ("C5", "120 pF", "código 121"), ("C7", "60 pF", "2 × 121 em série")]):
    A(f'<circle cx="{x}" cy="{fy}" r="3.5" fill="{BLK}"/>')
    cap_v(x, fy, gy - fy, f"{n} {v}", code)
text(60, 352, "Capacitores cerâmicos classe 1 (NP0/C0G, SL ou N750) de 500 V ou mais, ex.: 121K 2KV. C1 e C7 =", 11.5)
text(60, 370, "2 × 120 pF em série = 60 pF (54–66 pF com ±10%). Também serve 56 pF (560). Código 121 = 120 pF.", 11.5)
text(60, 392, "Com NP0 de 500 V ele também aguenta ficar depois de um linear de até ~50 W, se o linear não tiver filtro.", 11.5, "start",
     False, GREY)

# ============================================================ 2. coil detail
panel(690, 85, 680, 330, "2. Bobinas (L2, L4, L6)", "fio de cobre esmaltado 1 mm (18 AWG), núcleo de ar")
# drill bit
bx, by = 740, 210
A(f'<rect x="{bx}" y="{by - 14}" width="250" height="28" rx="3" fill="#d5d9de" stroke="#8a929b"/>')
text(bx + 265, by + 4, "broca de 8 mm", 11.5, "start", True, GREY)
text(bx + 265, by + 19, "(forma p/ enrolar)", 10.5, "start", False, GREY)
coil_h(bx + 50, by, 132, 6, 17)
line(f"M{bx + 50} {by + 17} L{bx + 50} {by + 52}", COPPER, 3.2)
line(f"M{bx + 182} {by + 17} L{bx + 182} {by + 52}", COPPER, 3.2)
text(bx + 50, by + 67, "perna 5 mm", 10.5, "middle", False, GREY)
text(bx + 182, by + 67, "perna 5 mm", 10.5, "middle", False, GREY)
dim(bx + 50, by - 34, bx + 182, by - 34, "comprimento (ver tabela)")
rows = [("", "espiras", "Ø interno", "comprimento"), ("L2", "6", "8 mm", "≈ 11 mm"), ("L4", "6", "8 mm", "≈ 9 mm"),
        ("L6", "6", "8 mm", "≈ 11 mm")]
tx, ty = 720, 315
for i, r in enumerate(rows):
    for j, s in enumerate(r):
        text(tx + [0, 60, 140, 240][j], ty + i * 18, s, 12, "start", i == 0 or j == 0)
notes2 = ["Enrole 6 espiras justas na broca, tire e estique",
          "até o comprimento da tabela (espaço ~1 mm entre",
          "espiras). Raspe o esmalte das pontas e estanhe.",
          "Esticar = menos nH (corte sobe); apertar = mais nH."]
for i, s in enumerate(notes2):
    text(1050, 300 + i * 18, s, 11.5, "start", False, GREY)

# ============================================================ 3. construction top view
panel(30, 435, 1340, 490, "3. Montagem na caixa (vista de cima)",
      "base de placa cobreada (o cobre é o terra) · 4 ilhas coladas · caixa metálica ou de placa cobreada soldada")
X0, Y0, BW, BH = 260, 520, 880, 270
A(f'<rect x="{X0 - 14}" y="{Y0 - 14}" width="{BW + 28}" height="{BH + 28}" rx="6" fill="#9aa3ad" stroke="#555"/>')
A(f'<rect x="{X0}" y="{Y0}" width="{BW}" height="{BH}" fill="#d9a15f" stroke="#a8743a"/>')
text(X0 + BW / 2, Y0 + BH - 14, "cobre da base = terra (ligado à caixa e às carcaças dos conectores)", 12, "middle",
     True, "#5a3a10")
cy = Y0 + 120
# connectors
for x, lab, anc in ((X0 - 14, "entrada (do módulo 2 W)", "end"), (X0 + BW + 14, "saída (p/ antena)", "start")):
    A(f'<rect x="{x - 22}" y="{cy - 22}" width="44" height="44" rx="4" fill="#c7ccd2" stroke="#555"/>')
    A(f'<circle cx="{x}" cy="{cy}" r="13" fill="#eef0f2" stroke="#555"/>')
    A(f'<circle cx="{x}" cy="{cy}" r="4" fill="#d4a017"/>')
    text(x + (-30 if anc == "end" else 30), cy - 30, "BNC ou SO-239", 11.5, anc, True)
    text(x + (-30 if anc == "end" else 30), cy - 14, "fêmea de painel", 10.5, anc, False, GREY)
    text(x + (-30 if anc == "end" else 30), cy + 40, lab, 11, anc, False, GREY)
# islands and parts
isl = [X0 + 100, X0 + 327, X0 + 553, X0 + 780]
line(f"M{X0 + 8} {cy} L{isl[0] - 16} {cy}", "#d4a017", 3)
line(f"M{isl[-1] + 16} {cy} L{X0 + BW - 8} {cy}", "#d4a017", 3)
for i, x in enumerate(isl):
    A(f'<rect x="{x - 16}" y="{cy - 16}" width="32" height="32" rx="3" fill="#e0b070" stroke="#7a5b12" stroke-width="1.5"/>')
    # capacitor to ground, below the island
    A(f'<rect x="{x - 13}" y="{cy + 34}" width="26" height="18" rx="7" fill="#e9a23b" stroke="#8a5a12"/>')
    line(f"M{x - 5} {cy + 16} L{x - 5} {cy + 34}", "#8a8a8a", 2)
    if i in (0, 3):
        # two 120 pF in series: legs soldered together, the second one goes to the copper
        A(f'<rect x="{x - 13}" y="{cy + 66}" width="26" height="18" rx="7" fill="#e9a23b" stroke="#8a5a12"/>')
        line(f"M{x + 5} {cy + 52} L{x + 5} {cy + 59} L{x - 5} {cy + 59} L{x - 5} {cy + 66}", "#8a8a8a", 2)
        A(f'<circle cx="{x}" cy="{cy + 59}" r="3" fill="#777"/>')
        line(f"M{x + 5} {cy + 84} L{x + 5} {cy + 98}", "#8a8a8a", 2)
        A(f'<circle cx="{x + 5}" cy="{cy + 100}" r="4" fill="#bbb" stroke="#555"/>')
        n = "C1" if i == 0 else "C7"
        tx, anc = (x + 22, "start") if i == 0 else (x - 22, "end")
        text(tx, cy + 48, f"{n} = 2 × 120 pF", 11.5, anc, True)
        text(tx, cy + 63, "em série (60 pF):", 10, anc, False, GREY)
        text(tx, cy + 77, "pernas do meio soldadas", 10, anc, False, GREY)
        text(tx, cy + 91, "juntas; a de baixo ao cobre", 10, anc, False, GREY)
    else:
        line(f"M{x + 5} {cy + 52} L{x + 5} {cy + 66}", "#8a8a8a", 2)
        A(f'<circle cx="{x + 5}" cy="{cy + 68}" r="4" fill="#bbb" stroke="#555"/>')
        text(x + 22, cy + 48, f"{'C3' if i == 1 else 'C5'} 120 pF", 11.5, "start", True)
        text(x + 22, cy + 63, "perna ao cobre", 10, "start", False, GREY)
for (x1, x2), n in zip(zip(isl, isl[1:]), ("L2", "L4", "L6")):
    length = 132 if n != "L4" else 108
    a = (x1 + x2) / 2 - length / 2
    line(f"M{x1 + 8} {cy} L{a} {cy}", COPPER, 3)
    line(f"M{a + length} {cy} L{x2 - 8} {cy}", COPPER, 3)
    coil_h(a, cy, length, 6, 18)
    text((x1 + x2) / 2, cy - 34, f"{n} ({'≈ 9' if n == 'L4' else '≈ 11'} mm)", 12, "middle", True)
    text((x1 + x2) / 2, cy + 34, "5 mm acima do cobre", 10, "middle", False, GREY)
text(isl[0], cy - 26, "ilha", 10.5, "middle", False, GREY)
dim(X0, Y0 + BH + 32, X0 + BW, Y0 + BH + 32, "≈ 10 cm (por dentro)", 22)
dim(X0 + BW + 175, Y0, X0 + BW + 175, Y0 + BH, "≈ 4 cm")
tips3 = [
    "Ilhas: quadradinhos de 6 × 6 mm de placa cobreada colados com cola instantânea sobre a base (estilo \"Manhattan\"),",
    "ou recortadas no próprio cobre com estilete. Cada ilha junta: bobina(s) + capacitor. Pernas dos capacitores bem curtas.",
    "Bobinas alinhadas, afastadas ≥ 15 mm uma da outra. Tampa metálica fechada (ou de placa cobreada soldada nas bordas).",
]
for i, s in enumerate(tips3):
    text(60, Y0 + BH + 74 + i * 18, s, 12)

# ============================================================ 4. material + test
panel(30, 945, 660, 290, "4. Material")
mat = [
    "• 2 conectores BNC (ou SO-239) fêmea de painel",
    "• placa de fenolite cobreada face simples (base + paredes),",
    "  ou caixinha de alumínio ~10 × 5 × 3 cm",
    "• 10 cap. 120 pF 121K 2KV, classe 1 (2 kits de 5): 2 em C3/C5, 4 em C1/C7, 4 reserva",
    "• ~40 cm de fio de cobre esmaltado 1 mm (18 AWG)",
    "• broca de 8 mm (só como forma)",
    "• cabo RG-58 curto com conectores entre módulo e filtro",
]
for i, s in enumerate(mat):
    text(50, 995 + i * 22, s, 12.5)

panel(710, 945, 660, 290, "5. Como testar")
test = [
    "Com NanoVNA (melhor): perda < 0,5 dB em 50,07 MHz,",
    "> 40 dB em 100 MHz; SWR < 1,3 em 50 MHz.",
    "Sem NanoVNA: beacon numa carga fantasma, filtro no meio.",
    "Ouça a 2ª harmônica em 100,134 MHz no RTL-SDR/RSP2",
    "(antena longe, sem ligar no TX!) com e sem o filtro:",
    "deve cair muito. Se a perda em 50 MHz estiver alta,",
    "estique um pouco L4; confira de novo.",
    "Nunca ligue a saída do TX direto no SDR.",
]
for i, s in enumerate(test):
    text(730, 995 + i * 22, s, 12.5, "start", i == 7, RED if i == 7 else BLK)
A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
