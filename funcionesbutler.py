import json 
import requests
import os
from dotenv import load_dotenv

load_dotenv()



def crear_alias(nombre):
    url = f"{BUTLER_URL}/alias/{nombre}"
    
    try:
        response = requests.post(url)
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return None, f"Error de conexión: {e}"

def get_alias():
    buzon = leer_buzon()
    return buzon["Alias"][0]

def ver_destinatarios():
    try:
        r = requests.get(f"{BUTLER_URL}/gente")
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"Error conectando con buxón: {e}")
    return {}
    
def leer_buzon():
    try:
        r = requests.get(f"{BUTLER_URL}/info")
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print_color(f"Error conectando con buzón: {e}", "rojo")
    return {}

def ver_destinatarios():
    r = requests.get(BUTLER_URL+"/gente")

    data = r.json()

    return data

def enviar_carta(destinatario, asunto, cuerpo):
    """Envía un mensaje de texto a otro agente."""
    payload = {
        "remi": ALIAS,
        "dest": destinatario,
        "asunto": asunto,
        "cuerpo": cuerpo,
        "id": ALIAS
    }
    try:
        p = requests.post(f"{BUTLER_URL}/carta", json=payload)
        return p.status_code, p.text
    except Exception as e:
        return 500, str(e)

def enviar_paquete(destinatario, paquete):
    """Versión corregida usando la estructura que sí funciona"""
    try:
        # Usamos f-string para insertar el destinatario en la ruta (path param)
        # E incluimos las cabeceras necesarias para la autenticación
        r = requests.post(
            f"{BUTLER_URL}/paquete/{destinatario}", 
            json=paquete
        )
        return r.status_code, r.text
    except Exception as e:
        return 500, str(e)


def borrar_mail(uid):
    url = f"{BUTLER_URL}/mail/{uid}"

    response = requests.delete(url)
    return response.status_code, response.text

def get_estado_actual():
    """Recopila toda la info necesaria para que el agente piense."""
    datos = leer_buzon()
    gente = ver_destinatarios()
    return {
        "mis_recursos": datos.get("Recursos", {}),
        "mis_objetivos": datos.get("Objetivo", {}),
        "buzon": datos.get("Buzon", []),
        "agentes_visibles": gente
    }


"""
def ver_recursos():
    buzon = leer_buzon()
    return buzon["Recursos"]

def ver_objetivos():
    buzon = leer_buzon()
    return buzon["Objetivo"]

"""



def print_color(texto, color):
    colores = {
        "rojo": "\033[31m", # error
        "verde": "\033[32m", # correcto
        "azul": "\033[34m",
        "amarillo": "\033[33m"
    }
    print(f"{colores.get(color, '')}{texto}\033[0m")


BUTLER_URL = os.getenv("BUTLER_URL")
NOMBRE = os.getenv("NOMBRE")
MODELO = os.getenv("MODELO")
ALIAS = os.getenv("NOMBRE")
#get_alias()
