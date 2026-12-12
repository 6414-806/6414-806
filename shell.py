#!/usr/bin/env python3
"""La shell falsa del perfil de 6414-806.

Sin entorno: regenera perfil.svg y README.md desde estado.json.
Con TITULO y VISITANTE en el entorno (lo hace la Action de un issue
«sh: <comando>»): resuelve el comando contra la tabla COMANDOS, guarda el
estado, regenera, y escribe en stdout el comentario para el issue.

Nada se ejecuta: cada comando es una función que devuelve texto. El texto
libre del visitante NUNCA llega al perfil (solo su login, validado); en el
comentario del issue va saneado.

Paleta: Flexo · Penumbra (~/dev/dotfiles/paleta/flexo.palette.json).
Capas del acertijo: lo visible, el cursor en morse (PALABRA) y un comentario
base64 dentro del SVG (FINAL).
"""
from __future__ import annotations

import json
import os
import re
import sys
from base64 import b64encode
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parent
ESTADO = RAIZ / "estado.json"
REPO = "6414-806/6414-806"
DUENO = "6414-806"
NACIMIENTO = datetime(2026, 12, 12, 19, 55, 26, tzinfo=timezone.utc)  # created_at del repo

# Flexo · Penumbra
BG, CARD, BORDER = "#312D28", "#26221E", "#413C38"
FG, DIM, GHOST = "#EAE2D4", "#C1BAAE", "#79746D"
AMBER, TEAL, RED, GREEN, BLUE = "#F6D99B", "#77CEC8", "#F0A9A0", "#ADE5B7", "#A3D4FF"

PALABRA = "DENTRO"
FINAL = "no había premio. querías saber, y has mirado. con eso basta."

MAX_HISTORIA, MAX_INCIDENTES, MAX_COLS = 20, 50, 70
LOGIN_OK = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")

# ---------------------------------------------------------------- comandos
# Cada comando: (visitante, estado) -> lista de líneas (texto, color).
Linea = list[tuple[str, str]]


def _uptime(_v, _e) -> list[Linea]:
    delta = datetime.now(timezone.utc) - NACIMIENTO
    dias, resto = delta.days, delta.seconds
    return [[(f"up {dias} days, {resto // 3600}:{resto % 3600 // 60:02d}, "
              f"{_e['ejecuciones']} visitors typed something", DIM)]]


def _history(_v, e) -> list[Linea]:
    ultimas = e["historia"][-5:]
    if not ultimas:
        return [[("(empty. you could be the first.)", DIM)]]
    base = e["ejecuciones"] - len(ultimas)
    return [[(f"{base + i + 1:>5}  ", GHOST), (h["cmd"], FG), (f"  # {h['user']}", GHOST)]
            for i, h in enumerate(ultimas)]


def _sudo(v, e) -> list[Linea]:
    if v not in e["incidentes"]:
        e["incidentes"].append(v)
        e["incidentes"] = e["incidentes"][-MAX_INCIDENTES:]
    return [[(f"{v} is not in the sudoers file.  This incident will be reported.", RED)],
            [(f"# reported. see the incident log below. ({len(e['incidentes'])} so far)", GHOST)]]


def _help(_v, _e) -> list[Linea]:
    return [[("whoami  ls -la  cat .plan  sudo cat .plan  uptime  history", DIM)],
            [("some things are not on this list.", GHOST)]]


COMANDOS = {
    "whoami": lambda v, e: [[(v, AMBER)], [("(you asked.)", GHOST)]],
    "ls": lambda v, e: [[("kyros-software/  perfil.svg", DIM)]],
    "ls -a": lambda v, e: [[(".  ..  .plan  ", DIM), ("kyros-software/", GREEN), ("  perfil.svg  ▒▒▒▒▒▒▒", DIM)]],
    "ls -la": lambda v, e: [
        [("d---------  ", GHOST), (".", DIM)],
        [("----------  ", GHOST), (".plan", DIM)],
        [("drwxr-xr-x  ", GHOST), ("kyros-software/", GREEN)],
        [("-rw-r--r--  ", GHOST), ("perfil.svg", DIM), ("   (look inside it)", GHOST)],
        [("??????????  ", GHOST), ("▒▒▒▒▒▒▒", GHOST)],
    ],
    "cat .plan": lambda v, e: [[("cat: .plan: Permission denied", DIM)]],
    "sudo cat .plan": _sudo,
    "sudo su": _sudo,
    "sudo -i": _sudo,
    "uptime": _uptime,
    "history": _history,
    "help": _help,
    "pwd": lambda v, e: [[("/home/6414-806", DIM)]],
    "cd kyros-software": lambda v, e: [[("-> github.com/kyros-software", GREEN)]],
    "cat perfil.svg": lambda v, e: [[("cat: perfil.svg: it is right above you.", DIM)]],
    "strings perfil.svg": lambda v, e: [[(b64encode(FINAL.encode()).decode()[:MAX_COLS], AMBER)]],
    "exit": lambda v, e: [[("there is no exit.", DIM)]],
    "clear": lambda v, e: [[("no.", DIM)]],
}
PUBLICOS = ["whoami", "ls -la", "cat .plan", "sudo cat .plan", "uptime", "history", "help"]


def normalizar(titulo: str) -> str:
    """«sh: <comando>» -> comando en minúsculas, espacios colapsados, como mucho 80 chars."""
    t = titulo.strip()
    if t.lower().startswith("sh:"):
        t = t[3:]
    return " ".join(t.split()).lower()[:80]


def resolver(cmd: str, visitante: str, estado: dict) -> tuple[str, list[Linea]]:
    """(comando tal como se muestra en el perfil, salida). Lo desconocido no se repite."""
    if cmd in COMANDOS:
        return cmd, COMANDOS[cmd](visitante, estado)
    if cmd.startswith("rm "):
        return "rm ▒▒▒", [[("nice try.", RED)]]
    if cmd.startswith("sudo "):
        return "sudo ▒▒▒", _sudo(visitante, estado)
    if not cmd:
        return "", [[("", DIM)]]
    return "▒▒▒", [[("sh: command not found (and not echoed: this is a public wall)", DIM)]]


def sanear_comentario(s: str) -> str:
    """Para el comentario del issue: solo ASCII imprimible sin backticks."""
    return re.sub(r"[^ -~]|`", "?", s)[:80]


# ---------------------------------------------------------------- estado
def cargar() -> dict:
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"ejecuciones": 0, "ultima": None, "historia": [], "incidentes": []}


def guardar(e: dict) -> None:
    ESTADO.write_text(json.dumps(e, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- SVG
MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
}
UNIDAD = 0.22  # segundos por unidad morse
FS, ALTO_LINEA, ANCHO_CHAR = 15, 24, 9.03  # métrica aproximada de monoespaciada
ANCHO, MARGEN, BARRA = 700, 28, 34

INTRO: list[Linea] = [
    [("$ ", TEAL), ("whoami", FG)],
    [("6414-806", AMBER)],
    [("$ ", TEAL), ("file 6414-806", FG)],
    [("6414-806: data", DIM)],
    [("$ ", TEAL), ("cat .plan", FG)],
    [("cat: .plan: Permission denied", DIM)],
    [("$ ", TEAL), ("sudo cat .plan", FG)],
    [("6414-806 is not in the sudoers file.  This incident will be reported.", RED)],
]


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


def recortar(linea: Linea) -> Linea:
    out, usados = [], 0
    for texto, color in linea:
        resto = MAX_COLS - usados
        if resto <= 0:
            break
        out.append((texto[:resto], color))
        usados += len(texto[:resto])
    return out


def lineas_terminal(e: dict) -> list[Linea]:
    lineas = list(INTRO)
    u = e.get("ultima")
    if u:
        lineas.append([(f"{u['user']}@6414-806", BLUE), (":~$ ", TEAL), (u["cmd"], FG)])
        lineas += [[tuple(t) for t in l] for l in u["salida"]]
    lineas.append([("$ ", TEAL)])
    return [recortar(l) for l in lineas]


def svg(e: dict) -> str:
    lineas = lineas_terminal(e)
    alto = BARRA + MARGEN + ALTO_LINEA * (len(lineas) - 1) + MARGEN
    kf, duracion = keyframes(PALABRA)
    x_cursor = MARGEN + ANCHO_CHAR * sum(len(t) for t, _ in lineas[-1])
    y_cursor = BARRA + MARGEN + ALTO_LINEA * (len(lineas) - 1)
    secreto = b64encode(FINAL.encode()).decode()
    cuerpo = "\n  ".join(
        f'<text x="{MARGEN}" y="{BARRA + MARGEN + ALTO_LINEA * i}" xml:space="preserve">'
        + "".join(f'<tspan fill="{c}">{escape(t)}</tspan>' for t, c in l)
        + "</text>"
        for i, l in enumerate(lineas)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="{alto}" viewBox="0 0 {ANCHO} {alto}" role="img" aria-label="6414-806">
  <!-- {secreto} -->
  <style>
    text {{ font-family: ui-monospace, 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace; font-size: {FS}px; }}
    .c {{ animation: m {duracion:.2f}s step-end infinite; }}
    @keyframes m {{ {kf} }}
  </style>
  <rect x="0.5" y="0.5" width="{ANCHO - 1}" height="{alto - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>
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


# ---------------------------------------------------------------- README
def nombre_svg(e: dict) -> str:
    return f"perfil-{e['ejecuciones']}.svg"


def enlace(cmd: str) -> str:
    titulo = quote(f"sh: {cmd}")
    cuerpo = quote("Just hit **Submit new issue**. The terminal on the profile answers in "
                   "about half a minute, and this issue closes itself.\n\n"
                   "(Any title starting with `sh: ` works. Not everything is in the menu.)")
    return (f'<a href="https://github.com/{REPO}/issues/new?title={titulo}&body={cuerpo}">'
            f"<code>{escape(cmd)}</code></a>")


def readme(e: dict) -> str:
    botones = " &middot; ".join(enlace(c) for c in PUBLICOS)
    if e["incidentes"]:
        filas = "\n".join(f"<code>{escape(u)}</code>" for u in reversed(e["incidentes"]))
        log = filas.replace("\n", " &middot; ")
    else:
        log = "<i>nobody yet.</i>"
    return f"""<p align="center">
  <img src="{nombre_svg(e)}" alt="$ whoami → 6414-806" width="700">
</p>

<p align="center">{botones}</p>

<details>
<summary><code>/var/log/incidents</code></summary>
<br>
{log}
</details>
"""


# ---------------------------------------------------------------- main
def main() -> int:
    e = cargar()
    titulo, visitante = os.environ.get("TITULO"), os.environ.get("VISITANTE")
    comentario = None
    if titulo is not None:
        if not visitante or not LOGIN_OK.match(visitante):
            print("visitante no válido", file=sys.stderr)
            return 1
        cmd = normalizar(titulo)
        mostrado, salida = resolver(cmd, visitante, e)
        e["ejecuciones"] += 1
        e["ultima"] = {"user": visitante, "cmd": mostrado, "salida": [[list(t) for t in l] for l in salida]}
        e["historia"] = (e["historia"] + [{"user": visitante, "cmd": mostrado}])[-MAX_HISTORIA:]
        texto = "\n".join("".join(t for t, _ in l) for l in salida)
        comentario = (f"```console\n{visitante}@6414-806:~$ {sanear_comentario(cmd)}\n"
                      f"{sanear_comentario(texto) if mostrado == '▒▒▒' else texto}\n```\n"
                      f"Now look at https://github.com/{DUENO} (it may take a minute to refresh).")
        guardar(e)
    # Un nombre por versión: /raw/main/<f> redirige a raw.githubusercontent.com
    # SIN la query y con max-age=300, así que «?v=N» no rompe la caché; un
    # nombre nuevo sí. Se borra la versión anterior.
    for viejo in RAIZ.glob("perfil*.svg"):
        viejo.unlink()
    (RAIZ / nombre_svg(e)).write_text(svg(e), encoding="utf-8")
    (RAIZ / "README.md").write_text(readme(e), encoding="utf-8")
    if comentario:
        print(comentario)
    return 0


if __name__ == "__main__":
    sys.exit(main())
