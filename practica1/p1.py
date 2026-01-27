import requests
from pprint import pprint
import json

butler = "http://147.96.81.252:8000"
alias = "leveraged"

r = requests.get(butler+"/info")



def crear_alias(nombre):
    url = f"{butler}/alias/{nombre}"
    
    try:
        response = requests.post(url)
        return response.status_code, response.text
    except requests.exceptions.RequestException as e:
        return None, f"Error de conexión: {e}"

def leer_buzon(guardado = False):
    r = requests.get(butler+"/info")

    data = r.json()

    if guardado: 
        with open("buzon.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    
    return data

def ver_destinatarios():
    r = requests.get(butler+"/gente")

    data = r.json()

    return data

def enviar_carta(destinatario, asunto, cuerpo):
    # Posible remitente es el alias
    payload = {
        "remi": str(alias),         
        "dest": str(destinatario),  
        "asunto": str(asunto),
        "cuerpo": str(cuerpo),
        "id": str(alias)        
    }

    p = requests.post(url=butler + "/carta", json=payload)

    return p.status_code, p.text

def enviar_paquete(destinatario, paquete):
    params = {
            "dest": destinatario
        }
    
    p = requests.post(url=butler + "/paquete",params=params, json=paquete)

    return p.status_code, p.text


def borrar_mail(uid):
    url = f"{butler}/mail/{uid}"

    response = requests.delete(url)
    return response.status_code, response.text




def ver_recursos():
    buzon = leer_buzon()
    return buzon["Recursos"]

def ver_objetivos():
    buzon = leer_buzon()
    return buzon["Objetivo"]

leer_buzon(True)
#print(enviar_carta("diegal04", "carta ", "pruebaa"))

#status, mensaje = crear_alias("leveraged")
#print(status, mensaje)   

#pprint(ver_destinatarios())

print(ver_recursos())
print(ver_objetivos())

"""
paquete = {
    "ladrillos":4
}

print(enviar_paquete("J.L. Abalos", paquete=paquete))
"""


# hacer bucle while para correr hasta que tengamos los objetivos

#funciones a crear: pedir recursos, para todo el mundo un for pidiendo todos los recursos
# enviar paquetes: enviar paquetes cuando hayamos recibido
#interfaz para decir lo que queremos hacer


# PONER UNA  CONTRASEÑA

