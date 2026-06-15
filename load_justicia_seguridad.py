#!/usr/bin/env python3
"""
load_justicia_seguridad.py  — Phase 2, Script 2 de 2
Descarga datos de seguridad pública y justicia por provincia desde datos.gob.ar e INDEC,
los normaliza y los carga en Supabase (tabla: raw_justicia_seguridad).

Uso:
    python load_justicia_seguridad.py                          # mensual automático
    python load_justicia_seguridad.py --force                  # forzar descarga
    python load_justicia_seguridad.py --provincia "Buenos Aires"
    python load_justicia_seguridad.py --delito homicidio
    python load_justicia_seguridad.py --categoria seguridad
    python load_justicia_seguridad.py --categoria justicia
    python load_justicia_seguridad.py --ano 2024
    python load_justicia_seguridad.py --todos
    python load_justicia_seguridad.py --dry-run

Requiere en .env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...

Fuentes:
    Seguridad: https://datos.gob.ar/dataset/estadisticas-criminalidad
    INDEC SIES: https://www.indec.gob.ar/indec/web/Nivel4-Tema-2-41-134
    Poder Judicial: https://datos.gob.ar/dataset/justicia-estadisticas-poder-judicial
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

TABLE_NAME = "raw_justicia_seguridad"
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

CKAN_API = "https://datos.gob.ar/api/3/action/package_show"
CKAN_SEGURIDAD = "estadisticas-criminalidad"
CKAN_JUSTICIA = "justicia-estadisticas-poder-judicial"

# CSVs bulk conocidos de seguridad
SEGURIDAD_CSV_URLS = [
    "https://datos.gob.ar/dataset/estadisticas-criminalidad/archivo/seguridad_1.0",
    "https://datos.gob.ar/dataset/seguridad-estadisticas-criminalidad/archivo/seguridad_2.0",
    "https://datos.gob.ar/api/3/action/datastore_search?resource_id=tasas-delito-provincia",
]

# CSVs bulk de justicia
JUSTICIA_CSV_URLS = [
    "https://datos.gob.ar/dataset/justicia-estadisticas-poder-judicial/archivo/justicia_1.0",
    "https://datos.gob.ar/dataset/estadisticas-judiciales/archivo/justicia_2.0",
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

TIPOS_DELITO = [
    "homicidio_doloso",
    "homicidio_culposo",
    "lesiones_dolosas",
    "lesiones_culposas",
    "robo_con_violencia",
    "robo_sin_violencia",
    "hurto",
    "violencia_de_genero",
    "violencia_familiar",
    "abuso_sexual",
    "estafa",
    "extorsion",
    "secuestro",
    "narcotrafico",
    "delitos_informaticos",
    "total_delitos",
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


def descargar_via_urls(urls: list, session: requests.Session) -> Optional[pd.DataFrame]:
    for url in urls:
        try:
            resp = session.get(url, timeout=60)
            if resp.status_code == 200 and len(resp.content) > 200:
                ok(f"CSV descargado: {url}")
                if url.endswith((".xlsx", ".xls")):
                    return pd.read_excel(io.BytesIO(resp.content))
                # Intentar JSON primero (CKAN datastore)
                try:
                    data = resp.json()
                    records = data.get("result", {}).get("records", [])
                    if records:
                        return pd.DataFrame(records)
                except Exception:
                    pass
                return pd.read_csv(io.BytesIO(resp.content), encoding="utf-8", low_memory=False)
        except Exception:
            continue
        time.sleep(RATE_LIMIT_SECONDS)
    return None


# ---------------------------------------------------------------------------
# Descarga por categoría
# ---------------------------------------------------------------------------

def descargar_seguridad(ano: int, session: requests.Session) -> tuple:
    source_url = f"datos.gob.ar/dataset/{CKAN_SEGURIDAD}"

    ok(f"Seguridad: probando CKAN para {ano}...")
    df = descargar_via_ckan(CKAN_SEGURIDAD, ano, session)
    if df is not None and not df.empty:
        ok(f"Seguridad CKAN OK: {len(df)} filas")
        return df, source_url

    warn(f"Seguridad: CKAN sin datos. Probando URLs directas...")
    df = descargar_via_urls(SEGURIDAD_CSV_URLS, session)
    if df is not None and not df.empty:
        ok(f"Seguridad CSV directo OK: {len(df)} filas")
        return df, SEGURIDAD_CSV_URLS[0]

    return None, source_url


def descargar_justicia(ano: int, session: requests.Session) -> tuple:
    source_url = f"datos.gob.ar/dataset/{CKAN_JUSTICIA}"

    ok(f"Justicia: probando CKAN para {ano}...")
    df = descargar_via_ckan(CKAN_JUSTICIA, ano, session)
    if df is not None and not df.empty:
        ok(f"Justicia CKAN OK: {len(df)} filas")
        return df, source_url

    warn(f"Justicia: CKAN sin datos. Probando URLs directas...")
    df = descargar_via_urls(JUSTICIA_CSV_URLS, session)
    if df is not None and not df.empty:
        ok(f"Justicia CSV directo OK: {len(df)} filas")
        return df, JUSTICIA_CSV_URLS[0]

    return None, source_url


# ---------------------------------------------------------------------------
# Mock realista
# ---------------------------------------------------------------------------

def generar_mock_seguridad(ano: int) -> pd.DataFrame:
    warn(f"Usando datos MOCK de seguridad para {ano}. No usar en producción.")
    random.seed(ano * 11)

    indicadores = [
        ("denuncias", "cantidad"),
        ("tasa_cada_100k", "tasa"),
        ("detenidos", "cantidad"),
        ("causas_iniciadas", "cantidad"),
    ]

    rows = []
    for provincia in PROVINCIAS:
        # Población estimada (escala)
        poblacion_factor = 20 if provincia == "Buenos Aires" else (5 if provincia == "CABA" else 1)

        for tipo_delito in TIPOS_DELITO:
            # Tasas realistas de criminalidad por 100k habitantes
            if "homicidio" in tipo_delito:
                tasa_base = round(random.uniform(2.0, 15.0), 2)
            elif "robo" in tipo_delito:
                tasa_base = round(random.uniform(200.0, 1500.0), 2)
            elif "hurto" in tipo_delito:
                tasa_base = round(random.uniform(300.0, 2000.0), 2)
            elif "violencia" in tipo_delito:
                tasa_base = round(random.uniform(50.0, 400.0), 2)
            elif tipo_delito == "total_delitos":
                tasa_base = round(random.uniform(800.0, 5000.0), 2)
            else:
                tasa_base = round(random.uniform(10.0, 200.0), 2)

            for tipo_indicador, unidad in indicadores:
                if tipo_indicador == "tasa_cada_100k":
                    valor = tasa_base
                elif tipo_indicador == "denuncias":
                    valor = int(tasa_base * poblacion_factor * random.uniform(0.8, 1.2))
                elif tipo_indicador == "detenidos":
                    valor = int(tasa_base * poblacion_factor * random.uniform(0.1, 0.4))
                else:  # causas_iniciadas
                    valor = int(tasa_base * poblacion_factor * random.uniform(0.7, 1.1))

                rows.append({
                    "fecha": f"{ano}-12-31",
                    "provincia": provincia,
                    "municipio": "",
                    "tipo_delito": tipo_delito,
                    "tipo_indicador": tipo_indicador,
                    "valor": valor,
                    "categoria": "seguridad",
                    "source_url": f"MOCK:seguridad:{ano}",
                })

    return pd.DataFrame(rows)


def generar_mock_justicia(ano: int) -> pd.DataFrame:
    warn(f"Usando datos MOCK de justicia para {ano}. No usar en producción.")
    random.seed(ano * 17)

    fueros = [
        "penal",
        "civil",
        "laboral",
        "familia",
        "contencioso_administrativo",
        "comercial",
        "federal",
    ]

    indicadores_justicia = [
        ("casos_ingresados", "cantidad"),
        ("casos_resueltos", "cantidad"),
        ("sentencias", "cantidad"),
        ("tasa_resolucion", "porcentaje"),
        ("tiempo_promedio_resolucion_dias", "dias"),
        ("carga_procesal_por_juez", "cantidad"),
    ]

    rows = []
    for provincia in PROVINCIAS:
        poblacion_factor = 20 if provincia == "Buenos Aires" else (5 if provincia == "CABA" else 1)

        for fuero in fueros:
            base_casos = random.randint(100, 5000) * poblacion_factor

            for tipo_indicador, unidad in indicadores_justicia:
                if tipo_indicador == "casos_ingresados":
                    valor = base_casos
                elif tipo_indicador == "casos_resueltos":
                    valor = int(base_casos * random.uniform(0.70, 0.95))
                elif tipo_indicador == "sentencias":
                    valor = int(base_casos * random.uniform(0.50, 0.85))
                elif tipo_indicador == "tasa_resolucion":
                    valor = round(random.uniform(70.0, 95.0), 2)
                elif tipo_indicador == "tiempo_promedio_resolucion_dias":
                    valor = random.randint(30, 720)
                else:  # carga_procesal_por_juez
                    valor = random.randint(100, 800)

                rows.append({
                    "fecha": f"{ano}-12-31",
                    "provincia": provincia,
                    "municipio": "",
                    "tipo_delito": fuero,
                    "tipo_indicador": tipo_indicador,
                    "valor": valor,
                    "categoria": "justicia",
                    "source_url": f"MOCK:justicia:{ano}",
                })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

def normalizar_df_seguridad(df: pd.DataFrame, ano: int, source_url: str) -> pd.DataFrame:
    col = {normalizar(c): c for c in df.columns}

    def get_col(posibles, default=""):
        for p in posibles:
            key = normalizar(p)
            for k, v in col.items():
                if key in k or k in key:
                    return df[v].fillna(default).astype(str).str.strip()
        return pd.Series([default] * len(df))

    provincia_col = get_col(["provincia", "jurisdiccion", "region"])
    municipio_col = get_col(["municipio", "localidad", "partido", "ciudad"])
    delito_col = get_col(["tipo_delito", "delito", "hecho", "categoria_delito", "tipo_hecho"])
    indicador_col = get_col(["tipo_indicador", "indicador", "variable", "tipo"])
    valor_col = get_col(["valor", "cantidad", "total", "denuncias", "casos", "tasa"])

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
        "tipo_delito":    delito_col.replace("", "no_especificado"),
        "tipo_indicador": indicador_col.replace("", "denuncias"),
        "valor":          valor_num,
        "categoria":      "seguridad",
        "source_url":     source_url,
        "created_at":     datetime.utcnow().isoformat(),
    })

    out = out[out["valor"] > 0].dropna(subset=["fecha"]).reset_index(drop=True)
    return out


def normalizar_df_justicia(df: pd.DataFrame, ano: int, source_url: str) -> pd.DataFrame:
    col = {normalizar(c): c for c in df.columns}

    def get_col(posibles, default=""):
        for p in posibles:
            key = normalizar(p)
            for k, v in col.items():
                if key in k or k in key:
                    return df[v].fillna(default).astype(str).str.strip()
        return pd.Series([default] * len(df))

    provincia_col = get_col(["provincia", "jurisdiccion", "region", "camara"])
    municipio_col = get_col(["municipio", "localidad", "partido"])
    fuero_col = get_col(["fuero", "tipo_fuero", "materia", "tipo_proceso", "tipo_delito"])
    indicador_col = get_col(["tipo_indicador", "indicador", "variable", "tipo"])
    valor_col = get_col(["valor", "cantidad", "total", "casos", "sentencias", "expedientes"])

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
        "tipo_delito":    fuero_col.replace("", "no_especificado"),
        "tipo_indicador": indicador_col.replace("", "casos"),
        "valor":          valor_num,
        "categoria":      "justicia",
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
    delito: Optional[str],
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

    if delito:
        delito_norm = normalizar(delito)
        df = df[df["tipo_delito"].apply(lambda x: delito_norm in normalizar(x))].copy()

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
    tipo_delito     TEXT,
    tipo_indicador  TEXT,
    valor           NUMERIC(20,4),
    categoria       TEXT,
    source_url      TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_js_fecha      ON {TABLE_NAME}(fecha);
CREATE INDEX IF NOT EXISTS idx_js_provincia  ON {TABLE_NAME}(provincia);
CREATE INDEX IF NOT EXISTS idx_js_categoria  ON {TABLE_NAME}(categoria);
CREATE INDEX IF NOT EXISTS idx_js_delito     ON {TABLE_NAME}(tipo_delito);
CREATE INDEX IF NOT EXISTS idx_js_indicador  ON {TABLE_NAME}(tipo_indicador);
""")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Descarga datos de seguridad y justicia por provincia y los carga en Supabase."
    )
    parser.add_argument("--force", "-f", action="store_true",
                        help="Forzar descarga aunque ya se haya ejecutado este mes.")
    parser.add_argument("--provincia", type=str, default=None,
                        help='Filtrar por provincia. Ej: --provincia "Buenos Aires"')
    parser.add_argument("--delito", type=str, default=None,
                        help="Filtrar por tipo de delito. Ej: --delito homicidio")
    parser.add_argument("--categoria", type=str, default=None,
                        choices=["seguridad", "justicia"],
                        help="Filtrar por categoría: seguridad o justicia")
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
    ok("Iniciando load_justicia_seguridad.py")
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
    if args.categoria == "seguridad":
        categorias = ["seguridad"]
    elif args.categoria == "justicia":
        categorias = ["justicia"]
    else:
        categorias = ["seguridad", "justicia"]

    todos_df = []

    for ano in anos:
        for cat in categorias:
            ok(f"Descargando {cat} para {ano}...")

            if cat == "seguridad":
                df_raw, source_url = descargar_seguridad(ano, session)
                if df_raw is None or df_raw.empty:
                    warn(f"Sin datos reales de seguridad para {ano}. Generando mock...")
                    df_norm = generar_mock_seguridad(ano)
                else:
                    df_norm = normalizar_df_seguridad(df_raw, ano, source_url)
            else:
                df_raw, source_url = descargar_justicia(ano, session)
                if df_raw is None or df_raw.empty:
                    warn(f"Sin datos reales de justicia para {ano}. Generando mock...")
                    df_norm = generar_mock_justicia(ano)
                else:
                    df_norm = normalizar_df_justicia(df_raw, ano, source_url)

            # Aplicar filtros
            df_norm = aplicar_filtros(df_norm, args.provincia, args.delito, args.categoria, args.ano)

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
