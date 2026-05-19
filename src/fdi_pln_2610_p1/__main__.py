from dotenv import load_dotenv

from fdi_pln_2610_p1.agente import ejecutar_ciclo, fila, titulo
from fdi_pln_2610_p1.butler import ALIAS, crear_alias

load_dotenv()


def main():
    titulo("AGENTE DE COMERCIO AUTONOMO", caracter="=")

    try:
        codigo, texto = crear_alias(ALIAS)
        if codigo in [200, 201]:
            fila("Alias registrado", ALIAS, "verde")
        else:
            fila(
                "Aviso alias",
                f"{ALIAS} ({codigo}): {texto}",
                "amarillo",
            )
    except Exception as e:
        fila("Aviso registro alias", str(e), "amarillo")

    ejecutar_ciclo()


if __name__ == "__main__":
    main()
