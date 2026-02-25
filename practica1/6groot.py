import sys
import json
import os
import requests
import ollama
from dotenv import load_dotenv

load_dotenv()

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
sys.path.append(root_dir)

from funcionesbutler2 import (
    ALIAS,
    BUTLER_URL,
    MODELO,
    get_estado_actual,
    ver_destinatarios,
    enviar_carta,
    enviar_paquete,
    cargar_leidos,
    guardar_leidos,
    filtrar_no_leidos,
    marcar_como_leidos,
    print_color,
)

# =====================
# ESTADO DE CORREOS LEÍDOS (se carga desde disco al arrancar)
# =====================
correos_leidos = cargar_leidos()


# =====================
# UTILIDADES DE TERMINAL
# =====================

ANCHO = 72


def linea(caracter="─"):
    print(caracter * ANCHO)


def titulo(texto, caracter="═"):
    print()
    print(caracter * ANCHO)
    print(f"  {texto}")
    print(caracter * ANCHO)


def seccion(texto):
    print()
    print(f"  ── {texto.upper()}")
    print("  " + "─" * (ANCHO - 2))


def fila(etiqueta, valor, color=None):
    linea_txt = f"  {etiqueta:<20} {valor}"
    if color:
        colores = {
            "verde": "\033[32m",
            "rojo": "\033[31m",
            "amarillo": "\033[33m",
            "cian": "\033[36m",
            "gris": "\033[90m",
            "azul": "\033[34m",
        }
        print(f"{colores.get(color, '')}{linea_txt}\033[0m")
    else:
        print(linea_txt)


def imprimir_inventario(recursos, objetivos):
    seccion("inventario vs objetivo")
    faltantes_local = {}
    sobrantes_local = {}
    todos = set(recursos) | set(objetivos)
    for r in sorted(todos):
        tengo = recursos.get(r, 0)
        necesito = objetivos.get(r, 0)
        diff = necesito - tengo
        if diff > 0:
            estado_txt = f"FALTA {diff}"
            color = "rojo"
            faltantes_local[r] = diff
        elif tengo > necesito:
            sobra = tengo - necesito
            estado_txt = f"SOBRA {sobra}"
            color = "verde"
            sobrantes_local[r] = sobra
        else:
            estado_txt = "OK"
            color = "gris"
        fila(r, f"{tengo:>3} / {necesito:<3}  {estado_txt}", color)
    return faltantes_local, sobrantes_local


def imprimir_buzon(buzon):
    seccion(f"correos nuevos  ({len(buzon)})")
    if not buzon:
        fila("", "(ninguno)", "gris")
        return
    for i, correo in enumerate(buzon, 1):
        remi = correo.get("remi", "?")
        asunto = correo.get("asunto", "sin asunto")
        cuerpo = correo.get("cuerpo", "")
        fecha = correo.get("fecha", "")[:16].replace("T", " ")
        print(f"\n  [{i}] De: {remi}  |  {fecha}")
        print(f"      Asunto: {asunto}")
        # Cuerpo: max 3 líneas, sangría
        lineas_cuerpo = [l for l in cuerpo.strip().splitlines() if l.strip()]
        for l in lineas_cuerpo[:3]:
            print(f"      {l}")
        if len(lineas_cuerpo) > 3:
            print(f"      ...")


def imprimir_decision(
    accion, destinatario, razonamiento, contenido_paquete, mensaje_carta
):
    seccion("decision del modelo")
    color_accion = {
        "cerrar_trato_y_enviar": "verde",
        "proponer_trato": "cian",
        "rechazar": "amarillo",
        "esperar": "gris",
    }.get(accion, None)
    fila("Accion", accion.upper(), color_accion)
    if destinatario:
        fila("Destinatario", destinatario)
    if contenido_paquete:
        fila("Paquete", json.dumps(contenido_paquete, ensure_ascii=False))
    if mensaje_carta:
        # Truncar si es muy largo
        msg_corto = mensaje_carta[:120] + ("..." if len(mensaje_carta) > 120 else "")
        fila("Mensaje", msg_corto)
    # Razonamiento resumido
    if razonamiento:
        print()
        print("  Razonamiento:")
        for l in razonamiento.strip().splitlines()[:4]:
            print(f"    {l}")


# =====================
# TOOL DE ESTRUCTURA DINÁMICA
# =====================
def generar_schema_dinamico(lista_validos):
    return {
        "type": "object",
        "properties": {
            "razonamiento": {
                "type": "string",
                "description": "Explica paso a paso. IMPORTANTE: Diferencia explícitamente entre 'Lo que doy' y 'Lo que recibo'.",
            },
            "accion": {
                "type": "string",
                "enum": [
                    "proponer_trato",
                    "cerrar_trato_y_enviar",
                    "rechazar",
                    "esperar",
                ],
                "description": "Acción a realizar.",
            },
            "destinatario": {
                "type": ["string", "null"],
                "enum": lista_validos + [None],
                "description": "El alias del otro agente.",
            },
            "mensaje_carta": {
                "type": ["string", "null"],
                "description": "Texto de la carta.",
            },
            "contenido_paquete": {
                "type": ["object", "null"],
                "description": "Recursos a enviar. OBLIGATORIO si la accion es 'cerrar_trato_y_enviar'. SOLO lo que sale de tu inventario. NUNCA lo que recibes.",
                "additionalProperties": {"type": "integer"},
            },
        },
        "required": [
            "razonamiento",
            "accion",
            "destinatario",
            "mensaje_carta",
            "contenido_paquete",
        ],
    }


# =====================
# SYSTEM PROMPT
# =====================

SYSTEM_PROMPT = f"""
Eres {ALIAS}, un agente comerciante experto.
TU META: Conseguir los recursos listados en 'FALTANTES' (Objetivos - Inventario).

PROTOCOLO DE ACTUACIÓN:

1. FASE DE CIERRE (Prioridad Máxima):
   - Si lees un "ACEPTO" reciente o recibes un paquete -> Debes usar la acción 'cerrar_trato_y_enviar'.
   - ***REGLA DE ORO DE ENVÍO***: En 'contenido_paquete' debes poner ÚNICAMENTE los recursos que TÚ prometiste dar. 
     - EJEMPLO CORRECTO: Trato "Doy 1 Arroz por 1 Piedra" -> contenido_paquete: {{"arroz": 1}}
     - EJEMPLO ERROR FATAL: contenido_paquete: {{"arroz": 1, "piedra": 1}} (ESTO ESTÁ PROHIBIDO, estarías regalando la piedra).
     - NUNCA envíes el recurso que esperas recibir, aunque lo tengas en el inventario.

2. FASE DE NEGOCIACIÓN:
   - Si recibes una oferta -> Evalúala. Si te sirve para reducir tus 'FALTANTES', acepta o contraoferta.
   - REGLA DE INTERCAMBIO: Solo acepta o propón intercambios simples de 1 unidad por 1 unidad (1:1). 
   - Si rechazas -> Sé educado.

3. FASE DE INICIATIVA (Si el buzón está vacío):
   - ESTÁ PROHIBIDO "ESPERAR" SI TE FALTAN RECURSOS.
   - Elige un agente de la lista de 'AGENTES DISPONIBLES' al azar o por estrategia.
   - Usa 'proponer_trato' ofreciendo EXACTAMENTE 1 unidad de lo que te sobra a cambio de EXACTAMENTE 1 unidad de lo que te falta.
"""


# =====================
# CICLO PRINCIPAL
# =====================


def ejecutar_ciclo():
    titulo(f"AGENTE {ALIAS}  |  Modo Proactivo 1:1")

    turno = 0
    while True:
        try:
            turno += 1

            # 1. Obtener estado completo
            estado = get_estado_actual()
            mis_recursos = estado["mis_recursos"]
            mis_objetivos = estado["mis_objetivos"]
            buzon_raw = estado.get("buzon") or []

            # ── Filtrar solo correos no leídos ──────────────────────────────
            no_leidos_con_uid = filtrar_no_leidos(buzon_raw, correos_leidos)
            buzon = [correo for _, correo in no_leidos_con_uid]
            uids_este_turno = [uid for uid, _ in no_leidos_con_uid]
            # ────────────────────────────────────────────────────────────────

            # Cabecera del turno
            titulo(
                f"TURNO {turno}  |  Buzon: {len(buzon_raw)} total  /  {len(buzon)} nuevos",
                caracter="─",
            )

            # 2. Calcular Faltantes y Sobrantes + mostrar inventario
            faltantes, sobrantes = imprimir_inventario(mis_recursos, mis_objetivos)

            # 3. Verificar Victoria
            if not faltantes:
                print()
                linea("═")
                print_color("  OBJETIVOS CUMPLIDOS", "verde")
                fila("Inventario final", json.dumps(mis_recursos, ensure_ascii=False))
                linea("═")
                break

            # 4. Preparar Contexto de Agentes
            raw_destinatarios = ver_destinatarios()
            nombres_validos = []
            for agente in raw_destinatarios:
                if isinstance(agente, dict):
                    alias_agente = agente.get("alias")
                    if alias_agente and alias_agente != ALIAS:
                        nombres_validos.append(alias_agente)
                elif agente != ALIAS:
                    nombres_validos.append(agente)

            seccion("agentes disponibles")
            fila("", "  ".join(nombres_validos) or "(ninguno)")

            # 5. Mostrar buzón
            imprimir_buzon(buzon)

            # 6. Generar Prompt Dinámico
            if not buzon:
                bloque_buzon = "BUZON VACIO. (Nadie te ha escrito o ya leíste todo)."
                instruccion_turno = (
                    f"ESTRATEGIA: No tienes mensajes nuevos. Tienes que TOMAR LA INICIATIVA. "
                    f"Elige a uno de los AGENTES DISPONIBLES: {nombres_validos} y propón un "
                    f"intercambio SIMPLE (1 unidad por 1 unidad) para conseguir {list(faltantes.keys())}."
                )
            else:
                bloque_buzon = (
                    f"MENSAJES NUEVOS (Lee atentamente):\n{json.dumps(buzon, indent=2)}"
                )
                instruccion_turno = (
                    "ESTRATEGIA: Tienes mensajes pendientes. Prioriza CERRAR TRATOS (enviar paquetes) "
                    "si te han aceptado, o responder ofertas manteniendo la regla de 1 unidad por 1 unidad."
                )

            prompt_usuario = f"""
            ESTADO ACTUAL:
            - Inventario: {json.dumps(mis_recursos)}
            - OBJETIVOS (FALTANTES): {json.dumps(faltantes)}
            - Lo que me sobra para cambiar: {json.dumps(sobrantes)}
            
            {bloque_buzon}
            
            AGENTES DISPONIBLES PARA COMERCIAR:
            {json.dumps(nombres_validos)}
            
            {instruccion_turno}
            """

            # 7. Llamada al Modelo
            schema_actual = generar_schema_dinamico(nombres_validos)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt_usuario},
            ]

            seccion("pensando...")
            response = ollama.chat(
                model=MODELO, messages=messages, format=schema_actual, think=False
            )

            contenido = response["message"]["content"]
            try:
                decision = json.loads(contenido)
            except Exception:
                print_color(
                    "  ERROR: No se pudo parsear la respuesta del modelo.", "rojo"
                )
                continue

            # Mapeo de respuesta
            accion = decision["accion"]
            destinatario = decision["destinatario"]
            mensaje_carta = decision["mensaje_carta"]
            contenido_paquete = decision.get("contenido_paquete")
            razonamiento = decision.get("razonamiento", "")

            imprimir_decision(
                accion, destinatario, razonamiento, contenido_paquete, mensaje_carta
            )

            # ── Marcar como leídos DESPUÉS de que el modelo los procesó ────
            marcar_como_leidos(correos_leidos, uids_este_turno)
            guardar_leidos(correos_leidos)  # persiste en disco
            # ────────────────────────────────────────────────────────────────

            # 8. Ejecución de Acciones
            seccion("resultado")

            if accion == "esperar":
                fila("Estado", "Esperando siguiente turno", "gris")

            elif accion == "cerrar_trato_y_enviar":
                if contenido_paquete and destinatario:
                    posible = all(
                        mis_recursos.get(k, 0) >= v
                        for k, v in contenido_paquete.items()
                    )
                    if posible:
                        c, txt = enviar_paquete(destinatario, contenido_paquete)
                        if c == 200:
                            fila(
                                "Paquete enviado",
                                f"a {destinatario}: {json.dumps(contenido_paquete)}",
                                "verde",
                            )
                            texto_confirmacion = (
                                f"CONFIRMACION: Te acabo de enviar el paquete con "
                                f"{json.dumps(contenido_paquete)}. {mensaje_carta}"
                            )
                            enviar_carta(
                                destinatario, "ENVIO_REALIZADO", texto_confirmacion
                            )
                        else:
                            fila("ERROR envio paquete", f"({c}): {txt}", "rojo")
                    else:
                        fila(
                            "AVISO",
                            f"Recursos insuficientes para enviar: {contenido_paquete}",
                            "amarillo",
                        )
                        enviar_carta(
                            destinatario,
                            "ERROR",
                            "Perdona, calculé mal y no tengo los recursos acordados.",
                        )
                else:
                    fila(
                        "ERROR logica",
                        "El modelo quiso enviar pero el paquete estaba vacío.",
                        "rojo",
                    )

            elif accion in ["proponer_trato", "rechazar"]:
                if destinatario and mensaje_carta:
                    s, m = enviar_carta(destinatario, accion.upper(), mensaje_carta)
                    fila("Carta enviada", f"a {destinatario} ({accion})", "cian")

        except KeyboardInterrupt:
            print()
            linea()
            print("  Agente detenido por el usuario.")
            linea()
            break
        except Exception as e:
            print_color(f"  ERROR CRITICO: {e}", "rojo")


if __name__ == "__main__":
    titulo("AGENTE DE COMERCIO AUTONOMO", caracter="═")

    crear = input("\n  Crear alias nuevo? (si/no): ")
    if crear.lower().strip() == "si":
        mi_alias = input("  Introduce tu ALIAS: ")
        try:
            url_registro = f"{BUTLER_URL}/alias/{mi_alias}"
            res = requests.post(url_registro)
            if res.status_code in [200, 201]:
                fila("Alias registrado", mi_alias, "verde")
                ejecutar_ciclo()
            else:
                fila("Error al registrar alias", res.text, "rojo")
        except Exception as e:
            fila("Error de conexion", str(e), "rojo")
    else:
        ejecutar_ciclo()
