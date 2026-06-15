# 05 · Dashboard · Arquitectura y Ejecución

**Estado:** Guía de construcción para Semana 4 (Días 22–28)
**Objetivo:** Demo funcional con datos reales en pantalla el Día 28
**Stack:** Next.js 14 + Supabase + Vercel + Tailwind + Recharts + Leaflet
**Dominio:** `ip.siwol.com.ar`

---

## Índice

1. Arquitectura completa del dashboard
2. Stack frontend: librerías y por qué
3. MCPs vs funciones serverless
4. Flujo diario de datos y monitoreo
5. Los 5 módulos en detalle (SQL + transformación + visual)
6. Cómo hacer que sea vendible en la demo (Día 28)
7. Infraestructura de despliegue
8. Monitoreo y alertas
9. Plan de ejecución frontend día a día (Días 22–28)
10. Handoff al cliente

---

## 1. Arquitectura completa del dashboard

```
[Fuentes externas]          [Crons en Supabase Edge / Vercel Cron]
  DINE (censo)       ──>   cron_dine (domingo)
  Meta Ads API       ──>   cron_meta (cada 6h)
  Google Trends      ──>   cron_trends (diario)
  datos.gob.ar       ──>   cron_gobار (semanal)
                              │
                              ▼
                    [Tablas crudas en Supabase]
                    raw_dine / raw_meta / raw_trends / raw_gob
                              │
                              ▼  cron_agregador (diario a las 23:00)
                    [Tabla agregada]
                    signal_territorial
                    (una fila por candidato/zona/día)
                              │
                    [Supabase Realtime / REST API]
                              │
                              ▼
                    [Next.js dashboard en ip.siwol.com.ar]
                    ┌─────────────────────────────────────┐
                    │  Sala de Situación  │  Poder Digital │
                    │  Mapa Electoral     │  Clima Social  │
                    │           Timeline                   │
                    └─────────────────────────────────────┘
                              │
                    [Cliente político en el browser]
```

**Flujo de datos paso a paso:**

1. Crons depositan datos en tablas `raw_*` sin procesar (JSON crudo de las APIs).
2. El agregador convierte los crudos en filas normalizadas en `signal_territorial`.
3. El dashboard hace queries directas a `signal_territorial` vía Supabase JS client.
4. Supabase Realtime notifica al browser cuando llegan filas nuevas, sin polling.

---

## 2. Stack frontend: librerías y por qué

### Framework: Next.js 14 (App Router)

- Un solo repo para frontend + API routes (los crons corren como `/api/crons/*`).
- Deploy en Vercel en 2 minutos, HTTPS automático, dominio custom sin configuración.
- Server Components para las queries iniciales (SSR), Client Components para los gráficos interactivos.

### Gráficos: Recharts (no Chart.js, no D3)

Chart.js no está pensado para React y requiere refs manuales. D3 es demasiado para lo que necesita este dashboard. Recharts es declarativo, funciona igual que cualquier componente React, tiene LineChart / BarChart / RadarChart listo sin wrapper.

```bash
npm install recharts
```

Componentes que vas a usar:
- `<LineChart>`: timeline de señal y sentimiento
- `<BarChart>`: ranking de candidatos en Poder Digital
- `<RadarChart>`: clima emocional (esperanza/enojo/miedo/etc.)
- `<AreaChart>`: evolución de alcance en el tiempo

### Mapas: Leaflet + react-leaflet

Mapbox requiere API key paga y es overkill. Leaflet es open source, funciona con tiles de OpenStreetMap, y `react-leaflet` lo integra en React sin dolor. Para los polígonos de departamentos de Córdoba, usás un GeoJSON público (ver Sección 5, módulo Mapa Electoral).

```bash
npm install leaflet react-leaflet
npm install @types/leaflet  # si usás TypeScript
```

### Real-time: Supabase Realtime

```typescript
// Subscripción a nuevas filas en signal_territorial
const channel = supabase
  .channel('signal-updates')
  .on('postgres_changes', {
    event: 'INSERT',
    schema: 'public',
    table: 'signal_territorial'
  }, (payload) => {
    // actualizar estado local
    setSignalData(prev => [...prev, payload.new])
  })
  .subscribe()
```

Esto elimina polling. El dashboard se actualiza solo cuando el agregador deposita datos nuevos.

### Estilos: Tailwind CSS

```bash
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
```

Paleta en `tailwind.config.js`:

```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        'siwol-bg': '#0A1628',
        'siwol-card': '#0F2040',
        'siwol-border': '#1a3050',
        'siwol-green': '#7BF542',
        'siwol-cyan': '#00E5FF',
        'siwol-red': '#FF4444',
        'siwol-yellow': '#FFD700',
      }
    }
  }
}
```

### Performance

- **Lazy loading de módulos:** cada módulo del dashboard es un componente dinámico.
  ```typescript
  const MapaElectoral = dynamic(() => import('@/components/MapaElectoral'), {
    ssr: false,  // Leaflet no funciona en SSR
    loading: () => <ModuleSkeleton />
  })
  ```
- **Code splitting:** automático con App Router. Cada módulo solo carga cuando entra al viewport.
- **Datos iniciales en SSR:** `SalaDeSituacion` hace la query en el servidor para el primer render. Los demás módulos cargan client-side para no bloquear.

---

## 3. MCPs vs funciones serverless

**Conclusión directa: no necesitás crear MCPs custom para el dashboard.**

Los MCPs son útiles cuando el modelo necesita llamar herramientas durante una conversación (como hace el skill `siwol-panel-politico`). El dashboard es diferente: consume datos que ya están en la DB, no genera contenido en tiempo real con Claude.

Lo que sí necesitás:

| Proceso | Dónde corre | Por qué |
|---|---|---|
| Crons de ingesta (DINE, Meta, Trends, gob.ar) | Vercel Cron Jobs (`/api/crons/*`) | Serverless, sin servidor que mantener |
| Agregador `signal_territorial` | Supabase Edge Function o Vercel Cron | Acceso directo a Postgres |
| Análisis de Claude (opcional, para insights) | `/api/analyze` route en Next.js | Llama a la API de Claude con datos de la DB |
| Queries del dashboard | Supabase JS client desde el browser | Directo, con RLS para seguridad |

**La única excepción:** si en el futuro querés que el cliente pida análisis narrativos desde el dashboard ("explicame por qué bajó el sentimiento esta semana"), ahí sí conviene un MCP que conecte Claude con `signal_territorial`. Por ahora, es una API route simple.

---

## 4. Flujo diario de datos y monitoreo

### Cron #1: DINE (cada domingo)

```typescript
// /api/crons/dine.ts
// DINE no tiene API pública; los datos son estáticos del último censo (2022)
// Se importan una sola vez y se actualizan manualmente cuando INDEC publica

export async function GET() {
  // Leer el JSON de censo descargado de datos.gob.ar
  // Tabla destino: raw_dine (zona, poblacion, edad_promedio, densidad)
  // Frecuencia: en realidad es semanal como "check", los datos cambian raramente
  const data = await fetch('https://datos.gob.ar/api/3/action/datastore_search?resource_id=RESOURCE_ID')
  // ... guardar en raw_dine
}
```

### Cron #2: Meta Ads (cada 6h)

```typescript
// /api/crons/meta.ts
// Requiere: META_ACCESS_TOKEN, META_AD_ACCOUNT_ID en env vars

export async function GET() {
  const accountId = process.env.META_AD_ACCOUNT_ID
  const token = process.env.META_ACCESS_TOKEN
  
  const url = `https://graph.facebook.com/v19.0/${accountId}/ads?` +
    `fields=name,reach,impressions,spend,ad_name&` +
    `date_preset=today&` +
    `access_token=${token}`
  
  const res = await fetch(url)
  const data = await res.json()
  
  // Guardar en raw_meta con timestamp
  await supabase.from('raw_meta').insert({
    fetched_at: new Date().toISOString(),
    data: data,
    candidato: inferirCandidato(data)
  })
}
```

### Cron #3: Google Trends (diario)

```typescript
// /api/crons/trends.ts
// Google Trends no tiene API oficial. Opciones:
// A) pytrends (Python) en un script separado que llama a esta route con los datos
// B) SerpAPI (gratis 100 búsquedas/mes) con google_trends engine
// C) Scraping manual de trends.google.com/trends/api (funciona pero frágil)
// Recomendado para MVP: SerpAPI

export async function GET() {
  const keywords = ['Milei', 'Kicillof', 'elecciones 2027', 'Córdoba política']
  
  for (const keyword of keywords) {
    const res = await fetch(
      `https://serpapi.com/search.json?engine=google_trends&q=${encodeURIComponent(keyword)}&date=today 3-m&geo=AR-X&api_key=${process.env.SERPAPI_KEY}`
    )
    const data = await res.json()
    await supabase.from('raw_trends').insert({
      keyword,
      fetched_at: new Date().toISOString(),
      timeline: data.interest_over_time?.timeline_data
    })
  }
}
```

### Cron #4: datos.gob.ar (semanal)

```typescript
// /api/crons/gobار.ts
// Datos de empleo, inflación, etc. del INDEC vía datos.gob.ar

export async function GET() {
  const endpoints = [
    { id: 'empleo', url: 'https://apis.datos.gob.ar/series/api/series/?ids=148.3_INIVELNAL_DICI_M_26&limit=12' },
    { id: 'inflacion', url: 'https://apis.datos.gob.ar/series/api/series/?ids=148.3_INIVELNAL_DICI_M_15&limit=12' },
  ]
  
  for (const ep of endpoints) {
    const res = await fetch(ep.url)
    const data = await res.json()
    await supabase.from('raw_gob').insert({
      tipo: ep.id,
      fetched_at: new Date().toISOString(),
      data: data.data
    })
  }
}
```

### Cron #5: Agregador (diario a las 23:00)

```typescript
// /api/crons/agregador.ts
// Toma los crudos del día y calcula signal_territorial

export async function GET() {
  const hoy = new Date().toISOString().split('T')[0]
  
  // 1. Leer datos crudos del día
  const { data: metaHoy } = await supabase
    .from('raw_meta')
    .select('*')
    .gte('fetched_at', hoy)
  
  const { data: trendsHoy } = await supabase
    .from('raw_trends')
    .select('*')
    .gte('fetched_at', hoy)
  
  // 2. Calcular señal por candidato y zona
  const candidatos = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']
  
  for (const candidato of candidatos) {
    const metaData = metaHoy?.filter(m => inferirCandidato(m) === candidato)
    const trendsData = trendsHoy?.filter(t => t.keyword.includes(candidato))
    
    const senalDigital = calcularSenalDigital(metaData, trendsData)
    const sentimiento = calcularSentimiento(metaData)
    const tendencia = calcularTendencia(trendsData)
    const alcanceEstimado = calcularAlcance(metaData)
    
    await supabase.from('signal_territorial').insert({
      fecha: hoy,
      candidato,
      zona: 'Córdoba', // expandir a departamentos cuando haya datos zonificados
      senal_digital: senalDigital,
      sentimiento,
      tendencia,
      alcance_estimado: alcanceEstimado,
      meta_spend: sumarGasto(metaData),
      trends_score: promediarTrends(trendsData)
    })
    
    // Log de ejecución para monitoreo
    await supabase.from('cron_logs').insert({
      cron: 'agregador',
      fecha: hoy,
      status: 'ok',
      candidatos_procesados: candidatos.length
    })
  }
}
```

### Schema de `signal_territorial`

```sql
CREATE TABLE signal_territorial (
  id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fecha           date NOT NULL,
  candidato       text NOT NULL,
  zona            text NOT NULL DEFAULT 'Córdoba',
  departamento    text,  -- ej: 'Capital', 'Rio Cuarto', 'San Justo'
  senal_digital   int CHECK (senal_digital BETWEEN 0 AND 100),
  sentimiento     int CHECK (sentimiento BETWEEN 0 AND 100),
  tendencia       numeric(5,2),  -- ej: +4.3, -2.1
  alcance_estimado bigint,
  meta_spend      numeric(10,2),
  trends_score    numeric(5,2),
  clima_esperanza int,
  clima_enojo     int,
  clima_miedo     int,
  clima_aprobacion int,
  temas_dominantes text[],
  created_at      timestamptz DEFAULT now()
);

-- Índice para queries frecuentes
CREATE INDEX idx_signal_fecha ON signal_territorial (fecha DESC);
CREATE INDEX idx_signal_candidato ON signal_territorial (candidato, fecha DESC);
```

### Schema de tablas de monitoreo

```sql
CREATE TABLE cron_logs (
  id         uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  cron       text NOT NULL,
  fecha      date NOT NULL,
  status     text NOT NULL,  -- 'ok', 'error', 'warning'
  message    text,
  duration_ms int,
  created_at timestamptz DEFAULT now()
);

CREATE TABLE data_quality_alerts (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fecha       date NOT NULL,
  tipo        text NOT NULL,  -- 'missing_data', 'outlier', 'stale'
  descripcion text,
  resuelto    boolean DEFAULT false,
  created_at  timestamptz DEFAULT now()
);
```

### Cómo monitorear sin revisar logs manualmente

Tres mecanismos, todos automáticos:

**A. Health check silencioso en el propio agregador:**
```typescript
// Al final del agregador, después de correr
const filasHoy = await supabase
  .from('signal_territorial')
  .select('count', { count: 'exact' })
  .eq('fecha', hoy)

if (filasHoy.count < 4) {  // menos candidatos que los esperados
  await supabase.from('data_quality_alerts').insert({
    fecha: hoy,
    tipo: 'missing_data',
    descripcion: `Solo ${filasHoy.count} candidatos procesados, se esperaban 4`
  })
  // Enviar webhook a Slack/WhatsApp o email
  await fetch(process.env.ALERT_WEBHOOK_URL, {
    method: 'POST',
    body: JSON.stringify({ text: `SIWOL ALERTA: Agregador procesó solo ${filasHoy.count}/4 candidatos el ${hoy}` })
  })
}
```

**B. Dashboard de health interno (solo Juan):** módulo `/health` en el mismo Next.js, protegido por un header simple, que muestra:
- Estado de cada cron (última ejecución, status, filas procesadas)
- Alertas de calidad sin resolver
- Historial de 7 días de ejecuciones

**C. Vercel Cron con alertas por email:** Vercel envía email automático cuando un cron falla (retorna status 500). Asegurate de que cada cron route retorne `Response.json({ ok: false, error: msg }, { status: 500 })` cuando falla.

---

## 5. Los 5 módulos del dashboard

### Módulo 1: Sala de Situación

**Qué ve el cliente:** 4 KPI cards en la parte superior. Son los números más importantes del día, de un vistazo.

**Cards:**
1. Señal Digital Promedio (candidato propio, hoy vs ayer)
2. Sentimiento (% positivo, tendencia flecha arriba/abajo)
3. Alcance Estimado (personas impactadas, acumulado 7 días)
4. Gasto Meta Ads (esta semana, comparado con semana anterior)

**Query SQL:**

```sql
-- KPIs de hoy vs ayer
WITH hoy AS (
  SELECT 
    AVG(senal_digital) as senal,
    AVG(sentimiento) as sentimiento,
    SUM(alcance_estimado) as alcance,
    SUM(meta_spend) as gasto
  FROM signal_territorial
  WHERE fecha = CURRENT_DATE
    AND candidato = $1  -- candidato del cliente
),
ayer AS (
  SELECT 
    AVG(senal_digital) as senal,
    AVG(sentimiento) as sentimiento,
    SUM(alcance_estimado) as alcance,
    SUM(meta_spend) as gasto
  FROM signal_territorial
  WHERE fecha = CURRENT_DATE - INTERVAL '1 day'
    AND candidato = $1
)
SELECT 
  hoy.*,
  hoy.senal - ayer.senal as delta_senal,
  hoy.sentimiento - ayer.sentimiento as delta_sentimiento
FROM hoy, ayer;
```

**Transformación:** los deltas se muestran con flecha verde si positivo, roja si negativo. El número grande es el valor de hoy. La variación es la diferencia absoluta.

**Pseudocódigo del componente:**

```typescript
// components/SalaDeSituacion.tsx
'use client'

export function SalaDeSituacion({ candidato }: { candidato: string }) {
  const [kpis, setKpis] = useState(null)
  
  useEffect(() => {
    supabase.rpc('get_kpis_hoy', { p_candidato: candidato })
      .then(({ data }) => setKpis(data))
  }, [candidato])
  
  return (
    <section className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
      <KpiCard
        titulo="Señal Digital"
        valor={kpis?.senal}
        delta={kpis?.delta_senal}
        sufijo="/100"
        color="green"
      />
      <KpiCard
        titulo="Sentimiento"
        valor={kpis?.sentimiento}
        delta={kpis?.delta_sentimiento}
        sufijo="/100"
        color={kpis?.sentimiento > 50 ? 'green' : 'red'}
      />
      <KpiCard
        titulo="Alcance estimado"
        valor={formatMillions(kpis?.alcance)}
        delta={null}
        sufijo="personas"
        color="cyan"
      />
      <KpiCard
        titulo="Inversión Meta"
        valor={`$${kpis?.gasto?.toLocaleString('es-AR')}`}
        delta={null}
        sufijo="esta semana"
        color="yellow"
      />
    </section>
  )
}
```

**Cómo lo interpreta el cliente:** Los números suben o bajan. El verde es bueno. Si Señal Digital baja 3 puntos en un día, algo pasó en la conversación pública que hay que investigar.

### Módulo 2: Mapa Electoral

**Qué ve el cliente:** Mapa de Córdoba dividido por departamentos (26 departamentos). Cada zona tiene un color según el sentimiento agregado: verde (positivo), amarillo (mixto), rojo (negativo). Al hover, tooltip con los números del departamento.

**Datos geográficos:** GeoJSON de departamentos de Córdoba. Fuente pública:
```
https://raw.githubusercontent.com/mgaitan/departamentos-cordoba/master/departamentos.geojson
```

Guardarlo en `/public/departamentos-cordoba.geojson` para no depender de un CDN externo.

**Query SQL:**

```sql
SELECT 
  departamento,
  AVG(senal_digital) as senal,
  AVG(sentimiento) as sentimiento,
  AVG(tendencia) as tendencia,
  MAX(fecha) as ultima_actualizacion
FROM signal_territorial
WHERE candidato = $1
  AND fecha >= CURRENT_DATE - INTERVAL '7 days'
  AND departamento IS NOT NULL
GROUP BY departamento;
```

**Pseudocódigo:**

```typescript
// components/MapaElectoral.tsx
'use client'
import { MapContainer, TileLayer, GeoJSON, Tooltip } from 'react-leaflet'

export function MapaElectoral({ candidato }: { candidato: string }) {
  const [departamentosData, setDepartamentosData] = useState({})
  const [geoJson, setGeoJson] = useState(null)
  
  useEffect(() => {
    // Cargar GeoJSON
    fetch('/departamentos-cordoba.geojson').then(r => r.json()).then(setGeoJson)
    
    // Cargar datos de sentimiento por departamento
    supabase
      .from('signal_territorial')
      .select('departamento, sentimiento, senal_digital, tendencia')
      .eq('candidato', candidato)
      .gte('fecha', new Date(Date.now() - 7*24*60*60*1000).toISOString().split('T')[0])
      .then(({ data }) => {
        // Agrupar por departamento
        const agrupado = agruparPorDepartamento(data)
        setDepartamentosData(agrupado)
      })
  }, [candidato])
  
  const getColor = (sentimiento) => {
    if (sentimiento >= 65) return '#7BF542'  // verde SIWOL
    if (sentimiento >= 45) return '#FFD700'  // amarillo
    return '#FF4444'                          // rojo
  }
  
  const style = (feature) => {
    const nombre = feature.properties.nombre
    const datos = departamentosData[nombre]
    return {
      fillColor: datos ? getColor(datos.sentimiento) : '#1a3050',
      weight: 1,
      color: '#0A1628',
      fillOpacity: 0.7
    }
  }
  
  const onEachFeature = (feature, layer) => {
    const nombre = feature.properties.nombre
    const datos = departamentosData[nombre]
    layer.bindTooltip(`
      <strong>${nombre}</strong><br>
      Sentimiento: ${datos?.sentimiento ?? 'sin datos'}/100<br>
      Señal: ${datos?.senal_digital ?? 'sin datos'}/100<br>
      Tendencia: ${datos?.tendencia > 0 ? '+' : ''}${datos?.tendencia ?? 0}
    `)
  }
  
  return (
    <div className="h-96 rounded-lg overflow-hidden border border-siwol-border">
      <MapContainer center={[-31.4, -64.2]} zoom={7} style={{ height: '100%', background: '#0A1628' }}>
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='CartoDB'
        />
        {geoJson && (
          <GeoJSON data={geoJson} style={style} onEachFeature={onEachFeature} />
        )}
      </MapContainer>
    </div>
  )
}
```

**Nota importante para el MVP:** Los datos de Meta Ads no vienen zonificados por departamento por defecto. En el MVP, el mapa puede mostrar Córdoba Capital como el único departamento con datos reales y el resto en gris ("sin datos suficientes"). Esto es honesto y se puede expandir.

### Módulo 3: Poder Digital (Ranking)

**Qué ve el cliente:** Tabla + gráfico de barras horizontal. Los candidatos rankeados de mayor a menor por Señal Digital. El candidato propio destacado en verde. Columnas: Señal, Sentimiento, Tendencia, Alcance.

**Query SQL:**

```sql
SELECT 
  candidato,
  AVG(senal_digital) as senal,
  AVG(sentimiento) as sentimiento,
  AVG(tendencia) as tendencia,
  SUM(alcance_estimado) as alcance
FROM signal_territorial
WHERE fecha = CURRENT_DATE
GROUP BY candidato
ORDER BY senal DESC;
```

**Transformación:** el array de candidatos se mapea directo a `<BarChart>` de Recharts. La tendencia se muestra como badge de color (verde/rojo/gris).

**Pseudocódigo:**

```typescript
// components/PoderDigital.tsx
'use client'
import { BarChart, Bar, XAxis, YAxis, Tooltip, Cell } from 'recharts'

export function PoderDigital({ candidatoCliente }: { candidatoCliente: string }) {
  const [ranking, setRanking] = useState([])
  
  useEffect(() => {
    supabase
      .from('signal_territorial')
      .select('candidato, senal_digital, sentimiento, tendencia, alcance_estimado')
      .eq('fecha', new Date().toISOString().split('T')[0])
      .order('senal_digital', { ascending: false })
      .then(({ data }) => setRanking(data))
  }, [])
  
  return (
    <div>
      <BarChart width={600} height={300} data={ranking} layout="vertical">
        <XAxis type="number" domain={[0, 100]} stroke="#1a3050" />
        <YAxis dataKey="candidato" type="category" stroke="#7BF542" width={100} />
        <Tooltip
          contentStyle={{ background: '#0F2040', border: '1px solid #1a3050' }}
          formatter={(value, name) => [value, 'Señal Digital']}
        />
        <Bar dataKey="senal_digital" radius={[0, 4, 4, 0]}>
          {ranking.map((entry, index) => (
            <Cell
              key={entry.candidato}
              fill={entry.candidato === candidatoCliente ? '#7BF542' : '#1a3050'}
            />
          ))}
        </Bar>
      </BarChart>
      
      {/* Tabla de detalles */}
      <table className="w-full mt-4 text-sm">
        <thead>
          <tr className="text-siwol-green border-b border-siwol-border">
            <th className="text-left py-2">Candidato</th>
            <th>Señal</th>
            <th>Sentimiento</th>
            <th>Tendencia</th>
          </tr>
        </thead>
        <tbody>
          {ranking.map((row, i) => (
            <tr key={row.candidato} className={`border-b border-siwol-border ${row.candidato === candidatoCliente ? 'text-siwol-green font-bold' : 'text-gray-300'}`}>
              <td className="py-2">{i + 1}. {row.candidato}</td>
              <td className="text-center">{row.senal_digital}</td>
              <td className="text-center">{row.sentimiento}</td>
              <td className="text-center">
                <TendenciaBadge valor={row.tendencia} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
```

### Módulo 4: Clima Social

**Qué ve el cliente:** Radar chart con 6 ejes emocionales (Esperanza, Enojo, Miedo, Aprobación, Rechazo, Indiferencia). Debajo, los 5 temas dominantes de la semana como badges.

**De dónde vienen las emociones:** El agregador llama a Claude (cláusula opcional) con los titulares del día y extrae el clima emocional estimado. Sin Claude, se calculan heurísticamente desde el sentimiento (si sentimiento < 40: enojo y miedo altos; si > 65: esperanza y aprobación altos).

**Query SQL:**

```sql
SELECT 
  AVG(clima_esperanza) as esperanza,
  AVG(clima_enojo) as enojo,
  AVG(clima_miedo) as miedo,
  AVG(clima_aprobacion) as aprobacion,
  100 - AVG(clima_aprobacion) as rechazo,
  50 as indiferencia,  -- placeholder hasta tener dato real
  ARRAY_AGG(DISTINCT temas_dominantes) as temas
FROM signal_territorial
WHERE candidato = $1
  AND fecha >= CURRENT_DATE - INTERVAL '7 days';
```

**Pseudocódigo:**

```typescript
// components/ClimasSocial.tsx
'use client'
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis } from 'recharts'

export function ClimaSocial({ candidato }: { candidato: string }) {
  const [clima, setClima] = useState(null)
  
  const data = [
    { eje: 'Esperanza', valor: clima?.esperanza ?? 0 },
    { eje: 'Aprobación', valor: clima?.aprobacion ?? 0 },
    { eje: 'Indiferencia', valor: clima?.indiferencia ?? 0 },
    { eje: 'Rechazo', valor: clima?.rechazo ?? 0 },
    { eje: 'Enojo', valor: clima?.enojo ?? 0 },
    { eje: 'Miedo', valor: clima?.miedo ?? 0 },
  ]
  
  return (
    <div className="flex flex-col md:flex-row gap-6">
      <RadarChart width={350} height={300} data={data}>
        <PolarGrid stroke="#1a3050" />
        <PolarAngleAxis dataKey="eje" tick={{ fill: '#7BF542', fontSize: 12 }} />
        <PolarRadiusAxis domain={[0, 100]} tick={false} />
        <Radar dataKey="valor" stroke="#7BF542" fill="#7BF542" fillOpacity={0.3} />
      </RadarChart>
      
      <div className="flex-1">
        <h4 className="text-siwol-green text-sm mb-3 font-semibold">TEMAS DOMINANTES</h4>
        <div className="flex flex-wrap gap-2">
          {clima?.temas?.flat()?.slice(0, 5).map(tema => (
            <span key={tema} className="px-3 py-1 bg-siwol-card border border-siwol-border rounded-full text-sm text-gray-300">
              {tema}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
```

### Módulo 5: Timeline

**Qué ve el cliente:** Gráfico de líneas con los últimos 30 días. Dos líneas: Señal Digital y Sentimiento. Opcional: tercera línea de Tendencia acumulada. Permite ver si el candidato viene subiendo o bajando en el tiempo.

**Query SQL:**

```sql
SELECT 
  fecha,
  candidato,
  AVG(senal_digital) as senal,
  AVG(sentimiento) as sentimiento,
  AVG(tendencia) as tendencia
FROM signal_territorial
WHERE candidato = ANY($1)  -- array de candidatos para comparar
  AND fecha >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY fecha, candidato
ORDER BY fecha ASC, candidato;
```

**Pseudocódigo:**

```typescript
// components/Timeline.tsx
'use client'
import { LineChart, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid } from 'recharts'

export function Timeline({ candidatos }: { candidatos: string[] }) {
  const [datos, setDatos] = useState([])
  
  // Transformar: [{fecha, candidato, senal}] -> [{fecha, Milei_senal, Kicillof_senal}]
  const datosPlanos = transformarParaRecharts(datos, candidatos)
  
  const colores = { 
    [candidatos[0]]: '#7BF542', 
    [candidatos[1]]: '#00E5FF',
    [candidatos[2]]: '#FFD700'
  }
  
  return (
    <LineChart width={700} height={300} data={datosPlanos}>
      <CartesianGrid strokeDasharray="3 3" stroke="#1a3050" />
      <XAxis dataKey="fecha" stroke="#7BF542" tick={{ fontSize: 11 }} />
      <YAxis domain={[0, 100]} stroke="#7BF542" />
      <Tooltip contentStyle={{ background: '#0F2040', border: '1px solid #1a3050' }} />
      <Legend />
      {candidatos.map(c => (
        <Line
          key={c}
          type="monotone"
          dataKey={`${c}_senal`}
          stroke={colores[c]}
          strokeWidth={2}
          dot={false}
          name={c}
        />
      ))}
    </LineChart>
  )
}
```

---

## 6. Cómo hacer que sea vendible en la demo (Día 28)

### Qué datos vas a tener en 28 días

Con el stack arriba y los crons funcionando desde el Día 1:
- 28 filas diarias en `signal_territorial` por candidato = ~112 filas totales (4 candidatos × 28 días)
- El Timeline muestra 28 días de evolución real
- La Sala de Situación muestra los últimos 7 días con comparaciones
- El Radar de Clima tiene datos de la semana

Estos son datos reales del período. No es mucho, pero es suficiente para una tendencia visible y para demostrar que el sistema funciona.

### Qué debe estar funcionando SÍ O SÍ (no puede faltar)

1. **Sala de Situación con los 4 KPIs en tiempo real.** Si solo esto anda, ya hay demo.
2. **Poder Digital: el ranking de candidatos.** El cliente quiere saber si está arriba o abajo. Esto es lo que más impacta emocionalmente.
3. **Timeline de 28 días.** Muestra que venís midiendo. Sin historico, no hay credibilidad.
4. **Un número de alcance estimado creíble.** Aunque sea una estimación conservadora, el cliente necesita ver "cuántas personas".
5. **Login funcionando.** El cliente tiene que poder entrar solo desde su cuenta.

### Qué es nice to have y se puede posponer

- Mapa Electoral por departamentos: mostrar solo Córdoba Capital está bien para la demo.
- Radar de Clima Social: si no tenés los datos de emociones, mostrá solo los temas dominantes como texto.
- Comparador con múltiples candidatos en el Timeline: empezá con 2 líneas.
- Alertas automáticas por email al cliente: lo configurás después de la demo.
- Datos de datos.gob.ar integrados: son contexto, no son el corazón del dashboard.

### Cómo presentar "riesgo de derrota" sin asustarlo

No usar la palabra "derrota". Usar "brecha a cerrar" o "zona de atención".

Frase modelo para el dashboard:
> "Tu Señal Digital está 12 puntos debajo del candidato líder. La brecha es manejable: en los últimos 7 días la diferencia se redujo 3 puntos. El ritmo actual de inversión en Meta te pone en paridad en 3-4 semanas."

El número negativo siempre va acompañado de una lectura accionable. No solo "estás abajo", sino "estás abajo y esto es lo que mueve el número".

### Cómo presentar "oportunidad política" sin sonar a campaña sucia

No usar datos del rival para atacarlo directamente. Usar el contraste como contexto.

Frase modelo:
> "El candidato X tiene alta señal pero sentimiento polarizado (48/100). Eso indica visibilidad sin adhesión. Tu sentimiento es más alto (61/100) con menor señal. La estrategia óptima es aumentar señal sin sacrificar sentimiento."

Esto es análisis estratégico, no ataque. El cliente lo entiende como ventaja competitiva.

---

## 7. Infraestructura de despliegue

### Dominio y hosting

```
ip.siwol.com.ar  ──>  CNAME  ──>  cname.vercel-dns.com
```

En el DNS de siwol.com.ar (donde esté registrado el dominio), agregar:
```
Tipo: CNAME
Nombre: ip
Valor: cname.vercel-dns.com
TTL: 3600
```

En Vercel: Project Settings → Domains → "ip.siwol.com.ar" → Add. Vercel genera SSL automático con Let's Encrypt.

### Estructura del proyecto Next.js

```
ip-siwol/
├── app/
│   ├── layout.tsx              ← layout global (fondo #0A1628, font)
│   ├── page.tsx                ← redirect a /login o /dashboard
│   ├── login/
│   │   └── page.tsx            ← página de login (email magic link)
│   ├── dashboard/
│   │   ├── layout.tsx          ← header con logo SIWOL, nav, logout
│   │   └── page.tsx            ← dashboard principal (los 5 módulos)
│   ├── health/
│   │   └── page.tsx            ← dashboard interno de monitoreo (solo Juan)
│   └── api/
│       ├── auth/               ← NextAuth routes
│       └── crons/
│           ├── meta/route.ts
│           ├── trends/route.ts
│           ├── gob/route.ts
│           ├── dine/route.ts
│           └── agregador/route.ts
├── components/
│   ├── SalaDeSituacion.tsx
│   ├── MapaElectoral.tsx
│   ├── PoderDigital.tsx
│   ├── ClimaSocial.tsx
│   ├── Timeline.tsx
│   ├── KpiCard.tsx
│   ├── ModuleSkeleton.tsx      ← skeleton de carga para cada módulo
│   └── TendenciaBadge.tsx
├── lib/
│   ├── supabase.ts             ← cliente de Supabase (browser y server)
│   ├── utils.ts                ← formatMillions, agruparPorDepartamento, etc.
│   └── calculos.ts             ← calcularSenalDigital, calcularSentimiento
├── public/
│   └── departamentos-cordoba.geojson
├── .env.local                  ← NUNCA commitear
└── vercel.json                 ← configuración de crons
```

### Variables de entorno

```bash
# .env.local (solo en tu máquina y en Vercel dashboard, NUNCA en git)
NEXT_PUBLIC_SUPABASE_URL=https://TU_PROYECTO.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...  # clave pública, va al browser
SUPABASE_SERVICE_ROLE_KEY=eyJ...      # clave de servicio, solo en server
ANTHROPIC_API_KEY=sk-ant-...
META_ACCESS_TOKEN=EAA...
META_AD_ACCOUNT_ID=act_...
SERPAPI_KEY=...                        # para Google Trends
ALERT_WEBHOOK_URL=https://...          # webhook de Slack o ntfy.sh
CRON_SECRET=un-token-largo-para-proteger-los-crons
```

### Autenticación

Opción recomendada: Supabase Auth con magic link (email). Sin contraseñas, sin fricción.

```typescript
// lib/supabase.ts
import { createBrowserClient } from '@supabase/ssr'

export const supabase = createBrowserClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
)

// Login con magic link
async function loginConEmail(email: string) {
  const { error } = await supabase.auth.signInWithOtp({
    email,
    options: { emailRedirectTo: 'https://ip.siwol.com.ar/dashboard' }
  })
  if (error) throw error
}
```

Row Level Security en Supabase para que cada cliente solo vea sus datos:

```sql
-- Política RLS en signal_territorial
-- Por ahora todos los clientes autenticados ven todos los datos del dashboard
-- En el futuro: filtrar por candidato asignado al cliente

ALTER TABLE signal_territorial ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Usuarios autenticados pueden leer"
  ON signal_territorial
  FOR SELECT
  TO authenticated
  USING (true);

-- Solo el service_role puede escribir (los crons)
CREATE POLICY "Solo service role puede escribir"
  ON signal_territorial
  FOR INSERT
  TO service_role
  WITH CHECK (true);
```

### Configuración de crons en Vercel

```json
// vercel.json
{
  "crons": [
    { "path": "/api/crons/meta", "schedule": "0 */6 * * *" },
    { "path": "/api/crons/trends", "schedule": "0 8 * * *" },
    { "path": "/api/crons/gob", "schedule": "0 9 * * 1" },
    { "path": "/api/crons/dine", "schedule": "0 10 * * 0" },
    { "path": "/api/crons/agregador", "schedule": "0 23 * * *" }
  ]
}
```

Proteger los crons para que no los pueda llamar cualquiera:

```typescript
// Al inicio de cada cron route
export async function GET(request: Request) {
  const authHeader = request.headers.get('authorization')
  if (authHeader !== `Bearer ${process.env.CRON_SECRET}`) {
    return Response.json({ error: 'Unauthorized' }, { status: 401 })
  }
  // ... lógica del cron
}
```

Vercel envía automáticamente el header `authorization: Bearer CRON_SECRET` en las ejecuciones programadas.

### CORS y rate limiting

En Next.js 14 con App Router, las API routes no tienen CORS habilitado por defecto (solo el mismo origen puede llamarlas). Para los crons no necesitás CORS. Para la API de Claude que llama el servidor, tampoco. Solo necesitás CORS si vas a llamar las API routes desde otro dominio, lo cual no aplica acá.

Rate limiting: con el plan Hobby de Vercel, las Function Invocations están limitadas por el plan. Para el MVP con 2-3 clientes, no hay problema. Si escala, Vercel tiene rate limiting nativo en el plan Pro.

---

## 8. Monitoreo y alertas

### Dashboard `/health` (solo Juan)

```typescript
// app/health/page.tsx
// Protegido con un query param secreto: /health?key=TU_KEY_INTERNA

export default async function HealthPage({ searchParams }) {
  if (searchParams.key !== process.env.HEALTH_KEY) {
    return <div>Not found</div>
  }
  
  const logs = await supabase
    .from('cron_logs')
    .select('*')
    .order('created_at', { ascending: false })
    .limit(50)
  
  const alertas = await supabase
    .from('data_quality_alerts')
    .select('*')
    .eq('resuelto', false)
    .order('created_at', { ascending: false })
  
  return (
    <div className="p-8 bg-siwol-bg text-white min-h-screen">
      <h1 className="text-siwol-green text-2xl mb-6">SIWOL · Health Monitor</h1>
      
      {/* Estado de crons */}
      <section className="mb-8">
        <h2 className="text-xl mb-4">Crons (últimas 24h)</h2>
        {['meta', 'trends', 'gob', 'dine', 'agregador'].map(cron => {
          const ultimo = logs.data?.find(l => l.cron === cron)
          return (
            <div key={cron} className="flex items-center gap-4 p-3 mb-2 bg-siwol-card rounded">
              <span className={`w-3 h-3 rounded-full ${ultimo?.status === 'ok' ? 'bg-siwol-green' : 'bg-siwol-red'}`} />
              <span className="font-mono">{cron}</span>
              <span className="text-gray-400 text-sm">{ultimo?.created_at ? new Date(ultimo.created_at).toLocaleString('es-AR') : 'Sin ejecutar'}</span>
              {ultimo?.message && <span className="text-red-400 text-sm">{ultimo.message}</span>}
            </div>
          )
        })}
      </section>
      
      {/* Alertas sin resolver */}
      {alertas.data?.length > 0 && (
        <section>
          <h2 className="text-xl text-red-400 mb-4">Alertas activas ({alertas.data.length})</h2>
          {alertas.data.map(a => (
            <div key={a.id} className="p-3 mb-2 bg-red-900/30 border border-red-700 rounded">
              <span className="font-semibold">{a.tipo}</span>: {a.descripcion}
              <span className="text-gray-400 ml-2 text-sm">{new Date(a.created_at).toLocaleDateString('es-AR')}</span>
            </div>
          ))}
        </section>
      )}
    </div>
  )
}
```

### Si un cron falla

1. Vercel envía email automático a la cuenta del proyecto.
2. El cron loguea el error en `cron_logs` con `status: 'error'` y el mensaje.
3. El agregador detecta que falta data y crea una alerta en `data_quality_alerts`.
4. El webhook opcional envía un mensaje a Slack/ntfy.sh con el detalle.

### Si la data se corrompe

Validaciones en el agregador antes de guardar en `signal_territorial`:

```typescript
function validarDatos(datos: any) {
  const errores = []
  if (datos.senal_digital < 0 || datos.senal_digital > 100) {
    errores.push(`senal_digital fuera de rango: ${datos.senal_digital}`)
  }
  if (datos.sentimiento < 0 || datos.sentimiento > 100) {
    errores.push(`sentimiento fuera de rango: ${datos.sentimiento}`)
  }
  if (Math.abs(datos.tendencia) > 20) {
    errores.push(`tendencia sospechosamente alta: ${datos.tendencia}`)
  }
  return errores
}
```

Si hay errores de validación, el agregador guarda la fila con un flag `data_suspect: true` y crea una alerta. El dashboard muestra esas filas con un badge "datos en revisión".

### Si el cliente ve números raros

En el dashboard, cada KPI tiene un botón de "Ver metodología" que explica cómo se calculó ese número. Esto reduce las consultas de soporte.

Para Juan: el log del agregador tiene el detalle de qué datos crudos se usaron para calcular cada número. Accediendo a `/health` puede rastrear cualquier número hasta su fuente.

---

## 9. Plan de ejecución frontend (Días 22–28)

### Día 22: Setup y Sala de Situación

**Objetivo:** Proyecto corriendo localmente con datos reales en la Sala de Situación.

```bash
# Comandos para arrancar
npx create-next-app@latest ip-siwol --typescript --tailwind --app
cd ip-siwol
npm install @supabase/supabase-js @supabase/ssr recharts
npm install leaflet react-leaflet @types/leaflet

# Configurar Supabase
# 1. Crear proyecto en supabase.com
# 2. Correr el SQL del schema (tablas signal_territorial, cron_logs, data_quality_alerts)
# 3. Copiar URL y keys a .env.local
```

Tareas del día:
- [ ] Crear proyecto Next.js con Tailwind configurado con paleta SIWOL
- [ ] Conectar Supabase (cliente browser + server)
- [ ] Insertar 5-10 filas de datos mock en `signal_territorial` (ver sección de datos mock abajo)
- [ ] Construir `KpiCard` y `SalaDeSituacion` con query real a Supabase
- [ ] Verificar que se ven los 4 KPIs con datos reales

### Día 23: Poder Digital + Login

**Objetivo:** Ranking funcionando y autenticación activa.

Tareas del día:
- [ ] Construir `PoderDigital` con `BarChart` de Recharts
- [ ] Configurar Supabase Auth con magic link en `/login`
- [ ] Middleware de Next.js que redirige a `/login` si no hay sesión
- [ ] Habilitar RLS en Supabase
- [ ] Testear login con tu propio email

### Día 24: Timeline

**Objetivo:** Gráfico de evolución de 28 días funcionando.

Tareas del día:
- [ ] Insertar datos mock históricos (28 días × 4 candidatos = 112 filas)
- [ ] Construir función `transformarParaRecharts` (pivotear de filas a columnas)
- [ ] Construir `Timeline` con `LineChart` y múltiples líneas
- [ ] Verificar que la interactividad del tooltip funciona

### Día 25: Mapa Electoral

**Objetivo:** Mapa de Córdoba con colores por sentimiento.

Tareas del día:
- [ ] Descargar y guardar GeoJSON de departamentos de Córdoba en `/public/`
- [ ] Construir `MapaElectoral` con `dynamic import` (ssr: false)
- [ ] Aplicar tiles oscuros de CartoDB (no requiere API key)
- [ ] Testear hover en cada departamento

Nota: Si el GeoJSON de departamentos no tiene datos reales (porque los crons aún no tienen data zonificada), mostrar solo Córdoba Capital en verde y el resto en gris. Es honesto y funciona para la demo.

### Día 26: Clima Social + Crons

**Objetivo:** Radar de emociones y primeros crons reales corriendo.

Tareas del día:
- [ ] Construir `ClimaSocial` con `RadarChart`
- [ ] Activar cron de Meta Ads (requiere que el cliente te dé acceso a su Ad Account)
- [ ] Activar cron de Google Trends con SerpAPI
- [ ] Activar agregador
- [ ] Verificar primeras filas reales en `signal_territorial`

### Día 27: Health + Pulido visual

**Objetivo:** Monitoreo activo y estética final.

Tareas del día:
- [ ] Construir `/health` con estado de crons y alertas
- [ ] Configurar webhook de alertas (ntfy.sh es gratis y no requiere registro)
- [ ] Pulir layout: header con logo SIWOL, nav entre módulos, footer con nota de metodología
- [ ] Agregar `ModuleSkeleton` para estados de carga
- [ ] Testear en mobile (aunque el cliente probablemente lo vea en desktop)

### Día 28: Deploy y demo

**Objetivo:** Dashboard en `ip.siwol.com.ar` con datos reales.

Tareas del día:
- [ ] Deploy en Vercel: conectar repo de GitHub, agregar variables de entorno
- [ ] Configurar dominio `ip.siwol.com.ar` en Vercel
- [ ] Verificar SSL
- [ ] Dar de alta al cliente en Supabase Auth (habilitar su email)
- [ ] Demo: el cliente entra con su email, ve el dashboard con datos reales

### Datos mock para testear visuals sin esperar datos reales

```typescript
// lib/mockData.ts
// Correr esto UNA VEZ para poblar la DB con datos de prueba

export async function insertarDatosMock() {
  const candidatos = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']
  const rows = []
  
  for (let d = 27; d >= 0; d--) {
    const fecha = new Date(Date.now() - d * 24 * 60 * 60 * 1000)
      .toISOString().split('T')[0]
    
    for (const candidato of candidatos) {
      // Milei: señal alta, sentimiento bajo
      // Kicillof: señal media, sentimiento alto
      // etc.
      const base = {
        'Milei': { senal: 78, sentimiento: 42, tendencia: -1.2 },
        'Kicillof': { senal: 61, sentimiento: 65, tendencia: +2.1 },
        'Schiaretti': { senal: 45, sentimiento: 58, tendencia: -0.5 },
        'Bullrich': { senal: 52, sentimiento: 38, tendencia: +0.8 },
      }[candidato]
      
      // Agregar variación aleatoria para que el gráfico se vea natural
      const noise = () => (Math.random() - 0.5) * 8
      
      rows.push({
        fecha,
        candidato,
        zona: 'Córdoba',
        departamento: 'Capital',
        senal_digital: Math.max(0, Math.min(100, base.senal + noise())),
        sentimiento: Math.max(0, Math.min(100, base.sentimiento + noise())),
        tendencia: base.tendencia + (Math.random() - 0.5) * 0.5,
        alcance_estimado: Math.round((Math.random() * 50000 + 10000)),
        meta_spend: Math.round(Math.random() * 5000 + 500),
        clima_esperanza: candidato === 'Kicillof' ? 62 : 38,
        clima_enojo: candidato === 'Milei' ? 55 : 40,
        clima_miedo: 35,
        clima_aprobacion: base.sentimiento,
        temas_dominantes: ['economía', 'seguridad', 'educación', 'salud']
      })
    }
  }
  
  await supabase.from('signal_territorial').insert(rows)
  console.log(`Insertadas ${rows.length} filas de datos mock`)
}
```

Llamar `insertarDatosMock()` una sola vez desde la consola del browser o desde un endpoint temporal `/api/seed`.

---

## 10. Handoff al cliente

### Cómo le explicás qué está viendo

Guión para la demo (5 minutos, no más):

> "Este es tu centro de comando digital. Hay cinco secciones.
>
> Arriba a la izquierda, los cuatro números más importantes de hoy: tu presencia en la conversación pública, el clima de esa conversación, cuántas personas te impactaron, y cuánto gastaste en Meta.
>
> El mapa te muestra cómo estás en cada zona de Córdoba: verde es a favor, amarillo es mixto, rojo es tensión. Al pasar el mouse sobre un departamento ves los detalles.
>
> El ranking de candidatos te dice dónde estás parado en relación a los otros. Verde sos vos.
>
> El radar emocional te muestra el clima de la conversación: qué emociones dominan cuando se habla de vos.
>
> La línea de tiempo muestra cómo evolucionaron tus números en los últimos 28 días. Si subís en esa línea, algo que hiciste funcionó."

### Qué datos son confiables vs tendencia temprana

Incluir esta nota visible en el dashboard (footer o panel de ayuda):

> **Índice de Señal Digital, no encuesta.** Los números de este dashboard miden presencia y conversación pública en medios digitales y redes. No miden intención de voto ni opinión con muestra estadística. Son una estimación derivada de señales digitales rastreables. Sirven para detectar tendencias y orientar estrategia, no para proyectar resultados electorales.
>
> **Los primeros 28 días de datos son preliminares.** El sistema calibra mejor con 60+ días de historico. Las tendencias son más confiables que los valores absolutos.

### Qué NO debería hacer el cliente

Decirle explícitamente en el onboarding:

1. No tomar decisiones de campaña basadas en un solo número o un solo día. Las tendencias de 7+ días son lo que importa.
2. No compartir el link del dashboard públicamente. Tiene datos de su estrategia.
3. No interpretar que "sentimiento bajo" significa que "la gente te odia": significa que la conversación es más negativa que positiva en medios digitales, que puede ser ruido de adversarios, no de votantes.
4. No esperar que el mapa refleje el resultado electoral. El mapa muestra dónde está la conversación, no dónde están los votos.

### Cómo actualizarle el dashboard semanalmente sin que se rompa

El dashboard se actualiza automáticamente. No hay que hacer nada. Los crons depositan datos todos los días. Si el cliente entra mañana, ve los datos de mañana.

Lo que sí requiere intervención manual de Juan:
- Si una API externa cambia su formato (Meta actualiza su Graph API cada versión, Google Trends puede cambiar la respuesta de SerpAPI): actualizás el cron afectado.
- Si el cliente quiere agregar un nuevo candidato al seguimiento: agregar el nombre en el array `candidatos` del agregador y en los crons de trends.
- Si los datos de un día son claramente erróneos: marcar `data_suspect: true` en esas filas directamente desde el panel de Supabase.

Para las actualizaciones de código: con Vercel + GitHub, hacés un commit y el deploy es automático en 2 minutos. Cero downtime para el cliente.

---

## Apéndice: CSS base del dashboard

```typescript
// app/globals.css (Tailwind base + variables SIWOL)
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  body {
    background-color: #0A1628;
    color: #e2e8f0;
    font-family: 'Inter', system-ui, sans-serif;
  }
}

@layer components {
  .kpi-card {
    @apply bg-siwol-card border border-siwol-border rounded-lg p-5 flex flex-col gap-2;
  }
  
  .kpi-value {
    @apply text-4xl font-bold text-white;
  }
  
  .kpi-label {
    @apply text-xs uppercase tracking-widest text-gray-400;
  }
  
  .kpi-delta-up {
    @apply text-siwol-green text-sm font-semibold;
  }
  
  .kpi-delta-down {
    @apply text-siwol-red text-sm font-semibold;
  }
  
  .module-container {
    @apply bg-siwol-card border border-siwol-border rounded-lg p-6 mb-6;
  }
  
  .module-title {
    @apply text-siwol-green text-xs uppercase tracking-widest font-semibold mb-4;
  }
}
```

```typescript
// components/ModuleSkeleton.tsx
export function ModuleSkeleton() {
  return (
    <div className="module-container animate-pulse">
      <div className="h-4 bg-siwol-border rounded w-1/4 mb-4" />
      <div className="h-48 bg-siwol-border rounded" />
    </div>
  )
}
```

---

*Documento generado el 14/06/2026 para el proyecto ip.siwol.com.ar.*
*Stack: Next.js 14 · Supabase · Vercel · Recharts · Leaflet · Tailwind.*
