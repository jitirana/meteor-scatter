#!/usr/bin/env python3
"""Installation of the 6 m delta loop (PU2OKE, apex down, fed at the bottom apex) for the beacon PU7NOW/B.

    python3 docs/antena_delta.py docs/antena-delta.svg

Labels in Portuguese.
"""
import html
import math
import sys

W, H = 1400, 1540
BLK, GREY, RED, BLUE, GREEN, ORANGE = "#222", "#55606e", "#d62728", "#1f5fa8", "#2f7d4f", "#e07b00"
F_MHZ = 50.067
LAMBDA = 299.792458 / F_MHZ                     # m
PERIM = 1.02 * LAMBDA                           # full-wave loop is a little longer than one wavelength
TOP = 2.40                                      # typical top side, m (isosceles, apex down)
SIDE = (PERIM - TOP) / 2
TRI_H = math.sqrt(SIDE ** 2 - (TOP / 2) ** 2)
MAST_MM = 50                                    # PVC mast outer diameter, mm
SPREAD_MM = 25                                  # spreader pipe (3/4"), mm
COAX_OD_MM = 5.0                                # RG-58
CHOKE_TURNS = 6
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


def choke(turns=CHOKE_TURNS, form_mm=MAST_MM, coax_mm=COAX_OD_MM, f_mhz=F_MHZ):
    """Close-wound coax choke on a form: (inductance uH, reactance ohm, coax used m), Wheeler's formula."""
    d = form_mm + coax_mm                            # turn diameter at the coax centre
    r_in, l_in = d / 2 / 25.4, turns * coax_mm / 25.4
    l_uh = r_in ** 2 * turns ** 2 / (9 * r_in + 10 * l_in)
    return l_uh, 2 * math.pi * f_mhz * l_uh, turns * math.pi * d / 1000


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
    rect(cx - 11, yt, 22, yb + 170 - yt, "#f2f2ee", "#8a8a80", 1.2, 2)
    rect(cx - 11, yb + 170, 22, roof - (yb + 170), "#b9c0c8", "#6b7580", 1.2, 2)
    line([(cx - 20, yb + 170), (cx + 20, yb + 170)], GREY, 1.5)
    text(cx + 20, yb + 192, "daqui para baixo pode ser metal", 11.5, "start", True, GREY)
    text(cx + 20, yb + 208, "(≥ 1 m abaixo da ponta)", 11, "start", False, GREY)
    text(cx + 30, yb + 84, f"mastro de PVC {MAST_MM} mm", 11.5, "start", True, GREY)
    # roof
    A(f'<path d="M60 {roof} L700 {roof} L700 {roof + 16} L60 {roof + 16} Z" fill="#d9c7a8" stroke="#8a7350"/>')
    text(80, roof + 34, "telhado / laje", 12, "start", True, "#6b5530")
    # spreader + T
    rect(xl - 30, yt - 5, (xr - xl) + 60, 10, "#f2f2ee", "#8a8a80", 1.2, 4)
    for sg in (-1, 1):
        x0 = cx + sg * 26
        A(f'<path d="M{x0} {yt - 10} L{x0 + sg * 14} {yt - 10} L{x0 + sg * 22} {yt - 6} L{x0 + sg * 22} {yt + 6} '
          f'L{x0 + sg * 14} {yt + 10} L{x0} {yt + 10} Z" fill="#e4e4dc" stroke="#6b6b60" stroke-width="1.2"/>')
    rect(cx - 26, yt - 13, 52, 26, "#e4e4dc", "#6b6b60", 1.4, 3)
    rect(cx - 13, yt + 13, 26, 12, "#e4e4dc", "#6b6b60", 1.4, 2)
    text(cx, yt - 22, f"T {MAST_MM} mm + buchas {MAST_MM} × {SPREAD_MM} (painel 3)", 12, "middle", True)
    text(cx, yt + 42, f"cano de PVC {SPREAD_MM} mm (¾\"), 2 pedaços", 11.5, "middle", False, GREY)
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
    text(cx, yt + 62, f"perímetro ≈ {m_fmt(PERIM)} m", 12, "middle", True, BLUE)
    dim_v(xl - 70, yt, yb, f"≈ {m_fmt(TRI_H)} m")
    # feed point at the bottom apex
    rect(cx - 14, yb - 4, 28, 30, "#2b2b2b", "#000", 1, 4)
    A(f'<circle cx="{cx - 20}" cy="{yb + 18}" r="6" fill="#c9ced6" stroke="#555"/>')
    text(cx + 22, yb + 6, "caixinha de alimentação (SO-239)", 11.5, "start", True)
    text(cx + 22, yb + 22, "abraçadeira de nylon no mastro", 11, "start", False, GREY)
    # coax with choke
    cy0 = yb + 40
    line([(cx - 20, yb + 24), (cx - 20, cy0)], BLUE, 4)
    for i in range(CHOKE_TURNS):
        A(f'<ellipse cx="{cx}" cy="{cy0 + 6 + i * 8}" rx="20" ry="6" fill="none" stroke="{BLUE}" stroke-width="3.5"/>')
    yc = cy0 + 6 + CHOKE_TURNS * 8
    line([(cx - 18, yc), (cx - 18, roof - 60), (cx - 34, roof - 40), (cx - 18, roof - 20), (cx - 18, roof)], BLUE, 4)
    _, xl_ohm, used = choke()
    text(cx - 34, cy0 + 12, f"choke: {CHOKE_TURNS} voltas no", 11.5, "end", True, BLUE)
    text(cx - 34, cy0 + 28, f"próprio mastro ({m_fmt(used)} m de cabo,", 11, "end", False, BLUE)
    text(cx - 34, cy0 + 44, f"≈ {xl_ohm:.0f} Ω), logo abaixo da ponta", 11, "end", False, BLUE)
    text(cx - 40, roof - 36, "RG-58 até o filtro", 11, "end", True, BLUE)
    # heights
    dim_v(690, yb, roof, "≥ 3 m (melhor 5 m)")
    text(690 - 8, (yb + roof) / 2 + 20, "da ponta ao telhado", 11, "end", False, GREY)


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


def details():
    panel(30, 800, 1340, 360, "3. Detalhe do topo e do choke",
          "T soldável de 50 mm com buchas de redução para o cano de ¾\"; choke enrolado no próprio mastro")
    # --- T assembly (front view, larger)
    cx, cy = 360, 940
    pipe = "#f2f2ee"
    # spreader pipes (25 mm)
    for sg in (-1, 1):
        x_b = cx + sg * 110
        rect(min(x_b, x_b + sg * 190), cy - 13, 190, 26, pipe, "#8a8a80", 1.2, 3)
        # hole for the cord at the far end
        A(f'<circle cx="{x_b + sg * 178}" cy="{cy}" r="4" fill="#fff" stroke="#555"/>')
        line([(x_b + sg * 178, cy), (x_b + sg * 205, cy - 22)], ORANGE, 2, "4 3")
    # reducing bushings 50 x 25 (long)
    for sg in (-1, 1):
        x0 = cx + sg * 62
        A(f'<path d="M{x0} {cy - 30} L{x0 + sg * 28} {cy - 30} L{x0 + sg * 40} {cy - 18} L{x0 + sg * 48} {cy - 18} '
          f'L{x0 + sg * 48} {cy + 18} L{x0 + sg * 40} {cy + 18} L{x0 + sg * 28} {cy + 30} L{x0} {cy + 30} Z" '
          f'fill="#dcdcd2" stroke="#6b6b60" stroke-width="1.4"/>')
    # T body (50 mm): run horizontal, branch down
    rect(cx - 62, cy - 34, 124, 68, "#e4e4dc", "#6b6b60", 1.6, 4)
    rect(cx - 36, cy + 34, 72, 46, "#e4e4dc", "#6b6b60", 1.6, 3)
    # mast entering the branch
    rect(cx - 30, cy + 80, 60, 120, pipe, "#8a8a80", 1.2, 2)
    line([(cx - 30, cy + 46), (cx + 30, cy + 46)], "#8a8a80", 1, )
    # locking bolt
    line([(cx - 52, cy + 60), (cx + 52, cy + 60)], "#555", 3)
    rect(cx - 60, cy + 54, 8, 12, "#777", "#333", 1, 1)
    rect(cx + 52, cy + 55, 10, 10, "#999", "#333", 1, 1)
    # loop top wire over the T, tied
    line([(cx - 300, cy - 40), (cx + 300, cy - 40)], BLK, 3)
    for x in (cx - 20, cx + 20):
        rect(x - 3, cy - 46, 6, 14, "#ffffff", "#333", 1, 1)
    text(cx, cy - 56, f"T soldável {MAST_MM} mm (o ramo do meio virado para baixo)", 12, "middle", True)
    text(cx - 250, cy - 70, "fio de cima da delta", 11, "middle", True)
    text(cx - 250, cy - 56, "(preso no T com abraçadeira)", 10.5, "middle", False, GREY)
    text(cx - 86, cy + 52, f"bucha de redução longa {MAST_MM} × {SPREAD_MM}", 11, "end", True)
    text(cx - 86, cy + 66, "(cola de PVC)", 10.5, "end", False, GREY)
    text(cx + 160, cy + 32, f"cano {SPREAD_MM} mm (¾\"), ~1,25 m de cada lado", 11, "start", True)
    text(cx + 160, cy + 46, "furo de 4 mm na ponta para a cordinha", 10.5, "start", False, GREY)
    text(cx + 70, cy + 92, "parafuso inox M5 × 70 + porca:", 11, "start", True)
    text(cx + 70, cy + 106, "trava o T no mastro, sem cola", 10.5, "start", False, GREY)
    text(cx + 70, cy + 120, "(tire, gire para mirar, recoloque)", 10.5, "start", False, GREY)
    text(cx - 40, cy + 150, f"mastro {MAST_MM} mm", 11, "end", True, GREY)
    # --- choke detail
    mx, my = 930, 880
    rect(mx - 30, my, 60, 250, pipe, "#8a8a80", 1.2, 2)
    rect(mx - 20, my + 8, 40, 36, "#2b2b2b", "#000", 1, 4)
    A(f'<circle cx="{mx - 34}" cy="{my + 30}" r="7" fill="#c9ced6" stroke="#555"/>')
    line([(mx - 20, my + 2), (mx - 60, my - 30)], BLK, 3)
    line([(mx + 20, my + 2), (mx + 60, my - 30)], BLK, 3)
    text(mx + 60, my - 36, "ponta da delta", 11, "start", True)
    line([(mx - 34, my + 37), (mx - 34, my + 62)], BLUE, 5)
    top = my + 70
    for i in range(CHOKE_TURNS):
        y = top + i * 12
        A(f'<path d="M{mx - 34} {y} Q{mx} {y + 14} {mx + 34} {y + 6}" stroke="{BLUE}" stroke-width="6" fill="none"/>')
        A(f'<path d="M{mx + 34} {y + 6} Q{mx} {y - 2} {mx - 34} {y + 12}" stroke="#7fa6d6" stroke-width="5" '
          f'fill="none" stroke-dasharray="3 3"/>')
    ye = top + CHOKE_TURNS * 12
    line([(mx - 34, ye), (mx - 34, my + 250)], BLUE, 5)
    for y in (top - 6, ye + 4):
        rect(mx - 38, y - 3, 76, 6, "#222", "#000", 1, 2)
    l_uh, x_ohm, used = choke()
    rows = [(f"{CHOKE_TURNS} voltas de RG-58 encostadas, sem cruzar", True),
            (f"no mastro de {MAST_MM} mm: espira de Ø ≈ {MAST_MM + COAX_OD_MM:.0f} mm", False),
            (f"≈ {m_fmt(used)} m de cabo · ≈ {l_uh:.1f} µH · ≈ {x_ohm:.0f} Ω em 50 MHz", False),
            ("abraçadeira UV em cima e embaixo (ou autofusão)", False),
            ("mais voltas não: acima de ~1,2 m de cabo o choke", False),
            ("ressoa abaixo de 50 MHz e deixa de bloquear", False),
            ("teste: com o beacon ligado, mexa no coaxial abaixo", True),
            ("do choke; se a ROE não muda, ele está funcionando", False)]
    for i, (s_, b) in enumerate(rows):
        text(mx + 56, my + 80 + i * 20, s_, 11.5, "start", b, BLUE if i < 3 else BLK)


def notes():
    panel(30, 1180, 1340, 340, "4. Montagem, ajuste e material", "")
    left = [
        ("Montagem", True),
        ("• Monte no chão: T + buchas coladas + canos de ¾\"; cantos de cima amarrados nas pontas com cordinha.", False),
        ("• O fio fica num plano só, esticado, sem torcer; a ponta de baixo presa no mastro com abraçadeira.", False),
        ("• Mastro de PVC 50 mm no T, travado com o parafuso: metal no meio do triângulo desafina a antena.", False),
        ("• Longe de calhas, fios, antenas de TV e do dipolo de FM (≥ 5 m; beacon e receptor na mesma casa).", False),
        ("• Choke no próprio mastro, logo abaixo da ponta; coaxial descendo junto do mastro e uma barriga", False),
        ("  (pingadeira) antes de entrar na casa. Fita de autofusão no SO-239.", False),
        ("Material", True),
        ("• Tubo de PVC soldável 50 mm ≈ 3 m (mastro: ≥ 1 m abaixo da ponta antes do metal), T 50 mm,", False),
        ("  2 buchas de redução longas 50 × 25, tubo 25 mm (¾\") ≈ 2,5 m, cola de PVC, parafuso inox M5 × 70.", False),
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
        y = 1242
        for s, b in rows:
            if b and y > 1242:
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
    details()
    notes()
    A('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "antena-delta.svg")
