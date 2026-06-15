-- ========================================================================
-- SETUP COMPLETO SUPABASE - IPO INTELIGENCIA POLÍTICA
-- ========================================================================
-- Ejecutar todo esto de una vez en Supabase SQL Editor
-- Proyecto: zlgudbhcbssldftunsug
-- Fecha: 2026-06-14
-- ========================================================================

-- 1. ENABLE EXTENSIONS
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 2. DROP TABLES (si existen, para limpiar)
DROP TABLE IF EXISTS data_quality_alerts CASCADE;
DROP TABLE IF EXISTS cron_logs CASCADE;
DROP TABLE IF EXISTS signal_territorial CASCADE;
DROP TABLE IF EXISTS raw_datos_gob CASCADE;
DROP TABLE IF EXISTS raw_google_trends CASCADE;
DROP TABLE IF EXISTS raw_meta_ads CASCADE;
DROP TABLE IF EXISTS raw_dine CASCADE;
DROP TABLE IF EXISTS temas CASCADE;
DROP TABLE IF EXISTS actores_politicos CASCADE;
DROP TABLE IF EXISTS geo_territorios CASCADE;

-- 3. CREATE ENUMS
CREATE TYPE categoria_tema AS ENUM (
  'economía',
  'seguridad',
  'educación',
  'salud',
  'infraestructura',
  'transporte',
  'vivienda',
  'empleo',
  'corrupción',
  'otro'
);

CREATE TYPE nivel_riesgo AS ENUM ('bajo', 'medio', 'alto');
CREATE TYPE status_cron AS ENUM ('success', 'failure');

-- ========================================================================
-- 4. TABLA: geo_territorios (Geografía normalizada - Córdoba)
-- ========================================================================
CREATE TABLE geo_territorios (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre TEXT NOT NULL,
  tipo TEXT NOT NULL, -- 'provincia' o 'departamento'
  codigo_indec VARCHAR(10),
  codigo_georef VARCHAR(10),
  provincia_nombre TEXT NOT NULL DEFAULT 'Córdoba',
  lat DECIMAL(10, 6),
  lng DECIMAL(10, 6),
  poblacion_estimada INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_geo_nombre ON geo_territorios USING GIN (nombre gin_trgm_ops);
CREATE INDEX idx_geo_codigo_indec ON geo_territorios(codigo_indec);
CREATE INDEX idx_geo_tipo ON geo_territorios(tipo);

-- Fixture: Córdoba (provincia)
INSERT INTO geo_territorios (nombre, tipo, codigo_indec, codigo_georef, lat, lng, poblacion_estimada)
VALUES ('Córdoba', 'provincia', '14', '14000', -31.416695, -64.188367, 3665901);

-- Fixture: 26 Departamentos de Córdoba
INSERT INTO geo_territorios (nombre, tipo, codigo_indec, codigo_georef, lat, lng)
VALUES
  ('Córdoba (Capital)', 'departamento', '14007', '14007', -31.413250, -64.188367),
  ('Colón', 'departamento', '14014', '14014', -31.700000, -64.233333),
  ('Punilla', 'departamento', '14028', '14028', -31.100000, -64.466667),
  ('Santa María', 'departamento', '14035', '14035', -30.600000, -64.333333),
  ('Tulumba', 'departamento', '14042', '14042', -31.316667, -65.100000),
  ('Río Cuarto', 'departamento', '14021', '14021', -33.116667, -64.350000),
  ('Juárez Celman', 'departamento', '14049', '14049', -33.566667, -62.483333),
  ('Tercero Arriba', 'departamento', '14056', '14056', -32.666667, -62.050000),
  ('General Roca', 'departamento', '14063', '14063', -32.850000, -62.933333),
  ('San Justo', 'departamento', '14070', '14070', -33.650000, -62.683333),
  ('Marcos Juárez', 'departamento', '14077', '14077', -33.916667, -62.150000),
  ('Ischilín', 'departamento', '14084', '14084', -30.550000, -65.450000),
  ('Calamuchita', 'departamento', '14091', '14091', -32.200000, -64.900000),
  ('Presidente Roque Sáenz Peña', 'departamento', '14098', '14098', -30.583333, -64.900000),
  ('Exaltación de la Cruz', 'departamento', '14105', '14105', -31.366667, -63.666667),
  ('Cruz del Eje', 'departamento', '14112', '14112', -30.650000, -65.500000),
  ('Río Segundo', 'departamento', '14119', '14119', -31.850000, -64.133333),
  ('San Alberto', 'departamento', '14126', '14126', -32.766667, -64.300000),
  ('Giménez', 'departamento', '14133', '14133', -31.933333, -65.266667),
  ('Ischilin (Cosquin)', 'departamento', '14140', '14140', -30.766667, -65.066667),
  ('Pocho', 'departamento', '14147', '14147', -31.500000, -65.700000),
  ('Achiras', 'departamento', '14154', '14154', -34.433333, -64.916667),
  ('Ayacucho', 'departamento', '14161', '14161', -33.050000, -62.300000),
  ('Gral. San Martín', 'departamento', '14168', '14168', -32.200000, -61.900000),
  ('Norte', 'departamento', '14175', '14175', -30.400000, -64.400000),
  ('Sobremonte', 'departamento', '14182', '14182', -31.650000, -65.900000);

-- ========================================================================
-- 5. TABLA: actores_politicos (Candidatos)
-- ========================================================================
CREATE TABLE actores_politicos (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre TEXT NOT NULL,
  apellido TEXT NOT NULL,
  partido TEXT,
  provincia TEXT DEFAULT 'Córdoba',
  color_hex VARCHAR(7),
  email TEXT,
  estado TEXT DEFAULT 'activo', -- 'activo', 'inactivo'
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_actores_provincia ON actores_politicos(provincia);
CREATE INDEX idx_actores_partido ON actores_politicos(partido);
CREATE UNIQUE INDEX idx_actores_nombre_apellido ON actores_politicos(nombre, apellido);

-- Fixture: Actores políticos de ejemplo
INSERT INTO actores_politicos (nombre, apellido, partido, color_hex, email, estado)
VALUES
  ('Axel', 'Kicillof', 'Frente de Todos', '#9C27B0', 'axel@politica.ar', 'activo'),
  ('Javier', 'Milei', 'La Libertad Avanza', '#FF6B00', 'javier@politica.ar', 'activo'),
  ('Patricia', 'Bullrich', 'PRO', '#0066CC', 'patricia@politica.ar', 'activo'),
  ('Sergio', 'Massa', 'Unión por la Patria', '#00AA44', 'sergio@politica.ar', 'activo');

-- ========================================================================
-- 6. TABLA: temas (Tópicos políticos)
-- ========================================================================
CREATE TABLE temas (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL,
  descripcion TEXT,
  categoria categoria_tema,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_temas_slug ON temas(slug);
CREATE INDEX idx_temas_categoria ON temas(categoria);

-- Fixture: Temas
INSERT INTO temas (nombre, slug, descripcion, categoria)
VALUES
  ('Economía', 'economia', 'Temas macroeconómicos, inflación, crecimiento', 'economía'),
  ('Inflación', 'inflacion', 'Aumento de precios y poder adquisitivo', 'economía'),
  ('Empleo', 'empleo', 'Desempleo, salarios, seguridad social', 'empleo'),
  ('Inseguridad', 'inseguridad', 'Delincuencia, violencia, seguridad ciudadana', 'seguridad'),
  ('Educación', 'educacion', 'Sistema educativo, universidades', 'educación'),
  ('Salud', 'salud', 'Sistema de salud, medicinas, hospitales', 'salud'),
  ('Transporte', 'transporte', 'Movilidad, rutas, transporte público', 'transporte'),
  ('Vivienda', 'vivienda', 'Acceso a vivienda, precios inmobiliarios', 'vivienda'),
  ('Corrupción', 'corrupcion', 'Actos de corrupción, transparencia', 'corrupción'),
  ('Reforma', 'reforma', 'Reformas estructurales, cambios institucionales', 'otro');

-- ========================================================================
-- 7. TABLA: raw_dine (Datos electorales sin procesar)
-- ========================================================================
CREATE TABLE raw_dine (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  fecha DATE,
  provincia TEXT,
  departamento TEXT,
  municipio TEXT,
  candidato TEXT,
  votos INT DEFAULT 0,
  participacion DECIMAL(5, 2),
  fuente_url TEXT,
  scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_raw_dine_fecha ON raw_dine(fecha);
CREATE INDEX idx_raw_dine_provincia ON raw_dine(provincia);
CREATE INDEX idx_raw_dine_candidato ON raw_dine(candidato);

-- ========================================================================
-- 8. TABLA: raw_meta_ads (Anuncios Meta sin procesar)
-- ========================================================================
CREATE TABLE raw_meta_ads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ad_id TEXT UNIQUE,
  actor_id UUID REFERENCES actores_politicos(id),
  texto_ad TEXT,
  presupuesto_estimado DECIMAL(12, 2),
  impresiones_est INT,
  clicks_est INT,
  fecha_inicio DATE,
  fecha_fin DATE,
  scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_raw_meta_actor ON raw_meta_ads(actor_id);
CREATE INDEX idx_raw_meta_fecha_inicio ON raw_meta_ads(fecha_inicio);

-- ========================================================================
-- 9. TABLA: raw_google_trends (Google Trends sin procesar)
-- ========================================================================
CREATE TABLE raw_google_trends (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  keyword TEXT,
  location TEXT,
  volume INT,
  date DATE,
  trend_score DECIMAL(5, 2),
  fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_raw_trends_keyword ON raw_google_trends(keyword);
CREATE INDEX idx_raw_trends_location ON raw_google_trends(location);
CREATE INDEX idx_raw_trends_date ON raw_google_trends(date);

-- ========================================================================
-- 10. TABLA: raw_datos_gob (Datos públicos sin procesar)
-- ========================================================================
CREATE TABLE raw_datos_gob (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  fecha DATE,
  provincia TEXT,
  departamento TEXT,
  indicador TEXT,
  valor DECIMAL(15, 4),
  fuente TEXT,
  fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_raw_datos_gob_provincia ON raw_datos_gob(provincia);
CREATE INDEX idx_raw_datos_gob_indicador ON raw_datos_gob(indicador);
CREATE INDEX idx_raw_datos_gob_fecha ON raw_datos_gob(fecha);

-- ========================================================================
-- 11. TABLA: signal_territorial (TABLA CENTRAL)
-- ========================================================================
CREATE TABLE signal_territorial (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  fecha DATE NOT NULL,
  provincia TEXT NOT NULL,
  departamento TEXT,
  municipio TEXT,
  fuente TEXT, -- 'meta_ads', 'google_trends', 'dine', 'datos_gob', 'facebook', 'youtube'
  tema_id UUID REFERENCES temas(id),
  actor_id UUID REFERENCES actores_politicos(id),
  menciones_count INT DEFAULT 0,
  sentimiento_score DECIMAL(3, 2), -- -1.0 a 1.0
  tendencia_7d DECIMAL(5, 2), -- cambio % en 7 días
  votos_historicos_pct DECIMAL(5, 2),
  participacion_hist DECIMAL(5, 2),
  indicador_social DECIMAL(5, 2),
  indicador_economico DECIMAL(5, 2),
  pauta_detectada BOOLEAN DEFAULT FALSE,
  riesgo nivel_riesgo DEFAULT 'bajo',
  oportunidad TEXT, -- texto libre de oportunidad política
  metadata JSONB, -- datos adicionales en JSON
  calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índices para performance
CREATE INDEX idx_signal_provincia ON signal_territorial(provincia);
CREATE INDEX idx_signal_departamento ON signal_territorial(departamento);
CREATE INDEX idx_signal_fecha ON signal_territorial(fecha);
CREATE INDEX idx_signal_actor ON signal_territorial(actor_id);
CREATE INDEX idx_signal_tema ON signal_territorial(tema_id);
CREATE INDEX idx_signal_fuente ON signal_territorial(fuente);

-- Índice compuesto (más usado)
CREATE INDEX idx_signal_composite ON signal_territorial(provincia, departamento, fecha, actor_id);

-- Índice GIN para búsquedas en JSONB
CREATE INDEX idx_signal_metadata_gin ON signal_territorial USING GIN(metadata);

-- ========================================================================
-- 12. TABLA: cron_logs (Logs de ejecución de crons)
-- ========================================================================
CREATE TABLE cron_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  cron_name TEXT NOT NULL,
  status status_cron NOT NULL,
  message TEXT,
  error_detail TEXT,
  row_count INT DEFAULT 0,
  executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_cron_logs_name ON cron_logs(cron_name);
CREATE INDEX idx_cron_logs_executed_at ON cron_logs(executed_at DESC);
CREATE INDEX idx_cron_logs_status ON cron_logs(status);

-- ========================================================================
-- 13. TABLA: data_quality_alerts (Alertas de calidad de datos)
-- ========================================================================
CREATE TABLE data_quality_alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_type TEXT, -- 'missing_data', 'stale_data', 'anomaly'
  severity TEXT, -- 'info', 'warning', 'critical'
  message TEXT NOT NULL,
  table_name TEXT,
  affected_rows INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_alerts_severity ON data_quality_alerts(severity);
CREATE INDEX idx_alerts_created_at ON data_quality_alerts(created_at DESC);
CREATE INDEX idx_alerts_alert_type ON data_quality_alerts(alert_type);

-- ========================================================================
-- 14. RLS POLICIES (desactivadas para MVP0, activar después)
-- ========================================================================
-- TODO: Activar RLS cuando se implemente multi-tenant
-- ALTER TABLE signal_territorial ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY "Users can view their own data" ON signal_territorial
--   FOR SELECT USING (auth.uid() = owner_id);

-- ========================================================================
-- 15. VALIDACIÓN FINAL
-- ========================================================================
-- Ejecuta estas queries para confirmar que todo se creó correctamente:
-- SELECT 'geo_territorios' AS tabla, COUNT(*) AS total FROM geo_territorios;
-- SELECT 'actores_politicos' AS tabla, COUNT(*) AS total FROM actores_politicos;
-- SELECT 'temas' AS tabla, COUNT(*) AS total FROM temas;
-- SELECT 'signal_territorial' AS tabla, COUNT(*) AS total FROM signal_territorial;
-- SELECT 'raw_dine' AS tabla, COUNT(*) AS total FROM raw_dine;

-- ========================================================================
-- FIN DEL SCRIPT
-- ========================================================================
