import requests
import json
from pprint import pprint
import ollama
import time

# =====================
# CONFIGURACIÓN
# =====================
BUTLER = "http://147.96.81.252:8000"
ALIAS = "garibaldi"

# =====================
# FUNCIONES API
# =====================
def leer_buzon(guardado=False):
    r = requests.get(BUTLER + "/info")
    data = r.json()
    if guardado:
        with open("buzon.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    return data

def ver_recursos():
    buzon = leer_buzon()
    return buzon.get("Recursos", {})

def ver_objetivos():
    buzon = leer_buzon()
    return buzon.get("Objetivo", {})

def enviar_carta(destinatario, asunto, cuerpo):
    payload = {
        "remi": ALIAS,
        "dest": destinatario,
        "asunto": asunto,
        "cuerpo": cuerpo,
        "id": ALIAS
    }
    p = requests.post(BUTLER + "/carta", json=payload)
    return p.status_code, p.text

def enviar_paquete(destinatario, paquete):
    params = {"dest": destinatario}
    p = requests.post(BUTLER + "/paquete", params=params, json=paquete)
    return p.status_code, p.text

# =====================
# AGENTE AUTÓNOMO CON NEGOCIACIÓN
# =====================
SYSTEM_PROMPT = """
Eres un agente autónomo que puede negociar recursos mediante cartas y paquetes.
Reglas:
- Solo puedes usar funciones: leer_buzon(), ver_recursos(), ver_objetivos(), enviar_carta(), enviar_paquete()
- Siempre responde en JSON con la siguiente estructura:

Ejemplos:
1) Revisar recursos:
{ "action": "ver_recursos" }

2) Enviar propuesta de intercambio:
{
  "action": "enviar_carta",
  "destinatario": "nombre",
  "asunto": "Negociación",
  "cuerpo": "Propongo cambiar X de recurso1 por Y de recurso2"
}

3) Enviar paquete tras confirmación:
{
  "action": "enviar_paquete",
  "destinatario": "nombre",
  "paquete": { "recurso1": cantidad }
}

4) Esperar antes de siguiente acción:
{ "action": "wait", "segundos": 5 }

Objetivo:
- Cumplir los objetivos dados por ver_objetivos()
- Maximizar oro
- Negociar inteligentemente intercambiando recursos según necesidad
"""

def agente_qwen3_autonomo():
    print("🤖 Agente negociador autónomo iniciado...")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    negociaciones_pendientes = {}  # key: remitente, value: propuesta enviada

    while True:
        recursos = ver_recursos()
        objetivos = ver_objetivos()
        buzones = leer_buzon()

        # Revisar correos de ofertas y confirmaciones
        for mail in buzones.get("Correos", []):
            remitente = mail.get("remi")
            asunto = mail.get("asunto", "").lower()
            cuerpo = mail.get("cuerpo", "").lower()

            if "oferta" in asunto and remitente not in negociaciones_pendientes:
                # Decidir propuesta de intercambio
                # regla simple: dar 1 unidad de lo que sobra por 1 unidad de lo que falta
                recurso_falta = None
                recurso_sobra = None
                for r, c in objetivos.items():
                    falta = c - recursos.get(r, 0)
                    if falta > 0:
                        recurso_falta = r
                        break
                for r, v in recursos.items():
                    if objetivos.get(r,0) <= v:
                        recurso_sobra = r
                        break

                if recurso_falta and recurso_sobra:
                    cuerpo_propuesta = f"Hola {remitente}, propongo cambiar 1 de {recurso_sobra} por 1 de {recurso_falta}."
                    status, msg = enviar_carta(remitente, "Negociación", cuerpo_propuesta)
                    print(f"✉️ Propuesta enviada a {remitente}: {cuerpo_propuesta} ({status})")
                    negociaciones_pendientes[remitente] = (recurso_sobra, recurso_falta)

            # Confirmación de intercambio
            if "confirmación" in asunto or "aceptado" in cuerpo:
                if remitente in negociaciones_pendientes:
                    sobra, falta = negociaciones_pendientes.pop(remitente)
                    paquete = {sobra: 1}
                    status, msg = enviar_paquete(remitente, paquete)
                    print(f"📦 Enviado paquete a {remitente} tras confirmación: {paquete} ({status})")

        # Comprobar si objetivo alcanzado
        cumplido = all(recursos.get(r, 0) >= c for r, c in objetivos.items())
        if cumplido:
            print("✅ Objetivo final alcanzado!")
            break

        # Dar tiempo antes de siguiente ciclo
        time.sleep(5)

# =====================
# ENTRY POINT
# =====================
if __name__ == "__main__":
    agente_qwen3_autonomo()
