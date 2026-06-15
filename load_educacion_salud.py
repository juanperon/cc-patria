#!/usr/bin/env python3
"""
load_educacion_salud.py  — Phase 2, Script 1 de 2
Descarga datos de educación y salud por provincia desde datos.gob.ar e INDEC,
los normaliza y los carga en Supabase (tabla: raw_educacion_salud).

Uso:
    python load_educacion_salud.py                          # mensual automático
    python load_educacion_salud.py --force                  # forzar descarga
    python load_educacion_salud.py --provincia "Buenos Aires"
    python load_educacion_salud.py --nivel primaria
    python load_educacion_salud.py --categoria educacion
    python load_educacion_salud.py --categoria salud
    python load_educacion_salud.py --ano 2024
    python load_educacion_salud.py --todos
    python load_educacion_salud.py --dry-run

Requiere en .env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...

Fuentes:
    Educación:  https://datos.gob.ar/dataset/estadisticas-educativas-por-provincia
    Salud INDEC: https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-33-121
    Salud datos.gob.ar: https://datos.gob.ar/dataset/salud-establecimientos-prestadores
"""

import argparse
import io
import logging
import os
import random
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

TABLE_NAME = "raw_educacion_salud"
START_YEAR = 2023
RATE_LIMIT_SECONDS = 1.0
BATCH_SIZE = 500

HEADERS = {
    "User-Agent": "SIWOL-DataLoader/1.0 (siwol.com.ar; info@siwol.com.ar) python-requests",
    "Accept": "application/json, text/csv, */*",
}

# ---------------------------------------------------------------------------
# Fuentes de datos
# ---------------------------------------------------------------------------

# Educación: datos.gob.ar
CKAN_API = "https://datos.gob.ar/api/3/action/package_show"
CKAN_EDUCACION = "educacion-matricula-docentes-establecimientos-educativos-por-provincia"
CKAN_SALUD = "salud-establecimientos-prestadores"

# INDEC SIES (Sistema Integrado de Estadísticas de Salud)
INDEC_SIES_BASE = "https://www.indec.gob.ar/ftp/cuadros/sociedad"

# CSVs bulk conocidos de datos.gob.ar para educación
EDUCACION_CSV_URLS = [
    "https://datos.gob.ar/dataset/educacion-matricula-docentes-establecimientos-educativos-por-provincia/archivo/educacion_1.3",
    "https://infod.educacion.gob.ar/estadistica/bases/base_mmed.zip",
    "https://datos.gob.ar/dataset/e9669b02-12c5-4e1c-9e1e-efa0d35b0613/archivo/e9669b02-12c5-4e1c-9e1e-efa0d35b0613",
]

# CSVs bulk para salud
SALUD_CSV_URLS = [
    "https://datos.gob.ar/dataset/salud-establecimientos-prestadores/archivo/salud_1.0",
    "https://datos.gob.ar/dataset/salud-indicadores-basicos/archivo/salud_2.0",
]

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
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

PROVINCIAS = [
    "CABA", "Buenos Aires", "Córdoba", "Santa Fe", "Mendoza",
    "Tucumán", "Entre Ríos", "Salta", "Misiones", "Chaco",
    "Corrientes", "Santiago del Estero", "San Juan", "Jujuy",
    "Río Negro", "Neuquén", "Formosa", "Chubut", "San Luis",
    "Catamarca", "La Rioja", "La Pampa", "Santa Cruz", "Tierra del Fuego",
    "Nacional",
]


def normalizar(texto: str) -> str:
    if not isinstance(texto, str):
        return ""
    nfkd = unicodedata.normalize("NFKD", texto.lower().strip())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def anos_requeridos(ano_filtro: Optional[int] = None) -> list:
    current_year = date.today().year
    if ano_filtro:
        return [ano_filtro]
    return list(range(START_YEAR, current_year + 1))


def ya_descargado_este_mes(supabase: Client) -> bool:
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
# Descarga vía CKAN datos.gob.ar
# ---------------------------------------------------------------------------

def descargar_via_ckan(package_id: str, ano: int, session: requests.Session) -> Optional[pd.DataFrame]:
    """
    Usa la API CKAN de datos.gob.ar para obtener recursos CSV del dataset.
    Intenta encontrar un recurso que corresponda al año dado o el más reciente.
    """
    try:
        resp = session.get(CKAN_API, params={"id": package_id}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        warn(f"CKAN API error (package={package_id}): {e}")
        return None

    resources = data.get("result", {}).get("resources", [])
    if not resources:
        warn(f"CKAN: sin recursos para {package_id}")
        return None

    # Priorizar recursos que mencionen el año, luego cualquier CSV
    candidatos = []
    for r in resources:
        name = r.get("name", "").lower()
        url = r.get("url", "")
        fmt = r.get("format", "").lower()
        if fmt in ("csv", "text/csv", "xlsx", "xls"):
            score = 1
            if str(ano) in name:
                score = 10
            candidatos.append((score, url, fmt))

    candidatos.sort(key=lambda x: -x[0])

    for score, url, fmt in candidatos[:5]:
        try:
            resp2 = session.get(url, timeout=60)
            if resp2.status_code == 200 and len(resp2.content) > 200:
                ok(f"CKAN CSV descargado: {url}")
                if fmt in ("xlsx", "xls"):
                    return pd.read_excel(io.BytesIO(resp2.content))
                return pd.read_csv(io.BytesIO(resp2.content), encoding="utf-8", low_memory=False)
        except Exception as exc:
            warn(f"No se pudo descargar {url}: {exc}")
            continue

    return None


# ---------------------------------------------------------------------------
# Descarga vía URLs directas (bulk CSV)
# ---------------------------------------------------------------------------

def descargar_via_urls(urls: list, session: requests.Session) -> Optional[pd.DataFrame]:
    for url in urls:
        try:
            resp = session.get(url, timeout=60)
            if resp.status_code == 200 and len(resp.content) > 200:
                ok(f"CSV descargado: {url}")
                if url.endswith((".xlsx", ".xls")):
                    return pd.read_excel(io.BytesIO(resp.content))
                return pd.read_csv(io.BytesIO(resp.content), encoding="utf-8", low_memory=False)
        except Exception:
            continue
        time.sleep(RATE_LIMIT_SECONDS)
    return None


# ---------------------------------------------------------------------------
# Descarga por categoría
# ---------------------------------------------------------------------------

def descargar_educacion(ano: int, session: requests.Session) -> tuple:
    source_url = f"datos.gob.ar/dataset/{CKAN_EDUCACION}"

    ok(f"Educación: probando CKAN para {ano}...")
    df = descargar_via_ckan(CKAN_EDUCACION, ano, session)
    if df is not None and not df.empty:
        ok(f"Educación CKAN OK: {len(df)} filas")
        return df, source_url

    warn(f"Educación: CKAN sin datos. Probando URLs directas...")
    df = descargar_via_urls(EDUCACION_CSV_URLS, session)
    if df is not None and not df.empty:
        ok(f"Educación CSV directo OK: {len(df)} filas")
        return df, EDUCACION_CSV_URLS[0]

    return None, source_url


def descargar_salud(ano: int, session: requests.Session) -> tuple:
    source_url = f"datos.gob.ar/dataset/{CKAN_SALUD}"

    ok(f"Salud: probando CKAN para {ano}...")
    df = descargar_via_ckan(CKAN_SALUD, ano, session)
    if df is not None and not df.empty:
        ok(f"Salud CKAN OK: {len(df)} filas")
        return df, source_url

    warn(f"Salud: CKAN sin datos. Probando URLs directas...")
    df = descargar_via_urls(SALUD_CSV_URLS, session)
    if df is not None and not df.empty:
        ok(f"Salud CSV directo OK: {len(df)} filas")
        return df, SALUD_CSV_URLS[0]

    return None, source_url


# ---------------------------------------------------------------------------
# Mock realista
# ---------------------------------------------------------------------------

def generar_mock_educacion(ano: int) -> pd.DataFrame:
    warn(f"Usando datos MOCK de educación para {ano}. No usar en producción.")
    random.seed(ano * 7)

    niveles = ["Inicial", "Primaria", "Secundaria", "Superior no universitario", "Universitario"]
    indicadores = [
        ("matricula", "cantidad"),
        ("docentes", "cantidad"),
        ("establecimientos", "cantidad"),
        ("tasa_repitencia", "porcentaje"),
        ("tasa_abandono", "porcentaje"),
        ("tasa_egreso", "porcentaje"),
    ]

    rows = []
    for provincia in PROVINCIAS:
        for nivel in niveles:
            for tipo_indicador, unidad in indicadores:
                # Rangos realistas por indicador
                if tipo_indicador == "matricula":
                    valor = random.randint(500, 5000) * (25 if provincia == "Buenos Aires" else 1)
                elif tipo_indicador == "docentes":
                    valor = random.randint(50, 500) * (20 if provincia == "Buenos Aires" else 1)
                elif tipo_indicador == "establecimientos":
                    valor = random.randint(10, 300) * (15 if provincia == "Buenos Aires" else 1)
                elif tipo_indicador == "tasa_repitencia":
                    valor = round(random.uniform(2.0, 15.0), 2)
                elif tipo_indicador == "tasa_abandono":
                    valor = round(random.uniform(1.5, 12.0), 2)
                else:  # tasa_egreso
                    valor = round(random.uniform(60.0, 95.0), 2)

                rows.append({
                    "fecha": f"{ano}-12-31",
                    "provincia": provincia,
                    "municipio": "",
                    "nivel": nivel,
                    "tipo_indicador": tipo_indicador,
                    "valor": valor,
                    "unidad": unidad,
                    "categoria": "educacion",
                    "source_url": f"MOCK:educacion:{ano}",
                })

    return pd.DataFrame(rows)


def generar_mock_salud(ano: int) -> pd.DataFrame:
    warn(f"Usando datos MOCK de salud para {ano}. No usar en producción.")
    random.seed(ano * 13)

    indicadores = [
        ("camas_hospitalarias", "cantidad", "tasa"),
        ("medicos_por_habitante", "tasa", "tasa"),
        ("tasa_mortalidad_infantil", "tasa", "tasa"),
        ("tasa_mortalidad_materna", "tasa", "tasa"),
        ("cobertura_salud", "porcentaje", "cobertura"),
        ("vacunacion_triple_bacteriana", "porcentaje", "vacunacion"),
        ("vacunacion_sarampion", "porcentaje", "vacunacion"),
        ("vacunacion_hepatitis_b", "porcentaje", "vacunacion"),
        ("establecimientos_salud", "cantidad", "infraestructura"),
        ("establecimientos_con_internacion", "cantidad", "infraestructura"),
    ]

    rows = []
    for provincia in PROVINCIAS:
        for tipo_indicador, unidad, subtipo in indicadores:
            if tipo_indicador == "camas_hospitalarias":
                valor = random.randint(100, 2000) * (10 if provincia == "Buenos Aires" else 1)
            elif tipo_indicador == "medicos_por_habitante":
                valor = round(random.uniform(1.5, 8.0), 2)
            elif tipo_indicador in ("tasa_mortalidad_infantil",):
                valor = round(random.uniform(5.0, 18.0), 2)
            elif tipo_indicador == "tasa_mortalidad_materna":
                valor = round(random.uniform(1.0, 6.0), 2)
            elif tipo_indicador == "cobertura_salud":
                valor = round(random.uniform(55.0, 95.0), 2)
            elif "vacunacion" in tipo_indicador:
                valor = round(random.uniform(70.0, 99.0), 2)
            elif tipo_indicador == "establecimientos_salud":
                valor = random.randint(20, 500) * (8 if provincia == "Buenos Aires" else 1)
            else:  # establecimientos_con_internacion
                valor = random.randint(5, 100) * (5 if provincia == "Buenos Aires" else 1)

            rows.append({
                "fecha": f"{ano}-12-31",
                "provincia": provincia,
                "municipio": "",
                "nivel": subtipo,
                "tipo_indicador": tipo_indicador,
                "valor": valor,
                "unidad": unidad,
                "categoria": "salud",
                "source_url": f"MOCK:salud:{ano}",
            })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

def normalizar_df_educacion(df: pd.DataFrame, ano: int, source_url: str) -> pd.DataFrame:
    """Convierte un DataFrame crudo de educación al esquema estándar."""
    col = {normalizar(c): c for c in df.columns}

    def get_col(posibles, default=""):
        for p in posibles:
            key = normalizar(p)
            for k, v in col.items():
                if key in k or k in key:
                    return df[v].fillna(default).astype(str).str.strip()
        return pd.Series([default] * len(df))

    provincia_col = get_col(["provincia", "jurisdiccion", "region", "department"])
    municipio_col = get_col(["municipio", "localidad", "partido", "ciudad"])
    nivel_col = get_col(["nivel", "nivel_educativo", "nivel_ensenanza", "tipo_establecimiento"])
    indicador_col = get_col(["tipo_indicador", "indicador", "variable", "tipo"])
    valor_col = get_col(["valor", "cantidad", "total", "matricula", "alumnos"])
    unidad_col = get_col(["unidad", "medida", "unidad_medida"])

    # Intentar extraer año y mes del DataFrame
    fecha_col = get_col(["fecha", "anio", "ano", "year", "periodo"])
    try:
        fecha_parsed = pd.to_datetime(fecha_col, errors="coerce")
        fecha_str = fecha_parsed.dt.strftime("%Y-%m-%d").fillna(f"{ano}-12-31")
    except Exception:
        fecha_str = pd.Series([f"{ano}-12-31"] * len(df))

    valor_num = pd.to_numeric(valor_col, errors="coerce").fillna(0)

    out = pd.DataFrame({
        "fecha":          fecha_str,
        "provincia":      provincia_col,
        "municipio":      municipio_col,
        "nivel":          nivel_col.replace("", "Sin clasificar"),
        "tipo_indicador": indicador_col.replace("", "no_especificado"),
        "valor":          valor_num,
        "unidad":         unidad_col.replace("", "cantidad"),
        "categoria":      "educacion",
        "source_url":     source_url,
        "created_at":     datetime.utcnow().isoformat(),
    })

    out = out[out["valor"] > 0].dropna(subset=["fecha"]).reset_index(drop=True)
    return out


def normalizar_df_salud(df: pd.DataFrame, ano: int, source_url: str) -> pd.DataFrame:
    """Convierte un DataFrame crudo de salud al esquema estándar."""
    col = {normalizar(c): c for c in df.columns}

    def get_col(posibles, default=""):
        for p in posibles:
            key = normalizar(p)
            for k, v in col.items():
                if key in k or k in key:
                    return df[v].fillna(default).astype(str).str.strip()
        return pd.Series([default] * len(df))

    provincia_col = get_col(["provincia", "jurisdiccion", "region"])
    municipio_col = get_col(["municipio", "localidad", "partido"])
    nivel_col = get_col(["nivel", "tipo_establecimiento", "nivel_atencion", "complejidad"])
    indicador_col = get_col(["indicador", "tipo_indicador", "variable", "tipo"])
    valor_col = get_col(["valor", "cantidad", "total", "camas", "tasa", "porcentaje"])
    unidad_col = get_col(["unidad", "medida"])

    fecha_col = get_col(["fecha", "anio", "ano", "year", "periodo"])
    try:
        fecha_parsed = pd.to_datetime(fecha_col, errors="coerce")
        fecha_str = fecha_parsed.dt.strftime("%Y-%m-%d").fillna(f"{ano}-12-31")
    except Exception:
        fecha_str = pd.Series([f"{ano}-12-31"] * len(df))

    valor_num = pd.to_numeric(valor_col, errors="coerce").fillna(0)

    out = pd.DataFrame({
        "fecha":          fecha_str,
        "provincia":      provincia_col,
        "municipio":      municipio_col,
        "nivel":          nivel_col.replace("", "Sin clasificar"),
        "tipo_indicador": indicador_col.replace("", "no_especificado"),
        "valor":          valor_num,
        "unidad":         unidad_col.replace("", "cantidad"),
        "categoria":      "salud",
        "source_url":     source_url,
        "created_at":     datetime.utcnow().isoformat(),
    })

    out = out[out["valor"] > 0].dropna(subset=["fecha"]).reset_index(drop=True)
    return out


# ---------------------------------------------------------------------------
# Filtros
# ---------------------------------------------------------------------------

def aplicar_filtros(
    df: pd.DataFrame,
    provincia: Optional[str],
    nivel: Optional[str],
    categoria: Optional[str],
    ano: Optional[int],
) -> pd.DataFrame:
    if df.empty:
        return df

    if categoria:
        df = df[df["categoria"] == normalizar(categoria)].copy()

    if ano:
        df = df[df["fecha"].str.startswith(str(ano))].copy()

    if provincia:
        prov_norm = normalizar(provincia)
        df = df[df["provincia"].apply(lambda x: prov_norm in normalizar(x))].copy()

    if nivel:
        nivel_norm = normalizar(nivel)
        df = df[df["nivel"].apply(lambda x: nivel_norm in normalizar(x))].copy()

    return df


# ---------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------

def conectar_supabase() -> Optional[Client]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        err("SUPABASE_URL o SUPABASE_ANON_KEY no definidos en .env")
        return None
    try:
        return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    except Exception as e:
        err(f"No se pudo conectar a Supabase: {e}")
        return None


def guardar_en_supabase(df: pd.DataFrame, supabase: Client) -> tuple:
    total = len(df)
    insertados = 0
    errores = 0
    records = df.where(pd.notnull(df), None).to_dict(orient="records")

    for i in range(0, total, BATCH_SIZE):
        lote = records[i: i + BATCH_SIZE]
        try:
            supabase.table(TABLE_NAME).insert(lote).execute()
            insertados += len(lote)
            ok(f"Lote {i // BATCH_SIZE + 1}: {len(lote)} registros insertados")
        except Exception as e:
            errores += len(lote)
            err(f"Error en lote {i // BATCH_SIZE + 1}: {e}")
        time.sleep(0.1)

    return insertados, errores


def asegurar_tabla(supabase: Client):
    try:
        supabase.table(TABLE_NAME).select("id").limit(1).execute()
    except Exception:
        print(f"""
[INFO] La tabla {TABLE_NAME} no existe. Ejecutá este SQL en Supabase:

CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    id              BIGSERIAL PRIMARY KEY,
    fecha           DATE,
    provincia       TEXT,
    municipio       TEXT,
    nivel           TEXT,
    tipo_indicador  TEXT,
    valor           NUMERIC(20,4),
    unidad          TEXT,
    categoria       TEXT,
    source_url      TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_es_fecha      ON {TABLE_NAME}(fecha);
CREATE INDEX IF NOT EXISTS idx_es_provincia  ON {TABLE_NAME}(provincia);
CREATE INDEX IF NOT EXISTS idx_es_categoria  ON {TABLE_NAME}(categoria);
CREATE INDEX IF NOT EXISTS idx_es_indicador  ON {TABLE_NAME}(tipo_indicador);
""")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Descarga datos de educación y salud por provincia y los carga en Supabase."
    )
    parser.add_argument("--force", "-f", action="store_true",
                        help="Forzar descarga aunque ya se haya ejecutado este mes.")
    parser.add_argument("--provincia", type=str, default=None,
                        help='Filtrar por provincia. Ej: --provincia "Buenos Aires"')
    parser.add_argument("--nivel", type=str, default=None,
                        help="Filtrar por nivel educativo. Ej: --nivel primaria")
    parser.add_argument("--categoria", type=str, default=None,
                        choices=["educacion", "salud"],
                        help="Filtrar por categoría: educacion o salud")
    parser.add_argument("--ano", type=int, default=None,
                        help="Filtrar por año. Ej: --ano 2024")
    parser.add_argument("--todos", action="store_true",
                        help="Descargar todos los años desde 2023 hasta hoy.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Descargar y normalizar sin guardar en Supabase.")
    parser.add_argument("--output", type=str, default=None,
                        help="Guardar CSV localmente. Ej: --output datos.csv")
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    print("")
    ok("Iniciando load_educacion_salud.py")
    ok(f"Fecha: {date.today().isoformat()}")

    supabase = None
    if not args.dry_run:
        ok("Conectando a Supabase...")
        supabase = conectar_supabase()
        if supabase is None:
            err("No se pudo conectar a Supabase. Usá --dry-run para probar sin DB.")
            sys.exit(1)
        ok("Supabase conectado.")
        asegurar_tabla(supabase)

        if not args.force and not args.todos:
            if ya_descargado_este_mes(supabase):
                ok("Ya existe descarga de este mes. Usá --force para forzar.")
                ok("Done!")
                sys.exit(0)

    session = requests.Session()
    session.headers.update(HEADERS)

    anos = anos_requeridos(args.ano)
    ok(f"Años a procesar: {anos}")

    # Determinar qué categorías procesar
    categorias = []
    if args.categoria == "educacion":
        categorias = ["educacion"]
    elif args.categoria == "salud":
        categorias = ["salud"]
    else:
        categorias = ["educacion", "salud"]

    todos_df = []

    for ano in anos:
        for cat in categorias:
            ok(f"Descargando {cat} para {ano}...")

            if cat == "educacion":
                df_raw, source_url = descargar_educacion(ano, session)
                if df_raw is None or df_raw.empty:
                    warn(f"Sin datos reales de educación para {ano}. Generando mock...")
                    df_norm = generar_mock_educacion(ano)
                else:
                    df_norm = normalizar_df_educacion(df_raw, ano, source_url)
            else:
                df_raw, source_url = descargar_salud(ano, session)
                if df_raw is None or df_raw.empty:
                    warn(f"Sin datos reales de salud para {ano}. Generando mock...")
                    df_norm = generar_mock_salud(ano)
                else:
                    df_norm = normalizar_df_salud(df_raw, ano, source_url)

            # Aplicar filtros
            df_norm = aplicar_filtros(df_norm, args.provincia, args.nivel, args.categoria, args.ano)

            ok(f"{cat} {ano}: {len(df_norm)} registros después de filtros")
            todos_df.append(df_norm)

        time.sleep(RATE_LIMIT_SECONDS)

    if not todos_df:
        err("No se obtuvieron datos.")
        sys.exit(1)

    df_final = pd.concat(todos_df, ignore_index=True)
    ok(f"Total: {len(df_final)} registros")

    if args.output:
        df_final.to_csv(args.output, index=False, encoding="utf-8-sig")
        ok(f"CSV guardado en {args.output}")

    if not args.dry_run and supabase:
        ok(f"Guardando en {TABLE_NAME}...")
        insertados, errores = guardar_en_supabase(df_final, supabase)
        ok(f"{insertados} registros guardados")
        if errores:
            warn(f"{errores} registros fallaron al insertar")
    else:
        ok("Dry-run: sin escritura en Supabase.")
        print(df_final.head(20).to_string())

    ok("Done!")
    print("")


if __name__ == "__main__":
    main()
