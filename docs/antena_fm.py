#!/usr/bin/env python3
"""Draw the FM-band receive dipole used to hunt for meteor echoes.

    python3 docs/antena_fm.py docs/antena-fm.svg

Labels in Portuguese.
"""
import sys

F_MHZ = 98.0                         # middle of 88-108 MHz
HALF_WAVE = 150 / F_MHZ * 0.95       # m, wire dipole shortening ~0.95
ARM = (HALF_WAVE - 0.02) / 2         # m, 2 cm gap at the centre

W, H = 1400, 980
RED, BLK, GREY, BLUE, GREEN = "#d62728", "#222", "#55606e", "#1f5fa8", "#2f7d4f"
o = []
A = o.append
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="Arial, Helvetica, sans-serif" font-size="14">')
A('<title>Antena FM para meteoros</title>')
A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')


def f(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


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
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linejoin="round"{da}/>')


def dim(x1, x2, y, label, lx=None):
    line(f"M{x1} {y} H{x2}", BLUE, 1.2)
    line(f"M{x1} {y-6} V{y+6} M{x2} {y-6} V{y+6}", BLUE, 1.2)
    text((x1 + x2) / 2 if lx is None else lx, y - 7, label, 12.5, "middle", True, BLUE)


text(W / 2, 40, "Antena para caçar ecos de meteoros na faixa FM (88-108 MHz): dipolo horizontal de fio", 21, "middle", True)
text(W / 2, 64, f"Meia onda em {f(F_MHZ, 0)} MHz: {f(HALF_WAVE, 2)} m no total.  "
     "Impedância ~73 Ω, liga direto no RG-6 (75 Ω) sem balun casador, só um choke.", 13, "middle", False, GREY)

# ===================== dipole =====================
panel(30, 85, W - 60, 380, "1. Dipolo", "fio flexível 1,5 mm² (o mesmo do dipolo do radio-shams) esticado num tubo de PVC")
cx, y0, s = 700, 230, 380                        # s = px per metre
xl, xr = cx - 10 - ARM * s, cx + 10 + ARM * s
A(f'<rect x="{xl-40}" y="{y0-9}" width="{xr-xl+80}" height="18" rx="6" fill="#eef1f4" stroke="#9aa3ad"/>')
text(xl - 46, y0 + 5, "PVC 3/4\" 1,6 m", 12, "end", False, GREY)
line(f"M{xl} {y0} H{cx-10}", RED, 4)
line(f"M{cx+10} {y0} H{xr}", RED, 4)
for x in (xl, xr):
    A(f'<rect x="{x-5}" y="{y0-12}" width="10" height="24" rx="2" fill="{GREY}"/>')
A(f'<rect x="{cx-38}" y="{y0-26}" width="76" height="52" rx="5" fill="#fff" stroke="#222" stroke-width="2"/>')
text(cx, y0 - 32, "caixinha / condulete", 11.5, "middle", False, GREY)
A(f'<circle cx="{cx-10}" cy="{y0}" r="5" fill="#222"/><circle cx="{cx+10}" cy="{y0}" r="5" fill="#222"/>')
dim(xl, cx - 10, y0 - 70, f"{f(ARM * 100, 0)} cm")
dim(cx + 10, xr, y0 - 70, f"{f(ARM * 100, 0)} cm")
dim(xl, xr, y0 + 70, f"total {f(HALF_WAVE * 100, 0)} cm (vão central 2 cm)", (xl + cx) / 2)
text(xl, y0 + 30, "ponta presa com abraçadeira", 11.5, "start", False, GREY)
# coax and choke
line(f"M{cx-10} {y0} V{y0+14} H{cx-4} V{y0+40}", BLK, 2)
line(f"M{cx+10} {y0} V{y0+14} H{cx+4} V{y0+40}", BLK, 2)
line(f"M{cx} {y0+40} V{y0+100}", "#111", 7)
for k in range(6):
    A(f'<ellipse cx="{cx}" cy="{y0+112+k*9}" rx="34" ry="9" fill="none" stroke="#111" stroke-width="5"/>')
line(f"M{cx} {y0+165} V{y0+215}", "#111", 7)
text(cx + 50, y0 + 125, "choke: 6 voltas do próprio RG-6", 12, "start", True)
text(cx + 50, y0 + 142, "em ~10 cm de diâmetro, logo abaixo da caixinha", 12, "start", False, GREY)
text(cx + 50, y0 + 200, "RG-6 até o RTL-SDR (conector F → adaptador SMA)", 12, "start", True)
text(cx - 50, y0 + 112, "malha → um braço", 11.5, "end", False, GREY)
text(cx - 50, y0 + 128, "vivo → outro braço", 11.5, "end", False, GREY)
text(1360, 140, "Ajuste: não precisa.", 12, "end", True)
text(1360, 157, "É só recepção e o dipolo", 12, "end", False, GREY)
text(1360, 174, "cobre 88-108 MHz bem.", 12, "end", False, GREY)

# ===================== mounting =====================
panel(30, 485, 660, 470, "2. Instalação e direção")
gx, gy = 170, 900
line(f"M60 {gy} H660", "#8a6d1a", 3)
line(f"M{gx} {gy} V{gy-330}", GREY, 8)
text(gx - 16, gy - 170, "mastro ≥ 4 m", 12, "end", True)
line(f"M{gx-70} {gy-330} H{gx+70}", RED, 5)
text(gx, gy - 345, "dipolo deitado", 12, "middle", True, RED)
for i, s_ in enumerate(["Horizontal: a maioria das FM transmite com",
                        "polarização horizontal ou mista.",
                        "",
                        "O dipolo recebe melhor de frente (90° do fio)",
                        "e mal pelas pontas. Para a caça, deixe o fio",
                        "no sentido Leste-Oeste: escuta Norte e Sul.",
                        "Depois de achar a estação, gire o fio para",
                        "ficar de frente para ela.",
                        "",
                        "Longe de telhado de metal, fiação e",
                        "da antena de TX da estação VHF.",
                        "Use o RTL-SDR sem o SpyVerter",
                        "(o SpyVerter é só para HF)."]):
    text(270, 560 + i * 22, s_, 12.5, "start", s_.startswith(("Horizontal", "Use o")))
# pattern
px, py = 560, 770
A(f'<ellipse cx="{px}" cy="{py-45}" rx="34" ry="45" fill="#dce9f7" stroke="{BLUE}"/>')
A(f'<ellipse cx="{px}" cy="{py+45}" rx="34" ry="45" fill="#dce9f7" stroke="{BLUE}"/>')
line(f"M{px-50} {py} H{px+50}", RED, 4)
text(px, py - 96, "N", 12, "middle", True)
text(px, py + 108, "S", 12, "middle", True)
text(px - 60, py + 4, "O", 12, "end", True)
text(px + 60, py + 4, "L", 12, "start", True)

# ===================== hunt =====================
panel(710, 485, 660, 470, "3. Como caçar a estação", fill="#eef7ee", stroke="#9cc5a6")
steps = [("b", "Uma noite inteira de varredura:"),
         ("c", "python3 -m meteorscatter.fmhunt scan --hours 10 hunt.csv"),
         ("", "Comece às 21 h; o pico de meteoros é de madrugada."),
         ("", ""),
         ("b", "De manhã:"),
         ("c", "python3 -m meteorscatter.fmhunt analyze hunt.csv --png hunt.png"),
         ("", ""),
         ("b", "O que procurar:"),
         ("", "candidato = canal vazio aqui, mas com ecos curtos"),
         ("", "(0,1 a 8 s) que aumentam perto das 6 h."),
         ("", "local = estação forte da região: não serve."),
         ("", "fraco = sinal contínuo de longe: também não serve."),
         ("", ""),
         ("b", "Boa hora: Geminídeas, pico na noite de 13 para 14/dez,"),
         ("", "com radiante alto a noite inteira."),
         ("", ""),
         ("", "Fio de 1,5 mm² + PVC + RG-6 que já tem: ~R$ 30.")]
for i, (k, s_) in enumerate(steps):
    if k == "c":
        A(f'<rect x="728" y="{536 + i*23}" width="626" height="20" rx="3" fill="#ffffff" stroke="#c9ced6"/>')
        text(736, 551 + i * 23, s_, 12, "start", False, "#1a3d5c")
    else:
        text(730, 551 + i * 23, s_, 12.5, "start", k == "b")
A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
