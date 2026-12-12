#!/usr/bin/env python3
"""Genera perfil.svg: la terminal del README de perfil de 6414-806.

Paleta: Flexo · Penumbra (~/dev/dotfiles/paleta/flexo.palette.json), copiada
aquí a mano para que el repo no dependa de los dotfiles.

Capas del acertijo:
  1. lo visible (la terminal);
  2. el cursor parpadea en morse (PALABRA);
  3. dentro del SVG, un comentario en base64 (FINAL).

Uso: python3 generar.py   → escribe perfil.svg junto a este script.
"""
from base64 import b64encode
from pathlib import Path
from xml.sax.saxutils import escape

# Flexo · Penumbra
BG, CARD, BORDER = "#312D28", "#26221E", "#413C38"
FG, DIM, GHOST = "#EAE2D4", "#C1BAAE", "#79746D"
AMBER, TEAL, RED, GREEN = "#F6D99B", "#77CEC8", "#F0A9A0", "#ADE5B7"

PALABRA = "DENTRO"
FINAL = "no había premio. querías saber, y has mirado. con eso basta."

MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
}
UNIDAD = 0.22  # segundos por unidad morse

# Una línea = lista de tramos (texto, color).
LINEAS = [
    [("$ ", TEAL), ("whoami", FG)],
    [("6414-806", AMBER)],
    [("$ ", TEAL), ("file 6414-806", FG)],
    [("6414-806: data", DIM)],
    [("$ ", TEAL), ("cat .plan", FG)],
    [("cat: .plan: Permission denied", DIM)],
    [("$ ", TEAL), ("sudo cat .plan", FG)],
    [("6414-806 is not in the sudoers file.  This incident will be reported.", RED)],
    [("$ ", TEAL), ("ls -a", FG)],
    [(".  ..  .plan  ", DIM), ("kyros-software/", GREEN), ("  ", DIM), ("▒▒▒▒▒▒▒", GHOST)],
    [("$ ", TEAL)],
]

FS, ALTO_LINEA, ANCHO_CHAR = 15, 24, 9.03  # métrica aproximada de monoespaciada
ANCHO, MARGEN, BARRA = 700, 28, 34
ALTO = BARRA + MARGEN + ALTO_LINEA * (len(LINEAS) - 1) + MARGEN


def tramos_morse(palabra: str) -> list[tuple[bool, int]]:
    """(encendido, unidades). Punto 1, raya 3, hueco 1/3/7; acaba en hueco de palabra."""
    out: list[tuple[bool, int]] = []
    for i, letra in enumerate(palabra):
        for j, simbolo in enumerate(MORSE[letra]):
            out.append((True, 1 if simbolo == "." else 3))
            if j < len(MORSE[letra]) - 1:
                out.append((False, 1))
        if i < len(palabra) - 1:
            out.append((False, 3))
    out.append((False, 7))
    return out


def keyframes(palabra: str) -> tuple[str, float]:
    tramos = tramos_morse(palabra)
    total = sum(u for _, u in tramos)
    pasos, t = [], 0
    for encendido, u in tramos:
        pasos.append(f"{100 * t / total:.3f}%{{opacity:{1 if encendido else 0}}}")
        t += u
    pasos.append("100%{opacity:0}")
    return "".join(pasos), total * UNIDAD


def linea_svg(i: int, tramos) -> str:
    y = BARRA + MARGEN + ALTO_LINEA * i
    partes = "".join(
        f'<tspan fill="{color}">{escape(texto)}</tspan>' for texto, color in tramos
    )
    return f'<text x="{MARGEN}" y="{y}" xml:space="preserve">{partes}</text>'


def svg() -> str:
    kf, duracion = keyframes(PALABRA)
    ultima = LINEAS[-1]
    x_cursor = MARGEN + ANCHO_CHAR * sum(len(t) for t, _ in ultima)
    y_cursor = BARRA + MARGEN + ALTO_LINEA * (len(LINEAS) - 1)
    secreto = b64encode(FINAL.encode()).decode()
    cuerpo = "\n  ".join(linea_svg(i, l) for i, l in enumerate(LINEAS))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{ALTO}" viewBox="0 0 {ANCHO} {ALTO}" role="img" aria-label="6414-806">
  <!-- {secreto} -->
  <style>
    text {{ font-family: ui-monospace, 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace; font-size: {FS}px; }}
    .c {{ animation: m {duracion:.2f}s step-end infinite; }}
    @keyframes m {{ {kf} }}
  </style>
  <rect x="0.5" y="0.5" width="{ANCHO - 1}" height="{ALTO - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>
  <path d="M0.5 {BARRA} H{ANCHO - 0.5}" stroke="{BORDER}"/>
  <path d="M10.5 0.5 H{ANCHO - 10.5} A10 10 0 0 1 {ANCHO - 0.5} 10.5 V{BARRA} H0.5 V10.5 A10 10 0 0 1 10.5 0.5 Z" fill="{CARD}"/>
  <circle cx="20" cy="{BARRA / 2}" r="5" fill="{RED}" opacity=".55"/>
  <circle cx="38" cy="{BARRA / 2}" r="5" fill="{AMBER}" opacity=".55"/>
  <circle cx="56" cy="{BARRA / 2}" r="5" fill="{GREEN}" opacity=".55"/>
  <text x="{ANCHO / 2}" y="{BARRA / 2 + 5}" text-anchor="middle" fill="{GHOST}" style="font-size:13px">~ · 6414-806</text>
  {cuerpo}
  <rect class="c" x="{x_cursor:.1f}" y="{y_cursor - FS + 2}" width="{ANCHO_CHAR:.1f}" height="{FS + 3}" fill="{FG}"/>
</svg>
"""


if __name__ == "__main__":
    destino = Path(__file__).with_name("perfil.svg")
    destino.write_text(svg(), encoding="utf-8")
    print(f"{destino} · morse {PALABRA!r} · {keyframes(PALABRA)[1]:.1f} s por ciclo")
