import re
from dataclasses import dataclass
from typing import Any


RECURSO_PATTERN = r"([a-zA-ZáéíóúÁÉÍÓÚñÑ_ -]+?)"


@dataclass(frozen=True)
class ResultadoValidacion:
    paquete: dict[str, int]
    valido: bool
    motivo: str = ""
    bloqueados: tuple[str, ...] = ()


@dataclass(frozen=True)
class IntercambioDetectado:
    recibo: dict[str, int]
    entrego: dict[str, int]


@dataclass(frozen=True)
class BroadcastRecursos:
    necesita: dict[str, int]
    ofrece: dict[str, int]


def _normalizar_recurso(nombre: str) -> str:
    return nombre.strip().strip(".!,;:").lower()


def _parsear_lista_recursos(texto: str) -> dict[str, int]:
    recursos = {}
    for parte in texto.split(","):
        match = re.match(r"\s*(\d+)\s+(.+?)\s*$", parte)
        if not match:
            continue
        cantidad, recurso = match.groups()
        nombre = _normalizar_recurso(recurso)
        if nombre and nombre != "de":
            recursos[nombre] = int(cantidad)
    return recursos


def _extraer_intercambio_texto(texto: str) -> IntercambioDetectado | None:
    patrones = [
        (
            rf"(?:te doy|ofrezco)\s+(\d+)\s+{RECURSO_PATTERN}\s+"
            rf"a cambio de\s+(\d+)\s+{RECURSO_PATTERN}(?:\.|,|;|$)"
        ),
        (
            rf"compro\s+(\d+)\s+{RECURSO_PATTERN}\s+"
            r"por\s+(\d+)\s+oro(?:\.|,|;|$)"
        ),
    ]

    oferta = re.search(patrones[0], texto, flags=re.IGNORECASE)
    if oferta:
        cantidad_recibo, recurso_recibo, cantidad_entrego, recurso_entrego = (
            oferta.groups()
        )
        return IntercambioDetectado(
            recibo={_normalizar_recurso(recurso_recibo): int(cantidad_recibo)},
            entrego={_normalizar_recurso(recurso_entrego): int(cantidad_entrego)},
        )

    compra = re.search(patrones[1], texto, flags=re.IGNORECASE)
    if compra:
        cantidad_recurso, recurso_entrego, cantidad_oro = compra.groups()
        return IntercambioDetectado(
            recibo={"oro": int(cantidad_oro)},
            entrego={_normalizar_recurso(recurso_entrego): int(cantidad_recurso)},
        )

    return None


def extraer_intercambio_de_correo(correo: dict) -> IntercambioDetectado | None:
    """Detecta ofertas simples que no necesitan razonamiento del LLM."""
    texto = f"{correo.get('asunto', '')}. {correo.get('cuerpo', '')}"

    asunto = correo.get("asunto", "")
    oferta_asunto = re.search(
        rf"oferta:\s*(\d+)\s+{RECURSO_PATTERN}\s+por\s+(\d+)\s+{RECURSO_PATTERN}$",
        asunto,
        flags=re.IGNORECASE,
    )
    if oferta_asunto:
        cantidad_recibo, recurso_recibo, cantidad_entrego, recurso_entrego = (
            oferta_asunto.groups()
        )
        return IntercambioDetectado(
            recibo={_normalizar_recurso(recurso_recibo): int(cantidad_recibo)},
            entrego={_normalizar_recurso(recurso_entrego): int(cantidad_entrego)},
        )

    return _extraer_intercambio_texto(texto)


def extraer_broadcast_recursos(correo: dict) -> BroadcastRecursos | None:
    """Extrae recursos de mensajes tipo 'Necesito ... Ofrezco ...'."""
    texto = f"{correo.get('asunto', '')}. {correo.get('cuerpo', '')}"
    match = re.search(
        r"necesito\s+(.+?)\.\s+ofrezco\s+(.+?)(?:\.|$)",
        texto,
        flags=re.IGNORECASE,
    )
    if not match:
        return None

    necesita_txt, ofrece_txt = match.groups()
    necesita = _parsear_lista_recursos(necesita_txt)
    ofrece = _parsear_lista_recursos(ofrece_txt)
    if not necesita or not ofrece:
        return None
    return BroadcastRecursos(necesita=necesita, ofrece=ofrece)


def calcular_diferencial(
    recursos: dict[str, int], objetivos: dict[str, int]
) -> tuple[dict[str, int], dict[str, int]]:
    """Devuelve recursos faltantes y recursos disponibles para negociar."""
    faltantes = {}
    sobrantes = {}

    for recurso in sorted(set(recursos) | set(objetivos)):
        tengo = recursos.get(recurso, 0)
        necesito = objetivos.get(recurso, 0)
        if necesito > tengo:
            faltantes[recurso] = necesito - tengo
        elif tengo > necesito:
            sobrantes[recurso] = tengo - necesito

    return faltantes, sobrantes


def normalizar_destinatarios(raw_destinatarios: Any, alias_propio: str) -> list[str]:
    """Extrae aliases validos de /gente, aceptando list[str] y list[dict]."""
    nombres = []
    for agente in raw_destinatarios or []:
        if isinstance(agente, dict):
            alias = agente.get("alias") or agente.get("Alias")
        else:
            alias = agente

        if alias and alias != alias_propio and alias not in nombres:
            nombres.append(alias)

    return nombres


def ordenar_sobrantes(sobrantes: dict[str, int]) -> dict[str, int]:
    """Prioriza recursos no oro; el oro queda como moneda de ultimo recurso."""
    ordenados = {
        clave: valor
        for clave, valor in sorted(sobrantes.items())
        if clave != "oro" and valor > 0
    }
    if sobrantes.get("oro", 0) > 0:
        ordenados["oro"] = sobrantes["oro"]
    return ordenados


def elegir_recurso_faltante(faltantes: dict[str, int]) -> str | None:
    """Elige el faltante mas urgente por cantidad pendiente."""
    if not faltantes:
        return None
    return max(faltantes, key=lambda recurso: faltantes[recurso])


def construir_frase_trato(faltantes: dict[str, int], sobrantes: dict[str, int]) -> str:
    """Construye una propuesta simple y concreta para el LLM."""
    recurso_objetivo = elegir_recurso_faltante(faltantes)
    sobrantes_ordenados = ordenar_sobrantes(sobrantes)
    recurso_ofrecido = next(iter(sobrantes_ordenados), None)

    if recurso_objetivo and recurso_ofrecido:
        return f"Ofrezco 1 {recurso_ofrecido} a cambio de 1 {recurso_objetivo}."
    if recurso_objetivo:
        return f"Necesito 1 {recurso_objetivo}; pide una contraoferta concreta."
    return "Sin faltantes claros; esperar nuevos mensajes."


def resumir_recursos(recursos: dict[str, int]) -> str:
    if not recursos:
        return "nada"
    return ", ".join(f"{cantidad} {nombre}" for nombre, cantidad in recursos.items())


def generar_broadcast_general(
    faltantes: dict[str, int], sobrantes: dict[str, int]
) -> tuple[str, str] | None:
    if not faltantes:
        return None
    return (
        "Busco intercambio",
        (
            f"Necesito {resumir_recursos(faltantes)}. "
            f"Ofrezco {resumir_recursos(ordenar_sobrantes(sobrantes))}. "
            "Si tienes algo que necesito, proponme un intercambio concreto."
        ),
    )


def generar_propuestas_1a1(
    faltantes: dict[str, int],
    sobrantes: dict[str, int],
    max_propuestas: int = 6,
) -> list[tuple[str, str]]:
    propuestas = []
    for recurso_dar, cantidad_dar in ordenar_sobrantes(sobrantes).items():
        if recurso_dar == "oro":
            continue
        for recurso_pedir in faltantes:
            asunto = f"Oferta: 1 {recurso_dar} por 1 {recurso_pedir}"
            cuerpo = (
                f"Te propongo: te doy 1 {recurso_dar} "
                f"a cambio de 1 {recurso_pedir}. "
                f"Tengo {cantidad_dar} {recurso_dar} disponibles. "
                f"Si aceptas, enviame 1 {recurso_pedir} y yo te envio 1 {recurso_dar}."
            )
            propuestas.append((asunto, cuerpo))
            if len(propuestas) >= max_propuestas:
                return propuestas
    return propuestas


def generar_compras_con_oro(
    faltantes: dict[str, int],
    sobrantes: dict[str, int],
    precio: int = 3,
) -> list[tuple[str, str]]:
    oro_disponible = sobrantes.get("oro", 0)
    if oro_disponible < precio:
        return []

    propuestas = []
    for recurso in faltantes:
        asunto = f"Compro 1 {recurso} por {precio} oro"
        cuerpo = (
            f"Compro 1 {recurso} a cambio de {precio} oro. "
            f"Tengo {oro_disponible} oro disponibles. "
            f"Si aceptas, enviame 1 {recurso} y te envio {precio} oro."
        )
        propuestas.append((asunto, cuerpo))
    return propuestas


def limpiar_paquete(paquete: Any) -> dict[str, int]:
    """Normaliza la salida del LLM a un paquete positivo y entero."""
    if not isinstance(paquete, dict):
        return {}
    return {
        str(clave): valor
        for clave, valor in paquete.items()
        if isinstance(valor, int) and valor > 0
    }


def validar_paquete(
    paquete: Any,
    inventario: dict[str, int],
    sobrantes: dict[str, int],
) -> ResultadoValidacion:
    """Bloquea envios vacios, recursos no sobrantes y cantidades imposibles."""
    paquete_limpio = limpiar_paquete(paquete)
    if not paquete_limpio:
        return ResultadoValidacion({}, False, "Paquete vacio tras limpieza")

    recursos_bloqueados = tuple(
        recurso
        for recurso, cantidad in paquete_limpio.items()
        if sobrantes.get(recurso, 0) < cantidad
    )
    if recursos_bloqueados:
        return ResultadoValidacion(
            paquete_limpio,
            False,
            "Intento de enviar recursos no sobrantes",
            recursos_bloqueados,
        )

    sin_stock = tuple(
        recurso
        for recurso, cantidad in paquete_limpio.items()
        if inventario.get(recurso, 0) < cantidad
    )
    if sin_stock:
        return ResultadoValidacion(
            paquete_limpio,
            False,
            "Stock insuficiente",
            sin_stock,
        )

    return ResultadoValidacion(paquete_limpio, True)
