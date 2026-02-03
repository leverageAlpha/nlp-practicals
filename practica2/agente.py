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

def ver_destinatarios():
    r = requests.get(BUTLER + "/gente")
    return r.json()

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

def ver_recursos():
    buzon = leer_buzon()
    return buzon.get("Recursos", {})

def ver_objetivos():
    buzon = leer_buzon()
    return buzon.get("Objetivo", {})

# =====================
# AGENTE AUTÓNOMO CON QWEN3
# =====================
SYSTEM_PROMPT = """
Eres un agente autónomo que puede usar estas funciones:

1. ver_recursos() -> devuelve los recursos actuales.
2. ver_objetivos() -> devuelve los objetivos.
3. leer_buzon() -> devuelve los correos recibidos.
4. enviar_carta(destinatario, asunto, cuerpo) -> envía una carta.
5. enviar_paquete(destinatario, paquete) -> envía recursos.

Normas:
- Siempre responde en JSON con un "action".
- Actions posibles:
  - "ver_recursos"
  - "ver_objetivos"
  - "leer_buzon"
  - "enviar_carta": { "destinatario": "...", "asunto": "...", "cuerpo": "..." }
  - "enviar_paquete": { "destinatario": "...", "paquete": { "recurso": cantidad } }
  - "wait": esperar antes de la siguiente acción

Tu objetivo:
- Cumplir todos los objetivos de ver_objetivos().
- Maximizar oro.
- Negociar recursos usando correos detectando ofertas.
"""

def agente_qwen3_autonomo():
    print("🤖 Agente Qwen3 autónomo iniciado...")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    while True:
        # Le damos al modelo información actual
        recursos = ver_recursos()
        objetivos = ver_objetivos()
        buzones = leer_buzon()

        context = {
            "recursos": recursos,
            "objetivos": objetivos,
            "correos": buzones.get("Correos", [])
        }

        messages.append({"role": "user", "content": f"Estado actual:\n{json.dumps(context)}\nDecide tu siguiente acción."})

        # Llamada a Qwen3
        response = ollama.chat(
            model="qwen3",
            messages=messages
        )

        assistant_msg = response['message']['content']
        messages.append({"role": "assistant", "content": assistant_msg})

        # Intentamos leer JSON del asistente
        try:
            decision = json.loads(assistant_msg)
        except:
            print("❌ Qwen3 no respondió en JSON válido, espera 5s y reintenta")
            time.sleep(5)
            continue

        # ===== Ejecutar acción del agente =====
        action = decision.get("action")

        if action == "ver_recursos":
            pprint(ver_recursos())
        elif action == "ver_objetivos":
            pprint(ver_objetivos())
        elif action == "leer_buzon":
            pprint(leer_buzon())
        elif action == "enviar_carta":
            d = decision.get("destinatario")
            a = decision.get("asunto")
            c = decision.get("cuerpo")
            status, msg = enviar_carta(d, a, c)
            print(f"✉️ Carta enviada a {d} ({a}): {status}")
        elif action == "enviar_paquete":
            d = decision.get("destinatario")
            p = decision.get("paquete")
            status, msg = enviar_paquete(d, p)
            print(f"📦 Paquete enviado a {d}: {p} ({status})")
        elif action == "wait":
            print("⏳ Esperando 5 segundos...")
            time.sleep(5)
        else:
            print("⚠️ Acción desconocida o fin del plan:", decision)

        # Chequear si ya cumplimos objetivo
        cumplido = all(recursos.get(r, 0) >= c for r, c in objetivos.items())
        if cumplido:
            print("✅ Objetivo final alcanzado!")
            break

        # Pequeña pausa antes del siguiente ciclo
        time.sleep(2)

# =====================
# ENTRY POINT
# =====================
if __name__ == "__main__":
    agente_qwen3_autonomo()
