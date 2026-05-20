import json
import os
import re
import time
from uuid import uuid4

from fdi_pln_2610_p1.butler import STATE_DIR

MEMORIA_PATH = os.path.join(STATE_DIR, "propuestas_pendientes.json")
PALABRAS_ACEPTACION = ("acepto", "trato hecho", "de acuerdo", "confirmo")


def cargar_memoria() -> dict:
    if os.path.exists(MEMORIA_PATH):
        try:
            with open(MEMORIA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"propuestas": []}
    return {"propuestas": []}


def guardar_memoria(memoria: dict) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(MEMORIA_PATH, "w", encoding="utf-8") as f:
        json.dump(memoria, f, ensure_ascii=False, indent=2)


def registrar_propuesta(
    destinatario: str,
    ofrezco: dict[str, int],
    pido: dict[str, int],
    mensaje: str,
    turno: int,
) -> None:
    memoria = cargar_memoria()
    memoria["propuestas"].append(
        {
            "id": str(uuid4()),
            "destinatario": destinatario,
            "ofrezco": ofrezco,
            "pido": pido,
            "mensaje": mensaje,
            "turno": turno,
            "estado": "pendiente",
            "timestamp": time.time(),
        }
    )
    guardar_memoria(memoria)


def marcar_cerrada(propuesta_id: str) -> None:
    memoria = cargar_memoria()
    for propuesta in memoria["propuestas"]:
        if propuesta["id"] == propuesta_id:
            propuesta["estado"] = "cerrada"
            break
    guardar_memoria(memoria)


def texto_es_aceptacion(texto: str) -> bool:
    texto = texto.lower()
    return any(palabra in texto for palabra in PALABRAS_ACEPTACION)


def buscar_propuesta_aceptada(correo: dict) -> dict | None:
    remitente = correo.get("remi")
    texto = f"{correo.get('asunto', '')} {correo.get('cuerpo', '')}"
    if not remitente or not texto_es_aceptacion(texto):
        return None

    pendientes = [
        propuesta
        for propuesta in cargar_memoria().get("propuestas", [])
        if propuesta.get("estado") == "pendiente"
        and propuesta.get("destinatario") == remitente
    ]
    if not pendientes:
        return None
    return max(pendientes, key=lambda propuesta: propuesta.get("timestamp", 0))


def extraer_trato_de_asunto(
    asunto: str,
) -> tuple[dict[str, int], dict[str, int]] | None:
    oferta = re.search(r"Oferta:\s*1\s+(.+?)\s+por\s+1\s+(.+)$", asunto)
    if oferta:
        recurso_dar, recurso_pedir = oferta.groups()
        return {recurso_dar.strip(): 1}, {recurso_pedir.strip(): 1}

    compra = re.search(r"Compro\s+1\s+(.+?)\s+por\s+(\d+)\s+oro", asunto)
    if compra:
        recurso_pedir, oro = compra.groups()
        return {"oro": int(oro)}, {recurso_pedir.strip(): 1}

    return None
