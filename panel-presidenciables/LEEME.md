# SIWOL · Panel Presidenciables 2027

Panel de inteligencia política autocontenido. Frontend estático + pipeline PHP que mide vigencia diaria desde fuentes públicas gratuitas (sin API keys).

## Qué incluye

```
panel-presidenciables/
├── index.html                          ← el panel (no requiere build)
├── config.php                          ← token y parámetros (EDITAR ANTES DE SUBIR)
├── updater.php                         ← pipeline de medición diaria
├── LEEME.md
└── data/
    ├── presidenciables_scores.json     ← ejes editoriales (los editás vos)
    ├── vigencia_today.json             ← lo genera updater.php
    └── historico.json                  ← series diarias, lo acumula updater.php
```

**Requisito**: PHP 7.4 o superior (cualquier hosting compartido actual lo cumple).

## Subida por FTP (5 minutos)

1. **Editá `config.php`**: cambiá `SIWOL_TOKEN` por una clave larga propia. Es lo único obligatorio.
2. Subí la carpeta completa a tu hosting (ej: `public_html/panel/`).
3. Verificá permisos de escritura en `data/` (CHMOD 755 en la carpeta y 644 en los .json suele alcanzar; si el updater falla al escribir, probá 775/666).
4. Abrí `https://tudominio.com/panel/` → el panel carga con los ejes editoriales y un aviso amarillo de que falta la primera medición.
5. Disparate la primera medición desde el navegador:
   `https://tudominio.com/panel/updater.php?token=TU_TOKEN`
   Tarda 3 a 4 minutos (GDELT exige 1 request cada 5 segundos). Al final devuelve un JSON resumen con el top 3.
6. Recargá el panel: la sección "Vigencia política hoy" ya muestra datos reales.

## Cron (actualización automática diaria)

En cPanel → Cron Jobs, agregá una corrida diaria (ideal 7:00 AM):

```
0 7 * * * /usr/bin/php /home/TU_USUARIO/public_html/panel/updater.php
```

Por CLI no pide token. Si tu hosting solo permite cron por URL (wget/curl):

```
0 7 * * * wget -qO- "https://tudominio.com/panel/updater.php?token=TU_TOKEN" >/dev/null 2>&1
```

## Cómo funciona la medición (metodología)

**Ejes estructurales** (proyección nacional, poder territorial, huella digital): valores editoriales 0-100 que asignás vos en `presidenciables_scores.json`. Son lectura analítica, no medición automática. Actualizalos cuando cambie el mapa político.

**Vigencia diaria** (la calcula `updater.php`):

| Señal | Fuente | Qué mide |
|---|---|---|
| Atención pública | Wikipedia pageviews (es) | Visitas al artículo de cada figura, último día vs promedio 7 días |
| Cobertura en medios | GDELT 2.0 DOC API | Volumen de cobertura en medios argentinos, últimas 24h vs semana |
| Clima | GDELT timelinetone | Tono promedio de la cobertura, últimas 48h |

El score 0-100 normaliza ambas señales contra el máximo del día (quien más señal tiene marca el 100). El momentum compara las últimas 24h contra la base semanal. `vs ayer` compara contra el score del día anterior guardado en `historico.json`.

**Etiquetado honesto**: el panel siempre presenta estos números como Índice de Señal Digital, nunca como encuesta. La nota de metodología es visible al pie. No la saques: te protege.

## Capa de inteligencia (API de Claude)

Con `SIWOL_ANTHROPIC_KEY` configurada en `config.php`, cada corrida del updater además:

1. Lee titulares reales de las últimas 48h (GDELT) para las 5 figuras con más vigencia.
2. Llama una vez a la API de Claude (`claude-haiku-4-5`, el modelo más económico) con la medición + titulares.
3. Genera `data/insights_today.json`: tema dominante por figura (aparece en las cards de vigencia) más 3 insights y la lectura del día (sección "Lectura estratégica").

Costo aproximado: una llamada Haiku diaria, centavos de dólar al mes. Si la key está vacía o la API falla, el updater lo saltea y el panel oculta la sección sin romperse. El análisis queda marcado en el panel como generado por IA.

**Seguridad de la key**: vive en `config.php`, que el servidor ejecuta y nunca sirve como texto. No subas ese archivo a repos públicos ni lo compartas. Si se filtra, rotala en console.anthropic.com → API Keys.

## Mantenimiento

- **Agregar o sacar una figura**: editá `perfiles` en `presidenciables_scores.json`. Campos clave: `wiki` (nombre EXACTO del artículo en es.wikipedia.org, con guiones bajos) y `gdelt` (query de búsqueda, entre comillas para frase exacta). El resto es editorial.
- **Verificar un nombre de artículo wiki**: abrí `https://es.wikipedia.org/wiki/NOMBRE` y copiá el título final de la URL (cuidado con desambiguaciones: el gobernador de Chubut es `Ignacio_Agustín_Torres`, el de Entre Ríos es `Rogelio_Frigerio_(nieto)`).
- **Probar sin red**: `updater.php?token=TU_TOKEN&test=1` genera datos simulados al instante para verificar que la escritura de archivos funciona. Después corré la medición real.
- **Si una figura aparece "sin señal"**: casi siempre es el nombre del artículo wiki mal escrito o una query GDELT demasiado restrictiva.

## Roadmap sugerido

- Sumar YouTube Data API (gratis con key) como tercera señal de huella digital.
- Gráfico de evolución por figura usando `historico.json` (los datos ya se acumulan solos).
- Integrarlo a ip.siwol.com.ar como módulo de informes.
