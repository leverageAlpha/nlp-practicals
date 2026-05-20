import json
import random
import time

import ollama
from dotenv import load_dotenv

from fdi_pln_2610_p1.butler import (
    ALIAS,
    MODELO,
    borrar_mail,
    cargar_leidos,
    enviar_carta,
    enviar_paquete,
    filtrar_no_leidos,
    get_estado_actual,
    guardar_leidos,
    marcar_como_leidos,
    print_color,
    ver_destinatarios,
)
from fdi_pln_2610_p1.estrategia import (
    construir_frase_trato,
    generar_broadcast_general,
    generar_compras_con_oro,
    generar_propuestas_1a1,
    normalizar_destinatarios,
    ordenar_sobrantes,
    validar_paquete,
)
from fdi_pln_2610_p1.memoria import (
    buscar_propuesta_aceptada,
    extraer_trato_de_asunto,
    marcar_cerrada,
    registrar_propuesta,
)

load_dotenv()

# Estado persistente de correos ya procesados.
correos_leidos = cargar_leidos()

PAUSA_ENTRE_TURNOS = 3
BROADCAST_CADA_TURNOS = 4
ANCHO = 72


def linea(caracter="-"):
    print(caracter * ANCHO)


def titulo(texto, caracter="="):
    print()
    print(caracter * ANCHO)
    print(f"  {texto}")
    print(caracter * ANCHO)


def seccion(texto):
    print()
    print(f"  -- {texto.upper()}")
    print("  " + "-" * (ANCHO - 2))


def fila(etiqueta, valor, color=None):
    linea_txt = f"  {etiqueta:<22} {valor}"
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
    faltantes = {}
    sobrantes = {}

    for recurso in sorted(set(recursos) | set(objetivos)):
        tengo = recursos.get(recurso, 0)
        necesito = objetivos.get(recurso, 0)
        diff = necesito - tengo

        if diff > 0:
            faltantes[recurso] = diff
            fila(recurso, f"{tengo:>3} / {necesito:<3}  FALTA {diff}", "rojo")
        elif tengo > necesito:
            sobra = tengo - necesito
            sobrantes[recurso] = sobra
            fila(recurso, f"{tengo:>3} / {necesito:<3}  SOBRA {sobra}", "verde")
        else:
            fila(recurso, f"{tengo:>3} / {necesito:<3}  OK", "gris")

    return faltantes, sobrantes


def imprimir_buzon(buzon):
    seccion(f"correos nuevos ({len(buzon)})")
    if not buzon:
        fila("", "(ninguno)", "gris")
        return

    for i, correo in enumerate(buzon, 1):
        remitente = correo.get("remi", "?")
        asunto = correo.get("asunto", "sin asunto")
        cuerpo = correo.get("cuerpo", "")
        fecha = correo.get("fecha", "")[:16].replace("T", " ")

        print(f"\n  [{i}] De: {remitente}  |  {fecha}")
        print(f"      Asunto: {asunto}")
        lineas_cuerpo = [
            linea for linea in cuerpo.strip().splitlines() if linea.strip()
        ]
        for linea_cuerpo in lineas_cuerpo[:4]:
            print(f"      {linea_cuerpo}")
        if len(lineas_cuerpo) > 4:
            print("      ...")


def imprimir_decision(
    accion, destinatario, razonamiento, contenido_paquete, mensaje_carta
):
    seccion("decision del modelo")
    color_accion = {
        "cerrar_trato_y_enviar": "verde",
        "proponer_trato": "cian",
        "rechazar": "amarillo",
        "esperar": "gris",
    }.get(accion)

    fila("Accion", accion.upper(), color_accion)
    if destinatario:
        fila("Destinatario", destinatario)
    if contenido_paquete:
        fila("Paquete", json.dumps(contenido_paquete, ensure_ascii=False))
    if mensaje_carta:
        msg_corto = mensaje_carta[:120] + ("..." if len(mensaje_carta) > 120 else "")
        fila("Mensaje", msg_corto)
    if razonamiento:
        print()
        print("  Razonamiento:")
        for linea_razonamiento in razonamiento.strip().splitlines()[:5]:
            print(f"    {linea_razonamiento}")


def generar_schema_dinamico(lista_validos):
    return {
        "type": "object",
        "properties": {
            "razonamiento": {
                "type": "string",
                "description": (
                    "Explica la decision indicando correo leido, accion y motivo."
                ),
            },
            "accion": {
                "type": "string",
                "enum": [
                    "proponer_trato",
                    "cerrar_trato_y_enviar",
                    "rechazar",
                    "esperar",
                ],
            },
            "destinatario": {
                "type": ["string", "null"],
                "enum": lista_validos + [None],
            },
            "mensaje_carta": {
                "type": ["string", "null"],
                "description": "Texto de la carta a enviar.",
            },
            "contenido_paquete": {
                "type": ["object", "null"],
                "description": (
                    "Solo para cerrar_trato_y_enviar. Incluye solo lo que entregas."
                ),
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


SYSTEM_PROMPT = f"""
Eres {ALIAS}, un agente comerciante autonomo.
META: Conseguir todos los recursos de NECESITO intercambiandolos 1:1 por recursos de PUEDO_DAR.

REGLAS DE LECTURA DE CORREOS:
- "Te doy X a cambio de Y"  -> el remitente te da X y quiere Y.
- "Ofrezco X a cambio de Y" -> el remitente ofrece X y quiere Y.
- "Necesito X, te doy Y"    -> el remitente quiere X y te da Y.
- "ACEPTO" o "trato hecho"  -> aceptaron tu propuesta.
- "Te envie X"              -> ya te han enviado algo y debes cerrar trato.

PROTOCOLO (prioridad):
1. Si te enviaron recursos y esperan los tuyos -> cerrar_trato_y_enviar.
2. Si alguien dice ACEPTO a tu propuesta -> cerrar_trato_y_enviar.
3. Si la oferta te sirve (recibes faltante, das sobrante) -> cerrar_trato_y_enviar.
4. Si no te sirve -> rechazar y proponer alternativa.
5. Si no hay mensajes utiles -> proponer_trato usando oro.

REGLA ABSOLUTA DE ENVIO:
contenido_paquete debe incluir solo lo que TU entregas.
Nunca incluyas lo que esperas recibir.
"""


def cerrar_correos_procesados(uids):
    marcar_como_leidos(correos_leidos, uids)
    guardar_leidos(correos_leidos)
    for uid in uids:
        borrar_mail(uid)


def enviar_broadcasts_deterministas(faltantes, sobrantes, destinatarios, turno):
    """Envia ofertas concretas a todos los agentes sin esperar al LLM."""
    if not destinatarios:
        fila("Broadcast", "Sin agentes disponibles", "amarillo")
        return 0

    propuestas = []
    general = generar_broadcast_general(faltantes, sobrantes)
    if general:
        propuestas.append(general)
    propuestas.extend(generar_propuestas_1a1(faltantes, sobrantes))
    propuestas.extend(generar_compras_con_oro(faltantes, sobrantes))

    enviados = 0
    for asunto, cuerpo in propuestas:
        for destinatario in destinatarios:
            codigo, texto = enviar_carta(destinatario, asunto, cuerpo)
            if codigo in [200, 201]:
                enviados += 1
                trato = extraer_trato_de_asunto(asunto)
                if trato:
                    ofrezco, pido = trato
                    registrar_propuesta(destinatario, ofrezco, pido, cuerpo, turno)
            else:
                fila("ERROR broadcast", f"{destinatario} ({codigo}): {texto}", "rojo")

    if enviados:
        fila("Broadcast", f"{enviados} cartas deterministas enviadas", "cian")
    else:
        fila("Broadcast", "No habia propuestas deterministas utiles", "gris")
    return enviados


def manejar_aceptaciones_pendientes(no_leidos_con_uid, mis_recursos, faltantes, sobrantes):
    """Cierra aceptaciones de propuestas que el agente recuerda haber enviado."""
    procesados = []
    for uid, correo in no_leidos_con_uid:
        propuesta = buscar_propuesta_aceptada(correo)
        if not propuesta:
            continue

        destinatario = correo.get("remi")
        validacion = validar_paquete(propuesta["ofrezco"], mis_recursos, sobrantes)
        if not validacion.valido:
            fila(
                "Memoria",
                f"No puedo cerrar propuesta recordada: {validacion.motivo}",
                "amarillo",
            )
            marcar_cerrada(propuesta["id"])
            procesados.append(uid)
            continue

        codigo, texto = enviar_paquete(destinatario, validacion.paquete)
        if codigo != 200:
            fila("ERROR memoria", f"({codigo}): {texto}", "rojo")
            continue

        for recurso, cantidad in validacion.paquete.items():
            mis_recursos[recurso] = mis_recursos.get(recurso, 0) - cantidad

        enviar_carta(
            destinatario,
            "ENVIO_REALIZADO",
            (
                f"Perfecto, cierro el trato recordado. Te envio "
                f"{json.dumps(validacion.paquete, ensure_ascii=False)}. "
                f"Espero recibir {json.dumps(propuesta['pido'], ensure_ascii=False)}."
            ),
        )
        marcar_cerrada(propuesta["id"])
        fila("Memoria", f"Trato cerrado con {destinatario}", "verde")
        procesados.append(uid)

    return procesados


def ejecutar_ciclo():
    titulo(f"AGENTE {ALIAS} | Estrategia groot")
    turno = 0

    while True:
        try:
            turno += 1

            estado = get_estado_actual()
            mis_recursos = estado.get("mis_recursos", {})
            mis_objetivos = estado.get("mis_objetivos", {})
            buzon_raw = estado.get("buzon") or []

            no_leidos_con_uid = filtrar_no_leidos(buzon_raw, correos_leidos)
            buzon = [correo for _, correo in no_leidos_con_uid]
            uids_este_turno = [uid for uid, _ in no_leidos_con_uid]

            titulo(
                f"TURNO {turno} | Buzon: {len(buzon_raw)} total / {len(buzon)} nuevos",
                caracter="-",
            )

            faltantes, sobrantes = imprimir_inventario(mis_recursos, mis_objetivos)

            if not faltantes:
                linea("=")
                print_color("  OBJETIVOS CUMPLIDOS", "verde")
                fila("Inventario final", json.dumps(mis_recursos, ensure_ascii=False))
                linea("=")
                break

            raw_destinatarios = ver_destinatarios() or []
            nombres_validos = normalizar_destinatarios(raw_destinatarios, ALIAS)
            random.shuffle(nombres_validos)

            seccion("agentes disponibles")
            fila("", "  ".join(nombres_validos) or "(ninguno)")
            imprimir_buzon(buzon)

            aceptaciones = manejar_aceptaciones_pendientes(
                no_leidos_con_uid, mis_recursos, faltantes, sobrantes
            )
            if aceptaciones:
                cerrar_correos_procesados(aceptaciones)
                no_leidos_con_uid = [
                    par for par in no_leidos_con_uid if par[0] not in aceptaciones
                ]
                buzon = [correo for _, correo in no_leidos_con_uid]
                uids_este_turno = [uid for uid, _ in no_leidos_con_uid]
                if not buzon:
                    if PAUSA_ENTRE_TURNOS > 0:
                        fila("Pausa", f"{PAUSA_ENTRE_TURNOS}s...", "gris")
                        time.sleep(PAUSA_ENTRE_TURNOS)
                    continue

            if not buzon and (turno == 1 or turno % BROADCAST_CADA_TURNOS == 0):
                seccion("broadcast determinista")
                enviar_broadcasts_deterministas(
                    faltantes, sobrantes, nombres_validos, turno
                )
                if PAUSA_ENTRE_TURNOS > 0:
                    fila("Pausa", f"{PAUSA_ENTRE_TURNOS}s...", "gris")
                    time.sleep(PAUSA_ENTRE_TURNOS)
                continue

            agente_sugerido = None
            if nombres_validos:
                agente_sugerido = nombres_validos[turno % len(nombres_validos)]

            frase_trato = construir_frase_trato(faltantes, sobrantes)
            sobrantes_ordenados = ordenar_sobrantes(sobrantes)

            if not buzon:
                bloque_buzon = "BUZON: sin mensajes nuevos."
                instruccion = (
                    f"No hay mensajes. Toma iniciativa con '{agente_sugerido}'. "
                    f"Propone: {frase_trato}. contenido_paquete=null."
                )
            else:
                correos_resumidos = [
                    {
                        "de": correo.get("remi"),
                        "asunto": correo.get("asunto"),
                        "cuerpo": (correo.get("cuerpo") or "")[:300],
                    }
                    for correo in buzon
                ]
                bloque_buzon = (
                    "CORREOS RECIBIDOS:\n"
                    f"{json.dumps(correos_resumidos, indent=2, ensure_ascii=False)}"
                )
                instruccion = (
                    "Aplica el protocolo por prioridad. "
                    "Para cerrar_trato_y_enviar manda solo lo que entregas. "
                    f"Si nada sirve, propon a '{agente_sugerido}': {frase_trato}"
                )

            prompt_usuario = (
                f"PUEDO_DAR: {json.dumps(sobrantes_ordenados, ensure_ascii=False)}\n"
                f"NECESITO: {json.dumps(faltantes, ensure_ascii=False)}\n"
                f"INVENTARIO: {json.dumps(mis_recursos, ensure_ascii=False)}\n\n"
                f"{bloque_buzon}\n\n"
                f"AGENTES_DISPONIBLES: {json.dumps(nombres_validos, ensure_ascii=False)}\n\n"
                f"INSTRUCCION: {instruccion}"
            )

            schema_actual = generar_schema_dinamico(nombres_validos)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt_usuario},
            ]

            seccion("pensando...")
            response = ollama.chat(
                model=MODELO,
                messages=messages,
                format=schema_actual,
                think=False,
            )

            contenido = response["message"]["content"]
            try:
                decision = json.loads(contenido)
            except Exception:
                print_color("  ERROR: No se pudo parsear respuesta del modelo.", "rojo")
                cerrar_correos_procesados(uids_este_turno)
                continue

            accion = decision["accion"]
            destinatario = decision["destinatario"]
            mensaje_carta = decision["mensaje_carta"]
            contenido_paquete = decision.get("contenido_paquete")
            razonamiento = decision.get("razonamiento", "")

            imprimir_decision(
                accion, destinatario, razonamiento, contenido_paquete, mensaje_carta
            )

            seccion("resultado")
            accion_procesada = True

            if accion == "esperar":
                fila("Estado", "Esperando", "gris")

            elif accion == "cerrar_trato_y_enviar":
                if not contenido_paquete or not destinatario:
                    fila("ERROR", "cerrar_trato sin paquete o destinatario", "rojo")
                else:
                    validacion = validar_paquete(
                        contenido_paquete, mis_recursos, sobrantes
                    )
                    paquete_limpio = validacion.paquete

                    if (
                        not validacion.valido
                        and validacion.motivo == "Paquete vacio tras limpieza"
                    ):
                        fila("ERROR", validacion.motivo, "rojo")
                    elif (
                        not validacion.valido
                        and validacion.motivo == "Intento de enviar recursos no sobrantes"
                    ):
                        fila(
                            "BLOQUEADO",
                            f"Intento de enviar no sobrantes: {list(validacion.bloqueados)}",
                            "rojo",
                        )
                        enviar_carta(
                            destinatario,
                            "ERROR",
                            "Perdona, calcule mal. Podemos replantear el trato?",
                        )
                    elif (
                        not validacion.valido
                        and validacion.motivo == "Stock insuficiente"
                    ):
                        fila(
                            "AVISO",
                            f"Stock insuficiente para {paquete_limpio}",
                            "amarillo",
                        )
                        enviar_carta(
                            destinatario,
                            "ERROR",
                            "Perdona, no tengo suficientes recursos ahora mismo.",
                        )
                    else:
                        codigo, texto = enviar_paquete(destinatario, paquete_limpio)
                        if codigo == 200:
                            fila(
                                "Paquete enviado",
                                f"a {destinatario}: {json.dumps(paquete_limpio, ensure_ascii=False)}",
                                "verde",
                            )
                            confirmacion = (
                                "Listo, te envio "
                                f"{json.dumps(paquete_limpio, ensure_ascii=False)} "
                                "como acordamos."
                            )
                            if mensaje_carta:
                                confirmacion += f" {mensaje_carta}"
                            enviar_carta(destinatario, "ENVIO_REALIZADO", confirmacion)
                        else:
                            fila("ERROR envio", f"({codigo}): {texto}", "rojo")
                            accion_procesada = False

            elif accion in {"proponer_trato", "rechazar"}:
                if destinatario and mensaje_carta:
                    codigo, texto = enviar_carta(
                        destinatario, accion.upper(), mensaje_carta
                    )
                    if codigo in [200, 201]:
                        fila("Carta enviada", f"a {destinatario} ({accion})", "cian")
                    else:
                        fila("ERROR carta", f"({codigo}): {texto}", "rojo")
                        accion_procesada = False
                else:
                    fila(
                        "AVISO",
                        "No hay destinatario o mensaje para la carta.",
                        "amarillo",
                    )
            else:
                fila("AVISO", f"Accion desconocida: {accion}", "amarillo")

            if accion_procesada:
                cerrar_correos_procesados(uids_este_turno)
            else:
                fila(
                    "Buzon",
                    "Correo conservado para reintento en el proximo turno",
                    "amarillo",
                )

            if PAUSA_ENTRE_TURNOS > 0:
                fila("Pausa", f"{PAUSA_ENTRE_TURNOS}s...", "gris")
                time.sleep(PAUSA_ENTRE_TURNOS)

        except KeyboardInterrupt:
            print()
            linea()
            print("  Agente detenido por el usuario.")
            linea()
            break
        except Exception as exc:
            print_color(f"  ERROR CRITICO: {exc}", "rojo")


