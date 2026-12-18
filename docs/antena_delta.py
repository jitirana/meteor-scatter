#!/usr/bin/env python3
"""Installation of the 6 m delta loop (PU2OKE, apex down, fed at the bottom apex) for the beacon PU7NOW/B.

    python3 docs/antena_delta.py docs/antena-delta.svg

Labels in Portuguese.
"""
import html
import math
import sys

W, H = 1400, 1160
BLK, GREY, RED, BLUE, GREEN, ORANGE = "#222", "#55606e", "#d62728", "#1f5fa8", "#2f7d4f", "#e07b00"
F_MHZ = 50.067
LAMBDA = 299.792458 / F_MHZ                     # m
PERIM = 1.02 * LAMBDA                           # full-wave loop is a little longer than one wavelength
TOP = 2.40                                      # typical top side, m (isosceles, apex down)
SIDE = (PERIM - TOP) / 2
TRI_H = math.sqrt(SIDE ** 2 - (TOP / 2) ** 2)
AIM = 200                                       # broadside azimuth, degrees (back lobe at AIM - 180)

# bearing (deg) and distance (km) from Cedro to cities in or near the meteor-scatter range
CITIES = [("Natal", 78, 435), ("Recife", 110, 488), ("Salvador", 175, 711), ("Vitória", 185, 1529),
          ("Belo Horizonte", 199, 1572), ("Brasília", 223, 1403), ("Palmas", 248, 1095),
          ("Teresina", 292, 446), ("Belém", 298, 1193), ("São Luís", 308, 736)]
o = []
A = o.append


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    fw = ' font-weight="bold"' if bold else ''
    A(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw} '
      f'stroke="#ffffff" stroke-width="4" paint-order="stroke">{html.escape(s, quote=False)}</text>')


def line(pts, color=BLK, w=2, dash=""):
    d = pts if isinstance(pts, str) else "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linecap="round" '
      f'stroke-linejoin="round"{da}/>')


def rect(x, y, w, h, fill, stroke=BLK, sw=1.5, rx=3):
    A(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" '
      f'stroke-width="{sw}"/>')


def panel(x, y, w, h, title, sub=""):
    rect(x, y, w, h, "#fafbfc", "#c9ced6", 1.5, 8)
    text(x + 20, y + 28, title, 15.5, "start", True)
    if sub:
        text(x + 20, y + 47, sub, 12, "start", False, GREY)


def dim_v(x, y1, y2, label):
    line([(x, y1), (x, y2)], GREY, 1.2)
    for y in (y1, y2):
        line([(x - 6, y), (x + 6, y)], GREY, 1.2)
    text(x - 8, (y1 + y2) / 2 + 4, label, 12, "end", True, GREY)


def dipole_gain(phi):
    """Half-wave dipole field pattern; phi = angle from the wire axis (rad)."""
    s = math.sin(phi)
    return 0.0 if abs(s) < 1e-6 else abs(math.cos(math.pi / 2 * math.cos(phi)) / s)


def m_fmt(v):
    return f"{v:.2f}".replace(".", ",")


def front_view():
    panel(30, 90, 700, 690, "1. Vista de frente", "triângulo com a ponta para baixo, como no folheto; sem escala na altura")
    cx, S = 380, 140                               # mast x, px per metre (triangle only)
    yt = 215                                       # spreader / top side
    xl, xr = cx - TOP / 2 * S, cx + TOP / 2 * S
    yb = yt + TRI_H * S
    roof = 690
    # mast: PVC on top, may be metal well below the loop
    rect(cx - 7, yt - 30, 14, yb + 80 - (yt - 30), "#f2f2ee", "#8a8a80", 1.2, 2)
    rect(cx - 8, yb + 80, 16, roof - (yb + 80), "#b9c0c8", "#6b7580", 1.2, 2)
    line([(cx - 16, yb + 80), (cx + 16, yb + 80)], GREY, 1.5)
    text(cx + 24, yb + 112, "daqui para baixo pode ser metal", 11.5, "start", True, GREY)
    text(cx + 24, yb + 128, "(≥ 1 m abaixo da ponta)", 11, "start", False, GREY)
    text(cx + 14, yb + 64, "mastro de PVC", 11.5, "start", True, GREY)
    # roof
    A(f'<path d="M60 {roof} L700 {roof} L700 {roof + 16} L60 {roof + 16} Z" fill="#d9c7a8" stroke="#8a7350"/>')
    text(80, roof + 34, "telhado / laje", 12, "start", True, "#6b5530")
    # spreader + T
    rect(xl - 30, yt - 7, (xr - xl) + 60, 14, "#f2f2ee", "#8a8a80", 1.2, 6)
    rect(cx - 16, yt - 12, 32, 24, "#e4e4dc", "#6b6b60", 1.4, 3)
    text(cx, yt - 22, "T de PVC ½\"", 12, "middle", True)
    text(cx, yt + 34, "cano de PVC ½\" (ou ¾\", se envergar)", 11.5, "middle", False, GREY)
    # loop wire
    line([(xl, yt), (xr, yt), (cx, yb), (xl, yt)], BLK, 3)
    # cords at the top corners
    for x, sgn in ((xl, -1), (xr, 1)):
        line([(x, yt), (x + sgn * 26, yt)], ORANGE, 2, "4 3")
        A(f'<circle cx="{x}" cy="{yt}" r="5" fill="#fff" stroke="{BLK}" stroke-width="1.5"/>')
    text(xl - 10, yt - 20, "cordinha de nylon", 11, "middle", True, ORANGE)
    text(xl - 10, yt - 6, "(nunca arame)", 10.5, "middle", False, ORANGE)
    # dimensions of the triangle
    text(cx, yt - 52, f"lado de cima ≈ {m_fmt(TOP)} m", 12.5, "middle", True)
    for x, a in ((xl + (cx - xl) / 2 - 22, "end"), (xr - (xr - cx) / 2 + 22, "start")):
        text(x, (yt + yb) / 2 + 4, f"lado ≈ {m_fmt(SIDE)} m", 12.5, a, True)
    text(cx, yt + 56, f"perímetro ≈ {m_fmt(PERIM)} m", 12, "middle", True, BLUE)
    dim_v(xl - 70, yt, yb, f"≈ {m_fmt(TRI_H)} m")
    # feed point at the bottom apex
    rect(cx - 13, yb - 4, 26, 30, "#2b2b2b", "#000", 1, 4)
    A(f'<circle cx="{cx}" cy="{yb + 30}" r="6" fill="#c9ced6" stroke="#555"/>')
    text(cx + 22, yb + 6, "caixinha de alimentação (SO-239)", 11.5, "start", True)
    text(cx + 22, yb + 22, "abraçadeira de nylon no mastro", 11, "start", False, GREY)
    # coax with choke
    cy0 = yb + 36
    line([(cx, cy0), (cx - 34, cy0 + 20), (cx - 34, cy0 + 40)], BLUE, 4)
    for i in range(6):
        A(f'<ellipse cx="{cx - 34}" cy="{cy0 + 58 + i * 7}" rx="24" ry="8" fill="none" stroke="{BLUE}" stroke-width="3"/>')
    line([(cx - 34, cy0 + 100), (cx - 34, roof - 60), (cx - 20, roof - 40), (cx - 34, roof - 20), (cx - 34, roof)], BLUE, 4)
    text(cx - 66, cy0 + 70, "choke: 5–6 voltas", 11.5, "end", True, BLUE)
    text(cx - 66, cy0 + 86, "do coaxial, Ø ≈ 10 cm,", 11, "end", False, BLUE)
    text(cx - 66, cy0 + 102, "logo abaixo da ponta", 11, "end", False, BLUE)
    text(cx - 46, roof - 36, "RG-58 até o filtro", 11, "end", True, BLUE)
    # heights
    dim_v(650, yb, roof, "≥ 3 m (melhor 5 m)")
    text(650 - 8, (yb + roof) / 2 + 20, "da ponta ao telhado", 11, "end", False, GREY)


def top_view():
    panel(750, 90, 620, 690, "2. Para onde virar (vista de cima)",
          "ela irradia de frente e de costas, para fora do plano do triângulo")
    cx, cy, R = 1060, 415, 230
    k = R / 1600.0                                  # px per km
    # meteor-scatter ring 500–1500 km
    A(f'<circle cx="{cx}" cy="{cy}" r="{1500 * k:.1f}" fill="#eef7ee" stroke="#9cc5a6"/>')
    A(f'<circle cx="{cx}" cy="{cy}" r="{500 * k:.1f}" fill="#fafbfc" stroke="#9cc5a6"/>')
    text(cx + 4, cy - 1500 * k + 16, "1500 km", 10.5, "middle", False, GREEN)
    text(cx + 4, cy - 500 * k + 14, "500 km", 10.5, "middle", False, GREEN)
    # pattern (wire axis = AIM - 90)
    axis = math.radians(AIM - 90)
    pts = []
    for i in range(361):
        az = math.radians(i)
        g = dipole_gain(abs(math.acos(max(-1, min(1, math.cos(az - axis))))))
        pts.append((cx + 0.92 * R * g * math.sin(az), cy - 0.92 * R * g * math.cos(az)))
    A('<path d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) +
      ' Z" fill="#1f5fa8" fill-opacity="0.12" stroke="#1f5fa8" stroke-width="1.5"/>')
    # loop plane seen from above
    ax, ay = math.sin(axis), -math.cos(axis)
    line([(cx - 60 * ax, cy - 60 * ay), (cx + 60 * ax, cy + 60 * ay)], BLK, 5)
    # aim arrows
    for b, lab in ((AIM, f"frente {AIM}° (SSO)"), (AIM - 180, f"costas {AIM - 180}° (mar)")):
        r = math.radians(b)
        x2, y2 = cx + (R + 10) * math.sin(r), cy - (R + 10) * math.cos(r)
        line([(cx, cy), (x2, y2)], RED, 2.5, "7 4")
        text(x2 + (8 if math.sin(r) >= 0 else -8), y2 + (16 if math.cos(r) < 0 else -6), lab, 12,
             "start" if math.sin(r) >= 0 else "end", True, RED)
    # cities
    for name, b, d in CITIES:
        r = math.radians(b)
        x, y = cx + d * k * math.sin(r), cy - d * k * math.cos(r)
        A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{BLK}"/>')
        text(x + (7 if math.sin(r) >= 0 else -7), y + 4, f"{name} {d}", 10.5,
             "start" if math.sin(r) >= 0 else "end", False)
    A(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{RED}"/>')
    text(cx - 10, cy + 20, "Cedro (HI03)", 11.5, "end", True, RED)
    # north arrow
    line([(1330, 150), (1330, 115)], BLK, 2)
    A('<path d="M1330 108 L1324 122 L1336 122 Z" fill="#222"/>')
    text(1330, 166, "N", 13, "middle", True)
    rows = [f"Traço preto no centro = o triângulo visto de cima (plano {AIM - 90}°–{AIM + 90}°).",
            f"Frente em ~{AIM}°: Salvador, Vitória, BH, Brasília, Goiás (o fã de ±40° cobre 160°–240°).",
            "As costas caem no mar: não há o que fazer, é o preço do padrão bidirecional.",
            "Achado o receptor distante, vire a frente da antena para ele (o plano fica perpendicular)."]
    for i, s in enumerate(rows):
        text(770, 702 + i * 18, s, 11.5, "start", i == 1)


def notes():
    panel(30, 800, 1340, 340, "3. Montagem, ajuste e material", "")
    left = [
        ("Montagem", True),
        ("• Monte no chão: T no meio do cano horizontal, cantos de cima amarrados nas pontas com cordinha.", False),
        ("• O fio fica num plano só, esticado, sem torcer; a ponta de baixo presa no mastro com abraçadeira.", False),
        ("• Topo do mastro em PVC: metal no meio do triângulo desafina a antena.", False),
        ("• Longe de calhas, fios, antenas de TV e do dipolo de FM (≥ 5 m; beacon e receptor na mesma casa).", False),
        ("• Coaxial descendo junto do mastro, com o choke logo abaixo da ponta e uma barriga", False),
        ("  (pingadeira) antes de entrar na casa. Fita de autofusão no SO-239.", False),
        ("Material", True),
        ("• Tubo de PVC ½\" ≈ 2,6 m (horizontal) + mastro de PVC ≥ 1,5 m acima do metal, T de PVC ½\".", False),
        ("• Cordinha de nylon, abraçadeiras de nylon (UV), fita de autofusão, RG-58 com PL-259 até o filtro.", False),
    ]
    right = [
        ("Ajuste e teste", True),
        (f"• Confira com trena: perímetro ≈ {m_fmt(PERIM)} m (1,02 × λ em {str(F_MHZ).replace('.', ',')} MHz).", False),
        ("  As medidas do desenho são típicas: vale a da sua antena.", False),
        ("• ROE em 50,067 MHz com o filtro já ligado, a antena no lugar:", False),
        ("  abaixo de 1,5 : 1 está ótimo; até 2 : 1 o módulo de 2 W aguenta.", False),
        ("• ROE mínima abaixo de 50,067 (antena longa): encurte o fio igual nos dois cantos de cima.", False),
        ("  ROE mínima acima (antena curta): emende fio igual nos dois cantos.", False),
        ("• ROE baixa mas alta em toda a faixa: mude a forma (abra ou feche o ângulo da ponta).", False),
        ("• Ponta a ~5 m dá ângulo baixo (≈ 10–15°): é o que o meteor scatter de 500–1500 km quer.", False),
        ("• Polarização horizontal só com a alimentação no eixo do triângulo (a ponta de baixo).", False),
    ]
    for col, rows in ((50, left), (720, right)):
        y = 862
        for s, b in rows:
            if b and y > 862:
                y += 8
            text(col, y, s, 12.5 if b else 12, "start", b)
            y += 24


def main(path):
    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
      'font-family="Arial, Helvetica, sans-serif">')
    A('<title>Delta loop 6 m do beacon</title>')
    A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    text(W / 2, 38, "Delta loop de 6 m (PU2OKE) — antena do beacon PU7NOW/B", 22, "middle", True)
    text(W / 2, 62, "triângulo isósceles com a ponta para baixo, alimentado na ponta (50 Ω, sem casador) · "
         "polarização horizontal · ~1 dB acima de um dipolo", 13, "middle", False, GREY)
    front_view()
    top_view()
    notes()
    A('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "antena-delta.svg")
