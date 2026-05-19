# PLN Practica 1 - Equipo 10

## Descripcion

Agente comerciante autonomo para Butler.
Alias por defecto `groot`.

## Requisitos

- Python 3.12+
- `uv`
- Ollama activo (`ollama serve`)
- Modelo disponible (`ollama pull qwen3:8b`)

## Configuracion

Variable obligatoria:

```bash
export FDI_PLN__BUTLER_ADDRESS="http://147.96.84.134:7719"
```

Tambien puede usarse `.env`:

```env
FDI_PLN__BUTLER_ADDRESS="http://147.96.84.134:7719"
NOMBRE="groot"
MODELO="qwen3:8b"
MODO_MONOPUESTO=false
```

### Modo Monopuesto

Para testing local con Butler en la misma máquina:

```env
MODO_MONOPUESTO=true
BUTLER_ADDRESS="http://localhost:7719"  # O la dirección local que uses
```

Cuando está habilitado, el agente agregará `?agente=ALIAS` a cada request HTTP, permitiendo que Butler identifique correctamente el agente en un entorno local.

Estado local de correos leidos:
- Por defecto se guarda en `~/.fdi_pln_2610_p1/correos_leidos.json`.
- Se puede cambiar con `FDI_PLN_STATE_DIR`.

## Ejecucion

```bash
uv run fdi-pln-2610-p1
```

## Validacion de formato

```bash
uv format --check
```

## Build de wheel

```bash
uv build
```

Genera un wheel con nombre tipo:
`fdi_pln_2610_p1-1.0-py3-none-any.whl`


## Arquitectura y Decisiones de Diseño

### Análisis Estructurado con JSON como Salida del LLM

**El problema:** Cuando le pides a un LLM que tome decisiones, a menudo devuelve párrafos largos, JSON mal formado o respuestas contradictorias. Es un caos intentar parsear eso en código.

**Lo que hicimos:** Le pusimos una restricción muy ajustada al modelo usando **JSON Schema**. En otras palabras, le decimos: "Respondeme SOLO con este formato, o rechazaré tu respuesta." Así forzamos a Ollama a devolver exactamente esto usando `format=schema_actual` en el llamada a `ollama.chat()`:

```python
{
  "accion": "proponer_trato",  # Una de: proponer_trato, cerrar_trato_y_enviar, rechazar, esperar
  "destinatario": "otro_agente",
  "mensaje_carta": "Te ofrezco 1 oro...",
  "contenido_paquete": {"oro": 1},  # Solo lo que entregamos
  "razonamiento": "Porque necesito..."
}
```

Con esto, `json.loads()` funciona y no causa problemas. El modelo no puede desviarse de este formato.

### Separación de Responsabilidades: `butler.py` vs `agente.py`

**La idea:** No lo metemos todo en un único archivo monolítico. Dividimos en dos responsabilidades bien claras:

- **`butler.py`**: El "recepcionista" del agente. Habla con Butler, maneja correos, persiste datos.
  - Gestión de API: `leer_buzon()`, `enviar_carta()`, `enviar_paquete()`, `borrar_mail()`
  - Persistencia: `cargar_leidos()`, `guardar_leidos()`, `filtrar_no_leidos()`
  - Parámetros HTTP: `_params()` que agrega `?agente=ALIAS` en modo monopuesto
  - Utilidades: `print_color()` para formatos coloridos

- **`agente.py`**: El "cerebro" del negociante. Analiza estado, piensa qué hacer, dialoga con Ollama.
  - Protocolo de negociación con 5 reglas de prioridad
  - System prompt que define el comportamiento
  - Diálogo con Ollama usando JSON Schema (función `generar_schema_dinamico()`)
  - Reportes visuales del estado: `imprimir_inventario()`, `imprimir_buzon()`, `imprimir_decision()`

**Por qué separar?** Porque cambiar cómo se negocia no requiere tocar cómo se comunica. Si en el futuro mejoramos el prompt, editamos solo `agente.py`.

### Diseño del System Prompt

El prompt tiene tres pilares que lo mantienen funcionando:

1. **Lectura clara de correos:** Definimos patrones explícitos que el modelo reconoce:
   - "Te doy X a cambio de Y" → el remitente te da X y quiere Y
   - "Ofrezco X a cambio de Y" → mismo patrón
   - "ACEPTO" o "trato hecho" → aceptaron tu propuesta anterior
   - "Te envié X" → ya mandaron recursos, debes completar tu parte
   
   Sin estos patrones, el modelo confunde quién da qué.

2. **Protocolo de 5 pasos:** Ordenamos las acciones posibles por prioridad:
   - Si te enviaron recursos → cerrar trato inmediatamente
   - Si alguien aceptó tu propuesta → cerrar trato
   - Si hay oferta útil (das sobrante, recibes faltante) → cerrar trato
   - Si no sirve → rechazar y proponer alternativa
   - Si no hay mensajes → proponer trato con oro
   
   Sin orden, el modelo improvisa acciones en secuencia aleatoria.

3. **La regla de oro (repetida):** "contenido_paquete debe incluir SOLO lo que TÚ entregas, nunca lo que esperas recibir." El LLM tiende a confundir roles constantemente, así que la repetimos múltiples veces en el prompt.

## Flujo de Ejecución del Agente

El agente ejecuta un **loop de turnos infinito** con la siguiente secuencia:

1. **Lectura de estado:** Consulta `/info` para obtener inventario, objetivos y buzón
2. **Filtrado de correos nuevos:** Mantiene un set local (`correos_leidos.json`) para evitar procesar duplicados
3. **Cálculo de diferencial:** Identifica recursos faltantes y sobrantes para negociar
4. **Consulta de agentes:** Lista agentes disponibles con `/gente`
5. **Pensamiento:** Envia contexto a Ollama con JSON Schema para obtener decisión
6. **Ejecución de acción:**
   - `esperar`: Nada, continúa al próximo turno
   - `proponer_trato`: Envía carta de negociación
   - `cerrar_trato_y_enviar`: Envia paquete de recursos
   - `rechazar`: Rechaza oferta y propone alternativa
7. **Limpieza:** Marca correo como leído, lo borra del servidor, persiste estado
8. **Pausa:** Espera 3s antes del siguiente turno

**Persistencia:** Los IDs de correos procesados se guardan en `~/.fdi_pln_2610_p1/correos_leidos.json` para sobrevivir a reinicios del agente.

## Desafíos Técnicos y Soluciones

### Problema 1: LLM No Respeta Formato de Salida
**Descripción:** El modelo generaba JSON malformado o incompleto, causando `json.loads()` fallidos.
**Solución:** Implementamos JSON Schema (`format=schema_actual` en Ollama) que **fuerza** al modelo a cumplir una estructura predefinida. El modelo no puede desviarse.

### Problema 2: Confusión de Remitente/Destinatario
**Descripción:** El LLM frecuentemente confundía quién envía y quién recibe en `contenido_paquete`, generando instrucciones para enviar recursos que faltaban.
**Solución:** 
- Incluir explícitamente `PUEDO_DAR` y `NECESITO` en el contexto del prompt
- Repetir la regla: "contenido_paquete debe incluir **solo lo que TU entregas**" múltiples veces
- Definir patrones claros de lectura de correos en el system prompt

### Problema 3: Procesar Correos Duplicados Infinitamente
**Descripción:** Sin persistencia, el agente procesaba el mismo correo en cada turno, causando loop infinito de propuestas, aceptaciones falsas y envíos duplicados.
**Solución:** Implementar sistema de persistencia con `correos_leidos.json`:
- Guardar IDs de correos procesados en disco
- Filtrar con `filtrar_no_leidos()` antes de pasar a Ollama
- Marcar como leído inmediatamente después de procesarlo

### Problema 4: Bloqueo de Envío de Recursos Faltantes
**Descripción:** El modelo podía intentar enviar recursos que eran necesarios (faltantes) para completar el objetivo, saboteando la negociación.
**Solución:** Validación antes de enviar:
```python
if any(clave in faltantes for clave in paquete_limpio):
    # Bloquear envío y notificar al modelo
```
Si intenta enviar faltantes, rechazamos el envío y enviamos un correo explicando el error.

### Problema 5: Stock Insuficiente al Ejecutar Tratos
**Descripción:** El modelo podía prometer recursos que no tenía, generando errores en runtime.
**Solución:** Verificación antes del envío:
```python
if not all(mis_recursos.get(clave, 0) >= cantidad for clave, cantidad in paquete_limpio.items()):
    # Rechazar y avisar al destinatario
```

### Problema 6: Lectura Perfecta del Protocolo de Negociación
**Descripción:** El modelo podía confundir cuándo un correo significaba aceptación, rechazo o contrapropuesta.
**Solución:** Definir patrones explícitos en el system prompt:
- "Te doy X a cambio de Y" → el remitente te da X y quiere Y
- "ACEPTO" o "trato hecho" → aceptaron tu propuesta
- "Te envié X" → ya te han mandado recursos, debes completar tu parte

