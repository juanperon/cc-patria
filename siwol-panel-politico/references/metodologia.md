# Metodología — Índice de Señal Digital

Este documento define cómo convertir señales públicas reales en los indicadores del dashboard. La regla central: **todo número es una estimación derivada de señales públicas, no una encuesta**. Etiquetarlo siempre así.

## Por qué importa
Es tentador presentar los números con lenguaje de medición dura ("imagen positiva 62%", "millones de casos"). Como esta skill usa búsqueda web real (no un panel propio ni una muestra estadística), presentar los números como encuesta sería falso y riesgoso. La solución honesta: encuadrarlos como **Índice de Señal Digital**, con metodología visible. Es defendible, verificable y sigue siendo visualmente potente.

## Los indicadores (escala 0–100)

### 1. Señal digital
Mide presencia y alcance en la conversación pública rastreable.
- Volumen de menciones y cobertura en el período (último mes).
- Cantidad y peso de los medios que lo cubren.
- Persistencia (¿aparece todos los días o fue un pico aislado?).

Guía de bandas:
- **80–100** Muy fuerte: presencia dominante y sostenida.
- **60–80** Competitivo: presencia regular, varios medios.
- **40–60** Débil: apariciones esporádicas.
- **<40** Marginal: casi sin huella digital.

### 2. Sentimiento
Mide el clima emocional de la conversación (no si es famoso, sino si lo nombran bien o mal).
- Balance entre cobertura/menciones positivas y negativas en las fuentes leídas.
- Tono de los titulares y de la conversación social rastreable.

Guía de bandas:
- **70–100** Positivo.
- **50–70** Mixto positivo.
- **30–50** Polarizado.
- **<30** Negativo.

### 3. Tendencia
Dirección del corto plazo. Se expresa con signo y magnitud (ej. `+4.3`, `-2.1`, `0.0`).
- Compará la intensidad/tono de las últimas semanas contra las previas.
- Verde (+) crecimiento, Rojo (-) caída, Gris (~0) estable.
- Rango típico: -10 a +10. No exagerar.

## Cómo asignar un número (procedimiento)
1. Leé las fuentes reunidas con WebSearch.
2. Para Señal: contá aproximadamente cuántos medios distintos y con qué frecuencia. Ubicá en una banda.
3. Para Sentimiento: clasificá mentalmente cada fuente como +, neutro o -. El balance ubica la banda.
4. Para Tendencia: ¿el sujeto viene ganando o perdiendo aire mediático/tono favorable? Asigná delta.
5. Anotá 1 frase de justificación por indicador. Esa justificación alimenta la lectura ejecutiva y permite defender el número.

No inventes precisión. Un "62" honesto es mejor que un "62.7" que finge exactitud que no existe.

## Modo TEMA / ENCUESTA
Para un tema o medida, en lugar de un perfil:
- **Distribución de postura estimada**: a favor / en contra / indiferente, en %. Estos % son una **lectura estimada de la conversación pública**, no un sondeo. Etiquetar: "Distribución estimada de postura (señal digital)".
- **Temperatura del tema**: cuán encendido está (volumen + polarización).
- **Segmentos**: si las fuentes lo permiten, qué grupos reaccionan distinto (ej. por provincia, por edad si hay señal). Si no hay señal real, no inventar segmentos; marcá "sin señal suficiente".

## Modo COMPARADOR
Mismos tres indicadores para cada figura, calculados igual. Agregar:
- **Ganador por dimensión**: quién puntúa más alto en cada eje.
- **Brecha**: diferencia numérica en cada eje.
- **Lectura cruzada**: 2-3 frases sobre la dinámica entre ambos.

## Nota de metodología obligatoria (va al pie del dashboard)
Texto sugerido:
> Los indicadores de este panel son un Índice de Señal Digital: estimaciones derivadas de menciones públicas, cobertura de medios y conversación rastreable en la web durante el período indicado. No constituyen una encuesta de opinión con muestra representativa ni miden intención de voto. Fuentes consultadas al pie.

## Encuadre del proyecto
Este proyecto tiene orientación (crítica a la gestión Milei basada en resultados, posicionamiento de Kicillof como alternativa). La **lectura ejecutiva y la selección de ángulo** pueden servir a ese objetivo, pero los **indicadores base se calculan sobre señal real** y no se falsean. Datos honestos, narrativa estratégica.