#!/usr/bin/env python3
"""Pin-by-pin wiring of the 6 m beacon: Nano, Si5351, DS3231, attenuator, 2 W module, power.

    python3 docs/beacon_wiring.py docs/beacon-wiring.svg

Labels in Portuguese.
"""
import html
import math
import sys

W, H = 1500, 1010
RED, BLK, GREY, BLUE, YEL, ORANGE, PURPLE, RF = ("#d62728", "#222", "#55606e", "#1f5fa8", "#c9a400",
                                                "#d46a00", "#7a4ea3", "#5b6b7a")
o = []
A = o.append
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="Arial, Helvetica, sans-serif" font-size="14">')
A('<title>Ligações do beacon 6 m</title>')
A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')


def text(x, y, s, size=12.5, anchor="start", bold=False, color=BLK):
    fw = ' font-weight="bold"' if bold else ''
    on_board = color in ("#ffffff", "#dfe8f1")
    halo = '' if on_board else ' stroke="#ffffff" stroke-width="4" paint-order="stroke"'
    A(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{fw}{halo}>'
      f'{html.escape(s, quote=False)}</text>')


def wire(pts, color, w=2.6, dash=""):
    d = "M" + " L".join(f"{x} {y}" for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    A(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none" stroke-linejoin="round" '
      f'stroke-linecap="round"{da}/>')


def dot(x, y, color=BLK):
    A(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')


def board(x, y, w, h, title, sub="", fill="#2b5d8a", dashed=False):
    da = ' stroke-dasharray="7 5"' if dashed else ''
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#1b2b3a" '
      f'stroke-width="1.8"{da}/>')
    text(x + w / 2, y + 24, title, 14.5, "middle", True, "#ffffff")
    if sub:
        text(x + w / 2, y + 42, sub, 11, "middle", False, "#dfe8f1")


def pin(x, y, name, side="right"):
    """A pin on a board edge: side = where the wire leaves."""
    A(f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" fill="#e8c26a" stroke="#7a5b12"/>')
    if side == "right":
        text(x - 10, y + 4, name, 12, "end", True, "#ffffff")
    elif side == "left":
        text(x + 10, y + 4, name, 12, "start", True, "#ffffff")
    elif side == "bottom":
        text(x, y - 10, name, 11.5, "middle", True, "#ffffff")
    else:                                   # top edge: label outside, above the board
        text(x + 8, y - 10, name, 11.5, "start", True)


def ground(x, y):
    wire([(x, y), (x, y + 8)], BLK, 2)
    wire([(x - 9, y + 8), (x + 9, y + 8)], BLK, 2)
    wire([(x - 5, y + 12), (x + 5, y + 12)], BLK, 2)
    wire([(x - 2, y + 16), (x + 2, y + 16)], BLK, 2)


def res_h(x1, x2, y, label):
    z = 30
    a = x1 + (x2 - x1 - z) / 2
    pts = [(x1, y), (a, y)] + [(a + (i + 0.5) * z / 6, y + (-6 if i % 2 == 0 else 6)) for i in range(6)] + \
          [(a + z, y), (x2, y)]
    wire(pts, BLK, 2)
    text((x1 + x2) / 2, y - 11, label, 11.5, "middle", True)


def res_v(x, y1, y2, label):
    z = 30
    a = y1 + (y2 - y1 - z) / 2
    pts = [(x, y1), (x, a)] + [(x + (-6 if i % 2 == 0 else 6), a + (i + 0.5) * z / 6) for i in range(6)] + \
          [(x, a + z), (x, y2)]
    wire(pts, BLK, 2)
    text(x + 12, (y1 + y2) / 2 + 4, label, 11.5, "start", True)


def cap_h(x1, x2, y, label):
    m = (x1 + x2) / 2
    wire([(x1, y), (m - 4, y)], BLK, 2)
    wire([(m - 4, y - 11), (m - 4, y + 11)], BLK, 2.4)
    wire([(m + 4, y - 11), (m + 4, y + 11)], BLK, 2.4)
    wire([(m + 4, y), (x2, y)], BLK, 2)
    text(m, y - 17, label, 11.5, "middle", True)


def arrow_end(x, y, color, ang=0.0):
    p = [(x, y), (x - 11 * math.cos(ang - 0.4), y - 11 * math.sin(ang - 0.4)),
         (x - 11 * math.cos(ang + 0.4), y - 11 * math.sin(ang + 0.4))]
    A(f'<path d="M{p[0][0]} {p[0][1]} L{p[1][0]} {p[1][1]} L{p[2][0]} {p[2][1]} Z" fill="{color}"/>')


text(W / 2, 38, "Beacon 6 m PU7NOW/B — ligações pino a pino", 22, "middle", True)
text(W / 2, 62, "Nano (ou Uno: mesmos pinos) · Si5351 · DS3231 (opcional) · atenuador · módulo de 2 W · "
     "chaveamento suave · filtro · antena", 13, "middle", False, GREY)

# ---------------------------------------------------------------- boards
NX, NY, NW, NH = 60, 300, 230, 440
board(NX, NY, NW, NH, "Arduino Nano", "USB: programar e monitor serial")
nano = {"5V": 360, "GND": 400, "A4 SDA": 440, "A5 SCL": 480, "D6 KEY": 600, "D7 PTT": 650}
R = NX + NW
for name, y in nano.items():
    pin(R, y, name)
text(NX + 20, NY + 90, "LED D13: pisca a ID", 11, "start", False, "#dfe8f1")
text(NX + 20, NY + 108, "e acende na portadora", 11, "start", False, "#dfe8f1")

SX, SY, SW, SH = 460, 272, 190, 168
board(SX, SY, SW, SH, "Si5351", "módulo CJMCU / Adafruit")
si = {"VIN": 330, "GND": 360, "SDA": 390, "SCL": 420}
for name, y in si.items():
    pin(SX, y, name, "left")
pin(SX + SW, 330, "CLK0", "right")

DX, DY, DW, DH = 460, 470, 190, 120
board(DX, DY, DW, DH, "DS3231", "opcional (TIME_RTC)", "#55606e", True)
ds = {"VCC": 495, "GND": 520, "SDA": 545, "SCL": 570}
for name, y in ds.items():
    pin(DX, y, name, "left")
text(DX + DW + 8, DY + 60, "32K e SQW:", 11, "start", False, GREY)
text(DX + DW + 8, DY + 75, "não ligar", 11, "start", False, GREY)

MX, MY, MW, MH = 930, 270, 200, 170
board(MX, MY, MW, MH, "Módulo 2 W", "1–930 MHz, entrada ≤ 0 dBm", "#7a3b2e")
pin(MX, 330, "RF IN", "left")
pin(MX + MW, 330, "RF OUT", "right")
pin(MX + 50, MY + MH, "+V", "bottom")
pin(MX + 140, MY + MH, "GND", "bottom")

KX, KY, KW, KH = 880, 545, 250, 165
board(KX, KY, KW, KH, "Chaveamento suave", "circuito: beacon-6m.png, painel 2", "#8a5a12")
pin(KX + 80, KY, "+V SAÍDA", "top")
pin(KX, 600, "KEY", "left")
pin(KX, 640, "GND", "left")
pin(KX + 80, KY + KH, "+V ENTRADA", "bottom")

LX, LY, LW, LH = 1175, 290, 150, 80
board(LX, LY, LW, LH, "Filtro PB 6 m", "7 polos, caixa metálica", "#2f7d4f")

# ---------------------------------------------------------------- I2C + power to Si5351
wire([(R, 360), (365, 360), (365, 330), (SX, 330)], RED)               # 5V -> VIN
wire([(R, 400), (380, 400), (380, 360), (SX, 360)], BLK)               # GND
wire([(R, 440), (395, 440), (395, 390), (SX, 390)], BLUE)              # SDA
wire([(R, 480), (410, 480), (410, 420), (SX, 420)], YEL)               # SCL
# DS3231 in parallel (dashed)
for xv, yfrom, yto, col in ((424, 330, 495, RED), (434, 360, 520, BLK), (444, 390, 545, BLUE),
                            (452, 420, 570, YEL)):
    dot(xv, yfrom, col)
    wire([(xv, yfrom), (xv, yto), (DX, yto)], col, 2, "6 4")
text(300, 236, "5 V · GND · SDA (azul) · SCL (amarelo)", 12, "start", True)
text(300, 252, "o DS3231 entra em paralelo nos mesmos 4 fios", 11, "start", False, GREY)

# ---------------------------------------------------------------- RF: CLK0 -> attenuator -> module
y = 330
cx = SX + SW
cap_h(cx, cx + 60, y, "100 nF")
na, nb = cx + 95, cx + 185
wire([(cx + 60, y), (na, y)], BLK, 2)
dot(na, y)
res_v(na, y, y + 60, "100 Ω")
ground(na, y + 60)
res_h(na, nb, y, "68 Ω")
dot(nb, y)
res_v(nb, y, y + 60, "100 Ω")
ground(nb, y + 60)
wire([(nb, y), (MX, y)], RF, 4)
text((nb + MX) / 2, y - 12, "coaxial curto", 11, "middle", False, GREY)
text(na + 45, y + 112, "atenuador 10 dB (π)", 11.5, "middle", True)
text(na + 45, y + 128, "perto do Si5351", 11, "middle", False, GREY)

# module -> filter -> antenna
wire([(MX + MW, 330), (LX, 330)], RF, 4)
wire([(LX + LW, 330), (1345, 330)], RF, 4)
# choke + ZEPP
for i in range(4):
    A(f'<ellipse cx="{1360 + i * 9}" cy="330" rx="9" ry="16" fill="none" stroke="{RF}" stroke-width="3"/>')
wire([(1390, 330), (1405, 330), (1405, 230)], RF, 4)
wire([(1405, 230), (1405, 120)], "#9aa3ad", 6)
text(1418, 150, "ZEPP 6 m", 13, "start", True)
text(1418, 167, "(lado largo para", 11, "start", False, GREY)
text(1418, 182, " o receptor)", 11, "start", False, GREY)
text(1370, 362, "choke", 11, "middle", False, GREY)
text((MX + MW + LX) / 2, 318, "RG-58", 11, "middle", False, GREY)

# ---------------------------------------------------------------- keying and PTT
wire([(R, 600), (KX, 600)], ORANGE)
text(600, 620, "D6 → KEY (alto = portadora)", 12, "middle", True, ORANGE)
wire([(KX + 80, KY), (KX + 80, 500), (MX + 50, 500), (MX + 50, MY + MH)], RED)
wire([(R, 650), (330, 650), (330, 770), (1250, 770), (1250, 690)], PURPLE, 2.4, "8 5")
arrow_end(1250, 690, PURPLE, -math.pi / 2)
A(f'<rect x="1170" y="600" width="210" height="90" rx="8" fill="#f7f0fb" stroke="{PURPLE}" '
  'stroke-width="1.8" stroke-dasharray="7 5"/>')
text(1275, 624, "Fase 2b: PTT do linear", 13, "middle", True, PURPLE)
text(1275, 642, "D7 → 4,7 kΩ → 2N2222", 11.5, "middle", False, GREY)
text(1275, 658, "coletor → PTT (fecha p/ terra)", 11.5, "middle", False, GREY)
text(1275, 674, "agora: não ligar", 11.5, "middle", True, GREY)

# ---------------------------------------------------------------- power
PX, PY = 60, 830
A(f'<rect x="{PX}" y="{PY}" width="230" height="80" rx="8" fill="#f4f6f8" stroke="{GREY}" stroke-width="1.8"/>')
text(PX + 115, PY + 26, "Fonte 19–24 V", 14, "middle", True)
text(PX + 115, PY + 45, "(carregador de notebook)", 11.5, "middle", False, GREY)
text(PX + 115, PY + 62, "+ vermelho · − preto", 11.5, "middle", False, GREY)
BX, BY = 400, 830
A(f'<rect x="{BX}" y="{BY}" width="200" height="80" rx="8" fill="#f4f6f8" stroke="{GREY}" stroke-width="1.8"/>')
text(BX + 100, BY + 26, "Regulador 7805", 14, "middle", True)
text(BX + 100, BY + 45, "com dissipador; 104 na", 11.5, "middle", False, GREY)
text(BX + 100, BY + 62, "entrada e na saída", 11.5, "middle", False, GREY)
# + rail
wire([(PX + 230, PY + 20), (BX, PY + 20)], RED)
dot(340, PY + 20, RED)
wire([(340, PY + 20), (340, 800), (KX + 80, 800), (KX + 80, KY + KH)], RED)
text(800, 792, "+19–24 V para o chaveamento → módulo", 12, "middle", True, RED)
# 7805 out -> Nano 5V pin
wire([(BX + 200, PY + 20), (640, PY + 20), (640, 740), (320, 740), (320, 360)], ORANGE)
dot(320, 360, RED)
text(480, 732, "5 V → pino 5V do Nano (não VIN)", 12, "middle", True, ORANGE)
# ground rail
gy = 940
wire([(PX + 115, PY + 80), (PX + 115, gy), (1040, gy)], BLK)
dot(BX + 100, gy)
wire([(BX + 100, PY + 80), (BX + 100, gy)], BLK)
dot(350, gy)
wire([(350, gy), (350, 690), (305, 690), (305, 400)], BLK)
dot(305, 400)
dot(860, gy)
wire([(860, gy), (860, 640), (KX, 640)], BLK)
dot(1040, gy)
wire([(1040, gy), (1040, 870), (1110, 870), (1110, 470), (MX + 140, 470), (MX + 140, MY + MH)], BLK)
text(700, gy + 18, "GND comum: fonte, regulador, Nano, chaveamento e módulo (um ponto só, fios curtos)",
     12, "middle", True)

# ---------------------------------------------------------------- notes
A(f'<rect x="1130" y="800" width="350" height="125" rx="8" fill="#eef7ee" stroke="#9cc5a6" stroke-width="1.5"/>')
text(1145, 822, "Ordem de montagem", 13.5, "start", True)
lines = [
    "1. Nano + Si5351 pelo USB: ouvir em 50,067",
    "   MHz no RTL-SDR e calibrar XTAL_HZ.",
    "2. Atenuador + módulo + filtro → carga 50 Ω.",
    "3. Antena ZEPP por último.",
    "Nunca 19–24 V no Nano: só os 5 V do 7805.",
]
for i, s_ in enumerate(lines):
    text(1145, 844 + i * 17, s_, 11.5, "start", i == 4)
A('</svg>')
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(o) + "\n")
