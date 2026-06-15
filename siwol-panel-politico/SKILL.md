---
name: siwol-panel-politico
description: Genera dashboards de inteligencia política en formato HTML autocontenido, estética oscura (fondo #000814, acento cian/verde neón), con índices de señal digital derivados de búsqueda web real. Cada informe se firma como "Informe realizado por Juan Domingo Perón · siwol.com.ar". Usá esta skill SIEMPRE que Juan pida analizar, medir, monitorear o visualizar la imagen pública de un candidato, político, funcionario o figura; cuando quiera una "encuesta", "termómetro", "pulso", "ranking", "índice de imagen", "sentimiento" o "lectura" de opinión sobre un tema o medida; o cuando pida comparar dos o más figuras políticas en los mismos indicadores. También activala con frases como "armame el panel de X", "quiero el informe de X", "cómo está la imagen de X", "compará a X con Y", "qué dice la gente de tal medida". Produce un artefacto HTML interactivo con scorecards, gráficos, lectura ejecutiva y, si aplica, mapa o comparador. Tres modos: FIGURA (perfil individual), COMPARADOR (dos o más figuras enfrentadas) y TEMA/ENCUESTA (lectura de opinión sobre un tema o medida). Los indicadores se etiquetan SIEMPRE como índice de señal digital, nunca como encuesta con muestra estadística.
---

# SIWOL · Panel de Inteligencia Política

Skill para generar dashboards de inteligencia política argentina como artefactos HTML autocontenidos. Cada dashboard convierte señales públicas reales (noticias, menciones, conversación social rastreable vía web) en índices visualizados con estética de centro de inteligencia. Todo informe se firma como **"Informe realizado por Juan Domingo Perón · siwol.com.ar"** (sin mencionar ninguna otra plataforma ni fuente de inspiración).

## Regla de oro: honestidad del dato

Los números NO son una encuesta con muestra representativa. Son un **Índice de Señal Digital**: una estimación construida a partir de menciones públicas, cobertura de medios y conversación rastreable en la web. SIEMPRE etiquetar así. Nunca escribir "imagen positiva 62%" como si fuera intención de voto medida. Escribir "Índice de sentimiento digital: 62/100". Cada dashboard lleva una nota de metodología visible al pie. Esto protege a Juan y a SIWOL de acusaciones de inventar encuestas.

Ver `references/metodologia.md` para cómo derivar cada indicador.

## Regla de marca y firma (OBLIGATORIA)

Cada informe que produce esta skill es **producción propia de Juan/SIWOL**. NUNCA mencionar Datacivis, Probability, data-probability ni ninguna otra plataforma externa, ni en el HTML, ni en el chat, ni en los nombres de archivo. La estética y el sistema son ahora de SIWOL. El pie de cada dashboard dice exactamente:

> Informe realizado por **Juan Domingo Perón** · siwol.com.ar

El kicker superior usa "Informe SIWOL · [mes año] · [modo]". Si alguna fuente de datos es de terceros (encuestas, INDEC), se cita como fuente externa al pie, pero el informe en sí es de SIWOL.

## Cuándo activar

- Pedidos sobre imagen/percepción de un candidato, político o funcionario.
- Pedidos de "encuesta", "pulso", "termómetro", "ranking", "sentimiento", "índice" político.
- Comparar dos o más figuras políticas.
- Lectura de opinión sobre un tema, medida o anuncio.
- Frases tipo "armame el panel de…", "informe de…", "cómo está X".

No activar para: redacción de tweets de persuasión (eso lo cubren las instrucciones del proyecto directamente), copys sueltos, o respuestas conversacionales breves.

## Los tres modos

1. **FIGURA** — Perfil individual de un político. Scorecards (Señal, Sentimiento, Tendencia), lectura ejecutiva de narrativa/riesgo/tensión, temas dominantes, gráfico de evolución, riesgos reputacionales.
2. **COMPARADOR** — Dos o más figuras enfrentadas en los mismos ejes. Tabla comparativa, gráfico de barras paralelas, quién gana en cada dimensión, lectura cruzada.
3. **TEMA / ENCUESTA** — Lectura de opinión sobre un tema o medida ("¿cómo se recibe el ajuste de X?"). Distribución por postura (a favor / en contra / indiferente estimada), segmentos, temas asociados, escenarios.

Si Juan no especifica el modo, inferilo del pedido. Si es ambiguo, preguntá con una sola pregunta.

## Flujo de trabajo

### Paso 1 — Definir sujeto y modo
Identificá: ¿quién o qué se analiza? ¿qué modo? ¿hay URLs provistas? **Si Juan provee URLs, verificá los datos exclusivamente desde esas URLs, nunca asumas por nombre similar** (regla del proyecto SIWOL).

### Paso 2 — Investigación web real (OBLIGATORIO)
Usá WebSearch para reunir señales reales del sujeto. Buscá, como mínimo:
- Nombre del sujeto + "noticias" (cobertura reciente, último mes).
- Nombre + "encuesta" / "imagen" (si existen mediciones públicas reales, citarlas como referencia externa, no como dato propio).
- Nombre + tema caliente del momento (para narrativa y tensión).
- Para TEMA: el tema + "reacciones" / "polémica" / "apoyo".

Registrá las fuentes con URL. El dashboard cita las fuentes al pie. Convertí fechas relativas a absolutas.

### Paso 3 — Derivar los índices
Seguí `references/metodologia.md`. En resumen, para cada indicador (0–100):
- **Señal digital**: volumen y alcance de menciones/cobertura. Mucha cobertura sostenida = alto.
- **Sentimiento**: balance del tono de la conversación (positivo vs negativo en las fuentes leídas).
- **Tendencia**: dirección del corto plazo (sube / baja / estable), con signo y magnitud.

Documentá mentalmente por qué cada número, para poder justificarlo. No inventes precisión falsa (evitá decimales que sugieran exactitud, salvo en Tendencia que sí usa un delta tipo +4.3).

### Paso 4 — Redactar la lectura ejecutiva
En español argentino con voseo, profesional, sin sonar a IA genérica. Bloques: Narrativa dominante, Nivel de riesgo (LOW/MEDIUM/HIGH), Tensión (foco del conflicto), Resumen narrativo (2-3 frases), Acción sugerida. Para el contexto del proyecto (crítica a Milei / posicionamiento Kicillof), la lectura puede orientarse estratégicamente pero los datos base se mantienen reales.

### Paso 5 — Generar el artefacto HTML
Tomá `assets/template.html`, reemplazá los marcadores `{{...}}` y el bloque de datos JSON embebido. Guardá el HTML en la carpeta del proyecto. NO dejes marcadores sin reemplazar.

### Paso 6 — Entregar
Presentá el archivo con present