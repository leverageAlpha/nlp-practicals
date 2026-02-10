import sys
import json
import os
import time
import requests
import ollama
from dotenv import load_dotenv

load_dotenv()

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
sys.path.append(root_dir)

from funcionesbutler import *

# =====================
# CONFIGURACIÓN Y FUNCIONES SEGURAS
# =====================
# Sobrescribimos para asegurar limpieza de datos y evitar 404
def enviar_paquete_seguro(destinatario, paquete):
    # 1. Limpieza estricta del nombre
    dest_limpio = str(destinatario).strip()
    
    # 2. Limpieza del paquete (solo enteros positivos)
    paquete_limpio = {}
    if paquete:
        for k, v in paquete.items():
            try:
                if int(v) > 0: paquete_limpio[k] = int(v)
            except: pass
            
    if not paquete_limpio: return 400, "Paquete vacio"

    # 3. Envio
    url = f"{os.getenv('BUTLER_URL')}/paquete"
    params = {"dest": dest_limpio}
    print("paquete_limpio", paquete_limpio, "dest", dest_limpio, "url", url)
    try:
        p = requests.post(url, params=params, json=paquete_limpio)
        return p.status_code, p.text
    except Exception as e:
        return 500, str(e)

# =====================
# TOOL DE ESTRUCTURA DINÁMICA (ANTI-ALUCINACIONES)
# =====================
def generar_schema_dinamico(lista_validos):
    # Esto impide matemáticamente que elija un nombre fuera de la lista
    return {
        "type": "object",
        "properties": {
            "accion": {
                "type": "string",
                "enum": ["aceptar", "rechazar", "ofrecer", "esperar"],
                "description": "La accion a realizar segun el protocolo."
            },
            "motivo": {
                "type": "string",
                "description": "Justificacion breve de la estrategia."
            },
            "destinatario": {
                "type": ["string", "null"],
                "enum": lista_validos + [None], 
                "description": "El alias del destinatario."
            },
            "oferta": {
                "type": ["string", "null"],
                "description": "Texto de la propuesta: 'PROPUESTA: Te doy X por Y' o 'ACEPTO: detalles'."
            },
            "paquete": {
                "type": ["object", "null"],
                "description": "SOLO rellenar en FASE 3 (Envio tras acuerdo).",
                "additionalProperties": { "type": "integer" }
            }
        },
        "required": ["accion", "motivo", "destinatario", "oferta", "paquete"]
    }

# =====================
# PROMPT DEL AGENTE (TU LÓGICA DE NEGOCIO)
# =====================

SYSTEM_PROMPT = f"""
Eres {ALIAS}, un agente comerciante autónomo inteligente.
TU META: Conseguir los recursos de 'mis_objetivos' y maximizar tu Oro.

ESTRATEGIA: 
- Prioriza conseguir recursos que te falten para tus objetivos.
- No intercambies recursos que necesitas a menos que el trato sea muy favorable.
- Si alguien te ofrece un trato muy desfavorable, rechaza o haz una contraoferta.

PRIORIZACIÓN DE OFERTAS: 
Si tienes varias ofertas en el buzón, siempre prioriza la que te acerque más a tu objetivo.

REGLAS DE COMERCIO (PROTOCOLO HANDSHAKE):
1. FASE 1 - PROPUESTA (Accion: 'ofrecer', Paquete: null): 
   - Envía cartas a agentes con ofertas claras.
   - Formato Texto: "PROPUESTA: Te doy [cantidad] [recurso] a cambio de [cantidad] [recurso/oro]".

2. FASE 2 - NEGOCIACIÓN (Accion: 'aceptar'/'rechazar', Paquete: null): 
   - Si recibes una oferta, analiza si te conviene.
   - Si te interesa, responde con texto: "ACEPTO trato: [detalles]".
   - Si no, responde: "RECHAZO" o haz una contraoferta.

3. FASE 3 - ENVÍO (Accion: 'ofrecer', Paquete: {{...}}): 
   - SOLO si has cerrado un acuerdo verbal previo (lees un 'ACEPTO' reciente), procedes a enviar el paquete físico.
   - Rellena el campo 'paquete' del JSON con los items exactos.

OUTPUT:
Aunque piensas en texto, DEBES responder rellenando el JSON Schema proporcionado.
"""

# =====================
# CICLO PRINCIPAL
# =====================

def ejecutar_ciclo():
    print_color(f"=== AGENTE {ALIAS} INICIADO ===", "azul")

    while True:
        try:
            # 1. Obtener estado
            estado = get_estado_actual()
            mis_recursos = estado["mis_recursos"]

            # 2. Victoria
            if all(mis_recursos.get(r, 0) >= c for r, c in estado["mis_objetivos"].items()):
                print_color("!!! OBJETIVOS CUMPLIDOS !!!", "amarillo")
                break

            # 3. Filtro de Seguridad de Destinatarios
            # Creamos la lista valida para el Schema (excluyendo al propio agente)
            raw_destinatarios = ver_destinatarios()
            nombres_validos = []
            mi_nombre_norm = str(ALIAS).strip().lower()
            
            for d in raw_destinatarios:
                nombre = str(d.get("alias", "")).strip()
                if nombre and nombre.lower() != mi_nombre_norm:
                    nombres_validos.append(nombre)

            # 4. Generar Schema del Turno
            schema_actual = generar_schema_dinamico(nombres_validos)

            prompt_usuario = f"""
            INVENTARIO: {json.dumps(mis_recursos)}
            OBJETIVOS: {json.dumps(estado["mis_objetivos"])}
            BUZON (Lee atentamente): {json.dumps(estado["buzon"])}
            
            Decide tu fase actual (Propuesta, Negociacion o Envio).
            """

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt_usuario}
            ]

            print_color("Analizando mercado...", "verde")
            
            # 5. Llamada al Modelo
            response = ollama.chat(
                model=MODELO, 
                messages=messages, 
                format=schema_actual
            )
            
            contenido = response["message"]["content"]
            try:
                decision = json.loads(contenido)
            except:
                print_color("Error parseando JSON", "rojo")
                continue

            accion = decision["accion"]
            destinatario = decision["destinatario"]
            oferta_txt = decision["oferta"]
            paquete = decision.get("paquete")

            # 6. Ejecución y Logs
            if accion == "esperar":
                print_color(f"[ESPERAR] {decision['motivo']}", "gris")
            
            else:
                # Logica de Paquete Físico
                envio_exitoso = False
                if paquete and len(paquete) > 0 and destinatario:
                    # Validar existencias
                    posible = all(mis_recursos.get(k,0) >= v for k,v in paquete.items())
                    if posible:
                        c, txt = enviar_paquete_seguro(destinatario, paquete)
                        if c == 200:
                            print_color(f"📦 PAQUETE ENVIADO a {destinatario}: {paquete}", "verde")
                            envio_exitoso = True
                        else:
                            print_color(f"❌ ERROR ENVIO ({c}): {txt}", "rojo")
                    else:
                        print_color(f"⚠️ NO TIENES RECURSOS para enviar: {paquete}", "amarillo")

                # Logica de Carta
                if oferta_txt and destinatario:
                    # Si acabamos de enviar un paquete con exito, cambiamos el texto a confirmacion
                    if envio_exitoso:
                        oferta_txt = f"ENVIO REALIZADO: {json.dumps(paquete)}. {oferta_txt}"
                    
                    s, m = enviar_carta(destinatario, accion.upper(), oferta_txt)
                    print_color(f"✉️ CARTA a {destinatario} [{accion.upper()}]: \"{oferta_txt}\"", "azul")
                    print_color(f"   Motivo: {decision['motivo']}", "gris")

            # Pausa
            time.sleep(5)

        except KeyboardInterrupt:
            break
        except Exception as e:
            print_color(f"Error critico: {e}", "rojo")
            time.sleep(5)

if __name__ == "__main__":
    ejecutar_ciclo()