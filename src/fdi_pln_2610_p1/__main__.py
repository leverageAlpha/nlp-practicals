import requests
from dotenv import load_dotenv

from fdi_pln_2610_p1.agente import ejecutar_ciclo, fila, titulo
from fdi_pln_2610_p1.butler import ALIAS, BUTLER_URL

load_dotenv()


def main():
    titulo("AGENTE DE COMERCIO AUTONOMO", caracter="=")

    try:
        url_registro = f"{BUTLER_URL}/alias/{ALIAS}"
        res = requests.post(url_registro)
        if res.status_code in [200, 201]:
            fila("Alias registrado", ALIAS, "verde")
        else:
            fila(
                "Aviso alias",
                f"{ALIAS} ({res.status_code}): {res.text}",
                "amarillo",
            )
    except Exception as e:
        fila("Aviso registro alias", str(e), "amarillo")

    ejecutar_ciclo()


if __name__ == "__main__":
    main()
