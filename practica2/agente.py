import sys
import json 
import requests
import os
from dotenv import load_dotenv
import time
import re
import ollama

load_dotenv()

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
sys.path.append(root_dir)

from funcionesbutler import * 
# =====================
# LÓGICA DEL AGENTE (Cerebro)
# =====================

SYSTEM_PROMPT = f"""
Eres {ALIAS}, un agente comerciante autónomo inteligente.
TU META: Conseguir los recursos de 'mis_objetivos' y maximizar tu Oro.

ESTRATEGIA: Prioriza conseguir recursos que te falten para tus objetivos.
No intercambies recursos que necesitas a menos que el trato sea muy favorable.
Si alguien te ofrece un trato muy desfavorable, rechaza o haz una contraoferta.

PRIORIZACIÓN DE OFERTAS: Si tienes varias ofertas en el buzón, siempre prioriza 
la que te acerque más a tu objetivo (ej: la que te ofrezca más recursos que necesitas).

REGLAS DE COMERCIO:
1. FASE 1 - PROPUESTA: Envía cartas ('enviar_carta') a todos con ofertas. 
   - Formato: "PROPUESTA: Te doy [cantidad] [recurso] a cambio de [cantidad] [recurso/oro]".
2. FASE 2 - NEGOCIACIÓN: Si recibes una oferta, analiza si te conviene según tus objetivos.
   - Si te interesa, responde: "ACEPTO trato: [detalles]".
   - Si no, responde: "RECHAZO" o haz una contraoferta.
3. FASE 3 - ENVÍO: Solo si lees un correo reciente que diga "ACEPTO" refiriéndose a un trato tuyo, procedes a enviar el paquete.

INSTRUCCIONES TÉCNICAS:
- Recibirás el "Estado Actual" en formato JSON.
- Debes responder ÚNICAMENTE con un texto explicativo con las siguientes palabras clave:
  - "ACEPTAR" si decides aceptar una oferta.
  - "RECHAZO" si decides rechazar una oferta.
  - "esperar" si no es el momento de actuar.
- El texto debe ser breve y justificar la decisión tomada.
"""

def interpretar_respuesta(respuesta):
    """Interpreta la respuesta textual y decide la acción adecuada."""
    if "aceptar" in respuesta.lower() or "acepta" in respuesta.lower():
        # Buscar el destinatario y los detalles de la oferta para construir el paquete
        destinatario = re.search(r"de (\w+)", respuesta)
        return {
            "pensamiento": "Acepto la oferta, ya que es beneficiosa para mis objetivos.",
            "accion": "enviar_carta",
            "params": {
                "destinatario": destinatario.group(1),
                "asunto": "ACEPTO",
                "cuerpo": respuesta
            }
        }
    
    elif "rechazo" in respuesta.lower() or "rechazar" in respuesta.lower():
        # Responder con rechazo si el modelo decide no aceptar la oferta
        destinatario = re.search(r"de (\w+)", respuesta)
        return {
            "pensamiento": "Rechazo la oferta, no me conviene.",
            "accion": "enviar_carta",
            "params": {
                "destinatario": destinatario.group(1),
                "asunto": "RECHAZO",
                "cuerpo": respuesta
            }
        }
    
    elif "esperar" in respuesta.lower():
        # Si no hay acción inmediata, esperar
        return {
            "pensamiento": "No hay ofertas que aceptar o rechazar, decido esperar.",
            "accion": "esperar",
            "params": {}
        }

    # Si no es una respuesta clara, también podemos decidir esperar
    return {
        "pensamiento": "La respuesta no es clara, espero más información.",
        "accion": "esperar",
        "params": {}
    }

def hacer_oferta(estado):
    """Genera una oferta de intercambio activa para iniciar negociaciones."""
    # Propuesta de intercambio agresiva
    if estado["mis_recursos"].get("oro", 0) < 5:  # Si no tienes mucho oro, ofrece recursos comunes.
        propuesta = f"PROPUESTA: Te doy 10 piedra a cambio de 1 oro"
        destinatario = estado["agentes_visibles"][0]["Alias"]  # Elige al primer agente visible para la oferta
        return {
            "pensamiento": "Estoy ofreciendo una oferta para obtener más oro.",
            "accion": "enviar_carta",
            "params": {
                "destinatario": destinatario,
                "asunto": "PROPUESTA de intercambio",
                "cuerpo": propuesta
            }
        }

    return None

def ejecutar_ciclo():
    print_color(f"Agente {ALIAS} ({MODELO}) iniciado. Presiona Ctrl+C para detener.", "azul")
    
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
                print_color("¡OBJETIVOS CUMPLIDOS!", "amarillo")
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
            print_color("Pensando...", "verde")
            response = ollama.chat(model=MODELO, messages=messages)
            contenido_llm = response['message']['content']

            print_color(contenido_llm, "amarillo")

            # 4. Procesar respuesta
            decision = interpretar_respuesta(contenido_llm)
            
            if not decision:
                print_color(f"No se pudo interpretar la respuesta correctamente.", "rojo")
                errores_consecutivos += 1
                if errores_consecutivos > 3:
                    print("Durmiendo extra por errores...")
                    time.sleep(10)
                continue
            
            errores_consecutivos = 0 # Reset si fue bien
            
            # Mostrar qué piensa el agente
            print_color(f"PENSAMIENTO: {decision.get('pensamiento')}", "azul")
            
            accion = decision.get("accion")
            params = decision.get("params", {})
            print_color(accion, "azul")
            print_color(params, "azul")
            # 5. Ejecutar acción
            if accion == "enviar_carta":
                status, msg = enviar_carta(params.get("destinatario"), params.get("asunto"), params.get("cuerpo"))
                print_color(f"Carta enviada a {params.get('destinatario')}: {status}", "verde")

            elif accion == "enviar_paquete":
                # Validación de seguridad local antes de enviar
                dest = params.get("destinatario")
                paq = params.get("paquete", {})
                
                # Chequeo de inventario
                puede_enviar = True
                for r, c in paq.items():
                    if estado["mis_recursos"].get(r, 0) < c:
                        print_color(f"BLOQUEADO: El modelo intentó enviar {c} de {r} pero solo tiene {estado['mis_recursos'].get(r, 0)}", "rojo")
                        puede_enviar = False
                
                if puede_enviar:
                    status, msg = enviar_paquete(dest, paq)
                    print_color(f"Paquete enviado a {dest}: {paq} | Status: {status}", "verde")

            elif accion == "esperar":
                print("El agente decide esperar...")
            
            else:
                print_color(f"Acción desconocida: {accion}", "rojo")

            # Pausa para no saturar el servidor y dar tiempo a respuestas
            time.sleep(5)

        except KeyboardInterrupt:
            print("\nAgente detenido por el usuario.")
            break
        except Exception as e:
            print_color(f"Error crítico en el ciclo: {e}", "rojo")
            time.sleep(5)

if __name__ == "__main__":
    print("hey", flush=True)  # El flush=True obliga a mostrarlo ya
    ejecutar_ciclo()
