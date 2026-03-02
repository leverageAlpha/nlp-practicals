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




A continuación voy a explicar el proceso que yo he seguido para constuir mis frases sintéticas, mediante Praat.


Lo primero que hice fue ponerme con la frase en español así que a diferencia de la frase en inglés, aquí he trabajado únicamente con la frase original en español.

En primer lugar, extraje unos silencios del audio original para poder así generar pausas en la frase sintética, que simulan el tiempo que se tarda entre palabra y palabra, o comas.

Luego, el proceso que he seguido ha sido el de intentar analizar si existe una palabra o subpalabra que contenga algo que quiero sintetizar.

El ejemplo más claro el **to** de exquisi**to** viene del **to** de **to**caba.
O un caso más extremo que se da en muy pocas ocasiones, si la palabra completa coincide pues la corto y pego tal cual como es el caso de **kiwi**.

En el caso de que nada de esto se cumpla, procedo al siguiente nivel de detalle que es **extraer la letra individualmente**. Esto, lo he tenido que hacer para muchas letras del abecedario porque la frase sintética cuenta con muchas combinaciones posibles de letras diferentes y no siempre te encuentras con una sílaba idéntica en otro lugar.

Al extraer la letra indiviudalmente me he encontrado problemas porque hay letras que aunque en un español perfecto se pronunciarían, con mi forma de hablar (aunque es un acento relativamente céntrico creo yo), no duran mucho.

Un caso de esto puede ser la **z** , que la junto mucho con la **c** de *cardillo*, dejando muy poco tiempo entre ambas y casi mezclándoe. O por ejemplo, en *tocaba el*, digo las palabras de seguido sin el hueco que se le presupone y dificulta mucho la extracción de la **a**, al mezclarse con la **e** durante un tiempo.

Por ello, he intentado acudir a las partes intermedias de las frases donde las letras se suelen pronunciar mejor, sin difuminarse.

También, he tenido en cuenta que por la acentuación del español algunas letras en diferentes posiciones suenan diferentes y no se puede considerar que una versión sea la definitiva. Como la **u** de *hindú* y *cigüeña*, que no tienen nada que ver, o la **a** de p**a**ja que es diferente a la de paj**a**.


##### Inglés (EN)

En cuanto al inglés, mi procedimiento ha variado un poco. A estas alturas ya tenía codificadas muchas letras en español, cuyos sonidos son iguales a otros sonidos en inglés.

Simplemente, la diferencia es que las mismas letras en español se pueden pronunciar de manera diferente en inglés. Sólo hay que leer la frase e identificar que letra en español podría ir en ese lugar. Por ejemplo, en expensi**ve**, no me he complicado la vida y he puesto una **f** de **f**rio y ha cumplido muy bien su papel.

Para los sonidos que no tenía, los he podido encontrar en la propia frase en inglés como la **g** de **g**owns que no se encuentra en el español (he usado la g de including), o la **j** de **J**im que no se encuentra en español más que en la letra **y**.

Además, he tenido que acudir a la letra t de por**t**ez del francés para la **t** de beau**t**iful.

A continuación, voy a poner de qqué lugar he extraído los sonidos para sintetizar cada palabra de la frase en ingles.



---jim---

inglés letra j
español letra i
español letra m

---quickly---

inglés qui de queen

inglés cl de including

español letra i

---realized---

inglés letra r proveniente de realized
español letra i
Aquí me he permitido un lujo porque he usado all de la frase en inglés en lugar de una a + l pero es que quedaba mejor.
español letra i
español letra s

No he usado nada de **t** al final que es lo que se suele pronunciar porque en algunos acentos se obvia.

---that---

inglés /that/ de la propia frase

---the---

inglés /the/ de la propia frase

---beautiful---

inglés /ve/ de veige
español letra /U/ v2
Fr letra /t/
español letra /i/
español letra /f/
inglés /all/


---gowns---

inglés letra g proveniente de again
español letra o
español letra u
español letra n
español letra s

---are---

/are/ de arthur

---expensive---

español letra e
español letra x de saxofon

español letra p

español letra e

español letra n

inglés si de symphony

español letra f. Usando  /ve/ de beige no se alcanza lo mismo que la f. Al final /ve/ se pronuncia como f.
