import requests
import json
import ollama
import time
import re

# =====================
# CONFIGURACIÓN
# =====================
BUTLER_URL = "http://147.96.81.252:8000"
ALIAS = "garibaldi"  # Tu nombre de agente
MODELO = "qwen3"     # El modelo de Ollama a usar

# =====================
# FUNCIONES API (Cliente)
# =====================

def leer_buzon():
    """Obtiene todos los mensajes y notificaciones."""
    try:
        r = requests.get(f"{BUTLER_URL}/info")
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"❌ Error conectando con buxón: {e}")
    return {}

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
    """Envía recursos físicos. paquete ej: {'madera': 10}"""
    params = {"dest": destinatario}
    try:
        p = requests.post(f"{BUTLER_URL}/paquete", params=params, json=paquete)
        return p.status_code, p.text
    except Exception as e:
        return 500, str(e)

def get_estado_actual():
    """Recopila toda la info necesaria para que el agente piense."""
    datos = leer_buzon()
    return {
        "mis_recursos": datos.get("Recursos", {}),
        "mis_objetivos": datos.get("Objetivo", {}),
        "buzon": datos.get("Correos", [])[-10:], # Solo los últimos 10 para no saturar contexto
        "agentes_visibles": datos.get("Gente", []) # Si la API devuelve gente conectada
    }

# =====================
# LÓGICA DEL AGENTE (Cerebro)
# =====================

SYSTEM_PROMPT = f"""
Eres {ALIAS}, un agente comerciante autónomo inteligente.
TU META: Conseguir los recursos de 'mis_objetivos' y maximizar tu Oro.

REGLAS DE COMERCIO (PROTOCOLO HANDSHAKE):
1. NUNCA envíes un paquete ('enviar_paquete') sin haber recibido un correo de confirmación explícito primero.
2. FASE 1 - PROPUESTA: Envía cartas ('enviar_carta') a otros con ofertas. 
   - Formato: "PROPUESTA: Te doy [cantidad] [recurso] a cambio de [cantidad] [recurso/oro]".
3. FASE 2 - NEGOCIACIÓN: Si recibes una oferta, analiza si te conviene según tus objetivos.
   - Si te interesa, responde: "ACEPTO trato: [detalles]".
   - Si no, responde: "RECHAZO" o haz una contraoferta.
4. FASE 3 - ENVÍO: Solo si lees un correo reciente que diga "ACEPTO" refiriéndose a un trato tuyo, procedes a enviar el paquete.

INSTRUCCIONES TÉCNICAS:
- Recibirás el "Estado Actual" en formato JSON.
- Debes responder ÚNICAMENTE con un objeto JSON válido.
- No incluyas texto fuera del JSON.

FORMATO DE RESPUESTA JSON:
{{
  "pensamiento": "Explicación breve de tu razonamiento paso a paso.",
  "accion": "nombre_accion", 
  "params": {{ ...argumentos... }}
}}

ACCIONES DISPONIBLES:
- "enviar_carta": {{ "destinatario": "nombre", "asunto": "...", "cuerpo": "..." }}
- "enviar_paquete": {{ "destinatario": "nombre", "paquete": {{ "recurso": cantidad }} }}
- "esperar": {{}} (Úsalo si no hay nada urgente que hacer)
"""

def extraer_json(texto):
    """Intenta extraer un JSON válido de la respuesta del LLM usando Regex."""
    # Busca contenido entre llaves, incluso si el modelo pone markdown ```json ... ```
    match = re.search(r'\{.*\}', texto, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return None

def ejecutar_ciclo():
    print(f"🤖 Agente {ALIAS} ({MODELO}) iniciado. Presiona Ctrl+C para detener.")
    
    errores_consecutivos = 0

    while True:
        try:
            # 1. Obtener percepción del entorno
            estado = get_estado_actual()
            
            # Verificación rápida de victoria
            cumplido = True
            for rec, cant in estado["mis_objetivos"].items():
                if estado["mis_recursos"].get(rec, 0) < cant:
                    cumplido = False
                    break
            
            if cumplido:
                print("🏆 ¡OBJETIVOS CUMPLIDOS!")
                break

            # 2. Construir el prompt (Stateless: Contexto limpio cada vez)
            prompt_usuario = f"""
            ESTADO ACTUAL:
            {json.dumps(estado, indent=2, ensure_ascii=False)}
            
            Analiza tu buzón buscando respuestas de "ACEPTO" o nuevas ofertas.
            Analiza tus recursos vs objetivos.
            Decide la siguiente mejor acción.
            """

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt_usuario}
            ]

            # 3. Llamada al modelo
            print("🤔 Pensando...")
            response = ollama.chat(model=MODELO, messages=messages)
            contenido_llm = response['message']['content']

            # 4. Procesar respuesta
            decision = extraer_json(contenido_llm)
            
            if not decision:
                print(f"⚠️ El modelo no devolvió JSON válido. Respuesta cruda:\n{contenido_llm[:100]}...")
                errores_consecutivos += 1
                if errores_consecutivos > 3:
                    print("💤 Durmiendo extra por errores...")
                    time.sleep(10)
                continue
            
            errores_consecutivos = 0 # Reset si fue bien
            
            # Mostrar qué piensa el agente
            print(f"🧠 PENSAMIENTO: {decision.get('pensamiento')}")
            
            accion = decision.get("accion")
            params = decision.get("params", {})

            # 5. Ejecutar acción
            if accion == "enviar_carta":
                status, msg = enviar_carta(params.get("destinatario"), params.get("asunto"), params.get("cuerpo"))
                print(f"✉️ Carta enviada a {params.get('destinatario')}: {status}")

            elif accion == "enviar_paquete":
                # Validación de seguridad local antes de enviar
                dest = params.get("destinatario")
                paq = params.get("paquete", {})
                
                # Chequeo de inventario
                puede_enviar = True
                for r, c in paq.items():
                    if estado["mis_recursos"].get(r, 0) < c:
                        print(f"🚫 BLOQUEADO: El modelo intentó enviar {c} de {r} pero solo tiene {estado['mis_recursos'].get(r, 0)}")
                        puede_enviar = False
                
                if puede_enviar:
                    status, msg = enviar_paquete(dest, paq)
                    print(f"📦 Paquete enviado a {dest}: {paq} | Status: {status}")

            elif accion == "esperar":
                print("⏳ El agente decide esperar...")
            
            else:
                print(f"❓ Acción desconocida: {accion}")

            # Pausa para no saturar el servidor y dar tiempo a respuestas
            time.sleep(5)

        except KeyboardInterrupt:
            print("\n🛑 Agente detenido por el usuario.")
            break
        except Exception as e:
            print(f"🔥 Error crítico en el ciclo: {e}")
            time.sleep(5)

if __name__ == "__main__":
    ejecutar_ciclo()