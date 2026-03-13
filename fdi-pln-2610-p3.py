import sys
from pathlib import Path

import typer

app = typer.Typer(help="Herramienta para codificar y decodificar entre UTF-8 y PLNCG26")

PUNTUACION_DEC = {
    70: ".",
    71: ",",
    72: ";",
    73: ":",
    74: "¿",
    75: "?",
    76: "¡",
    77: "!",
    78: "—",
    79: '"',
    80: "'",
    81: "(",
    82: ")",
    83: "[",
    84: "]",
    85: "{",
    86: "}",
    87: "<",
    88: ">",
    89: "/",
    90: "\\",
    91: "-",
    92: "_",
    93: "+",
    94: "=",
    95: "&",
    96: "%",
    97: "$",
    98: "@",
    99: "~",
    100: "#",
    101: "*",
}
PUNTUACION_COD = {v: k for k, v in PUNTUACION_DEC.items()}

TILDES_DEC = {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú"}
LETRAS_COD = {
    "á": (20, 50),
    "é": (24, 50),
    "í": (28, 50),
    "ó": (34, 50),
    "ú": (40, 50),
    "ñ": (33, 52),
    "ü": (40, 51),
}
MODIFICADORES = {50, 51, 52, 53}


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
            tiene_tilde = False
            tiene_dieresis = False
            tiene_ene = False

            while i < len(data) and data[i] in MODIFICADORES:
                m = data[i]
                i += 1
                if m == 53:
                    mayuscula = True
                elif m == 50:
                    tiene_tilde = True
                elif m == 51:
                    tiene_dieresis = True
                elif m == 52:
                    tiene_ene = True

            if tiene_ene and char == "n":
                char = "ñ"
            elif tiene_dieresis and char == "u":
                char = "ü"
            elif tiene_tilde and char in TILDES_DEC:
                char = TILDES_DEC[char]

            resultado.append(char.upper() if mayuscula else char)
        elif 60 <= b < 70:
            resultado.append(str(b - 60))
        elif b in PUNTUACION_DEC:
            resultado.append(PUNTUACION_DEC[b])
        else:
            resultado.append("�")

    return "".join(resultado).encode("utf-8")


def codificar_plncg26(data: bytes) -> bytes:
    texto = (
        data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    )
    resultado = bytearray()

    for c in texto:
        if c == "\n":
            resultado.append(10)
        elif c == " ":
            resultado.append(11)
        elif c in PUNTUACION_COD:
            resultado.append(PUNTUACION_COD[c])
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
        else:
            if "?" in PUNTUACION_COD:
                resultado.append(PUNTUACION_COD["?"])

    return bytes(resultado)


def detectar_plncg26(data: bytes) -> float:
    if not data:
        return 0.0

    texto = decodificar_plncg26(data[:2000]).decode("utf-8", errors="ignore")
    if not texto:
        return 0.0

    buenos = 0
    puntuacion_valida = set(PUNTUACION_COD.keys())
    for c in texto:
        if c.isalpha() or c.isdigit() or c in {" ", "\n"} or c in puntuacion_valida:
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

"""
PROCESO MENTAL

Empezamos a partir de la pista de que principal.bin era la frase “El veloz murciélago…”, 
es decir, solo con un .bin y un texto conocido.

Al visualizar el contenido del binario vimos que se repetía mucho el número 0x0b. Por eso,
lo tomamos como candidato a espacio.

Después, nos fijamos en el principio del binario y lo comparamos con el inicio del texto. 
Como sabemos que empieza por “El ”, buscamos una secuencia corta de bytes que encaje con dos 
letras y un separador. Encontramos algo como 18 35 1f 0b. La duda aparece porque hay tres bytes
antes del espacio: ahí deducimos que uno de esos bytes no es una letra, sino un modificador (por
ejemplo, la mayúscula de la “E”).

Luego intentamos deducir cómo están codificadas las letras. El 0x18 parece corresponder a “e”,
por lo que miramos si hay un patrón parecido para otras letras. En estos casos, las diferencias
entre bytes coinciden con el orden alfabético, por lo que concluimos que las letras normales
están en un rango y se obtienen con una fórmula del tipo “valor base + posición”.

Después, nos fijamos en palabras con caracteres especiales como “cigüeña”, “saxofón” o “murciélago”.
En el binario aparecen bytes extra justo después de la letra base, lo que sugiere modificadores.
Probamos a asignarlos a “tilde”, “diéresis” y “ñ” y verificamos si encaja en todos los casos.

Finalmente, revisamos los signos de puntuación. Buscamos el byte que aparece justo donde hay un
punto final en el texto. Como el byte era constante a lo largo del binario donde había signos de puntuación,
lo asignamos a ese símbolo.

Este ha sido nuestro proceso para construir el diccionario "traductor". No lo hemos dado por hecho
sino que lo hemos ido deduciendo y validando con cada coincidencia.
"""
