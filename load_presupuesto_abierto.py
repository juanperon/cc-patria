#!/usr/bin/env python3
"""
load_presupuesto_abierto.py  — Script 1 de 3
Descarga datos de ejecución presupuestaria de Presupuesto Abierto
(presupuestoabierto.gob.ar) desde diciembre 2023 hasta hoy,
los normaliza y los carga en Supabase (tabla: raw_presupuesto).

Uso:
    python load_presupuesto_abierto.py                     # mensual automático
    python load_presupuesto_abierto.py --force             # forzar descarga
    python load_presupuesto_abierto.py --provincia Cordoba
    python load_presupuesto_abierto.py --rubro educacion
    python load_presupuesto_abierto.py --año 2024
    python load_presupuesto_abierto.py --todos

Requiere en .env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...

Fuentes:
    API REST:  https://www.presupuestoabierto.gob.ar/api/v1/credito
    CSV bulk:  https://dgsiaf-repo.mecon.gob.ar/repository/pa/gastos/
    Datos.gob: https://datos.gob.ar/dataset/economia-ejecucion-presupuestaria-sector-publico-nacional-nivel-programa
"""

import argparse
import io
import logging
import os
import sys
import time
import unicodedata
from datetime import date, datetime
from typing import Optional

import pandas as pd
import requests
from dotenv import load_dotenv
from supabase import create_client, Client

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")

TABLE_NAME = "raw_presupuesto"

# Años cubiertos: diciembre 2023 en adelante
START_YEAR = 2023
START_MONTH = 12

HEADERS = {
    "User-Agent": "SIWOL-DataLoader/1.0 (siwol.com.ar; info@siwol.com.ar) python-requests",
    "Accept": "application/json, text/csv, */*",
}

RATE_LIMIT_SECONDS = 1.0  # pausa entre requests

# ---------------------------------------------------------------------------
# Fuentes de datos
# ---------------------------------------------------------------------------

# Endpoint principal de la API REST de Presupuesto Abierto
# Documentada en https://www.presupuestoabierto.gob.ar/api/
API_BASE = "https://www.presupuestoabierto.gob.ar/api/v1"

# Archivos CSV anuales de datos abiertos (bulk download)
# Patrón: gastos_{ejercicio}.csv
CSV_BASE = "https://dgsiaf-repo.mecon.gob.ar/repository/pa/gastos"

# Alternativa: datos.gob.ar CKAN API (metadatos + enlaces directos a CSV)
CKAN_API = "https://datos.gob.ar/api/3/action/package_show"
CKAN_PACKAGE = "economia-ejecucion-presupuestaria-sector-publico-nacional-nivel-programa"

# ---------------------------------------------------------------------------
# Mapeo de rubros a finalidades/funciones del presupuesto
# Para filtrar por --rubro se cruza con la columna 'finalidad_nombre'
# ---------------------------------------------------------------------------
RUBRO_MAP = {
    "educacion":      ["educacion", "educacion y cultura", "ciencia y tecnica"],
    "salud":          ["salud", "atencion medica"],
    "obra publica":   ["transporte", "ecologia y medio ambiente", "vivienda y urbanismo",
                       "agua potable y alcantarillado", "comunicaciones"],
    "defensa":        ["defensa", "seguridad interior"],
    "social":         ["promocion y asistencia social", "trabajo", "prevision social"],
    "administracion": ["administracion gubernamental", "deuda publica"],
    "energia":        ["energia, combustible y mineria"],
    "produccion":     ["agricultura", "industria", "comercio y turismo"],
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)


def ok(msg: str):
    log.info(f"[OK] {msg}")


def err(msg: str):
    log.error(f"[ERROR] {msg}")


def warn(msg: str):
    log.warning(f"[WARN] {msg}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def normalizar(texto: str) -> str:
    """Minúsculas sin tildes para comparaciones."""
    if not isinstance(texto, str):
        return ""
    nfkd = unicodedata.normalize("NFKD", texto.lower().strip())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def años_requeridos(año_filtro: Optional[int] = None) -> list[int]:
    """Devuelve la lista de años a descargar."""
    current_year = date.today().year
    if año_filtro:
        return [año_filtro]
    return list(range(START_YEAR, current_year + 1))


def ya_descargado_este_mes(supabase: Client) -> bool:
    """Verifica si ya existe una descarga del mes actual en raw_presupuesto."""
    hoy = date.today()
    inicio_mes = hoy.replace(day=1).isoformat()
    try:
        resp = (
            supabase.table(TABLE_NAME)
            .select("id")
            .gte("created_at", inicio_mes)
            .limit(1)
            .execute()
        )
        return len(resp.data) > 0
    except Exception as e:
        warn(f"No se pudo verificar descarga previa: {e}")
        return False


# ---------------------------------------------------------------------------
# Descarga vía API REST (endpoint /credito)
# ---------------------------------------------------------------------------

def descargar_via_api(ejercicio: int, session: requests.Session) -> Optional[pd.DataFrame]:
    """
    Descarga datos del ejercicio dado via la API REST de Presupuesto Abierto.

    Endpoint: GET /api/v1/credito
    Parámetros relevantes:
        ejercicio   = año (ej: 2024)
        limit       = registros por página (máx ~500)
        offset      = paginación

    La API devuelve JSON con campos:
        ejercicio, mes, jurisdiccion_nombre, jurisdiccion_id,
        subjurisdiccion_nombre, entidad_nombre,
        programa_nombre, subprograma_nombre, actividad_nombre,
        finalidad_nombre, funcion_nombre,
        tipo_clasificacion, tipo_recurso,
        credito_original, credito_vigente, compromiso, devengado, pagado
    """
    url = f"{API_BASE}/credito"
    all_records = []
    offset = 0
    limit = 500

    while True:
        params = {
            "ejercicio": ejercicio,
            "limit": limit,
            "offset": offset,
        }
        try:
            resp = session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.RequestException as e:
            warn(f"API request fallida (ejercicio={ejercicio}, offset={offset}): {e}")
            return None
        except ValueError:
            warn(f"Respuesta no-JSON para ejercicio={ejercicio}")
            return None

        # La API puede devolver lista directa o dict con key 'data'/'results'
        if isinstance(data, list):
            registros = data
        elif isinstance(data, dict):
            registros = data.get("data", data.get("results", data.get("items", [])))
        else:
            registros = []

        if not registros:
            break

        all_records.extend(registros)

        if len(registros) < limit:
            break  # última página

        offset += limit
        time.sleep(RATE_LIMIT_SECONDS)

    if not all_records:
        return None

    return pd.DataFrame(all_records)


# ---------------------------------------------------------------------------
# Descarga vía CSV bulk
# ---------------------------------------------------------------------------

def descargar_via_csv(ejercicio: int, session: requests.Session) -> Optional[pd.DataFrame]:
    """
    Descarga el CSV anual de gastos desde el repositorio de datos abiertos.
    URL patrón: https://dgsiaf-repo.mecon.gob.ar/repository/pa/gastos/gastos_{ejercicio}.csv
    """
    urls_candidatas = [
        f"{CSV_BASE}/gastos_{ejercicio}.csv",
        f"{CSV_BASE}/presupuesto_gasto_{ejercicio}.csv",
        f"{CSV_BASE}/gasto_{ejercicio}.csv",
        # alternativa con nombre largo
        f"https://dgsiaf-repo.mecon.gob.ar/repository/pa/presupuesto_gasto_{ejercicio}.csv",
    ]

    for url in urls_candidatas:
        try:
            resp = session.get(url, timeout=60)
            if resp.status_code == 200 and len(resp.content) > 100:
                ok(f"CSV descargado: {url}")
                df = pd.read_csv(io.BytesIO(resp.content), encoding="utf-8", low_memory=False)
                return df
            time.sleep(RATE_LIMIT_SECONDS)
        except requests.exceptions.RequestException:
            continue

    return None


# ---------------------------------------------------------------------------
# Descarga vía datos.gob.ar CKAN
# ---------------------------------------------------------------------------

def descargar_via_ckan(ejercicio: int, session: requests.Session) -> Optional[pd.DataFrame]:
    """
    Usa la API CKAN de datos.gob.ar para obtener los links de descarga
    del dataset de ejecución presupuestaria y descarga el CSV del año.
    """
    try:
        resp = session.get(
            CKAN_API,
            params={"id": CKAN_PACKAGE},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        warn(f"CKAN API error: {e}")
        return None

    resources = data.get("result", {}).get("resources", [])
    for r in resources:
        name = r.get("name", "").lower()
        url = r.get("url", "")
        fmt = r.get("format", "").lower()
        if str(ejercicio) in name and fmt in ("csv", "text/csv"):
            try:
                resp2 = session.get(url, timeout=60)
                if resp2.status_code == 200:
                    ok(f"CKAN CSV descargado: {url}")
                    return pd.read_csv(io.BytesIO(resp2.content), low_memory=False)
            except Exception:
                continue

    return None


# ---------------------------------------------------------------------------
# Mock realista para cuando todo falla
# ---------------------------------------------------------------------------

def generar_mock(ejercicio: int) -> pd.DataFrame:
    """
    Genera datos mock realistas de presupuesto nacional argentino.
    Basado en estructura real del SIDIF/Presupuesto Abierto.
    Solo para desarrollo/testing.
    """
    warn(f"Usando datos MOCK para ejercicio {ejercicio}. No conectarse a producción con estos datos.")

    provincias = [
        "CABA", "Buenos Aires", "Córdoba", "Santa Fe", "Mendoza",
        "Tucumán", "Entre Ríos", "Salta", "Misiones", "Chaco",
        "Corrientes", "Santiago del Estero", "San Juan", "Jujuy",
        "Río Negro", "Neuquén", "Formosa", "Chubut", "San Luis",
        "Catamarca", "La Rioja", "La Pampa", "Santa Cruz", "Tierra del Fuego",
        "Nacional",
    ]

    finalidades = [
        "Administración Gubernamental",
        "Servicios de Seguridad",
        "Servicios Sociales",
        "Servicios Económicos",
        "Deuda Pública",
    ]

    funciones = {
        "Administración Gubernamental": ["Legislativa", "Judicial", "Dirección Superior Ejecutiva", "Administración Fiscal"],
        "Servicios de Seguridad": ["Defensa", "Seguridad Interior"],
        "Servicios Sociales": ["Educación y Cultura", "Salud", "Agua Potable y Alcantarillado",
                               "Vivienda y Urbanismo", "Promoción y Asistencia Social", "Trabajo", "Previsión Social"],
        "Servicios Económicos": ["Energía, Combustible y Minería", "Comunicaciones", "Transporte",
                                 "Ecología y Medio Ambiente", "Agricultura", "Industria", "Comercio y Turismo"],
        "Deuda Pública": ["Deuda Pública"],
    }

    import random
    random.seed(ejercicio)

    meses_validos = range(1, 13)
    if ejercicio == START_YEAR:
        meses_validos = range(START_MONTH, 13)

    rows = []
    for mes in meses_validos:
        for provincia in provincias:
            for finalidad in finalidades:
                for funcion in funciones[finalidad]:
                    # Montos en millones de pesos (realistas para 2024)
                    base = random.uniform(500, 50_000) * (1 + (ejercicio - 2023) * 0.80)
                    presupuestado = base * 1_000_000
                    ejec_pct = random.uniform(0.55, 0.99)
                    ejecutado = presupuestado * ejec_pct

                    rows.append({
                        "ejercicio": ejercicio,
                        "mes": mes,
                        "jurisdiccion_nombre": provincia,
                        "jurisdiccion_id": str(random.randint(1, 99)).zfill(2),
                        "finalidad_nombre": finalidad,
                        "funcion_nombre": funcion,
                        "credito_original": presupuestado,
                        "credito_vigente": presupuestado * random.uniform(0.95, 1.05),
                        "devengado": ejecutado,
                        "pagado": ejecutado * random.uniform(0.85, 1.0),
                        "programa_nombre": f"PROGRAMA MOCK {random.randint(1,50)}",
                        "subjurisdiccion_nombre": "",
                    })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

def normalizar_df(df: pd.DataFrame, ejercicio: int, source_url: str) -> pd.DataFrame:
    """
    Convierte cualquier DataFrame crudo (API o CSV) al esquema estándar:
        fecha, provincia, municipio, rubro, sub_rubro,
        monto_presupuestado, monto_ejecutado, ejecucion_pct, source_url
    """
    col = {c.lower().strip(): c for c in df.columns}

    def get(posibles):
        for p in posibles:
            p_norm = normalizar(p)
            for k, v in col.items():
                if normalizar(k) == p_norm or p_norm in normalizar(k):
                    return df[v]
        return pd.Series([""] * len(df))

    # Mapeo de columnas por nombres alternativos conocidos
    ejercicio_col  = get(["ejercicio", "anio", "año", "year"])
    mes_col        = get(["mes", "month", "periodo"])
    provincia_col  = get(["jurisdiccion_nombre", "provincia", "jurisdiccion", "region"])
    municipio_col  = get(["municipio", "localidad", "partido", "ciudad", "subjurisdiccion_nombre"])
    finalidad_col  = get(["finalidad_nombre", "finalidad", "funcion_nombre", "funcion",
                           "clasificacion_descripcion", "rubro", "tema", "descripcion_funcion"])
    sub_rubro_col  = get(["programa_nombre", "programa", "actividad", "subprograma_nombre"])
    presup_col     = get(["credito_original", "credito_inicial", "credito_vigente",
                           "presupuesto_original", "monto_presupuestado", "cuota"])
    ejecutado_col  = get(["devengado", "ejecutado", "gasto_devengado",
                           "monto_ejecutado", "ejecucion"])

    # Construir fecha
    mes_num = pd.to_numeric(mes_col, errors="coerce").fillna(1).astype(int)
    año_num = pd.to_numeric(ejercicio_col, errors="coerce").fillna(ejercicio).astype(int)
    fecha_serie = pd.to_datetime(
        {"year": año_num, "month": mes_num, "day": 1},
        errors="coerce"
    ).dt.strftime("%Y-%m-%d")

    # Montos
    presupuestado = pd.to_numeric(presup_col, errors="coerce").fillna(0)
    ejecutado = pd.to_numeric(ejecutado_col, errors="coerce").fillna(0)

    ejecucion_pct = (ejecutado / presupuestado.replace(0, float("nan")) * 100).round(2)

    out = pd.DataFrame({
        "fecha":               fecha_serie,
        "año":                 año_num,
        "mes":                 mes_num,
        "provincia":           provincia_col.fillna("").astype(str).str.strip(),
        "municipio":           municipio_col.fillna("").astype(str).str.strip(),
        "rubro":               finalidad_col.fillna("Sin clasificar").astype(str).str.strip(),
        "sub_rubro":           sub_rubro_col.fillna("").astype(str).str.strip(),
        "monto_presupuestado": presupuestado,
        "monto_ejecutado":     ejecutado,
        "ejecucion_pct":       ejecucion_pct,
        "source_url":          source_url,
        "created_at":          datetime.utcnow().isoformat(),
    })

    # Filtrar filas vacías / sin datos útiles
    out = out[out["monto_presupuestado"] > 0].copy()
    out = out.dropna(subset=["fecha"]).reset_index(drop=True)

    return out


# ---------------------------------------------------------------------------
# Filtros
# ---------------------------------------------------------------------------

def aplicar_filtros(
    df: pd.DataFrame,
    provincia: Optional[str],
    rubro: Optional[str],
    año: Optional[int],
) -> pd.DataFrame:
    if df.empty:
        return df

    if año:
        df = df[df["año"] == año].copy()

    if provincia:
        prov_norm = normalizar(provincia)
        mask = df["provincia"].apply(lambda x: prov_norm in normalizar(x))
        df = df[mask].copy()

    if rubro:
        rubro_norm = normalizar(rubro)
        # Buscar en el mapeo
        keywords = RUBRO_MAP.get(rubro_norm, [rubro_norm])
        def match_rubro(val):
            val_n = normalizar(val)
            return any(k in val_n for k in keywords)
        mask = df["rubro"].apply(match_rubro) | df["sub_rubro"].apply(match_rubro)
        df = df[mask].copy()

    return df


# ---------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------

def conectar_supabase() -> Optional[Client]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        err("SUPABASE_URL o SUPABASE_ANON_KEY no definidos en .env")
        return None
    try:
        client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
        return client
    except Exception as e:
        err(f"No se pudo conectar a Supabase: {e}")
        return None


def guardar_en_supabase(df: pd.DataFrame, supabase: Client, batch_size: int = 500):
    """Inserta en lotes de batch_size registros."""
    total = len(df)
    insertados = 0
    errores = 0

    # Convertir a lista de dicts, reemplazando NaN por None
    records = df.where(pd.notnull(df), None).to_dict(orient="records")

    for i in range(0, total, batch_size):
        lote = records[i : i + batch_size]
        try:
            supabase.table(TABLE_NAME).insert(lote).execute()
            insertados += len(lote)
            ok(f"Lote {i//batch_size + 1}: {len(lote)} registros insertados")
        except Exception as e:
            errores += len(lote)
            err(f"Error en lote {i//batch_size + 1}: {e}")
        time.sleep(0.1)

    return insertados, errores


def asegurar_tabla(supabase: Client):
    """
    Verifica que la tabla raw_presupuesto existe.
    Si no existe, imprime el SQL para crearla.
    """
    try:
        supabase.table(TABLE_NAME).select("id").limit(1).execute()
    except Exception:
        print("""
[INFO] La tabla raw_presupuesto no existe. Ejecutá este SQL en Supabase:

CREATE TABLE IF NOT EXISTS raw_presupuesto (
    id              BIGSERIAL PRIMARY KEY,
    fecha           DATE,
    año             INTEGER,
    mes             INTEGER,
    provincia       TEXT,
    municipio       TEXT,
    rubro           TEXT,
    sub_rubro       TEXT,
    monto_presupuestado NUMERIC(20,2),
    monto_ejecutado     NUMERIC(20,2),
    ejecucion_pct       NUMERIC(7,2),
    source_url      TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rp_fecha     ON raw_presupuesto(fecha);
CREATE INDEX IF NOT EXISTS idx_rp_provincia ON raw_presupuesto(provincia);
CREATE INDEX IF NOT EXISTS idx_rp_rubro     ON raw_presupuesto(rubro);
CREATE INDEX IF NOT EXISTS idx_rp_año       ON raw_presupuesto(año);
""")


# ---------------------------------------------------------------------------
# Descarga principal
# ---------------------------------------------------------------------------

def descargar_ejercicio(ejercicio: int, session: requests.Session) -> tuple[Optional[pd.DataFrame], str]:
    """
    Intenta descargar datos para un ejercicio dado en orden de prioridad:
    1. API REST de Presupuesto Abierto
    2. CSV bulk desde dgsiaf-repo.mecon.gob.ar
    3. CKAN datos.gob.ar
    4. Mock (solo si --mock activado o falla todo)
    Devuelve (DataFrame, source_url).
    """
    source_url = f"{API_BASE}/credito?ejercicio={ejercicio}"

    ok(f"Intentando API REST para {ejercicio}...")
    df = descargar_via_api(ejercicio, session)
    if df is not None and not df.empty:
        ok(f"API REST OK: {len(df)} filas para {ejercicio}")
        return df, source_url

    warn(f"API REST sin datos. Probando CSV bulk para {ejercicio}...")
    source_url = f"{CSV_BASE}/gastos_{ejercicio}.csv"
    df = descargar_via_csv(ejercicio, session)
    if df is not None and not df.empty:
        ok(f"CSV bulk OK: {len(df)} filas para {ejercicio}")
        return df, source_url

    warn(f"CSV bulk sin datos. Probando CKAN para {ejercicio}...")
    source_url = f"{CKAN_API}?id={CKAN_PACKAGE}"
    df = descargar_via_ckan(ejercicio, session)
    if df is not None and not df.empty:
        ok(f"CKAN OK: {len(df)} filas para {ejercicio}")
        return df, source_url

    return None, source_url


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Descarga datos de Presupuesto Abierto y los carga en Supabase."
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Forzar descarga aunque ya se haya ejecutado este mes."
    )
    parser.add_argument(
        "--provincia",
        type=str,
        default=None,
        help='Filtrar por provincia. Ej: --provincia "Córdoba"',
    )
    parser.add_argument(
        "--rubro",
        type=str,
        default=None,
        help='Filtrar por rubro. Ej: --rubro educacion',
    )
    parser.add_argument(
        "--año",
        type=int,
        default=None,
        help="Filtrar por año. Ej: --año 2024",
    )
    parser.add_argument(
        "--todos",
        action="store_true",
        help="Descargar todos los años desde 2023 hasta hoy (sin filtros de tiempo).",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Usar datos mock si la API no responde (útil para desarrollo).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Descargar y normalizar sin guardar en Supabase.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Guardar CSV localmente además de Supabase. Ej: --output datos.csv",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    print("")
    ok("Iniciando load_presupuesto_abierto.py")
    ok(f"Fecha: {date.today().isoformat()}")

    # Conexión Supabase
    supabase = None
    if not args.dry_run:
        ok("Conectando a Supabase...")
        supabase = conectar_supabase()
        if supabase is None:
            err("No se pudo conectar a Supabase. Usá --dry-run para probar sin DB.")
            sys.exit(1)
        ok("Supabase conectado.")
        asegurar_tabla(supabase)

        # Verificar si ya se descargó este mes (a menos que sea --force o --todos)
        if not args.force and not args.todos:
            if ya_descargado_este_mes(supabase):
                ok("Ya existe descarga de este mes. Usá --force para forzar.")
                ok("Done!")
                sys.exit(0)

    # Session HTTP
    session = requests.Session()
    session.headers.update(HEADERS)

    # Determinar años a procesar
    ejercicios = años_requeridos(args.año)
    ok(f"Ejercicios a procesar: {ejercicios}")

    # Conectar a Presupuesto Abierto
    ok("Conectando a Presupuesto Abierto...")

    todos_df = []
    total_descargados = 0

    for ejercicio in ejercicios:
        ok(f"Descargando datos {ejercicio}...")

        df_raw, source_url = descargar_ejercicio(ejercicio, session)

        if df_raw is None or df_raw.empty:
            if args.mock:
                warn(f"Sin datos reales. Generando mock para {ejercicio}...")
                df_raw = generar_mock(ejercicio)
                source_url = f"MOCK:{ejercicio}"
            else:
                err(f"No se pudo obtener datos para {ejercicio}. Omitiendo.")
                continue

        # Filtro de período: solo desde diciembre 2023
        if ejercicio == START_YEAR and "mes" in df_raw.columns:
            df_raw = df_raw[pd.to_numeric(df_raw["mes"], errors="coerce").fillna(0) >= START_MONTH]

        ok(f"Normalizando {len(df_raw)} filas para {ejercicio}...")
        df_norm = normalizar_df(df_raw, ejercicio, source_url)

        # Aplicar filtros
        df_norm = aplicar_filtros(df_norm, args.provincia, args.rubro, args.año)

        ok(f"{len(df_norm)} registros después de filtros para {ejercicio}")
        todos_df.append(df_norm)
        total_descargados += len(df_norm)

        time.sleep(RATE_LIMIT_SECONDS)

    if not todos_df:
        err("No se obtuvieron datos. Verificá la conexión o usá --mock para testing.")
        sys.exit(1)

    df_final = pd.concat(todos_df, ignore_index=True)
    ok(f"{total_descargados} registros descargados en total")

    # Guardar CSV local si se pidió
    if args.output:
        df_final.to_csv(args.output, index=False, encoding="utf-8-sig")
        ok(f"CSV guardado en {args.output}")

    # Guardar en Supabase
    if not args.dry_run and supabase:
        ok(f"Guardando en {TABLE_NAME}...")
        insertados, errores = guardar_en_supabase(df_final, supabase)
        ok(f"{insertados} registros guardados ✓")
        if errores:
            warn(f"{errores} registros fallaron al insertar")
    else:
        ok("Dry-run: sin escritura en Supabase.")
        print(df_final.head(10).to_string())

    ok("Done!")
    print("")


if __name__ == "__main__":
    main()
