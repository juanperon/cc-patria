# CC PATRIA - Setup de GitHub Actions

Este documento explica cómo configurar la automatización mensual de los scripts `load_*.py` usando GitHub Actions.

---

## Qué hace el workflow

El archivo `.github/workflows/cc-patria-cron.yml` ejecuta los 8 scripts de carga de datos en orden, el primer día de cada mes a las 00:00 UTC. Si un script falla, el workflow continúa con el siguiente y al final abre un issue automático detallando qué falló.

Scripts que se ejecutan, en orden:
1. `load_dine_data.py --todos`
2. `load_meta_ads.py --todos`
3. `load_google_trends.py --todos`
4. `load_presupuesto_abierto.py --todos`
5. `load_mapa_inversiones.py --todos`
6. `load_publicidad_oficial.py --todos`
7. `load_educacion_salud.py --todos`
8. `load_justicia_seguridad.py --todos`

---

## Paso 1: Crear el repositorio en GitHub

1. Ir a https://github.com/new
2. Nombre sugerido: `cc-patria` (o `persuasion-politica-argentina-2026`)
3. Visibilidad: **Private** (recomendado, los scripts tienen credenciales)
4. No inicializar con README (ya tenés archivos locales)
5. Crear el repositorio

---

## Paso 2: Subir los archivos al repositorio

Desde la carpeta del proyecto, ejecutar en terminal:

```bash
cd "Persuasión Política Argentina 2026"
git init
git add .
git commit -m "Initial commit - CC PATRIA scripts"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/cc-patria.git
git push -u origin main
```

Verificar que el archivo `.github/workflows/cc-patria-cron.yml` quedó incluido en el commit.

**Importante:** agregar `.env` al `.gitignore` antes del primer commit:
```bash
echo ".env" >> .gitignore
```

---

## Paso 3: Agregar los Secrets de Supabase

Los secrets son variables cifradas que GitHub inyecta en el workflow. Nunca quedan expuestos en los logs.

1. Ir al repositorio en GitHub
2. Entrar a **Settings > Secrets and variables > Actions**
3. Hacer clic en **New repository secret** y agregar:

| Nombre | Valor |
|--------|-------|
| `SUPABASE_URL` | `https://tu-proyecto.supabase.co` |
| `SUPABASE_ANON_KEY` | `eyJ...` (la anon key de tu proyecto) |

Los valores los encontrás en: Supabase > tu proyecto > Settings > API.

---

## Paso 4: Trigger manual

Para ejecutar el workflow en cualquier momento sin esperar al cron:

1. Ir al repositorio en GitHub
2. Entrar a la pestaña **Actions**
3. En el panel izquierdo, hacer clic en **CC PATRIA - Actualización de datos**
4. Hacer clic en **Run workflow** (botón azul a la derecha)
5. Opciones disponibles:
   - **Forzar recarga completa**: pasa el flag `--force` a todos los scripts
   - **Activar modo semanal**: útil antes de elecciones (por ahora mismo comportamiento, se puede customizar)
6. Hacer clic en **Run workflow**

---

## Paso 5: Verificar que funcionó

Después de ejecutar (manual o automático):

1. Ir a **Actions** en el repositorio
2. Hacer clic en el run más reciente (aparece con fecha y hora)
3. Ver el resumen en la pestaña **Summary**: tabla con el estado de cada script
4. Para ver los logs detallados de un script específico, hacer clic en el job `Actualizar datos CC PATRIA` y expandir el step correspondiente

Si algo falló, GitHub abre un issue automáticamente con el detalle de qué scripts fallaron y un link al run.

---

## Ajustar el cronograma

El cron está definido en `.github/workflows/cc-patria-cron.yml`, línea:

```yaml
- cron: "0 0 1 * *"
```

Formato: `minuto hora día-del-mes mes día-de-la-semana`

Ejemplos útiles:

| Cron | Cuándo |
|------|--------|
| `0 0 1 * *` | Primer día de cada mes, 00:00 UTC |
| `0 3 * * 1` | Todos los lunes a las 03:00 UTC (00:00 Argentina) |
| `0 3 1,15 * *` | Día 1 y 15 de cada mes, 03:00 UTC |
| `0 3 * * 1,4` | Lunes y jueves (modo semanal pre-elecciones) |

Para cambiar el cronograma: editar el archivo, commitear y pushear. GitHub lo activa automáticamente.

**Nota sobre UTC vs Argentina:** Argentina (ART) es UTC-3. Para que el cron corra a medianoche argentina, usar hora UTC 03:00.

---

## Logs públicos vs privados

- Si el repositorio es **privado**: los logs de Actions solo los ve quien tenga acceso al repo.
- Si el repositorio es **público**: los logs de Actions son visibles para cualquiera, pero los valores de los Secrets nunca aparecen en los logs (GitHub los enmascara automáticamente).

Recomendación: mantener el repo privado durante el desarrollo. Si en algún momento lo hacés público, revisar que los logs no impriman datos sensibles.

---

## Modo semanal antes de elecciones

Para activar ejecuciones semanales antes de las elecciones de octubre 2026, agregar una segunda entrada al cron:

```yaml
on:
  schedule:
    - cron: "0 3 1 * *"    # mensual
    - cron: "0 3 * * 1"    # semanal (lunes) - activar en agosto/septiembre
```

También podés crear un workflow separado (`cc-patria-semanal.yml`) con el subconjunto de scripts más relevantes para monitoreo frecuente.
