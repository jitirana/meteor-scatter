#!/usr/bin/env python3
"""Home-made 10 dB pi attenuator (100 / 68 / 100 ohm) between the Si5351 and the 2 W module.

    python3 docs/beacon_atenuador.py docs/beacon-atenuador.svg

Labels in Portuguese.
"""
import html
import math
import sys

W, H = 1400, 1030
BLK, GREY, RED, BLUE, GREEN, COPPER = "#222", "#55606e", "#d62728", "#1f5fa8", "#2f7d4f", "#c87533"
RS, RP = 68.0, 100.0                     # series and shunt resistors, ohm
o = []
A = o.append


def pi_pad(rs, rp, z=50.0):
    """Attenuation (dB) and input SWR of a pi pad between z ohm source and load."""
    zl = rp * z / (rp + z)
    zin = rp * (rs + zl) / (rp + rs + zl)
    vout = 2 * zin / (zin + z) * zl / (rs + zl)
    g = abs((zin - z) / (zin + z))
    return -20 * math.log10(vout), (1 + g) / (1 - g)


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    fw = ' font-weight="bold"' if bold else ''
    A(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw} '
      f'stroke="#ffffff" stroke-width="4" paint-order="stroke">{html.escape(s, quote=False)}</text>')


def line(d, color=BLK, w=2):
    if not isinstance(d, str):
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in d)
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')


def rect(x, y, w, h, fill, stroke=BLK, sw=1.5, rx=3):
    A(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" '
      f'stroke-width="{sw}"/>')


def panel(x, y, w, h, title, sub=""):
    rect(x, y, w, h, "#fafbfc", "#c9ced6", 1.5, 8)
    text(x + 20, y + 28, title, 15.5, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


BANDS = {100: ["#7b4a1e", "#111", "#7b4a1e", "#c8a23a"], 68: ["#1f5fa8", "#8a8a8a", "#111", "#c8a23a"]}


def zigzag_h(x1, x2, y, label):
    m, L = (x1 + x2) / 2, 48
    d = f"M{x1} {y} L{m - L / 2} {y} "
    for i in range(6):
        d += f"L{m - L / 2 + (i + 0.5) * L / 6} {y + (-7 if i % 2 == 0 else 7)} "
    line(d + f"L{m + L / 2} {y} L{x2} {y}")
    text(m, y - 14, label, 12, "middle", True)


def zigzag_v(x, y1, y2, label):
    m, L = (y1 + y2) / 2, 48
    d = f"M{x} {y1} L{x} {m - L / 2} "
    for i in range(6):
        d += f"L{x + (-7 if i % 2 == 0 else 7)} {m - L / 2 + (i + 0.5) * L / 6} "
    line(d + f"L{x} {m + L / 2} L{x} {y2}")
    text(x + 14, m + 4, label, 12, "start", True)


def ground(x, y):
    line(f"M{x - 11} {y} L{x + 11} {y} M{x - 7} {y + 5} L{x + 7} {y + 5} M{x - 3} {y + 10} L{x + 3} {y + 10}")


def dot(x, y):
    A(f'<circle cx="{x}" cy="{y}" r="4" fill="{BLK}"/>')


def resistor_body(cx, cy, value, vertical=False, scale=1.0):
    L, T = 40 * scale, 14 * scale
    if vertical:
        rect(cx - T / 2, cy - L / 2, T, L, "#e6d3a8", "#8a7350", 1.2, 5)
        for i, col in enumerate(BANDS[value]):
            A(f'<rect x="{cx - T / 2}" y="{cy - L / 2 + (6 + i * 8 + (4 if i == 3 else 0)) * scale}" '
              f'width="{T}" height="{4 * scale}" fill="{col}"/>')
    else:
        rect(cx - L / 2, cy - T / 2, L, T, "#e6d3a8", "#8a7350", 1.2, 5)
        for i, col in enumerate(BANDS[value]):
            A(f'<rect x="{cx - L / 2 + (6 + i * 8 + (4 if i == 3 else 0)) * scale}" y="{cy - T / 2}" '
              f'width="{4 * scale}" height="{T}" fill="{col}"/>')


def main(path):
    att, swr = pi_pad(RS, RP)
    A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
      'font-family="Arial, Helvetica, sans-serif" font-size="14">')
    A('<title>Atenuador 10 dB do beacon</title>')
    A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    text(W / 2, 38, "Atenuador 10 dB caseiro (π, 50 Ω) — entre o Si5351 e o módulo de 2 W", 22, "middle", True)
    text(W / 2, 62, "baixa o sinal do Si5351 para o módulo não saturar (menos harmônicas); substitui o atenuador SMA "
         "comprado", 13, "middle", False, GREY)

    # ---------------------------------------------------------------- 1. schematic
    panel(30, 85, 640, 360, "1. Esquema e valores", f"atenuação calculada {att:.1f} dB · ROE {swr:.2f} ".replace(".", ",") +
          "(exato para 10 dB: 96 / 71 / 96 Ω)")
    ya, yg = 190, 330
    xa, xb = 200, 470
    line([(80, ya), (xa, ya)], BLUE, 2.5)
    line([(xb, ya), (600, ya)], BLUE, 2.5)
    text(80, ya - 12, "entrada", 12, "start", True, BLUE)
    text(80, ya + 20, "(CLK0 do Si5351)", 11, "start", False, GREY)
    text(600, ya - 12, "saída", 12, "end", True, BLUE)
    text(600, ya + 20, "(p/ módulo 2 W)", 11, "end", False, GREY)
    zigzag_h(xa, xb, ya, "R7 68 Ω")
    for x, lab in ((xa, "R6 100 Ω"), (xb, "R8 100 Ω")):
        dot(x, ya)
        zigzag_v(x, ya, yg, lab)
        ground(x, yg)
    line([(80, yg), (600, yg)], GREY, 1.5)
    text(340, yg + 26, "terra = cobre da plaquinha = malha dos dois coaxiais", 11.5, "middle", False, GREY)
    rows = [("100 Ω", 100, "marrom · preto · marrom · ouro"), ("68 Ω", 68, "azul · cinza · preto · ouro")]
    for i, (v, key, s) in enumerate(rows):
        yy = 390 + i * 24
        for j, col in enumerate(BANDS[key]):
            A(f'<rect x="{60 + j * 8}" y="{yy - 11}" width="6" height="13" fill="{col}" stroke="#555" stroke-width="0.5"/>')
        text(100, yy, f"{v}: {s}", 12)
    text(380, 402, "resistores 1/4 W de carbono ou", 12)
    text(380, 420, "filme (o Si5351 dá poucos mW)", 12)

    # ---------------------------------------------------------------- 2. top view
    panel(690, 85, 680, 360, "2. Montagem na plaquinha cobreada (vista de cima)",
          "estilo Manhattan: o cobre inteiro é o terra; 2 ilhas coladas · escala 4:1")
    S = 4.5                                       # px per mm
    bx, by = 790, 160                             # 30 x 20 mm board
    bw, bh = 30 * S, 20 * S
    A(f'<rect x="{bx}" y="{by}" width="{bw * 3.3}" height="{bh * 2.6}" rx="4" fill="#d9a15f" stroke="#a8743a" stroke-width="1.5"/>')
    BW, BH = bw * 3.3, bh * 2.6
    text(bx + BW / 2, by + BH - 12, "cobre = terra (≈ 3 × 2 cm)", 12, "middle", True, "#5a3a10")
    isl = 5 * S * 2.6                             # island ~5 mm
    iy = by + BH * 0.32
    ixa, ixb = bx + BW * 0.33, bx + BW * 0.67
    for x, lab in ((ixa, "ilha A"), (ixb, "ilha B")):
        rect(x - isl / 2, iy - isl / 2, isl, isl, "#e0b070", "#7a5b12", 1.5, 3)
        text(x, iy - isl / 2 - 8, lab, 11.5, "middle", True)
    # R7 between islands
    line([(ixa + 8, iy), (ixb - 8, iy)], "#8a8a8a", 2.5)
    resistor_body((ixa + ixb) / 2, iy, 68, scale=1.5)
    text((ixa + ixb) / 2, iy - 20, "R7 68 Ω", 11.5, "middle", True)
    # R6, R8 from islands down to the copper
    for x, ref in ((ixa, "R6"), (ixb, "R8")):
        gy_ = iy + 95
        line([(x, iy + 8), (x, gy_)], "#8a8a8a", 2.5)
        resistor_body(x, iy + 50, 100, vertical=True, scale=1.5)
        A(f'<circle cx="{x}" cy="{gy_}" r="5" fill="#bbb" stroke="#555"/>')
        text(x + 16, iy + 54, f"{ref} 100 Ω", 11.5, "start", True)
        text(x + 16, gy_ + 4, "solda no cobre", 10.5, "start", False, GREY)
    # coax in and out
    for side, x_isl in ((-1, ixa), (1, ixb)):
        edge = bx if side < 0 else bx + BW
        xe = edge + side * 70
        line([(xe, iy), (edge + side * 6, iy)], "#1b2a3a", 12)
        line([(xe, iy), (x_isl - side * 8, iy)], BLUE, 3)
        A(f'<circle cx="{edge - side * 14}" cy="{iy + 16}" r="5" fill="#bbb" stroke="#555"/>')
        line([(edge + side * 4, iy + 5), (edge - side * 14, iy + 16)], "#9aa0a6", 3)
        lab = "do Si5351" if side < 0 else "p/ módulo 2 W"
        text(xe, iy - 14, lab, 11.5, "middle", True, BLUE)
        text(edge - side * 14, iy + 36, "malha", 10.5, "middle", True, GREY)
    text(bx + BW / 2, by + BH + 26, "vivo do coaxial → ilha · malha → cobre, logo na borda", 12, "middle", True)

    # ---------------------------------------------------------------- 3. side view
    panel(30, 465, 640, 280, "3. Vista de lado: pernas curtas", "em 50 MHz perna comprida vira bobina; deixe 3–5 mm")
    gy2 = 680
    rect(80, gy2, 520, 16, "#d9a15f", "#a8743a", 1.5, 2)
    text(340, gy2 + 34, "placa cobreada (cobre p/ cima)", 12, "middle", True, "#5a3a10")
    for x in (210, 470):
        rect(x - 24, gy2 - 8, 48, 8, "#e0b070", "#7a5b12", 1.2, 1)
    line([(210, gy2 - 8), (210, gy2 - 40), (470, gy2 - 40), (470, gy2 - 8)], "#8a8a8a", 2.5)
    resistor_body(340, gy2 - 40, 68, scale=1.6)
    text(340, gy2 - 62, "R7 deitado, a ~3 mm das ilhas", 11.5, "middle", True)
    for x, side in ((210, -1), (470, 1)):
        xr = x + side * 48
        line([(x + side * 20, gy2 - 8), (xr, gy2 - 30), (xr, gy2 - 60)], "#8a8a8a", 2.5)
        resistor_body(xr, gy2 - 78, 100, vertical=True, scale=1.3)
        line([(xr, gy2 - 96), (xr, gy2 - 112), (xr + side * 22, gy2 - 112), (xr + side * 22, gy2)], "#8a8a8a", 2.5)
        text(xr + side * 30, gy2 - 120, "R6" if side < 0 else "R8", 11.5, "middle", True)
    text(340, gy2 - 150, "R6 e R8 em pé: uma perna na ilha, a outra direto no cobre", 11.5, "middle", True)
    text(60, 736, "Ilhas: quadradinhos de placa cobreada colados com cola instantânea (como no filtro).", 11.5, "start",
         False, GREY)

    # ---------------------------------------------------------------- 4. where + test
    panel(690, 465, 680, 280, "4. Onde vai e como isolar")
    rows = [
        "• Fica no meio do coaxial, entre o SMA (CLK0) do Si5351 e a entrada do módulo",
        "  de 2 W, dentro da caixa grande, longe do módulo.",
        "• Entrada: um rabicho SMA cortado (vivo na ilha A, malha no cobre).",
        "• Saída: coaxial fino até o módulo (vivo na ilha B, malha no cobre).",
        "• Envolva tudo com termo-retrátil largo ou fita isolante grossa: o cobre",
        "  não pode encostar na caixa (o terra vai só pelas malhas).",
        "• Alternativa sem solda: atenuador SMA pronto de 10 dB (≥ 1 W).",
    ]
    for i, s in enumerate(rows):
        text(710, 520 + i * 24, s, 12.5)

    panel(30, 765, 1340, 240, "5. Material e teste")
    rows = [
        "• R6, R8: 2 resistores de 100 Ω 1/4 W · R7: 1 resistor de 68 Ω 1/4 W (sem 68 Ω: 2 × 33 Ω em série ou 2 × 150 Ω em "
        "paralelo = 75 Ω, dá 10,1 dB)",
        "• Placa cobreada ~3 × 2 cm + 2 quadradinhos de 5 × 5 mm · cola instantânea · rabicho SMA · ~15 cm de coaxial fino "
        "(RG-174 ou RG-316) · termo-retrátil largo",
        "• Teste com multímetro (sem nada ligado): entrada↔terra ≈ 63 Ω e saída↔terra ≈ 63 Ω (100 Ω em paralelo com "
        "68 + 100 Ω); entrada↔saída ≈ 50 Ω.",
        "• Teste com o beacon (TIME_NONE, carga fantasma de 50 Ω): no SDR a portadora fica limpa; sem o atenuador o "
        "módulo satura e as harmônicas sobem.",
        "• O sketch usa CLK0_DRIVE 0 (2 mA): com os 10 dB, a entrada do módulo fica abaixo de 0 dBm. Só aumente o drive "
        "medindo a saída.",
    ]
    for i, s in enumerate(rows):
        text(50, 820 + i * 30, s, 12.5)
    A('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
