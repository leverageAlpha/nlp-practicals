import hashlib
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv()

# =====================
# CONFIGURACIÓN
# =====================

BUTLER_URL = os.getenv("FDI_PLN__BUTLER_ADDRESS")
NOMBRE = os.getenv("NOMBRE", "groot")
MODELO = os.getenv("MODELO", "qwen3:8b")
ALIAS = NOMBRE
# Modo monopuesto: si está activo, se envía ?agente= en cada request
# Útil para testing local. En el laboratorio (multipuesto) no es necesario.
MODO_MONOPUESTO = os.getenv("MODO_MONOPUESTO", "").lower() in ("1", "true", "si")


def _params():
    """Devuelve los query params comunes. En modo monopuesto incluye ?agente=ALIAS."""
    if MODO_MONOPUESTO and ALIAS:
        return {"agente": ALIAS}
    return {}


# =====================
# GESTIÓN DE CORREOS LEÍDOS
# Persistencia en fichero JSON: los IDs procesados se guardan en disco
# para que sobrevivan a reinicios del agente.
# =====================

STATE_DIR = os.getenv(
    "FDI_PLN_STATE_DIR",
    os.path.join(os.path.expanduser("~"), ".fdi_pln_2610_p1"),
)
LEIDOS_PATH = os.path.join(STATE_DIR, "correos_leidos.json")


def cargar_leidos():
    """Carga el set de IDs leídos desde disco. Si no existe el fichero, devuelve set vacío."""
    if os.path.exists(LEIDOS_PATH):
        try:
            with open(LEIDOS_PATH, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception as e:
            print_color(
                f"[LEÍDOS] No se pudo leer {LEIDOS_PATH}: {e}. Empezando vacío.",
                "amarillo",
            )
    return set()


def guardar_leidos(leidos):
    """Persiste el set de IDs leídos en disco."""
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(LEIDOS_PATH, "w", encoding="utf-8") as f:
            json.dump(list(leidos), f)
    except Exception as e:
        print_color(f"[LEÍDOS] Error guardando {LEIDOS_PATH}: {e}", "rojo")


def filtrar_no_leidos(buzon_completo, correos_leidos):
    """
    Devuelve solo los correos cuyo ID no está en correos_leidos.
    Soporta que el campo identificador sea 'id', 'uid' o 'Id'.
    """
    no_leidos = []
    for correo in buzon_completo:
        # Intentamos varios nombres de campo comunes para el ID
        uid = correo.get("id") or correo.get("uid") or correo.get("Id")
        if not uid:
            serializado = json.dumps(correo, sort_keys=True, ensure_ascii=False)
            uid = hashlib.sha256(serializado.encode("utf-8")).hexdigest()
        if uid not in correos_leidos:
            no_leidos.append((uid, correo))
    return no_leidos


def marcar_como_leidos(correos_leidos, uids):
    """Añade los IDs procesados en este turno al set de leídos."""
    correos_leidos.update(uids)


# =====================
# FUNCIONES BUTLER
# =====================


def crear_alias(nombre):
    url = f"{BUTLER_URL}/alias/{nombre}"
    try:
        response = requests.post(url, params=_params())
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return None, f"Error de conexión: {e}"


def get_alias():
    buzon = leer_buzon()
    return buzon["Alias"][0]


def leer_buzon():
    try:
        r = requests.get(f"{BUTLER_URL}/info", params=_params())
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print_color(f"Error conectando con buzón: {e}", "rojo")
    return {}


def ver_destinatarios():
    try:
        r = requests.get(BUTLER_URL + "/gente", params=_params())
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"Error conectando con buzón: {e}")
    return {}


def enviar_carta(destinatario, asunto, cuerpo):
    """Envía un mensaje de texto a otro agente."""
    payload = {
        "remi": ALIAS,
        "dest": destinatario,
        "asunto": asunto,
        "cuerpo": cuerpo,
        "id": ALIAS,
    }
    try:
        p = requests.post(f"{BUTLER_URL}/carta", json=payload, params=_params())
        return p.status_code, p.text
    except Exception as e:
        return 500, str(e)


def enviar_paquete(destinatario, paquete):
    """Versión corregida usando la estructura que sí funciona"""
    try:
        r = requests.post(
            f"{BUTLER_URL}/paquete/{destinatario}",
            json=paquete,
            params=_params(),
        )
        return r.status_code, r.text
    except Exception as e:
        return 500, str(e)


def borrar_mail(uid):
    """Borra un correo del servidor Butler por su ID."""
    try:
        url = f"{BUTLER_URL}/mail/{uid}"
        response = requests.delete(url, params=_params())
        return response.status_code, response.text
    except Exception as e:
        return 500, str(e)


def get_estado_actual():
    """Recopila toda la info necesaria para que el agente piense."""
    datos = leer_buzon()
    gente = ver_destinatarios()

    # El Buzón puede llegar como dict {uuid: correo} o como lista [correo, ...]
    # Lo normalizamos siempre a lista para que filtrar_no_leidos funcione igual.
    buzon_raw = datos.get("Buzon", [])
    if isinstance(buzon_raw, dict):
        buzon_lista = []
        for uuid_clave, correo in buzon_raw.items():
            # Si el correo ya trae campo "id", lo respetamos; si no, usamos la clave del dict
            if "id" not in correo:
                correo = {**correo, "id": uuid_clave}
            buzon_lista.append(correo)
    else:
        buzon_lista = buzon_raw

    return {
        "mis_recursos": datos.get("Recursos", {}),
        "mis_objetivos": datos.get("Objetivo", {}),
        "buzon": buzon_lista,
        "agentes_visibles": gente,
    }


# =====================
# UTILIDADES
# =====================


def print_color(texto, color):
    colores = {
        "rojo": "\033[31m",  # error
        "verde": "\033[32m",  # correcto
        "azul": "\033[34m",
        "amarillo": "\033[33m",
        "cian": "\033[36m",
        "gris": "\033[90m",
    }
    print(f"{colores.get(color, '')}{texto}\033[0m")
