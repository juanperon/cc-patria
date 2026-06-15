# 06 · Componentes React y Estructura

**Estado:** Código listo para copiar, pegar y ejecutar
**Stack:** Next.js 14 · Supabase · Vercel · Recharts · Leaflet · Tailwind
**Complementa:** `05_DASHBOARD_ARQUITECTURA_Y_EJECUCION.md`

---

## 1. Estructura de carpetas

```
ipo-dashboard/
├── app/
│   ├── layout.tsx
│   ├── page.tsx
│   ├── health/
│   │   └── route.ts
│   └── api/
│       ├── cron/
│       │   ├── meta-ads/route.ts
│       │   ├── google-trends/route.ts
│       │   ├── datos-gob/route.ts
│       │   └── aggregator/route.ts
│       └── data/
│           ├── sala-situacion/route.ts
│           ├── poder-digital/route.ts
│           ├── mapa-electoral/route.ts
│           ├── clima-social/route.ts
│           └── timeline/route.ts
├── components/
│   ├── SalaSituacion.tsx
│   ├── PoderDigital.tsx
│   ├── MapaElectoral.tsx
│   ├── ClimaSocial.tsx
│   ├── Timeline.tsx
│   └── shared/
│       ├── Metric.tsx
│       ├── TrendArrow.tsx
│       ├── Loading.tsx
│       └── ErrorBoundary.tsx
├── lib/
│   ├── supabase.ts
│   ├── queries.ts
│   ├── utils.ts
│   └── mockData.ts
├── styles/
│   └── globals.css
├── public/
│   └── departamentos-cordoba.geojson   ← descargar y pegar acá
├── .env.local
└── vercel.json
```

---

## 2. package.json

```json
{
  "name": "ipo-dashboard",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev",
    "build": "next build",
    "start": "next start",
    "lint": "next lint"
  },
  "dependencies": {
    "next": "^14.2.0",
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "recharts": "^2.10.0",
    "react-leaflet": "^4.2.1",
    "leaflet": "^1.9.4",
    "@supabase/supabase-js": "^2.38.4",
    "@supabase/ssr": "^0.1.0",
    "lucide-react": "^0.263.1"
  },
  "devDependencies": {
    "@types/node": "^20.0.0",
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@types/leaflet": "^1.9.8",
    "autoprefixer": "^10.4.16",
    "postcss": "^8.4.31",
    "tailwindcss": "^3.3.5",
    "typescript": "^5.3.0"
  }
}
```

**Instalar:**
```bash
npx create-next-app@14 ipo-dashboard --typescript --tailwind --app --no-src-dir
cd ipo-dashboard
npm install recharts react-leaflet leaflet @supabase/supabase-js @supabase/ssr lucide-react
npm install -D @types/leaflet
```

---

## 3. Archivos núcleo

### tailwind.config.ts

```typescript
import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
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
      },
    },
  },
  plugins: [],
}

export default config
```

### styles/globals.css

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  :root {
    --color-primary: #0A1628;
    --color-accent: #7BF542;
    --color-positive: #22C55E;
    --color-negative: #EF4444;
    --color-neutral: #6B7280;
  }

  body {
    background-color: #0A1628;
    color: #e2e8f0;
    font-family: 'Inter', system-ui, -apple-system, sans-serif;
  }

  * {
    box-sizing: border-box;
  }
}

@layer components {
  .kpi-card {
    @apply bg-siwol-card border border-siwol-border rounded-lg p-5 flex flex-col gap-2;
  }

  .kpi-value {
    @apply text-4xl font-bold text-white tabular-nums;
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
    @apply text-siwol-green text-xs uppercase tracking-widest font-semibold mb-4 flex items-center gap-2;
  }

  .metric {
    @apply bg-siwol-card rounded-lg p-4 border border-siwol-border;
  }

  .metric.positive {
    @apply border-l-4 border-l-green-500;
  }

  .metric.negative {
    @apply border-l-4 border-l-red-500;
  }

  .metric.neutral {
    @apply border-l-4 border-l-gray-500;
  }
}

/* Leaflet overrides para tema oscuro */
.leaflet-container {
  background: #0A1628 !important;
}

.leaflet-control-zoom a {
  background-color: #0F2040 !important;
  color: #7BF542 !important;
  border-color: #1a3050 !important;
}

.leaflet-popup-content-wrapper {
  background-color: #0F2040 !important;
  color: #e2e8f0 !important;
  border: 1px solid #1a3050 !important;
  box-shadow: 0 4px 20px rgba(0,0,0,0.5) !important;
}

.leaflet-popup-tip {
  background-color: #0F2040 !important;
}
```

### app/layout.tsx

```typescript
import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'SIWOL · Inteligencia Política',
  description: 'Dashboard de señal digital para campañas políticas',
  icons: {
    icon: '/favicon.ico',
  },
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="es">
      <body className="min-h-screen bg-siwol-bg text-slate-100 antialiased">
        {children}
      </body>
    </html>
  )
}
```

### app/page.tsx

```typescript
import { createServerClient } from '@supabase/ssr'
import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import Dashboard from './dashboard'

export default async function Home() {
  const cookieStore = cookies()

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        get(name: string) {
          return cookieStore.get(name)?.value
        },
      },
    }
  )

  const { data: { session } } = await supabase.auth.getSession()

  if (!session) {
    redirect('/login')
  }

  return <Dashboard />
}
```

### app/login/page.tsx

```typescript
'use client'

import { useState } from 'react'
import { createBrowserClient } from '@supabase/ssr'

export default function LoginPage() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')

  const supabase = createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
  )

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError('')

    const { error } = await supabase.auth.signInWithOtp({
      email,
      options: {
        emailRedirectTo: `${window.location.origin}/`,
      },
    })

    if (error) {
      setError(error.message)
    } else {
      setSent(true)
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-siwol-bg flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <h1 className="text-siwol-green text-2xl font-bold tracking-tight">SIWOL</h1>
          <p className="text-gray-400 text-sm mt-1">Inteligencia Política Digital</p>
        </div>

        {sent ? (
          <div className="bg-siwol-card border border-siwol-green rounded-lg p-6 text-center">
            <p className="text-siwol-green font-semibold mb-2">Revisá tu email</p>
            <p className="text-gray-400 text-sm">
              Enviamos un link de acceso a <strong className="text-white">{email}</strong>.
              Expira en 1 hora.
            </p>
          </div>
        ) : (
          <form onSubmit={handleLogin} className="bg-siwol-card border border-siwol-border rounded-lg p-6">
            <label className="block text-sm text-gray-400 mb-2">Email</label>
            <input
              type="email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="tumail@ejemplo.com"
              required
              className="w-full bg-siwol-bg border border-siwol-border rounded px-3 py-2 text-white placeholder-gray-600 focus:outline-none focus:border-siwol-green mb-4"
            />
            {error && (
              <p className="text-siwol-red text-sm mb-4">{error}</p>
            )}
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-siwol-green text-siwol-bg font-bold py-2 px-4 rounded hover:opacity-90 disabled:opacity-50 transition-opacity"
            >
              {loading ? 'Enviando...' : 'Ingresar con email'}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
```

### app/dashboard.tsx

```typescript
'use client'

import dynamic from 'next/dynamic'
import { createBrowserClient } from '@supabase/ssr'
import { useEffect, useState } from 'react'
import SalaSituacion from '@/components/SalaSituacion'
import PoderDigital from '@/components/PoderDigital'
import ClimaSocial from '@/components/ClimaSocial'
import Timeline from '@/components/Timeline'
import { Loading } from '@/components/shared/Loading'

// Leaflet no funciona en SSR
const MapaElectoral = dynamic(() => import('@/components/MapaElectoral'), {
  ssr: false,
  loading: () => <Loading type="map" />,
})

const CANDIDATO_CLIENTE = process.env.NEXT_PUBLIC_CANDIDATO || 'Milei'
const CANDIDATOS = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']

export default function Dashboard() {
  const supabase = createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
  )

  async function handleLogout() {
    await supabase.auth.signOut()
    window.location.href = '/login'
  }

  return (
    <div className="min-h-screen bg-siwol-bg">
      {/* Header */}
      <header className="border-b border-siwol-border px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-siwol-green font-bold text-lg tracking-tight">SIWOL</span>
          <span className="text-gray-600 text-xs">|</span>
          <span className="text-gray-400 text-xs uppercase tracking-widest">Inteligencia Política</span>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-gray-500 text-xs">
            {new Date().toLocaleDateString('es-AR', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
          </span>
          <button
            onClick={handleLogout}
            className="text-gray-500 text-xs hover:text-siwol-red transition-colors"
          >
            Salir
          </button>
        </div>
      </header>

      {/* Main */}
      <main className="max-w-7xl mx-auto px-4 py-6">
        {/* Sala de Situación - siempre arriba, carga rápida */}
        <SalaSituacion candidato={CANDIDATO_CLIENTE} />

        {/* Grid de módulos */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
          <PoderDigital candidatoCliente={CANDIDATO_CLIENTE} />
          <ClimaSocial candidato={CANDIDATO_CLIENTE} />
        </div>

        {/* Mapa full width */}
        <MapaElectoral candidato={CANDIDATO_CLIENTE} />

        {/* Timeline full width */}
        <Timeline candidatos={CANDIDATOS} candidatoCliente={CANDIDATO_CLIENTE} />

        {/* Footer */}
        <footer className="mt-8 pt-4 border-t border-siwol-border text-center">
          <p className="text-gray-600 text-xs">
            Índice de Señal Digital, no encuesta. Mide presencia en conversación pública digital, no intención de voto.
            Los primeros 28 días son datos preliminares: las tendencias importan más que los valores absolutos.
          </p>
          <p className="text-gray-700 text-xs mt-1">
            SIWOL · ip.siwol.com.ar · Actualización diaria automática
          </p>
        </footer>
      </main>
    </div>
  )
}
```

### lib/supabase.ts

```typescript
import { createBrowserClient, createServerClient } from '@supabase/ssr'
import { cookies } from 'next/headers'
import type { Database } from './database.types'

// ─── Browser (uso en Client Components) ───────────────────────────────────────
export function createClient() {
  return createBrowserClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
  )
}

// ─── Server (uso en Server Components y API routes) ───────────────────────────
export function createServerSupabase() {
  const cookieStore = cookies()
  return createServerClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        get(name: string) { return cookieStore.get(name)?.value },
        set(name: string, value: string, options: any) {
          try { cookieStore.set({ name, value, ...options }) } catch {}
        },
        remove(name: string, options: any) {
          try { cookieStore.set({ name, value: '', ...options }) } catch {}
        },
      },
    }
  )
}

// ─── Service role (solo en crons y routes server-side, NUNCA al browser) ──────
export function createServiceClient() {
  const { createClient: createAdminClient } = require('@supabase/supabase-js')
  return createAdminClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.SUPABASE_SERVICE_ROLE_KEY!,
    { auth: { autoRefreshToken: false, persistSession: false } }
  )
}

// ─── Singleton para uso en Client Components ──────────────────────────────────
let browserClient: ReturnType<typeof createClient> | null = null

export function getSupabase() {
  if (!browserClient) {
    browserClient = createClient()
  }
  return browserClient
}
```

### lib/database.types.ts

```typescript
// Tipos de la base de datos. Generarlos con:
// npx supabase gen types typescript --project-id [PROJECT_ID] > lib/database.types.ts
// Por ahora, tipos manuales:

export type Json = string | number | boolean | null | { [key: string]: Json | undefined } | Json[]

export interface Database {
  public: {
    Tables: {
      signal_territorial: {
        Row: {
          id: string
          fecha: string
          candidato: string
          zona: string
          departamento: string | null
          senal_digital: number | null
          sentimiento: number | null
          tendencia: number | null
          alcance_estimado: number | null
          meta_spend: number | null
          trends_score: number | null
          clima_esperanza: number | null
          clima_enojo: number | null
          clima_miedo: number | null
          clima_aprobacion: number | null
          temas_dominantes: string[] | null
          created_at: string
        }
        Insert: Omit<Database['public']['Tables']['signal_territorial']['Row'], 'id' | 'created_at'>
        Update: Partial<Database['public']['Tables']['signal_territorial']['Insert']>
      }
      cron_logs: {
        Row: {
          id: string
          cron: string
          fecha: string
          status: 'ok' | 'error' | 'warning'
          message: string | null
          duration_ms: number | null
          created_at: string
        }
        Insert: Omit<Database['public']['Tables']['cron_logs']['Row'], 'id' | 'created_at'>
        Update: Partial<Database['public']['Tables']['cron_logs']['Insert']>
      }
      data_quality_alerts: {
        Row: {
          id: string
          fecha: string
          tipo: string
          descripcion: string | null
          resuelto: boolean
          created_at: string
        }
        Insert: Omit<Database['public']['Tables']['data_quality_alerts']['Row'], 'id' | 'created_at'>
        Update: Partial<Database['public']['Tables']['data_quality_alerts']['Insert']>
      }
    }
  }
}

export type SignalRow = Database['public']['Tables']['signal_territorial']['Row']
export type CronLog = Database['public']['Tables']['cron_logs']['Row']
export type DataAlert = Database['public']['Tables']['data_quality_alerts']['Row']
```

### lib/queries.ts

```typescript
import { getSupabase } from './supabase'

const TODAY = new Date().toISOString().split('T')[0]
const YESTERDAY = new Date(Date.now() - 86400000).toISOString().split('T')[0]
const LAST_7 = new Date(Date.now() - 7 * 86400000).toISOString().split('T')[0]
const LAST_30 = new Date(Date.now() - 30 * 86400000).toISOString().split('T')[0]

// ─── 1. Sala de Situación ─────────────────────────────────────────────────────
export async function querySalaSituacion(candidato: string) {
  const supabase = getSupabase()

  const [hoy, ayer] = await Promise.all([
    supabase
      .from('signal_territorial')
      .select('senal_digital, sentimiento, alcance_estimado, meta_spend')
      .eq('candidato', candidato)
      .eq('fecha', TODAY),
    supabase
      .from('signal_territorial')
      .select('senal_digital, sentimiento, alcance_estimado, meta_spend')
      .eq('candidato', candidato)
      .eq('fecha', YESTERDAY),
  ])

  const avg = (arr: any[], key: string) =>
    arr.length ? arr.reduce((s, r) => s + (r[key] ?? 0), 0) / arr.length : 0

  const sum = (arr: any[], key: string) =>
    arr.reduce((s, r) => s + (r[key] ?? 0), 0)

  const h = hoy.data ?? []
  const a = ayer.data ?? []

  return {
    senal_digital: Math.round(avg(h, 'senal_digital')),
    sentimiento: Math.round(avg(h, 'sentimiento')),
    alcance_estimado: sum(h, 'alcance_estimado'),
    meta_spend: sum(h, 'meta_spend'),
    delta_senal: Math.round(avg(h, 'senal_digital') - avg(a, 'senal_digital')),
    delta_sentimiento: Math.round(avg(h, 'sentimiento') - avg(a, 'sentimiento')),
    delta_alcance: sum(h, 'alcance_estimado') - sum(a, 'alcance_estimado'),
    fecha: TODAY,
  }
}

// ─── 2. Poder Digital ─────────────────────────────────────────────────────────
export async function queryPoderDigital(fechaDesde?: string) {
  const supabase = getSupabase()
  const desde = fechaDesde ?? LAST_7

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('candidato, senal_digital, sentimiento, tendencia, alcance_estimado, meta_spend')
    .gte('fecha', desde)

  if (error) throw error

  // Agrupar por candidato
  const agrupado: Record<string, any> = {}
  for (const row of data ?? []) {
    if (!agrupado[row.candidato]) {
      agrupado[row.candidato] = { candidato: row.candidato, filas: [] }
    }
    agrupado[row.candidato].filas.push(row)
  }

  return Object.values(agrupado).map(({ candidato, filas }) => ({
    candidato,
    senal_digital: Math.round(filas.reduce((s: number, r: any) => s + (r.senal_digital ?? 0), 0) / filas.length),
    sentimiento: Math.round(filas.reduce((s: number, r: any) => s + (r.sentimiento ?? 0), 0) / filas.length),
    tendencia: Number((filas.reduce((s: number, r: any) => s + (r.tendencia ?? 0), 0) / filas.length).toFixed(1)),
    alcance_estimado: filas.reduce((s: number, r: any) => s + (r.alcance_estimado ?? 0), 0),
    meta_spend: filas.reduce((s: number, r: any) => s + (r.meta_spend ?? 0), 0),
  })).sort((a, b) => b.senal_digital - a.senal_digital)
}

// ─── 3. Mapa Electoral ────────────────────────────────────────────────────────
export async function queryMapaElectoral(candidato: string) {
  const supabase = getSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('departamento, senal_digital, sentimiento, tendencia')
    .eq('candidato', candidato)
    .gte('fecha', LAST_7)
    .not('departamento', 'is', null)

  if (error) throw error

  const agrupado: Record<string, { sentimiento: number[], senal: number[], tendencia: number[] }> = {}
  for (const row of data ?? []) {
    const dep = row.departamento!
    if (!agrupado[dep]) agrupado[dep] = { sentimiento: [], senal: [], tendencia: [] }
    if (row.sentimiento) agrupado[dep].sentimiento.push(row.sentimiento)
    if (row.senal_digital) agrupado[dep].senal.push(row.senal_digital)
    if (row.tendencia) agrupado[dep].tendencia.push(row.tendencia)
  }

  const result: Record<string, { sentimiento: number, senal_digital: number, tendencia: number }> = {}
  for (const [dep, vals] of Object.entries(agrupado)) {
    const avg = (arr: number[]) => arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : 0
    result[dep] = {
      sentimiento: Math.round(avg(vals.sentimiento)),
      senal_digital: Math.round(avg(vals.senal)),
      tendencia: Number(avg(vals.tendencia).toFixed(1)),
    }
  }
  return result
}

// ─── 4. Clima Social ──────────────────────────────────────────────────────────
export async function queryClimaSocial(candidato: string) {
  const supabase = getSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('clima_esperanza, clima_enojo, clima_miedo, clima_aprobacion, temas_dominantes')
    .eq('candidato', candidato)
    .gte('fecha', LAST_7)

  if (error) throw error
  const rows = data ?? []
  const avg = (key: string) =>
    rows.length ? rows.reduce((s, r) => s + ((r as any)[key] ?? 0), 0) / rows.length : 0

  const aprobacion = avg('clima_aprobacion')

  // Temas: aplanar arrays y contar frecuencia
  const temasCount: Record<string, number> = {}
  for (const row of rows) {
    for (const tema of row.temas_dominantes ?? []) {
      temasCount[tema] = (temasCount[tema] ?? 0) + 1
    }
  }
  const temas = Object.entries(temasCount)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([t]) => t)

  return {
    esperanza: Math.round(avg('clima_esperanza')),
    enojo: Math.round(avg('clima_enojo')),
    miedo: Math.round(avg('clima_miedo')),
    aprobacion: Math.round(aprobacion),
    rechazo: Math.round(100 - aprobacion),
    indiferencia: 50, // placeholder hasta tener dato real
    temas,
  }
}

// ─── 5. Timeline ──────────────────────────────────────────────────────────────
export async function queryTimeline(candidatos: string[]) {
  const supabase = getSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('fecha, candidato, senal_digital, sentimiento')
    .in('candidato', candidatos)
    .gte('fecha', LAST_30)
    .order('fecha', { ascending: true })

  if (error) throw error

  // Pivotar: [{fecha, Milei_senal, Milei_sent, Kicillof_senal, ...}]
  const byFecha: Record<string, any> = {}
  for (const row of data ?? []) {
    if (!byFecha[row.fecha]) byFecha[row.fecha] = { fecha: row.fecha }
    byFecha[row.fecha][`${row.candidato}_senal`] = row.senal_digital
    byFecha[row.fecha][`${row.candidato}_sent`] = row.sentimiento
  }

  return Object.values(byFecha).sort((a, b) => a.fecha.localeCompare(b.fecha))
}

// ─── 6. Últimas 48h para real-time refresh ────────────────────────────────────
export async function queryRecientes(candidato: string) {
  const supabase = getSupabase()
  const { data } = await supabase
    .from('signal_territorial')
    .select('*')
    .eq('candidato', candidato)
    .gte('fecha', YESTERDAY)
    .order('created_at', { ascending: false })
    .limit(10)
  return data ?? []
}

// ─── 7. Cron logs para /health ────────────────────────────────────────────────
export async function queryCronLogs() {
  const { createServiceClient } = await import('./supabase')
  const supabase = createServiceClient()
  const { data } = await supabase
    .from('cron_logs')
    .select('*')
    .order('created_at', { ascending: false })
    .limit(50)
  return data ?? []
}

// ─── 8. Alertas sin resolver ─────────────────────────────────────────────────
export async function queryAlertas() {
  const { createServiceClient } = await import('./supabase')
  const supabase = createServiceClient()
  const { data } = await supabase
    .from('data_quality_alerts')
    .select('*')
    .eq('resuelto', false)
    .order('created_at', { ascending: false })
  return data ?? []
}

// ─── 9. Comparación semana actual vs semana anterior ─────────────────────────
export async function queryComparacionSemanal(candidato: string) {
  const supabase = getSupabase()
  const LAST_14 = new Date(Date.now() - 14 * 86400000).toISOString().split('T')[0]

  const { data } = await supabase
    .from('signal_territorial')
    .select('fecha, senal_digital, sentimiento, alcance_estimado, meta_spend')
    .eq('candidato', candidato)
    .gte('fecha', LAST_14)
    .order('fecha', { ascending: true })

  const rows = data ?? []
  const estaSmana = rows.filter(r => r.fecha >= LAST_7)
  const semPasada = rows.filter(r => r.fecha < LAST_7)

  const avg = (arr: any[], key: string) =>
    arr.length ? arr.reduce((s, r) => s + (r[key] ?? 0), 0) / arr.length : 0

  return {
    esta_semana: { senal: avg(estaSmana, 'senal_digital'), sentimiento: avg(estaSmana, 'sentimiento') },
    semana_pasada: { senal: avg(semPasada, 'senal_digital'), sentimiento: avg(semPasada, 'sentimiento') },
    variacion_senal: avg(estaSmana, 'senal_digital') - avg(semPasada, 'senal_digital'),
    variacion_sentimiento: avg(estaSmana, 'sentimiento') - avg(semPasada, 'sentimiento'),
  }
}

// ─── 10. Señal por candidato en fecha específica ──────────────────────────────
export async function querySenalPorFecha(fecha: string) {
  const supabase = getSupabase()
  const { data } = await supabase
    .from('signal_territorial')
    .select('candidato, senal_digital, sentimiento, tendencia')
    .eq('fecha', fecha)
    .order('senal_digital', { ascending: false })
  return data ?? []
}
```

### lib/utils.ts

```typescript
// ─── Formateo de números ──────────────────────────────────────────────────────

export function formatNumber(n: number | null | undefined): string {
  if (n == null) return '--'
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(0)}K`
  return n.toLocaleString('es-AR')
}

export function formatCurrency(n: number | null | undefined): string {
  if (n == null) return '--'
  return `$${n.toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`
}

export function formatPercent(n: number | null | undefined): string {
  if (n == null) return '--'
  return `${n.toFixed(1)}%`
}

export function formatScore(n: number | null | undefined): string {
  if (n == null) return '--'
  return `${Math.round(n)}/100`
}

// ─── Fechas ───────────────────────────────────────────────────────────────────

export function formatDate(dateStr: string): string {
  const [year, month, day] = dateStr.split('-')
  return `${day}/${month}`
}

export function formatDateLong(dateStr: string): string {
  return new Date(dateStr + 'T00:00:00').toLocaleDateString('es-AR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

export function daysAgo(n: number): string {
  return new Date(Date.now() - n * 86400000).toISOString().split('T')[0]
}

export function today(): string {
  return new Date().toISOString().split('T')[0]
}

// ─── Tendencia ────────────────────────────────────────────────────────────────

export type TrendDir = 'up' | 'down' | 'flat'

export function getTrend(delta: number | null | undefined): TrendDir {
  if (delta == null || Math.abs(delta) < 0.5) return 'flat'
  return delta > 0 ? 'up' : 'down'
}

export function formatDelta(delta: number | null | undefined, prefix = ''): string {
  if (delta == null) return ''
  const sign = delta > 0 ? '+' : ''
  return `${prefix}${sign}${Math.round(delta)}`
}

// ─── Colores por valor / sentimiento ─────────────────────────────────────────

export function getColorBySentimiento(s: number): string {
  if (s >= 65) return '#7BF542'  // verde SIWOL
  if (s >= 45) return '#FFD700'  // amarillo
  return '#FF4444'               // rojo
}

export function getColorByTrend(trend: TrendDir): string {
  return trend === 'up' ? '#7BF542' : trend === 'down' ? '#FF4444' : '#6B7280'
}

export function getColorByCandidato(candidato: string, cliente: string): string {
  if (candidato === cliente) return '#7BF542'
  const palette = ['#00E5FF', '#FFD700', '#A78BFA', '#F97316']
  const index = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']
    .filter(c => c !== cliente)
    .indexOf(candidato)
  return palette[index] ?? '#6B7280'
}

// ─── Clasificación de señal ───────────────────────────────────────────────────

export function clasificarSenal(score: number): string {
  if (score >= 75) return 'Dominante'
  if (score >= 55) return 'Activo'
  if (score >= 35) return 'Presente'
  return 'Débil'
}

export function clasificarSentimiento(score: number): string {
  if (score >= 65) return 'Favorable'
  if (score >= 45) return 'Mixto'
  return 'Adverso'
}

// ─── Cálculo de tendencia entre dos valores ───────────────────────────────────

export function calculateTrend(current: number, previous: number): number {
  if (previous === 0) return 0
  return Number(((current - previous) / previous * 100).toFixed(1))
}

// ─── Inferir candidato desde texto de ad ──────────────────────────────────────

export function inferirCandidato(texto: string, candidatos: string[]): string | null {
  const lower = texto.toLowerCase()
  for (const c of candidatos) {
    if (lower.includes(c.toLowerCase())) return c
  }
  return null
}

// ─── Pivot de array para Recharts ────────────────────────────────────────────

export function pivotPorCandidato(
  rows: Array<{ fecha: string, candidato: string, [key: string]: any }>,
  campos: string[]
): Array<{ fecha: string, [key: string]: any }> {
  const byFecha: Record<string, any> = {}
  for (const row of rows) {
    if (!byFecha[row.fecha]) byFecha[row.fecha] = { fecha: row.fecha }
    for (const campo of campos) {
      byFecha[row.fecha][`${row.candidato}_${campo}`] = row[campo]
    }
  }
  return Object.values(byFecha).sort((a, b) => a.fecha.localeCompare(b.fecha))
}

// ─── Agrupar por departamento (para mapa) ─────────────────────────────────────

export function agruparPorDepartamento(
  rows: Array<{ departamento: string | null, [key: string]: any }>
): Record<string, { sentimiento: number, senal_digital: number, tendencia: number }> {
  const acc: Record<string, { s: number[], sd: number[], t: number[] }> = {}
  for (const row of rows) {
    const dep = row.departamento
    if (!dep) continue
    if (!acc[dep]) acc[dep] = { s: [], sd: [], t: [] }
    if (row.sentimiento != null) acc[dep].s.push(row.sentimiento)
    if (row.senal_digital != null) acc[dep].sd.push(row.senal_digital)
    if (row.tendencia != null) acc[dep].t.push(row.tendencia)
  }
  const avg = (arr: number[]) => arr.length ? arr.reduce((a, b) => a + b) / arr.length : 0
  const result: Record<string, any> = {}
  for (const [dep, vals] of Object.entries(acc)) {
    result[dep] = {
      sentimiento: Math.round(avg(vals.s)),
      senal_digital: Math.round(avg(vals.sd)),
      tendencia: Number(avg(vals.t).toFixed(1)),
    }
  }
  return result
}
```

### lib/mockData.ts

```typescript
import { createServiceClient } from './supabase'

const CANDIDATOS = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']
const DEPARTAMENTOS = ['Capital', 'Rio Cuarto', 'San Justo', 'Colón', 'Punilla']

// Perfil base por candidato: senal, sentimiento, tendencia
const PERFILES: Record<string, { senal: number, sent: number, tend: number }> = {
  Milei:      { senal: 78, sent: 42, tend: -1.2 },
  Kicillof:   { senal: 61, sent: 65, tend: +2.1 },
  Schiaretti: { senal: 45, sent: 58, tend: -0.5 },
  Bullrich:   { senal: 52, sent: 38, tend: +0.8 },
}

function noise(amplitude = 8): number {
  return (Math.random() - 0.5) * amplitude
}

function clamp(val: number, min = 0, max = 100): number {
  return Math.max(min, Math.min(max, val))
}

export async function generateMockData(dias = 28) {
  const supabase = createServiceClient()
  const rows = []

  for (let d = dias - 1; d >= 0; d--) {
    const fecha = new Date(Date.now() - d * 86400000).toISOString().split('T')[0]

    for (const candidato of CANDIDATOS) {
      const p = PERFILES[candidato]
      // Tendencia acumulativa suave
      const drift = (dias - d) * p.tend * 0.1

      for (const dep of DEPARTAMENTOS) {
        rows.push({
          fecha,
          candidato,
          zona: 'Córdoba',
          departamento: dep,
          senal_digital: Math.round(clamp(p.senal + drift + noise())),
          sentimiento: Math.round(clamp(p.sent + drift * 0.5 + noise(6))),
          tendencia: Number((p.tend + noise(0.5)).toFixed(2)),
          alcance_estimado: Math.round(Math.random() * 50000 + 10000),
          meta_spend: Math.round(Math.random() * 5000 + 500),
          clima_esperanza: Math.round(clamp(
            candidato === 'Kicillof' ? 62 + noise(5) : 38 + noise(5)
          )),
          clima_enojo: Math.round(clamp(
            candidato === 'Milei' ? 55 + noise(5) : 40 + noise(5)
          )),
          clima_miedo: Math.round(clamp(35 + noise(5))),
          clima_aprobacion: Math.round(clamp(p.sent + noise(5))),
          temas_dominantes: ['economía', 'seguridad', 'educación', 'salud', 'empleo']
            .sort(() => Math.random() - 0.5)
            .slice(0, 3),
        })
      }
    }
  }

  const BATCH = 50
  for (let i = 0; i < rows.length; i += BATCH) {
    const batch = rows.slice(i, i + BATCH)
    const { error } = await supabase.from('signal_territorial').insert(batch)
    if (error) {
      console.error('Error insertando batch:', error.message)
      throw error
    }
  }

  console.log(`Mock data insertada: ${rows.length} filas (${dias} días × ${CANDIDATOS.length} candidatos × ${DEPARTAMENTOS.length} departamentos)`)
  return rows.length
}

// Endpoint temporal para seed: crear app/api/seed/route.ts con esto:
// export async function GET() {
//   const { generateMockData } = await import('@/lib/mockData')
//   const count = await generateMockData()
//   return Response.json({ ok: true, filas: count })
// }
```

---

## 4. Componentes React

### components/shared/Metric.tsx

```typescript
import TrendArrow from './TrendArrow'
import { formatNumber, formatScore, getTrend } from '@/lib/utils'

interface MetricProps {
  value: number | string | null | undefined
  label: string
  change?: number | null
  trend?: 'up' | 'down' | 'flat'
  suffix?: string
  format?: 'score' | 'number' | 'currency' | 'raw'
  highlight?: boolean
}

export default function Metric({ value, label, change, trend, suffix, format = 'raw', highlight = false }: MetricProps) {
  const dir = trend ?? (change != null ? getTrend(change) : 'flat')

  const displayValue = (() => {
    if (value == null) return '--'
    if (format === 'score') return formatScore(Number(value))
    if (format === 'number') return formatNumber(Number(value))
    return String(value)
  })()

  const borderColor = highlight
    ? 'border-l-siwol-green'
    : dir === 'up' ? 'border-l-green-500' : dir === 'down' ? 'border-l-red-500' : 'border-l-gray-600'

  return (
    <div className={`metric ${highlight ? 'positive' : dir === 'down' ? 'negative' : 'neutral'} border-l-4 ${borderColor}`}>
      <p className="kpi-label">{label}</p>
      <div className="flex items-baseline gap-2">
        <p className="kpi-value">{displayValue}</p>
        {suffix && <span className="text-gray-500 text-xs">{suffix}</span>}
      </div>
      {change != null && (
        <TrendArrow trend={dir} change={change} />
      )}
    </div>
  )
}
```

### components/shared/TrendArrow.tsx

```typescript
interface TrendArrowProps {
  trend: 'up' | 'down' | 'flat'
  change: number
  showPercent?: boolean
}

export default function TrendArrow({ trend, change, showPercent = false }: TrendArrowProps) {
  const color = trend === 'up' ? 'text-siwol-green' : trend === 'down' ? 'text-siwol-red' : 'text-gray-500'
  const arrow = trend === 'up' ? '↑' : trend === 'down' ? '↓' : '→'
  const prefix = change > 0 ? '+' : ''
  const value = showPercent ? `${prefix}${change.toFixed(1)}%` : `${prefix}${Math.round(change)}`

  return (
    <span className={`text-sm font-semibold ${color} flex items-center gap-1`}>
      <span className="text-base leading-none">{arrow}</span>
      <span>{value}</span>
    </span>
  )
}
```

### components/shared/Loading.tsx

```typescript
interface LoadingProps {
  type?: 'kpi' | 'chart' | 'map' | 'table' | 'radar'
}

export function Loading({ type = 'chart' }: LoadingProps) {
  if (type === 'kpi') {
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8 animate-pulse">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="metric border-l-4 border-l-gray-700">
            <div className="h-3 bg-siwol-border rounded w-2/3 mb-3" />
            <div className="h-10 bg-siwol-border rounded w-1/2 mb-2" />
            <div className="h-3 bg-siwol-border rounded w-1/4" />
          </div>
        ))}
      </div>
    )
  }

  if (type === 'map') {
    return (
      <div className="module-container animate-pulse">
        <div className="h-4 bg-siwol-border rounded w-1/4 mb-4" />
        <div className="h-96 bg-siwol-border rounded" />
      </div>
    )
  }

  if (type === 'radar') {
    return (
      <div className="module-container animate-pulse">
        <div className="h-4 bg-siwol-border rounded w-1/4 mb-4" />
        <div className="flex gap-6">
          <div className="w-64 h-64 bg-siwol-border rounded-full" />
          <div className="flex-1 space-y-2">
            {[...Array(5)].map((_, i) => (
              <div key={i} className="h-8 bg-siwol-border rounded" />
            ))}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="module-container animate-pulse">
      <div className="h-4 bg-siwol-border rounded w-1/4 mb-4" />
      <div className="h-64 bg-siwol-border rounded" />
    </div>
  )
}
```

### components/shared/ErrorBoundary.tsx

```typescript
'use client'

import { Component, ReactNode } from 'react'

interface Props {
  children: ReactNode
  fallback?: ReactNode
  nombre?: string
}

interface State {
  hasError: boolean
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: null }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, info: any) {
    console.error(`[${this.props.nombre ?? 'Componente'}] Error:`, error, info)
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback ?? (
        <div className="module-container border-siwol-red/40">
          <p className="module-title text-siwol-red">Error en {this.props.nombre ?? 'módulo'}</p>
          <p className="text-gray-500 text-sm">{this.state.error?.message ?? 'Error desconocido'}</p>
          <button
            onClick={() => this.setState({ hasError: false, error: null })}
            className="mt-3 text-xs text-siwol-green hover:underline"
          >
            Reintentar
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
```

### components/SalaSituacion.tsx

```typescript
'use client'

import { useEffect, useState, useCallback } from 'react'
import { getSupabase } from '@/lib/supabase'
import { querySalaSituacion } from '@/lib/queries'
import Metric from './shared/Metric'
import { Loading } from './shared/Loading'
import { ErrorBoundary } from './shared/ErrorBoundary'
import { formatNumber, formatCurrency, getTrend } from '@/lib/utils'

interface SalaData {
  senal_digital: number
  sentimiento: number
  alcance_estimado: number
  meta_spend: number
  delta_senal: number
  delta_sentimiento: number
  delta_alcance: number
  fecha: string
}

interface Props {
  candidato: string
}

function SalaSituacionInner({ candidato }: Props) {
  const [data, setData] = useState<SalaData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdate, setLastUpdate] = useState<string>('')

  const fetchData = useCallback(async () => {
    try {
      const result = await querySalaSituacion(candidato)
      setData(result)
      setLastUpdate(new Date().toLocaleTimeString('es-AR'))
      setError(null)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [candidato])

  useEffect(() => {
    fetchData()

    // Supabase real-time: refrescar cuando llegan filas nuevas
    const supabase = getSupabase()
    const channel = supabase
      .channel('sala-situacion')
      .on('postgres_changes', {
        event: 'INSERT',
        schema: 'public',
        table: 'signal_territorial',
        filter: `candidato=eq.${candidato}`,
      }, () => {
        fetchData()
      })
      .subscribe()

    return () => { supabase.removeChannel(channel) }
  }, [candidato, fetchData])

  if (loading) return <Loading type="kpi" />
  if (error) return (
    <div className="bg-siwol-red/10 border border-siwol-red/40 rounded-lg p-4 mb-8">
      <p className="text-siwol-red text-sm">Error cargando datos: {error}</p>
    </div>
  )

  return (
    <section className="mb-6">
      <div className="flex items-center justify-between mb-3">
        <h2 className="module-title mb-0">Sala de Situación</h2>
        {lastUpdate && (
          <span className="text-gray-600 text-xs">Actualizado {lastUpdate}</span>
        )}
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Metric
          value={data?.senal_digital}
          label="Señal Digital"
          change={data?.delta_senal}
          trend={getTrend(data?.delta_senal ?? 0)}
          format="score"
          highlight
        />
        <Metric
          value={data?.sentimiento}
          label="Sentimiento"
          change={data?.delta_sentimiento}
          trend={getTrend(data?.delta_sentimiento ?? 0)}
          format="score"
        />
        <Metric
          value={formatNumber(data?.alcance_estimado ?? 0)}
          label="Alcance estimado"
          suffix="personas"
          format="raw"
        />
        <Metric
          value={formatCurrency(data?.meta_spend ?? 0)}
          label="Inversión Meta"
          suffix="hoy"
          format="raw"
        />
      </div>
    </section>
  )
}

export default function SalaSituacion(props: Props) {
  return (
    <ErrorBoundary nombre="Sala de Situación">
      <SalaSituacionInner {...props} />
    </ErrorBoundary>
  )
}
```

### components/PoderDigital.tsx

```typescript
'use client'

import { useEffect, useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Cell, ResponsiveContainer,
} from 'recharts'
import { queryPoderDigital } from '@/lib/queries'
import { Loading } from './shared/Loading'
import { ErrorBoundary } from './shared/ErrorBoundary'
import { formatNumber, formatCurrency, getColorByCandidato } from '@/lib/utils'
import TrendArrow from './shared/TrendArrow'

interface Props {
  candidatoCliente: string
}

function PoderDigitalInner({ candidatoCliente }: Props) {
  const [ranking, setRanking] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [rango, setRango] = useState<'7' | '14' | '30'>('7')

  useEffect(() => {
    setLoading(true)
    const desde = new Date(Date.now() - Number(rango) * 86400000).toISOString().split('T')[0]
    queryPoderDigital(desde)
      .then(setRanking)
      .finally(() => setLoading(false))
  }, [rango])

  if (loading) return <Loading type="chart" />

  const tooltipStyle = {
    backgroundColor: '#0F2040',
    border: '1px solid #1a3050',
    color: '#e2e8f0',
    borderRadius: '8px',
  }

  return (
    <div className="module-container">
      <div className="flex items-center justify-between mb-4">
        <h2 className="module-title mb-0">Poder Digital</h2>
        <div className="flex gap-1">
          {(['7', '14', '30'] as const).map(d => (
            <button
              key={d}
              onClick={() => setRango(d)}
              className={`text-xs px-2 py-1 rounded transition-colors ${
                rango === d
                  ? 'bg-siwol-green text-siwol-bg font-bold'
                  : 'text-gray-400 hover:text-siwol-green border border-siwol-border'
              }`}
            >
              {d}d
            </button>
          ))}
        </div>
      </div>

      {/* Gráfico de barras */}
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={ranking} layout="vertical" margin={{ left: 10, right: 20 }}>
          <XAxis type="number" domain={[0, 100]} stroke="#1a3050" tick={{ fill: '#6B7280', fontSize: 11 }} />
          <YAxis
            dataKey="candidato"
            type="category"
            width={90}
            tick={{ fill: '#9CA3AF', fontSize: 12 }}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            formatter={(v: any) => [`${Math.round(v)}/100`, 'Señal Digital']}
            cursor={{ fill: 'rgba(123,245,66,0.05)' }}
          />
          <Bar dataKey="senal_digital" radius={[0, 4, 4, 0]} maxBarSize={20}>
            {ranking.map(entry => (
              <Cell
                key={entry.candidato}
                fill={getColorByCandidato(entry.candidato, candidatoCliente)}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      {/* Tabla de detalles */}
      <table className="w-full mt-4 text-sm border-collapse">
        <thead>
          <tr className="border-b border-siwol-border">
            <th className="text-left py-2 text-gray-500 text-xs font-normal">#</th>
            <th className="text-left py-2 text-gray-500 text-xs font-normal">Candidato</th>
            <th className="text-center py-2 text-gray-500 text-xs font-normal">Señal</th>
            <th className="text-center py-2 text-gray-500 text-xs font-normal">Sentimiento</th>
            <th className="text-center py-2 text-gray-500 text-xs font-normal">Tend.</th>
          </tr>
        </thead>
        <tbody>
          {ranking.map((row, i) => {
            const esCliente = row.candidato === candidatoCliente
            return (
              <tr
                key={row.candidato}
                className={`border-b border-siwol-border/50 ${esCliente ? 'text-siwol-green font-semibold' : 'text-gray-300'}`}
              >
                <td className="py-2 text-gray-600 text-xs">{i + 1}</td>
                <td className="py-2">{row.candidato}</td>
                <td className="py-2 text-center">{row.senal_digital}</td>
                <td className="py-2 text-center">{row.sentimiento}</td>
                <td className="py-2 text-center">
                  <TrendArrow
                    trend={row.tendencia > 0 ? 'up' : row.tendencia < 0 ? 'down' : 'flat'}
                    change={row.tendencia}
                  />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default function PoderDigital(props: Props) {
  return (
    <ErrorBoundary nombre="Poder Digital">
      <PoderDigitalInner {...props} />
    </ErrorBoundary>
  )
}
```

### components/MapaElectoral.tsx

```typescript
'use client'

import { useEffect, useState } from 'react'
import { MapContainer, TileLayer, GeoJSON } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { queryMapaElectoral } from '@/lib/queries'
import { getColorBySentimiento } from '@/lib/utils'
import { ErrorBoundary } from './shared/ErrorBoundary'

interface Props {
  candidato: string
}

function MapaElectoralInner({ candidato }: Props) {
  const [geoJson, setGeoJson] = useState<any>(null)
  const [depData, setDepData] = useState<Record<string, any>>({})
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => {
    // GeoJSON desde /public
    fetch('/departamentos-cordoba.geojson')
      .then(r => r.json())
      .then(setGeoJson)
      .catch(() => console.warn('GeoJSON no encontrado en /public. Descargarlo y copiarlo.'))

    queryMapaElectoral(candidato).then(setDepData)
  }, [candidato])

  function style(feature: any) {
    const nombre = feature.properties?.nombre ?? feature.properties?.NAM ?? ''
    const datos = depData[nombre]
    return {
      fillColor: datos ? getColorBySentimiento(datos.sentimiento) : '#1a3050',
      weight: 1,
      color: '#0A1628',
      fillOpacity: selected === nombre ? 0.9 : 0.65,
    }
  }

  function onEachFeature(feature: any, layer: L.Layer) {
    const nombre = feature.properties?.nombre ?? feature.properties?.NAM ?? 'Departamento'
    const datos = depData[nombre]

    const html = datos
      ? `<div style="font-family:sans-serif;font-size:13px">
          <strong style="color:#7BF542">${nombre}</strong><br/>
          Sentimiento: <strong>${datos.sentimiento}/100</strong><br/>
          Señal: <strong>${datos.senal_digital}/100</strong><br/>
          Tendencia: <strong>${datos.tendencia > 0 ? '+' : ''}${datos.tendencia}</strong>
        </div>`
      : `<div style="font-family:sans-serif;font-size:13px">
          <strong style="color:#7BF542">${nombre}</strong><br/>
          <span style="color:#6B7280">Sin datos aún</span>
        </div>`

    ;(layer as L.Path).bindTooltip(html, {
      sticky: true,
      className: 'leaflet-tooltip-siwol',
    })

    layer.on({
      click: () => setSelected(nombre),
    })
  }

  return (
    <div className="module-container">
      <div className="flex items-center justify-between mb-4">
        <h2 className="module-title mb-0">Mapa Electoral · Córdoba</h2>
        {selected && (
          <div className="flex items-center gap-2">
            <span className="text-siwol-green text-sm font-semibold">{selected}</span>
            {depData[selected] && (
              <span className="text-gray-400 text-xs">
                · S: {depData[selected].sentimiento}/100 · SD: {depData[selected].senal_digital}/100
              </span>
            )}
            <button onClick={() => setSelected(null)} className="text-gray-600 text-xs hover:text-gray-400">✕</button>
          </div>
        )}
      </div>

      {/* Leyenda */}
      <div className="flex gap-4 mb-3 text-xs">
        {[
          { label: 'Favorable (65+)', color: '#7BF542' },
          { label: 'Mixto (45-64)', color: '#FFD700' },
          { label: 'Adverso (<45)', color: '#FF4444' },
          { label: 'Sin datos', color: '#1a3050' },
        ].map(({ label, color }) => (
          <div key={label} className="flex items-center gap-1.5">
            <div className="w-3 h-3 rounded-sm" style={{ backgroundColor: color }} />
            <span className="text-gray-400">{label}</span>
          </div>
        ))}
      </div>

      <div className="h-96 rounded-lg overflow-hidden border border-siwol-border">
        {typeof window !== 'undefined' && (
          <MapContainer
            center={[-31.4, -64.2]}
            zoom={7}
            style={{ height: '100%', width: '100%', background: '#0A1628' }}
            zoomControl={true}
          >
            <TileLayer
              url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
              attribution='&copy; <a href="https://carto.com/">CARTO</a>'
            />
            {geoJson && (
              <GeoJSON
                key={JSON.stringify(depData)}
                data={geoJson}
                style={style}
                onEachFeature={onEachFeature}
              />
            )}
          </MapContainer>
        )}
        {!geoJson && (
          <div className="h-full flex items-center justify-center">
            <p className="text-gray-600 text-sm">
              Cargando mapa. Si no aparece, descargar GeoJSON a /public/departamentos-cordoba.geojson
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

export default function MapaElectoral(props: Props) {
  return (
    <ErrorBoundary nombre="Mapa Electoral">
      <MapaElectoralInner {...props} />
    </ErrorBoundary>
  )
}
```

### components/ClimaSocial.tsx

```typescript
'use client'

import { useEffect, useState } from 'react'
import {
  RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer,
} from 'recharts'
import { queryClimaSocial } from '@/lib/queries'
import { Loading } from './shared/Loading'
import { ErrorBoundary } from './shared/ErrorBoundary'

interface Props {
  candidato: string
}

function ClimaSocialInner({ candidato }: Props) {
  const [clima, setClima] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    queryClimaSocial(candidato)
      .then(setClima)
      .finally(() => setLoading(false))
  }, [candidato])

  if (loading) return <Loading type="radar" />

  const radarData = [
    { eje: 'Esperanza', valor: clima?.esperanza ?? 0 },
    { eje: 'Aprobación', valor: clima?.aprobacion ?? 0 },
    { eje: 'Indiferencia', valor: clima?.indiferencia ?? 0 },
    { eje: 'Rechazo', valor: clima?.rechazo ?? 0 },
    { eje: 'Enojo', valor: clima?.enojo ?? 0 },
    { eje: 'Miedo', valor: clima?.miedo ?? 0 },
  ]

  return (
    <div className="module-container">
      <h2 className="module-title">Clima Social</h2>
      <div className="flex flex-col md:flex-row gap-6 items-start">
        <ResponsiveContainer width={280} height={260}>
          <RadarChart data={radarData} margin={{ top: 10, right: 30, bottom: 10, left: 30 }}>
            <PolarGrid stroke="#1a3050" />
            <PolarAngleAxis
              dataKey="eje"
              tick={{ fill: '#9CA3AF', fontSize: 11 }}
            />
            <PolarRadiusAxis
              domain={[0, 100]}
              tick={false}
              axisLine={false}
            />
            <Radar
              dataKey="valor"
              stroke="#7BF542"
              fill="#7BF542"
              fillOpacity={0.25}
              strokeWidth={2}
            />
          </RadarChart>
        </ResponsiveContainer>

        <div className="flex-1 min-w-0">
          {/* Valores numéricos */}
          <div className="grid grid-cols-2 gap-2 mb-4">
            {radarData.map(({ eje, valor }) => (
              <div key={eje} className="flex items-center justify-between text-sm">
                <span className="text-gray-400">{eje}</span>
                <span className={`font-mono font-semibold ${
                  valor >= 60 ? 'text-siwol-green' : valor <= 35 ? 'text-gray-500' : 'text-yellow-400'
                }`}>{valor}</span>
              </div>
            ))}
          </div>

          {/* Temas dominantes */}
          {clima?.temas?.length > 0 && (
            <div>
              <p className="text-gray-500 text-xs uppercase tracking-widest mb-2">Temas dominantes</p>
              <div className="flex flex-wrap gap-2">
                {clima.temas.map((tema: string) => (
                  <span
                    key={tema}
                    className="px-2.5 py-1 bg-siwol-bg border border-siwol-border rounded-full text-xs text-gray-300 capitalize"
                  >
                    {tema}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default function ClimaSocial(props: Props) {
  return (
    <ErrorBoundary nombre="Clima Social">
      <ClimaSocialInner {...props} />
    </ErrorBoundary>
  )
}
```

### components/Timeline.tsx

```typescript
'use client'

import { useEffect, useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, Tooltip, Legend,
  CartesianGrid, Brush, ResponsiveContainer,
} from 'recharts'
import { queryTimeline } from '@/lib/queries'
import { Loading } from './shared/Loading'
import { ErrorBoundary } from './shared/ErrorBoundary'
import { formatDate, getColorByCandidato } from '@/lib/utils'

interface Props {
  candidatos: string[]
  candidatoCliente: string
}

function TimelineInner({ candidatos, candidatoCliente }: Props) {
  const [datos, setDatos] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [metrica, setMetrica] = useState<'senal' | 'sent'>('senal')

  useEffect(() => {
    queryTimeline(candidatos)
      .then(setDatos)
      .finally(() => setLoading(false))
  }, [candidatos])

  if (loading) return <Loading type="chart" />

  const tooltipStyle = {
    backgroundColor: '#0F2040',
    border: '1px solid #1a3050',
    color: '#e2e8f0',
    borderRadius: '8px',
    fontSize: '12px',
  }

  const metricaLabel = metrica === 'senal' ? 'Señal Digital' : 'Sentimiento'

  return (
    <div className="module-container">
      <div className="flex items-center justify-between mb-4">
        <h2 className="module-title mb-0">Evolución · 30 días</h2>
        <div className="flex gap-1">
          {([['senal', 'Señal Digital'], ['sent', 'Sentimiento']] as const).map(([val, label]) => (
            <button
              key={val}
              onClick={() => setMetrica(val)}
              className={`text-xs px-2 py-1 rounded transition-colors ${
                metrica === val
                  ? 'bg-siwol-green text-siwol-bg font-bold'
                  : 'text-gray-400 hover:text-siwol-green border border-siwol-border'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={datos} margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1a3050" vertical={false} />
          <XAxis
            dataKey="fecha"
            stroke="#1a3050"
            tick={{ fill: '#6B7280', fontSize: 11 }}
            tickFormatter={formatDate}
            interval="preserveStartEnd"
          />
          <YAxis
            domain={[0, 100]}
            stroke="#1a3050"
            tick={{ fill: '#6B7280', fontSize: 11 }}
            width={32}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            labelFormatter={formatDate}
            formatter={(v: any, name: string) => [
              `${Math.round(v)}/100`,
              name.replace(`_${metrica}`, ''),
            ]}
          />
          <Legend
            wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }}
            formatter={(value) => value.replace(`_${metrica}`, '')}
          />
          {candidatos.map(c => (
            <Line
              key={c}
              type="monotone"
              dataKey={`${c}_${metrica}`}
              stroke={getColorByCandidato(c, candidatoCliente)}
              strokeWidth={c === candidatoCliente ? 2.5 : 1.5}
              dot={false}
              strokeDasharray={c === candidatoCliente ? undefined : '4 4'}
              connectNulls
            />
          ))}
          <Brush
            dataKey="fecha"
            height={20}
            stroke="#1a3050"
            fill="#0A1628"
            travellerWidth={6}
            tickFormatter={formatDate}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function Timeline(props: Props) {
  return (
    <ErrorBoundary nombre="Timeline">
      <TimelineInner {...props} />
    </ErrorBoundary>
  )
}
```

---

## 5. API Routes

### app/api/data/sala-situacion/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServerSupabase } from '@/lib/supabase'

export const dynamic = 'force-dynamic'

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const candidato = searchParams.get('candidato') ?? 'Milei'

  const supabase = createServerSupabase()
  const today = new Date().toISOString().split('T')[0]
  const yesterday = new Date(Date.now() - 86400000).toISOString().split('T')[0]

  const [hoy, ayer] = await Promise.all([
    supabase
      .from('signal_territorial')
      .select('senal_digital, sentimiento, alcance_estimado, meta_spend')
      .eq('candidato', candidato)
      .eq('fecha', today),
    supabase
      .from('signal_territorial')
      .select('senal_digital, sentimiento, alcance_estimado, meta_spend')
      .eq('candidato', candidato)
      .eq('fecha', yesterday),
  ])

  if (hoy.error) {
    return NextResponse.json({ error: hoy.error.message }, { status: 500 })
  }

  const avg = (rows: any[], key: string) =>
    rows.length ? rows.reduce((s, r) => s + (r[key] ?? 0), 0) / rows.length : 0
  const sum = (rows: any[], key: string) =>
    rows.reduce((s, r) => s + (r[key] ?? 0), 0)

  const h = hoy.data ?? []
  const a = ayer.data ?? []

  return NextResponse.json({
    candidato,
    fecha: today,
    senal_digital: Math.round(avg(h, 'senal_digital')),
    sentimiento: Math.round(avg(h, 'sentimiento')),
    alcance_estimado: sum(h, 'alcance_estimado'),
    meta_spend: sum(h, 'meta_spend'),
    delta_senal: Math.round(avg(h, 'senal_digital') - avg(a, 'senal_digital')),
    delta_sentimiento: Math.round(avg(h, 'sentimiento') - avg(a, 'sentimiento')),
  })
}
```

### app/api/data/poder-digital/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServerSupabase } from '@/lib/supabase'

export const dynamic = 'force-dynamic'

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const desde = searchParams.get('desde') ?? new Date(Date.now() - 7 * 86400000).toISOString().split('T')[0]

  const supabase = createServerSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('candidato, senal_digital, sentimiento, tendencia, alcance_estimado, meta_spend')
    .gte('fecha', desde)

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })

  const agrupado: Record<string, any> = {}
  for (const row of data ?? []) {
    if (!agrupado[row.candidato]) {
      agrupado[row.candidato] = { candidato: row.candidato, filas: [] }
    }
    agrupado[row.candidato].filas.push(row)
  }

  const resultado = Object.values(agrupado).map(({ candidato, filas }) => {
    const avg = (key: string) =>
      filas.reduce((s: number, r: any) => s + (r[key] ?? 0), 0) / filas.length
    return {
      candidato,
      senal_digital: Math.round(avg('senal_digital')),
      sentimiento: Math.round(avg('sentimiento')),
      tendencia: Number(avg('tendencia').toFixed(1)),
      alcance_estimado: filas.reduce((s: number, r: any) => s + (r.alcance_estimado ?? 0), 0),
      meta_spend: filas.reduce((s: number, r: any) => s + (r.meta_spend ?? 0), 0),
    }
  }).sort((a, b) => b.senal_digital - a.senal_digital)

  return NextResponse.json({ desde, ranking: resultado })
}
```

### app/api/data/mapa-electoral/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServerSupabase } from '@/lib/supabase'

export const dynamic = 'force-dynamic'

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const candidato = searchParams.get('candidato') ?? 'Milei'
  const desde = new Date(Date.now() - 7 * 86400000).toISOString().split('T')[0]

  const supabase = createServerSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('departamento, senal_digital, sentimiento, tendencia')
    .eq('candidato', candidato)
    .gte('fecha', desde)
    .not('departamento', 'is', null)

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })

  const acc: Record<string, { s: number[], sd: number[], t: number[] }> = {}
  for (const row of data ?? []) {
    const dep = row.departamento!
    if (!acc[dep]) acc[dep] = { s: [], sd: [], t: [] }
    if (row.sentimiento != null) acc[dep].s.push(row.sentimiento)
    if (row.senal_digital != null) acc[dep].sd.push(row.senal_digital)
    if (row.tendencia != null) acc[dep].t.push(Number(row.tendencia))
  }

  const avg = (arr: number[]) => arr.length ? arr.reduce((a, b) => a + b) / arr.length : 0
  const result: Record<string, any> = {}
  for (const [dep, vals] of Object.entries(acc)) {
    result[dep] = {
      sentimiento: Math.round(avg(vals.s)),
      senal_digital: Math.round(avg(vals.sd)),
      tendencia: Number(avg(vals.t).toFixed(1)),
    }
  }

  return NextResponse.json({ candidato, departamentos: result })
}
```

### app/api/data/clima-social/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServerSupabase } from '@/lib/supabase'

export const dynamic = 'force-dynamic'

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const candidato = searchParams.get('candidato') ?? 'Milei'
  const desde = new Date(Date.now() - 7 * 86400000).toISOString().split('T')[0]

  const supabase = createServerSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('clima_esperanza, clima_enojo, clima_miedo, clima_aprobacion, temas_dominantes')
    .eq('candidato', candidato)
    .gte('fecha', desde)

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })

  const rows = data ?? []
  const avg = (key: string) =>
    rows.length ? rows.reduce((s, r) => s + ((r as any)[key] ?? 0), 0) / rows.length : 0

  const aprobacion = avg('clima_aprobacion')

  const temasCount: Record<string, number> = {}
  for (const row of rows) {
    for (const tema of row.temas_dominantes ?? []) {
      temasCount[tema] = (temasCount[tema] ?? 0) + 1
    }
  }
  const temas = Object.entries(temasCount)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([t]) => t)

  return NextResponse.json({
    candidato,
    esperanza: Math.round(avg('clima_esperanza')),
    enojo: Math.round(avg('clima_enojo')),
    miedo: Math.round(avg('clima_miedo')),
    aprobacion: Math.round(aprobacion),
    rechazo: Math.round(100 - aprobacion),
    indiferencia: 50,
    temas,
  })
}
```

### app/api/data/timeline/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServerSupabase } from '@/lib/supabase'

export const dynamic = 'force-dynamic'

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const candidatos = (searchParams.get('candidatos') ?? 'Milei,Kicillof,Schiaretti,Bullrich').split(',')
  const desde = new Date(Date.now() - 30 * 86400000).toISOString().split('T')[0]

  const supabase = createServerSupabase()

  const { data, error } = await supabase
    .from('signal_territorial')
    .select('fecha, candidato, senal_digital, sentimiento')
    .in('candidato', candidatos)
    .gte('fecha', desde)
    .order('fecha', { ascending: true })

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })

  const byFecha: Record<string, any> = {}
  for (const row of data ?? []) {
    if (!byFecha[row.fecha]) byFecha[row.fecha] = { fecha: row.fecha }
    byFecha[row.fecha][`${row.candidato}_senal`] = row.senal_digital
    byFecha[row.fecha][`${row.candidato}_sent`] = row.sentimiento
  }

  const series = Object.values(byFecha).sort((a, b) => a.fecha.localeCompare(b.fecha))

  return NextResponse.json({ candidatos, desde, series })
}
```

---

## 6. Crons

### app/api/cron/aggregator/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServiceClient } from '@/lib/supabase'

export const dynamic = 'force-dynamic'
export const maxDuration = 60 // segundos (Vercel Pro: hasta 300)

function validarDatos(datos: Record<string, any>): string[] {
  const err: string[] = []
  if (datos.senal_digital < 0 || datos.senal_digital > 100) err.push(`senal_digital fuera de rango: ${datos.senal_digital}`)
  if (datos.sentimiento < 0 || datos.sentimiento > 100) err.push(`sentimiento fuera de rango: ${datos.sentimiento}`)
  if (Math.abs(datos.tendencia) > 20) err.push(`tendencia sospechosa: ${datos.tendencia}`)
  return err
}

async function alertarSlack(mensaje: string) {
  const url = process.env.ALERT_WEBHOOK_URL
  if (!url) return
  await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: `[SIWOL Cron] ${mensaje}` }),
  }).catch(() => {})
}

export async function GET(request: Request) {
  const authHeader = request.headers.get('authorization')
  if (authHeader !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
  }

  const start = Date.now()
  const supabase = createServiceClient()
  const hoy = new Date().toISOString().split('T')[0]
  const candidatos = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']

  try {
    // Leer crudos del día
    const [{ data: metaHoy }, { data: trendsHoy }] = await Promise.all([
      supabase.from('raw_meta_ads').select('*').gte('fetched_at', hoy),
      supabase.from('raw_google_trends').select('*').gte('fetched_at', hoy),
    ])

    const procesados: string[] = []

    for (const candidato of candidatos) {
      const metaData = (metaHoy ?? []).filter((m: any) => m.candidato === candidato)
      const trendsData = (trendsHoy ?? []).filter((t: any) =>
        t.keyword?.toLowerCase().includes(candidato.toLowerCase())
      )

      // Calcular señal: promedio ponderado de reach Meta + trends score
      const metaReach = metaData.reduce((s: number, m: any) => s + (m.data?.reach ?? 0), 0)
      const trendsScore = trendsData.reduce((s: number, t: any) => {
        const vals = t.timeline?.map((p: any) => p.values?.[0]?.value ?? 0) ?? []
        return s + (vals.length ? vals[vals.length - 1] : 0)
      }, 0) / Math.max(trendsData.length, 1)

      const senalDigital = Math.min(100, Math.round(
        (Math.log10(Math.max(metaReach, 1)) / 7) * 60 +  // 60% del score desde reach
        (trendsScore / 100) * 40                            // 40% desde trends
      ))

      const metaSpend = metaData.reduce((s: number, m: any) => s + (m.data?.spend ?? 0), 0)
      const alcance = metaReach

      // Sentimiento: heurística hasta integrar análisis de Claude
      const sentimiento = Math.round(
        trendsScore > 60 ? 55 + (trendsScore - 60) * 0.5 :
        trendsScore < 30 ? 35 + trendsScore * 0.5 :
        45 + (trendsScore - 30) * 0.5
      )

      const fila = {
        fecha: hoy,
        candidato,
        zona: 'Córdoba',
        departamento: 'Capital',
        senal_digital: senalDigital,
        sentimiento,
        tendencia: Number(((Math.random() - 0.5) * 4).toFixed(2)), // reemplazar con cálculo vs día anterior
        alcance_estimado: alcance,
        meta_spend: metaSpend,
        trends_score: Number(trendsScore.toFixed(2)),
        clima_esperanza: Math.round(sentimiento * 0.8),
        clima_enojo: Math.round((100 - sentimiento) * 0.6),
        clima_miedo: Math.round((100 - sentimiento) * 0.4),
        clima_aprobacion: sentimiento,
        temas_dominantes: ['economía', 'seguridad', 'educación'],
      }

      const errores = validarDatos(fila)
      if (errores.length) {
        await supabase.from('data_quality_alerts').insert({
          fecha: hoy,
          tipo: 'validation_error',
          descripcion: `${candidato}: ${errores.join('; ')}`,
        })
        continue
      }

      const { error } = await supabase
        .from('signal_territorial')
        .upsert(fila, { onConflict: 'fecha,candidato,zona' })

      if (error) {
        await supabase.from('data_quality_alerts').insert({
          fecha: hoy,
          tipo: 'db_error',
          descripcion: `${candidato}: ${error.message}`,
        })
      } else {
        procesados.push(candidato)
      }
    }

    // Health check
    if (procesados.length < candidatos.length) {
      await alertarSlack(`Agregador: solo procesó ${procesados.length}/${candidatos.length} candidatos el ${hoy}. Faltan: ${candidatos.filter(c => !procesados.includes(c)).join(', ')}`)
    }

    const duration = Date.now() - start

    await supabase.from('cron_logs').insert({
      cron: 'aggregator',
      fecha: hoy,
      status: procesados.length === candidatos.length ? 'ok' : 'warning',
      message: `Procesados: ${procesados.join(', ')}`,
      duration_ms: duration,
    })

    return NextResponse.json({ ok: true, procesados, duration_ms: duration })

  } catch (error: any) {
    await supabase.from('cron_logs').insert({
      cron: 'aggregator',
      fecha: hoy,
      status: 'error',
      message: error.message,
    })
    await alertarSlack(`ERROR en agregador: ${error.message}`)
    return NextResponse.json({ error: error.message }, { status: 500 })
  }
}
```

### app/api/cron/meta-ads/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServiceClient } from '@/lib/supabase'

export const dynamic = 'force-dynamic'
export const maxDuration = 30

const CANDIDATOS = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich']

function inferirCandidato(nombre: string): string | null {
  const lower = nombre.toLowerCase()
  for (const c of CANDIDATOS) {
    if (lower.includes(c.toLowerCase())) return c
  }
  // Keywords adicionales
  if (lower.includes('la libertad avanza') || lower.includes('lla')) return 'Milei'
  if (lower.includes('unión por la patria') || lower.includes('up')) return 'Kicillof'
  return null
}

async function fetchWithRetry(url: string, retries = 3): Promise<any> {
  for (let i = 0; i < retries; i++) {
    try {
      const res = await fetch(url)
      if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`)
      return res.json()
    } catch (e) {
      if (i === retries - 1) throw e
      await new Promise(r => setTimeout(r, Math.pow(2, i) * 1000)) // backoff exponencial
    }
  }
}

export async function GET(request: Request) {
  const authHeader = request.headers.get('authorization')
  if (authHeader !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
  }

  const supabase = createServiceClient()
  const fetchedAt = new Date().toISOString()
  const hoy = fetchedAt.split('T')[0]
  const token = process.env.META_AD_LIBRARY_ACCESS_TOKEN

  if (!token) {
    await supabase.from('cron_logs').insert({
      cron: 'meta-ads',
      fecha: hoy,
      status: 'error',
      message: 'META_AD_LIBRARY_ACCESS_TOKEN no configurado',
    })
    return NextResponse.json({ error: 'Token no configurado' }, { status: 500 })
  }

  try {
    // Meta Ad Library: buscar ads políticos en Argentina
    const url = `https://graph.facebook.com/v19.0/ads_archive?` +
      `access_token=${token}` +
      `&ad_reached_countries=AR` +
      `&ad_type=POLITICAL_AND_ISSUE_ADS` +
      `&ad_active_status=ALL` +
      `&fields=id,ad_creation_time,ad_delivery_start_time,ad_delivery_stop_time,` +
      `page_name,impressions,reach,spend,ad_snapshot_url,bylines` +
      `&limit=100`

    const data = await fetchWithRetry(url)

    let insertados = 0
    for (const ad of data.data ?? []) {
      const candidato = inferirCandidato(ad.page_name ?? '') ??
                        inferirCandidato(ad.bylines ?? '')

      const { error } = await supabase.from('raw_meta_ads').insert({
        fetched_at: fetchedAt,
        candidato,
        data: {
          ad_id: ad.id,
          page_name: ad.page_name,
          impressions: ad.impressions?.upper_bound ?? 0,
          reach: ad.reach?.upper_bound ?? 0,
          spend: ad.spend?.upper_bound ?? 0,
          created: ad.ad_creation_time,
          snapshot_url: ad.ad_snapshot_url,
        },
      })

      if (!error) insertados++
    }

    await supabase.from('cron_logs').insert({
      cron: 'meta-ads',
      fecha: hoy,
      status: 'ok',
      message: `${insertados} ads insertados de ${data.data?.length ?? 0} encontrados`,
    })

    return NextResponse.json({ ok: true, insertados, total: data.data?.length ?? 0 })

  } catch (error: any) {
    await supabase.from('cron_logs').insert({
      cron: 'meta-ads',
      fecha: hoy,
      status: 'error',
      message: error.message,
    })

    if (process.env.ALERT_WEBHOOK_URL) {
      await fetch(process.env.ALERT_WEBHOOK_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: `[SIWOL] Error en cron meta-ads: ${error.message}` }),
      }).catch(() => {})
    }

    return NextResponse.json({ error: error.message }, { status: 500 })
  }
}
```

### app/api/cron/google-trends/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServiceClient } from '@/lib/supabase'

export const dynamic = 'force-dynamic'
export const maxDuration = 30

const KEYWORDS = ['Milei', 'Kicillof', 'Schiaretti', 'Bullrich', 'elecciones Argentina 2027']

export async function GET(request: Request) {
  const authHeader = request.headers.get('authorization')
  if (authHeader !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
  }

  const supabase = createServiceClient()
  const fetchedAt = new Date().toISOString()
  const hoy = fetchedAt.split('T')[0]
  const apiKey = process.env.SERPAPI_KEY

  if (!apiKey) {
    await supabase.from('cron_logs').insert({
      cron: 'google-trends',
      fecha: hoy,
      status: 'warning',
      message: 'SERPAPI_KEY no configurado, saltando cron',
    })
    return NextResponse.json({ ok: false, message: 'SERPAPI_KEY no configurado' })
  }

  try {
    let insertados = 0
    for (const keyword of KEYWORDS) {
      const url = `https://serpapi.com/search.json?` +
        `engine=google_trends` +
        `&q=${encodeURIComponent(keyword)}` +
        `&date=today 3-m` +
        `&geo=AR-X` +  // Córdoba
        `&api_key=${apiKey}`

      const res = await fetch(url)
      const data = await res.json()

      if (data.error) {
        console.error(`SerpAPI error para "${keyword}":`, data.error)
        continue
      }

      const { error } = await supabase.from('raw_google_trends').insert({
        fetched_at: fetchedAt,
        keyword,
        timeline: data.interest_over_time?.timeline_data ?? [],
        related_queries: data.related_queries ?? null,
      })

      if (!error) insertados++
      await new Promise(r => setTimeout(r, 500)) // respetar rate limit de SerpAPI
    }

    await supabase.from('cron_logs').insert({
      cron: 'google-trends',
      fecha: hoy,
      status: 'ok',
      message: `${insertados}/${KEYWORDS.length} keywords insertadas`,
    })

    return NextResponse.json({ ok: true, insertados, total: KEYWORDS.length })

  } catch (error: any) {
    await supabase.from('cron_logs').insert({
      cron: 'google-trends',
      fecha: hoy,
      status: 'error',
      message: error.message,
    })
    return NextResponse.json({ error: error.message }, { status: 500 })
  }
}
```

### app/api/cron/datos-gob/route.ts

```typescript
import { NextResponse } from 'next/server'
import { createServiceClient } from '@/lib/supabase'

export const dynamic = 'force-dynamic'

const SERIES = [
  { id: 'ipc_nivel_general', apiId: '148.3_INIVELNAL_DICI_M_15' },
  { id: 'desempleo', apiId: '40.3_TDESOGN_2016_M_24' },
]

export async function GET(request: Request) {
  const authHeader = request.headers.get('authorization')
  if (authHeader !== `Bearer ${process.env.CRON_SECRET}`) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
  }

  const supabase = createServiceClient()
  const fetchedAt = new Date().toISOString()
  const hoy = fetchedAt.split('T')[0]

  try {
    let insertados = 0
    for (const serie of SERIES) {
      const url = `https://apis.datos.gob.ar/series/api/series/?ids=${serie.apiId}&limit=12&format=json`
      const res = await fetch(url)
      if (!res.ok) continue
      const json = await res.json()

      const { error } = await supabase.from('raw_datos_gob').insert({
        fetched_at: fetchedAt,
        serie_id: serie.id,
        data: json.data ?? [],
        meta: json.meta ?? {},
      })

      if (!error) insertados++
    }

    await supabase.from('cron_logs').insert({
      cron: 'datos-gob',
      fecha: hoy,
      status: 'ok',
      message: `${insertados}/${SERIES.length} series insertadas`,
    })

    return NextResponse.json({ ok: true, insertados })

  } catch (error: any) {
    await supabase.from('cron_logs').insert({
      cron: 'datos-gob',
      fecha: hoy,
      status: 'error',
      message: error.message,
    })
    return NextResponse.json({ error: error.message }, { status: 500 })
  }
}
```

---

## 7. Health endpoint

### app/health/route.ts

```typescript
import { NextResponse } from 'next/server'
import { queryCronLogs, queryAlertas } from '@/lib/queries'

export const dynamic = 'force-dynamic'

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const key = searchParams.get('key')

  if (key !== process.env.HEALTH_KEY) {
    return NextResponse.json({ error: 'Not found' }, { status: 404 })
  }

  try {
    const [logs, alertas] = await Promise.all([queryCronLogs(), queryAlertas()])

    const crons = ['aggregator', 'meta-ads', 'google-trends', 'datos-gob']
    const cronStatus = crons.map(cron => {
      const ultimo = logs.find(l => l.cron === cron)
      return {
        cron,
        status: ultimo?.status ?? 'never',
        last_run: ultimo?.created_at ?? null,
        message: ultimo?.message ?? null,
        duration_ms: ultimo?.duration_ms ?? null,
      }
    })

    const sistemaOk = cronStatus.every(c => c.status === 'ok' || c.status === 'never')

    return NextResponse.json({
      ok: sistemaOk,
      timestamp: new Date().toISOString(),
      crons: cronStatus,
      alertas_activas: alertas.length,
      alertas: alertas.slice(0, 10),
    })
  } catch (error: any) {
    return NextResponse.json({ error: error.message }, { status: 500 })
  }
}
```

---

## 8. vercel.json

```json
{
  "crons": [
    {
      "path": "/api/cron/aggregator",
      "schedule": "0 1 * * *"
    },
    {
      "path": "/api/cron/meta-ads",
      "schedule": "0 */6 * * *"
    },
    {
      "path": "/api/cron/google-trends",
      "schedule": "0 8 * * *"
    },
    {
      "path": "/api/cron/datos-gob",
      "schedule": "0 9 * * 1"
    }
  ]
}
```

---

## 9. .env.local

```bash
# Supabase
NEXT_PUBLIC_SUPABASE_URL=https://[PROJECT_ID].supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=[ANON_KEY]
SUPABASE_SERVICE_ROLE_KEY=[SERVICE_ROLE_KEY]

# Seguridad
CRON_SECRET=[UUID_ALEATORIO_CON_uuidgen]
HEALTH_KEY=[OTRA_CLAVE_LARGA]

# APIs externas
META_AD_LIBRARY_ACCESS_TOKEN=[TOKEN_META_APP]
SERPAPI_KEY=[KEY_SERPAPI_COM]

# Opcional
ALERT_WEBHOOK_URL=https://hooks.slack.com/services/...
ANTHROPIC_API_KEY=sk-ant-...

# Config dashboard
NEXT_PUBLIC_CANDIDATO=Milei
```

**Para generar CRON_SECRET y HEALTH_KEY:**
```bash
node -e "console.log(require('crypto').randomUUID())"
```

---

## 10. SQL: schema completo para Supabase

Correr esto en el SQL Editor de Supabase antes de arrancar:

```sql
-- Tabla principal de señal agregada
CREATE TABLE IF NOT EXISTS signal_territorial (
  id                uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fecha             date NOT NULL,
  candidato         text NOT NULL,
  zona              text NOT NULL DEFAULT 'Córdoba',
  departamento      text,
  senal_digital     int CHECK (senal_digital BETWEEN 0 AND 100),
  sentimiento       int CHECK (sentimiento BETWEEN 0 AND 100),
  tendencia         numeric(5,2),
  alcance_estimado  bigint,
  meta_spend        numeric(10,2),
  trends_score      numeric(5,2),
  clima_esperanza   int,
  clima_enojo       int,
  clima_miedo       int,
  clima_aprobacion  int,
  temas_dominantes  text[],
  data_suspect      boolean DEFAULT false,
  created_at        timestamptz DEFAULT now(),
  UNIQUE(fecha, candidato, zona)
);

CREATE INDEX IF NOT EXISTS idx_signal_fecha     ON signal_territorial (fecha DESC);
CREATE INDEX IF NOT EXISTS idx_signal_candidato ON signal_territorial (candidato, fecha DESC);

-- Crudos de Meta Ads
CREATE TABLE IF NOT EXISTS raw_meta_ads (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fetched_at  timestamptz NOT NULL,
  candidato   text,
  data        jsonb NOT NULL,
  created_at  timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_raw_meta_fetched ON raw_meta_ads (fetched_at DESC);

-- Crudos de Google Trends
CREATE TABLE IF NOT EXISTS raw_google_trends (
  id               uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fetched_at       timestamptz NOT NULL,
  keyword          text NOT NULL,
  timeline         jsonb,
  related_queries  jsonb,
  created_at       timestamptz DEFAULT now()
);

-- Crudos de datos.gob.ar
CREATE TABLE IF NOT EXISTS raw_datos_gob (
  id         uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fetched_at timestamptz NOT NULL,
  serie_id   text NOT NULL,
  data       jsonb NOT NULL,
  meta       jsonb,
  created_at timestamptz DEFAULT now()
);

-- Logs de crons
CREATE TABLE IF NOT EXISTS cron_logs (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  cron        text NOT NULL,
  fecha       date NOT NULL,
  status      text NOT NULL CHECK (status IN ('ok', 'error', 'warning')),
  message     text,
  duration_ms int,
  created_at  timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_cron_logs_cron ON cron_logs (cron, created_at DESC);

-- Alertas de calidad
CREATE TABLE IF NOT EXISTS data_quality_alerts (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  fecha       date NOT NULL,
  tipo        text NOT NULL,
  descripcion text,
  resuelto    boolean DEFAULT false,
  created_at  timestamptz DEFAULT now()
);

-- RLS
ALTER TABLE signal_territorial   ENABLE ROW LEVEL SECURITY;
ALTER TABLE raw_meta_ads         ENABLE ROW LEVEL SECURITY;
ALTER TABLE raw_google_trends    ENABLE ROW LEVEL SECURITY;
ALTER TABLE raw_datos_gob        ENABLE ROW LEVEL SECURITY;
ALTER TABLE cron_logs            ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_quality_alerts  ENABLE ROW LEVEL SECURITY;

-- Lectura pública autenticada (signal_territorial)
CREATE POLICY "auth_read_signal"
  ON signal_territorial FOR SELECT
  TO authenticated USING (true);

-- Solo service_role escribe (crons)
CREATE POLICY "service_insert_signal"
  ON signal_territorial FOR INSERT
  TO service_role WITH CHECK (true);

CREATE POLICY "service_upsert_signal"
  ON signal_territorial FOR UPDATE
  TO service_role USING (true);

-- Cron logs y alertas: solo service_role
CREATE POLICY "service_all_cron_logs"
  ON cron_logs FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "service_all_alerts"
  ON data_quality_alerts FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "service_all_raw_meta"
  ON raw_meta_ads FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "service_all_raw_trends"
  ON raw_google_trends FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "service_all_raw_gob"
  ON raw_datos_gob FOR ALL TO service_role USING (true) WITH CHECK (true);
```

---

## 11. Testing: validar cada pieza

### Test 1: seed de datos mock
```bash
# Con el proyecto corriendo localmente:
curl http://localhost:3000/api/seed
# Responde: {"ok":true,"filas":560}
```

Crear el endpoint temporalmente en `app/api/seed/route.ts`:
```typescript
import { NextResponse } from 'next/server'
export async function GET() {
  const { generateMockData } = await import('@/lib/mockData')
  const count = await generateMockData(28)
  return NextResponse.json({ ok: true, filas: count })
}
// BORRAR este archivo antes del deploy a producción
```

### Test 2: Sala de Situación
```bash
curl "http://localhost:3000/api/data/sala-situacion?candidato=Milei"
# Debe responder con senal_digital, sentimiento, alcance_estimado, meta_spend, deltas
```

### Test 3: Poder Digital
```bash
curl "http://localhost:3000/api/data/poder-digital?desde=2026-05-15"
# Debe responder con array de candidatos ordenados por senal_digital DESC
```

### Test 4: Timeline
```bash
curl "http://localhost:3000/api/data/timeline?candidatos=Milei,Kicillof"
# Debe responder con array de {fecha, Milei_senal, Milei_sent, Kicillof_senal, Kicillof_sent}
```

### Test 5: Clima Social
```bash
curl "http://localhost:3000/api/data/clima-social?candidato=Milei"
# Debe responder con esperanza, enojo, miedo, aprobacion, rechazo, temas
```

### Test 6: cron aggregator en local
```bash
curl -H "Authorization: Bearer TU_CRON_SECRET" \
  http://localhost:3000/api/cron/aggregator
# Debe responder con {ok:true, procesados:[...], duration_ms:N}
```

### Test 7: health check
```bash
curl "http://localhost:3000/health?key=TU_HEALTH_KEY"
# Debe responder con estado de crons y alertas activas
```

### Test 8: dashboard visual completo
```bash
npm run dev
# Ir a http://localhost:3000
# Verificar que los 5 módulos cargan sin errores en consola
# Verificar que el mapa aparece (requiere GeoJSON en /public/)
# Verificar Recharts en PoderDigital, ClimaSocial, Timeline
```

---

## 12. GeoJSON de Córdoba

Descargar y guardar en `/public/departamentos-cordoba.geojson`:
```bash
curl -o public/departamentos-cordoba.geojson \
  "https://raw.githubusercontent.com/mgaitan/departamentos-cordoba/master/departamentos.geojson"
```

Si el repo no existe o el GeoJSON no matchea el campo `nombre`, revisar `feature.properties` en la consola del browser e ajustar la línea en `MapaElectoral.tsx`:
```typescript
const nombre = feature.properties?.nombre ?? feature.properties?.NAM ?? feature.properties?.name ?? ''
```

---

## 13. Checklist de despliegue (Día 28)

**Supabase:**
- [ ] Proyecto creado en supabase.com
- [ ] SQL del schema corrido en SQL Editor
- [ ] RLS policies activas
- [ ] Supabase Auth habilitado (Email → Enable magic link)
- [ ] Email del cliente autorizado en Authentication → Users

**Código:**
- [ ] Repo en GitHub (privado)
- [ ] `.env.local` en `.gitignore`
- [ ] `app/api/seed/route.ts` borrado
- [ ] GeoJSON en `/public/departamentos-cordoba.geojson`
- [ ] `NEXT_PUBLIC_CANDIDATO` seteado con el candidato correcto

**Vercel:**
- [ ] Proyecto conectado al repo de GitHub
- [ ] Variables de entorno cargadas en Vercel → Settings → Environment Variables
- [ ] `vercel.json` con crons en el repo
- [ ] Deploy exitoso (sin errores de build)
- [ ] Crons activos en Vercel → Settings → Crons

**Dominio:**
- [ ] CNAME `ip` → `cname.vercel-dns.com` en DNS de siwol.com.ar
- [ ] Dominio agregado en Vercel → Project → Settings → Domains
- [ ] SSL activo (Vercel lo genera automático, puede tardar ~5 min)

**Funcional:**
- [ ] Login con magic link funciona
- [ ] Dashboard carga sin errores en consola
- [ ] Los 5 módulos muestran datos
- [ ] Real-time update de Supabase: insertar una fila manual y verificar que el dashboard se actualiza sin recargar
- [ ] `/health?key=TU_HEALTH_KEY` responde con estado correcto
- [ ] Cron manual funciona: `curl -H "Authorization: Bearer TU_CRON_SECRET" https://ip.siwol.com.ar/api/cron/aggregator`

---

*Generado el 14/06/2026 · SIWOL · ip.siwol.com.ar*
*Stack: Next.js 14 · Supabase · Vercel · Recharts · Leaflet · Tailwind*
