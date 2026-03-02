# PLN Practica 2 - Equipo 10

## Descripción

*Art Attack con el sonido.*

### Objetivo

*Partir de una serie de frases objetivo y sintetizar otras frases a partir de fragmentos de audio de las originales.*

### *Frases usadas*

#### Español (ES)
**Frase original:**
`El veloz murciélago hindú comía feliz cardillo y kiwi. La cigüeña tocaba el saxofón detrás del palenque de paja.`

**Frase objetivo:**
`Un jugoso zumo de piña y kiwi bien frío es exquisito y no lleva alcohol.`

#### Inglés (EN)
**Frase original:**
`The beige hue on the waters of the lodge impressed all, including the French queen. Before she heard that symphony again, just as young Arthur wanted.`

**Frase objetivo:**
`Jim quickly realized that the beautiful gowns are expensive.`

#### Francés (FR)
**Frase original:**
`Pour te ce vieux whisky à bouche blond qui fonce sur son il intérieur.`

**Frase objetivo:**
`monsieur Jack vous dactylographiez bien mieux que votre ami Wolf.`

## Estructura de la práctica
El proyecto contiene dos carpetas:
- `originales`: directorio que contiene las frases originales.
- `sinteticos`: directorio que contiene las frases sintéticas, reconstruidas a partir de los sonidos extraidos de las frases originales.

## Comentarios sobre la entrega

Se han codificado 6 frases:
 - *Álvaro* ha codificado **3 frases: español, inglés y francés.**
 - *Daniel* ha codificado **2 frases: español e inglés.**

Luego, hemos hecho una comparativa de los resultados de las frases en español e inglés.

Como hemos visto que las frases en español eran las dos relativamente comprensibles a nuestro parecer, **hemos decidido únicamente combinar las dos frases sintéticas de inglés en una nueva combinada.**

A continuación, como cada uno hemos seguido una lógica independiente para sintetizar las nuevas frases, vamos a intentar explicar nuestros procesos y razonamientos para llegar a las frases sintéticas.

### Decisiones de diseño

#### ÁLVARO

##### Español (ES)
Frase original:
`El veloz murciélago hindú comía feliz cardillo y kiwi. La cigüeña tocaba el saxofón detrás del palenque de paja.`

Frase objetivo:
`Un jugoso zumo de piña y kiwi bien frío es exquisito y no lleva alcohol.`

Implementación y optimizaciones:
- En `de`, se usa solo el sonido `d` (sin `e`).
- `piña` sale completa con el material disponible.
- Se aprovecha `y kiwi` casi directo.
- Se toma `i` y `y` como el mismo sonido.
- En `exquisito`, la `x` se resuelve como sonido `s` (pronunciación canaria).
- En `alcohol`, se omiten la `h` y la segunda `o` para ajustarlo a la pronunciación usada.

Reconstrucción aproximada usada:
`un jugoso zumo d piña y kiwi bien frío es esquisito y no lleva alcol`

##### Inglés (EN)
Frase original:
`The beige hue on the waters of the lodge impressed all, including the French queen. Before she heard that symphony again, just as young Arthur wanted.`

Frase objetivo:
`Jim quickly realized that the beautiful gowns are expensive.`

Implementación y optimizaciones:
- `Jim`: se mantiene igual.
- `quickly`: se compone con los sonidos disponibles (equivalencias tipo `k/ck`, `l`, `y`).
- `realized`: se ajusta a pronunciación; la `e` se omite y la `r` se reduce por poca presencia sonora.
- `that` y `the`: se usan casi directos.
- `beautiful`: se adapta con equivalencias de sonido (`i` y `y` como mismo sonido, uso de `ph` para cubrir faltantes).
- `gowns`: se simplifica a algo cercano a `gons` (frente a la escritura `g-o-u-w-n-s`).
- `are`: se reduce a `ar`.
- `expensive`: se adapta por sonido con combinación aproximada tipo `e-sph-e-n-s-y-ph`.

Reconstrucción aproximada usada:
`jim quikly ialysd that the byutyphl gons ar esphensyph`

##### Francés (FR)
Frase original:
`Pour te ce vieux whisky à bouche blond qui fonce sur son il intérieur.`

Frase objetivo:
`monsieur Jack vous dactylographiez bien mieux que votre ami Wolf.`

Implementación y optimizaciones:
- `monsieur Jack vous` se compone de forma aproximada como `MOSIUGJACKVU`.
- En `vous`, se usa forma reducida (`vu`).
- `bien` se aproxima como `bia`.
- `mieux` se aproxima como `miu`.
- `dactylographiez` se aproxima como `dactilografie`.
- Para `que`, se usa equivalencia `ck` como apoyo del sonido de `q`.
- `votre` se deja como `votr`.
- `Wolf` se aproxima como `vos`, omitiendo `l` por ajuste de pronunciación.

Reconstrucción aproximada usada:
`MOSIUGJACKVU TAPE BIA MIU CKE VOTR VOS`

##### Proceso seguido
1. Decir en voz alta la frase objetivo para identificar cómo suena de verdad.
2. Separar la frase en sonidos útiles (no solo en letras escritas).
3. Buscar en la frase original y en los audios qué piezas podían reutilizarse.
4. Montar una primera versión reconstruida.
5. Escuchar, comparar y ajustar con pequeñas optimizaciones.

##### Problemas encontrados
- En español hubo pocos problemas, porque casi todo lo escrito se pronuncia. Los ajustes fueron puntuales (`de` -> `d`, `x` -> `s`, y simplificación de `alcohol`).
- En inglés hubo más diferencias entre escritura y sonido. Palabras como `realized` o `expensive` obligaron a adaptar bastante la reconstrucción.
- En francés fue donde más diferencia hubo entre lo escrito y lo que se oye. Fue el idioma más difícil para alinear ortografía y pronunciación.

##### Entrenamiento y conclusiones
- Se hizo práctica de escucha y repetición para decidir qué sonidos eran realmente necesarios.
- Se entrenó la detección de equivalencias fonéticas entre letras (`i/y`, `q/ck`, `v/ph` según el caso).
- Conclusión general: el español fue el más directo, el inglés exigió adaptación constante y el francés fue el más complejo por su distancia entre escritura y pronunciación.
- En francés, una explicación simple es que la escritura conservó formas antiguas mientras la pronunciación fue cambiando con el tiempo, por eso hoy hay más letras mudas y más diferencias.

#### DANIEL

##### Español (ES)
Implementación y optimizaciones:
- Se trabajó únicamente con el audio original en español (sin reutilizar material de otros idiomas).
- Se extrajeron fragmentos de silencio del audio original para generar pausas artificiales (entre palabras y en comas).
- Prioridad de ensamblaje (de mayor a menor granularidad):
  1) palabra o subpalabra ya presente en la frase original,  
  2) sílabas coincidentes,  
  3) letras individuales cuando no había alternativa.
- Ejemplos de reutilización por subpalabra:
  - `to` de exquisi`to` se tomó del `to` de `to`caba.
  - `kiwi` se reutilizó directo (corte y pegado) al coincidir la palabra completa.
- Al extraer letras individuales aparecieron problemas de duración y coarticulación (por el habla/acentuación):
  - La `z` quedó muy unida a la `c` en *cardillo*, con muy poco margen de separación.
  - En *tocaba el* las palabras salieron encadenadas y la `a` se mezcló con la `e`, dificultando aislarla.
- Para minimizar estos problemas, se priorizaron posiciones “más limpias” dentro de palabras (zonas intermedias) donde los sonidos se perciben mejor y no están tan difuminados por transiciones.
- Se tuvo en cuenta que en español el mismo grafema puede sonar diferente según contexto y acentuación; por ejemplo:
  - La `u` de *hindú* vs. la `ü`/`u` de *cigüeña* (calidades claramente distintas).
  - Diferencias de `a` según posición/sílaba (p. ej., p`a`ja vs. paj`a`), evitando tratar una única extracción como “definitiva”.

##### Inglés (EN)
Frase original:
`The beige hue on the waters of the lodge impressed all, including the French queen. Before she heard that symphony again, just as young Arthur wanted.`

Frase objetivo:
`Jim quickly realized that the beautiful gowns are expensive.`

Implementación y optimizaciones:
- Se reutilizaron muchas letras ya segmentadas en español cuando el sonido era compatible o suficientemente parecido.
- Ajuste clave: aunque “la letra sea la misma”, en inglés puede requerir un sonido equivalente distinto; se eligieron sustituciones fonéticas prácticas en lugar de forzar coincidencia ortográfica.
- Ejemplo de equivalencia usada:
  - En expensi`ve`, se usó una `f` de **f**río (ES) porque el resultado sonaba mejor que intentar aproximarlo solo con material de inglés tipo `/ve/`.
- Para sonidos no disponibles en español, se recurrió al propio audio en inglés:
  - `g` (para *gowns*) se obtuvo de segmentos como *including/again*.
  - `j` (para *Jim*) se obtuvo del propio inglés, ya que en español no aparece ese mismo ataque consonántico (más allá de aproximaciones tipo `y`).
- También se reutilizó un fonema de francés cuando faltaba en inglés/español:
  - La `t` necesaria para beau`t`iful se tomó de por`t`ez (FR).

Origen de segmentos (por palabra):
- `Jim`
  - `j` (EN): de *Jim* (audio inglés).
  - `i` (ES): de material segmentado en español.
  - `m` (ES): de material segmentado en español.

- `quickly`
  - `qui` (EN): de `que`en.
  - `cl` (EN): de in`cl`uding.
  - `i` (ES): de material segmentado en español.

- `realized`
  - `r` (EN): de `r`ealized (audio inglés).
  - `i` (ES): de material segmentado en español.
  - `all` (EN): se usó el bloque `all` completo en lugar de `a`+`l` por mejor resultado auditivo.
  - `i` (ES): de material segmentado en español.
  - `s` (ES): de material segmentado en español.
  - Nota: no se añadió el sonido final tipo `t` que a veces aparece en ciertas realizaciones, porque en algunos acentos se debilita u omite y no aportaba claridad.

- `that`
  - `that` (EN): tomado directamente de la frase original en inglés.

- `the`
  - `the` (EN): tomado directamente de la frase original en inglés.

- `beautiful`
  - `/ve/` (EN): de `bei`ge (para aproximar el ataque sonoro).
  - `/u/` (ES): versión 2 de `u` (de tu set español).
  - `t` (FR): de por`t`ez.
  - `i` (ES): de tu set español.
  - `f` (ES): de **f**río (set español).
  - `all` (EN): bloque `all` para cerrar con mejor continuidad.

- `gowns`
  - `g` (EN): de a`g`ain (audio inglés) o de in`g`cluding (según el corte que mejor encaje).
  - `o` (ES): set español.
  - `u` (ES): set español.
  - `n` (ES): set español.
  - `s` (ES): set español.

- `are`
  - `are` (EN): de `Ar`thur (audio inglés).

- `expensive`
  - `e` (ES): set español.
  - `x` (ES): de sa`x`ofón (para el sonido /s/ o aproximación fricativa).
  - `p` (ES): set español.
  - `e` (ES): set español.
  - `n` (ES): set español.
  - `si` (EN): de `sy`mphony (para la secuencia /sɪ/ aproximada).
  - `f` (ES): de **f**río. Nota: se probó aproximar con `/ve/` de *beige*, pero la `f` española daba un cierre más convincente.
 

##### Influencia del acento en el resultado (ES)

Al comparar las frases en español, tuvimos en cuenta que **Álvaro tiene acento canario** y **Daniel un acento peninsular más neutro**. Esto influye en la síntesis porque no trabajamos con “letras”, sino con **trozos de audio** sacados de la frase original.

Observaciones (explicado de forma simple):
- En el **acento canario**, un mismo sonido puede salir **distinto según la palabra** y según dónde esté dentro de la palabra. Es decir, puede que tengas “la letra” que necesitas, pero justo en esa palabra **no suena igual** o **no está tan marcada**, y luego en otra palabra sí suena mejor.
- Eso hace que, al recortar, muchas veces el trozo que necesitas esté **menos claro** (más corto, más suave o mezclado con el sonido de al lado), y al pegarlo en la frase sintética **se nota más**.
- En un acento **más neutro**, los sonidos suelen ser **más parecidos** entre palabras, así que es más fácil encontrar un recorte que funcione “bien” en varios sitios.

Conclusión:
- En nuestro caso, la frase en español se pudo montar **mejor** con material del acento peninsular más neutro.
- Con el material canario hubo más casos en los que el sonido que buscábamos estaba, pero **no en la forma más útil** (dependía mucho de la palabra concreta), y eso empeoró un poco el resultado final.
