import sys
import json
import os
import time
import random
import requests
import ollama
from dotenv import load_dotenv

load_dotenv()

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
sys.path.append(root_dir)

from funcionesbutler import (
    ALIAS, BUTLER_URL, MODELO,
    get_estado_actual, ver_destinatarios,
    enviar_carta, enviar_paquete,
    cargar_leidos, guardar_leidos,
    filtrar_no_leidos, marcar_como_leidos,
    print_color,
)

# =====================
# ESTADO GLOBAL
# =====================
correos_leidos = cargar_leidos()

PAUSA_ENTRE_TURNOS = 3
ANCHO = 72

RECURSOS_VALIDOS = {
    "aceite", "arroz", "ladrillos", "madera", "oro",
    "piedra", "queso", "trigo", "vino", "tela"
}

# =====================
# UTILIDADES TERMINAL
# =====================
def linea(c="─"):   print(c * ANCHO)
def titulo(t, c="═"): print(); print(c * ANCHO); print(f"  {t}"); print(c * ANCHO)
def seccion(t): print(); print(f"  ── {t.upper()}"); print("  " + "─" * (ANCHO - 2))
def fila(k, v, color=None):
    txt = f"  {k:<22} {v}"
    colores = {"verde":"\033[32m","rojo":"\033[31m","amarillo":"\033[33m","cian":"\033[36m","gris":"\033[90m","azul":"\033[34m"}
    print(f"{colores.get(color,'')}{txt}\033[0m" if color else txt)

def imprimir_inventario(recursos, objetivos):
    seccion("inventario vs objetivo")
    faltantes, sobrantes = {}, {}
    for r in sorted(set(recursos) | set(objetivos)):
        tengo, necesito = recursos.get(r, 0), objetivos.get(r, 0)
        diff = necesito - tengo
        if diff > 0:
            faltantes[r] = diff
            fila(r, f"{tengo:>3} / {necesito:<3}  FALTA {diff}", "rojo")
        elif tengo > necesito:
            sobrantes[r] = tengo - necesito
            fila(r, f"{tengo:>3} / {necesito:<3}  SOBRA {tengo - necesito}", "verde")
        else:
            fila(r, f"{tengo:>3} / {necesito:<3}  OK", "gris")
    return faltantes, sobrantes


# =====================
# SCHEMA DINÁMICO
# =====================
def generar_schema_dinamico(lista_validos):
    return {
        "type": "object",
        "properties": {
            "razonamiento": {
                "type": "string",
                "description": "Explica tu decisión: qué correo leíste, qué acción tomas y por qué."
            },
            "accion": {
                "type": "string",
                "enum": ["proponer_trato", "cerrar_trato_y_enviar", "rechazar", "esperar"],
            },
            "destinatario": {
                "type": ["string", "null"],
                "enum": lista_validos + [None],
            },
            "mensaje_carta": {
                "type": ["string", "null"],
                "description": "Texto de la carta a enviar."
            },
            "contenido_paquete": {
                "type": ["object", "null"],
                "description": (
                    "SOLO para cerrar_trato_y_enviar. "
                    "Pon ÚNICAMENTE lo que TÚ entregas (lo que sale de tu inventario). "
                    "NUNCA pongas el recurso que vas a recibir. "
                    "null para cualquier otra acción."
                ),
                "additionalProperties": {"type": "integer"}
            }
        },
        "required": ["razonamiento", "accion", "destinatario", "mensaje_carta", "contenido_paquete"]
    }


# =====================
# SYSTEM PROMPT
# =====================
SYSTEM_PROMPT = f"""Eres {ALIAS}, un agente comerciante autónomo.
META: Conseguir todos los recursos de NECESITO intercambiándolos 1:1 por recursos de PUEDO_DAR.

━━━ REGLAS DE LECTURA DE CORREOS ━━━
Cuando recibes un correo, el remitente habla desde SU perspectiva:
  - "Te doy X a cambio de Y"  →  ÉL te da X, ÉL quiere Y de ti  →  TÚ recibes X, TÚ envías Y
  - "Ofrezco X a cambio de Y" →  ÉL ofrece X, ÉL quiere Y de ti →  TÚ recibes X, TÚ envías Y
  - "Necesito X, te doy Y"    →  ÉL quiere X de ti, ÉL da Y     →  TÚ envías X, TÚ recibes Y
  - "ACEPTO" o "trato hecho"  →  Aceptó tu propuesta anterior    →  TÚ envías lo que prometiste
  - "Te envié / te mandé X"   →  Ya te enviaron X                →  TÚ debes enviar lo que acordaste

━━━ PROTOCOLO (prioridad estricta) ━━━
1. Si alguien ya te envió recursos y espera los tuyos → cerrar_trato_y_enviar (paga tu deuda)
2. Si alguien dice ACEPTO a tu propuesta → cerrar_trato_y_enviar (envía lo que prometiste)
3. Si recibes una oferta que te conviene (recibes algo de NECESITO, das algo de PUEDO_DAR) → cerrar_trato_y_enviar
4. Si la oferta no te conviene → rechazar y proponer: "Ofrezco 1 ORO a cambio de 1 [recurso_que_necesito]"
5. Sin mensajes útiles → proponer_trato al agente sugerido ofreciendo ORO

━━━ REGLA DE ORO ━━━
- Tengo oro de sobra → úsalo para conseguir lo que necesito.
- Al proponer: "Ofrezco 1 ORO a cambio de 1 [faltante]"
- ACEPTA si recibes arroz/queso/madera/ladrillos a cambio de oro o sobrantes.
- RECHAZA si te piden dar recursos que necesitas, o si te ofrecen oro que ya tienes de sobra.

━━━ REGLA ABSOLUTA DE ENVÍO ━━━
contenido_paquete = SOLO los recursos que TÚ entregas (salen de tu inventario).
JAMÁS incluyas el recurso que esperas recibir, aunque lo tengas.
Ejemplo correcto — acordamos "doy 1 oro por 1 queso": contenido_paquete = {{"oro": 1}}
Ejemplo PROHIBIDO: contenido_paquete = {{"oro": 1, "queso": 1}}  ← estarías regalando el queso
"""


# =====================
# CICLO PRINCIPAL
# =====================
def ejecutar_ciclo():
    titulo(f"AGENTE {ALIAS}")
    turno = 0

    while True:
        try:
            turno += 1

            estado        = get_estado_actual()
            mis_recursos  = estado["mis_recursos"]
            mis_objetivos = estado["mis_objetivos"]
            buzon_raw     = estado.get("buzon") or []

            no_leidos_con_uid = filtrar_no_leidos(buzon_raw, correos_leidos)
            buzon             = [c for _, c in no_leidos_con_uid]
            uids_este_turno   = [u for u, _ in no_leidos_con_uid]

            titulo(f"TURNO {turno}  |  Buzón: {len(buzon_raw)} total  /  {len(buzon)} nuevos", c="─")

            faltantes, sobrantes = imprimir_inventario(mis_recursos, mis_objetivos)

            if not faltantes:
                linea("═")
                print_color("  ¡OBJETIVOS CUMPLIDOS!", "verde")
                fila("Inventario final", json.dumps(mis_recursos, ensure_ascii=False))
                linea("═")
                break

            # Agentes disponibles
            raw_destinatarios = ver_destinatarios()
            nombres_validos = [
                a.get("alias") if isinstance(a, dict) else a
                for a in raw_destinatarios
                if (a.get("alias") if isinstance(a, dict) else a) != ALIAS
            ]
            random.shuffle(nombres_validos)

            seccion("agentes disponibles")
            fila("", "  ".join(nombres_validos) or "(ninguno)")

            # Mostrar buzón
            seccion(f"correos nuevos ({len(buzon)})")
            if not buzon:
                fila("", "(ninguno)", "gris")
            else:
                for i, correo in enumerate(buzon, 1):
                    remi   = correo.get("remi", "?")
                    asunto = correo.get("asunto", "sin asunto")
                    cuerpo = correo.get("cuerpo", "")
                    fecha  = correo.get("fecha", "")[:16].replace("T", " ")
                    print(f"\n  [{i}] De: {remi}  |  {fecha}")
                    print(f"      Asunto: {asunto}")
                    for l in cuerpo.strip().splitlines()[:4]:
                        if l.strip():
                            print(f"      {l}")

            # Agente sugerido (rotación simple)
            agente_sugerido = nombres_validos[turno % len(nombres_validos)] if nombres_validos else None

            # Sobrantes con ORO primero
            sobrantes_ord = {}
            if "oro" in sobrantes:
                sobrantes_ord["oro"] = sobrantes["oro"]
            sobrantes_ord.update({k: v for k, v in sobrantes.items() if k != "oro"})

            # Construir prompt
            if not buzon:
                bloque_buzon = "BUZÓN: sin mensajes nuevos."
                instruccion = (
                    f"No hay mensajes. Toma la iniciativa.\n"
                    f"Usa proponer_trato a '{agente_sugerido}'.\n"
                    f"Ejemplo: 'Ofrezco 1 oro a cambio de 1 {list(faltantes.keys())[0]}.'\n"
                    f"contenido_paquete = null."
                )
            else:
                # Pasar correos tal cual al modelo, sin parsear
                correos_resumidos = [
                    {
                        "de":     c.get("remi"),
                        "asunto": c.get("asunto"),
                        "cuerpo": c.get("cuerpo", "")[:300],
                    }
                    for c in buzon
                ]
                bloque_buzon = (
                    f"CORREOS RECIBIDOS (lee cada uno y decide la acción):\n"
                    f"{json.dumps(correos_resumidos, indent=2, ensure_ascii=False)}"
                )
                instruccion = (
                    "Lee los correos y aplica el PROTOCOLO en orden de prioridad.\n"
                    "Recuerda: el remitente habla desde SU perspectiva — traduce correctamente quién da qué.\n"
                    "Para cerrar_trato_y_enviar: contenido_paquete = solo lo que TÚ entregas.\n"
                    f"Si no hay nada útil, propón a '{agente_sugerido}': 'Ofrezco 1 ORO a cambio de 1 {list(faltantes.keys())[0]}.'"
                )

            prompt_usuario = (
                f"PUEDO_DAR (mis sobrantes, en orden de preferencia): {json.dumps(sobrantes_ord)}\n"
                f"NECESITO (mis faltantes): {json.dumps(faltantes)}\n"
                f"MI INVENTARIO COMPLETO: {json.dumps(mis_recursos)}\n\n"
                f"{bloque_buzon}\n\n"
                f"AGENTES_DISPONIBLES: {json.dumps(nombres_validos)}\n\n"
                f"INSTRUCCIÓN: {instruccion}"
            )

            schema_actual = generar_schema_dinamico(nombres_validos)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": prompt_usuario}
            ]

            seccion("pensando...")
            response = ollama.chat(
                model=MODELO,
                messages=messages,
                format=schema_actual,
                think=False
            )

            contenido = response["message"]["content"]
            try:
                decision = json.loads(contenido)
            except Exception:
                print_color("  ERROR: No se pudo parsear respuesta del modelo.", "rojo")
                marcar_como_leidos(correos_leidos, uids_este_turno)
                guardar_leidos(correos_leidos)
                continue

            accion            = decision["accion"]
            destinatario      = decision["destinatario"]
            mensaje_carta     = decision["mensaje_carta"]
            contenido_paquete = decision.get("contenido_paquete")
            razonamiento      = decision.get("razonamiento", "")

            # Mostrar decisión
            seccion("decision del modelo")
            color_accion = {"cerrar_trato_y_enviar":"verde","proponer_trato":"cian","rechazar":"amarillo","esperar":"gris"}.get(accion)
            fila("Accion",       accion.upper(), color_accion)
            if destinatario:   fila("Destinatario", destinatario)
            if contenido_paquete: fila("Paquete", json.dumps(contenido_paquete, ensure_ascii=False))
            if mensaje_carta:  fila("Mensaje", mensaje_carta[:120] + ("..." if len(mensaje_carta) > 120 else ""))
            if razonamiento:
                print()
                print("  Razonamiento:")
                for l in razonamiento.strip().splitlines()[:5]:
                    print(f"    {l}")

            marcar_como_leidos(correos_leidos, uids_este_turno)
            guardar_leidos(correos_leidos)

            seccion("resultado")

            # ── Ejecutar acción ──────────────────────────────────────────────
            if accion == "esperar":
                fila("Estado", "Esperando", "gris")

            elif accion == "cerrar_trato_y_enviar":
                if not contenido_paquete or not destinatario:
                    fila("ERROR", "cerrar_trato sin paquete o destinatario", "rojo")
                else:
                    # Limpiar posibles alucinaciones del modelo
                    paquete_limpio = {
                        k: v for k, v in contenido_paquete.items()
                        if isinstance(v, int) and v > 0 and k in RECURSOS_VALIDOS
                    }
                    if not paquete_limpio:
                        fila("ERROR", "Paquete vacío tras limpieza", "rojo")
                    elif any(k in faltantes for k in paquete_limpio):
                        # El modelo quiso enviar algo que necesitamos — bloquear
                        mal = [k for k in paquete_limpio if k in faltantes]
                        fila("BLOQUEADO", f"Intentó enviar FALTANTES {mal}", "rojo")
                        enviar_carta(destinatario, "ERROR",
                                     "Disculpa, calculé mal. ¿Podemos replantear el intercambio?")
                    elif not all(mis_recursos.get(k, 0) >= v for k, v in paquete_limpio.items()):
                        fila("AVISO", f"Stock insuficiente para {paquete_limpio}", "amarillo")
                        enviar_carta(destinatario, "ERROR",
                                     "Perdona, no tengo suficientes recursos ahora mismo.")
                    else:
                        c, txt = enviar_paquete(destinatario, paquete_limpio)
                        if c == 200:
                            fila("Paquete enviado", f"a {destinatario}: {json.dumps(paquete_limpio)}", "verde")
                            enviar_carta(destinatario, "ENVIO_REALIZADO",
                                         f"Listo, te envío {json.dumps(paquete_limpio)} como acordamos. {mensaje_carta or ''}")
                        else:
                            fila("ERROR envio", f"({c}): {txt}", "rojo")

            elif accion in ["proponer_trato", "rechazar"]:
                if destinatario and mensaje_carta:
                    enviar_carta(destinatario, accion.upper(), mensaje_carta)
                    fila("Carta enviada", f"a {destinatario} ({accion})", "cian")

            if PAUSA_ENTRE_TURNOS > 0:
                fila("Pausa", f"{PAUSA_ENTRE_TURNOS}s...", "gris")
                time.sleep(PAUSA_ENTRE_TURNOS)

        except KeyboardInterrupt:
            print(); linea(); print("  Agente detenido."); linea()
            break
        except Exception as e:
            print_color(f"  ERROR CRITICO: {e}", "rojo")
            import traceback; traceback.print_exc()


if __name__ == "__main__":
    titulo("AGENTE DE COMERCIO AUTONOMO")
    crear = input("\n  Crear alias nuevo? (si/no): ")
    if crear.lower().strip() == "si":
        mi_alias = input("  Introduce tu ALIAS: ")
        try:
            res = requests.post(f"{BUTLER_URL}/alias/{mi_alias}")
            if res.status_code in [200, 201]:
                fila("Alias registrado", mi_alias, "verde")
                ejecutar_ciclo()
            else:
                fila("Error al registrar alias", res.text, "rojo")
        except Exception as e:
            fila("Error de conexion", str(e), "rojo")
    else:
        ejecutar_ciclo()