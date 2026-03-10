import sys
from pathlib import Path

import typer

app = typer.Typer(help="Herramienta para codificar y decodificar entre UTF-8 y PLNCG26")

SIGNOS_DEC = {
    70: ".",  71: ",",  72: ";",  73: ":",
    74: "¿",  75: "?",  76: "¡",  77: "!",
    78: "—",  79: '"',  80: '"',
    81: "(",  82: ")",  100: "#", 101: "*",
}

SIGNOS_COD = {
    ".": 70, ",": 71, ";": 72, ":": 73,
    "¿": 74, "?": 75, "¡": 76, "!": 77,
    "—": 78, "(": 81, ")": 82, "#": 100, "*": 101,
}

TILDES_DEC = {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú"}

LETRAS_COD = {
    "á": (20, 50), "é": (24, 50), "í": (28, 50),
    "ó": (34, 50), "ú": (40, 50),
    "ñ": (33, 52), "ü": (40, 51),
}


def decodificar_plncg26(data: bytes) -> bytes:
    resultado = []
    i = 0

    while i < len(data):
        b = data[i]
        i += 1

        if b == 10:
            resultado.append("\n")
        elif b == 11:
            resultado.append(" ")
        elif 20 <= b < 46:
            char = chr(b - 20 + ord("a"))
            mayuscula = False

            while i < len(data):
                m = data[i]
                if m == 53:
                    mayuscula = True
                    i += 1
                elif m == 50 and char in TILDES_DEC:
                    char = TILDES_DEC[char]
                    i += 1
                elif m == 51 and char == "u":
                    char = "ü"
                    i += 1
                elif m == 52 and char == "n":
                    char = "ñ"
                    i += 1
                else:
                    break

            resultado.append(char.upper() if mayuscula else char)
        elif 60 <= b < 70:
            resultado.append(str(b - 60))
        elif b in SIGNOS_DEC:
            resultado.append(SIGNOS_DEC[b])

    return "".join(resultado).encode("utf-8")


def codificar_plncg26(data: bytes) -> bytes:
    texto = data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    resultado = bytearray()

    for i, c in enumerate(texto):
        if c == "\n":
            resultado.append(10)
        elif c == " ":
            resultado.append(11)
        elif c in SIGNOS_COD:
            resultado.append(SIGNOS_COD[c])
        elif c in ('"', '"', '"'):
            anterior = texto[i - 1] if i > 0 else ""
            siguiente = texto[i + 1] if i + 1 < len(texto) else ""
            resultado.append(79 if anterior.isalpha() and siguiente.isalpha() else 80)
        elif c in ("'", "'", "'"):
            resultado.append(80)
        elif c in "0123456789":
            resultado.append(60 + int(c))
        elif c.lower() in "abcdefghijklmnopqrstuvwxyzáéíóúñü":
            base = c.lower()
            mayuscula = c.isupper()

            if base in LETRAS_COD:
                byte_base, byte_mod = LETRAS_COD[base]
                resultado.append(byte_base)
                if mayuscula:
                    resultado.append(53)
                resultado.append(byte_mod)
            else:
                resultado.append(20 + ord(base) - ord("a"))
                if mayuscula:
                    resultado.append(53)

    return bytes(resultado)


def detectar_plncg26(data: bytes) -> float:
    if not data:
        return 0.0

    texto = decodificar_plncg26(data[:2000]).decode("utf-8", errors="ignore")
    if not texto:
        return 0.0

    buenos = 0
    for c in texto:
        if c.isalpha() or c.isdigit() or c in ' \n.,;:¿?¡!—"()#*':
            buenos += 1

    probabilidad = buenos / min(len(data), 2000)
    if probabilidad > 0.6:
        probabilidad = min(1.0, probabilidad + 0.2)

    return probabilidad


def leer_fichero(fichero: str) -> bytes:
    try:
        return Path(fichero).read_bytes()
    except FileNotFoundError:
        typer.echo(f"Error: el archivo {fichero} no existe", err=True)
        raise typer.Exit(code=1)


@app.command()
def decode(fichero: str):
    datos = leer_fichero(fichero)
    sys.stdout.buffer.write(decodificar_plncg26(datos))


@app.command()
def encode(fichero: str):
    datos = leer_fichero(fichero)
    sys.stdout.buffer.write(codificar_plncg26(datos))


@app.command()
def detect(fichero: str):
    datos = leer_fichero(fichero)
    typer.echo(f"{detectar_plncg26(datos):.4f}")


if __name__ == "__main__":
    app()
