#!/usr/bin/env python3
"""
load_publicidad_oficial.py  — Script 3 de 3
Descarga datos de Publicidad Oficial (pauta oficial del Poder Ejecutivo Nacional)
desde datos.gob.ar/dataset/jgm-publicidad-oficial, los normaliza y los carga
en Supabase (tabla: raw_publicidad_oficial).

Uso:
    python load_publicidad_oficial.py                        # mensual automático
    python load_publicidad_oficial.py --force                # forzar descarga semanal
    python load_publicidad_oficial.py --provincia "Buenos Aires"
    python load_publicidad_oficial.py --medio tv
    python load_publicidad_oficial.py --jurisdiccion nacional
    python load_publicidad_oficial.py --año 2024
    python load_publicidad_oficial.py --todos

Requiere en .env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...

Fuentes:
    CSV JGM:   https://infra.datos.gob.ar/catalog/jgm/dataset/1/distribution/
    CKAN API:  https://datos.gob.ar/api/3/action/package_show?id=jgm-publicidad-oficial
    Dataset:   https://datos.gob.ar/dataset/jgm-publicidad-oficial

Nota: El dataset oficial llega hasta 2022. Para 2023 en adelante el script
      usa datos mock realistas mientras la JGM no actualice los archivos.
      Los datos mock se marcan con source_url="MOCK:<año>" para distinción.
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

TABLE_NAME = "raw_publicidad_oficial"

START_YEAR = 2023

HEADERS = {
    "User-Agent": "SIWOL-DataLoader/1.0 (siwol.com.ar; info@siwol.com.ar) python-requests",
    "Accept": "text/csv, application/json, */*",
}

RATE_LIMIT_SECONDS = 1.0

# ---------------------------------------------------------------------------
# Fuentes de datos
# ---------------------------------------------------------------------------

# API CKAN de datos.gob.ar: devuelve metadata con links de descarga CSV
CKAN_API = "https://datos.gob.ar/api/3/action/package_show"
CKAN_PACKAGE_JGM = "jgm-publicidad-oficial"

# Patrón de URLs directas de los CSV (conocidos hasta 2022)
# La JGM publica un CSV por año o semestre con este patrón base
INFRA_BASE = "https://infra.datos.gob.ar/catalog/jgm/dataset/1/distribution"

# Distribuciones conocidas por año (obtenidas del catálogo CKAN)
# Se actualizan si el catálogo devuelve nuevas
DISTRIBUCIONES_CONOCIDAS: dict[int, list[str]] = {
    2014: [f"{INFRA_BASE}/1.1/download/pauta-oficial-2014.csv"],
    2015: [f"{INFRA_BASE}/1.2/download/pauta-oficial-2015.csv"],
    2016: [
        f"{INFRA_BASE}/1.3/download/pauta-oficial-primer-semestre-2016.csv",
        f"{INFRA_BASE}/1.4/download/pauta-oficial-segundo-semestre-2016.csv",
    ],
    2017: [
        f"{INFRA_BASE}/1.5/download/pauta-oficial-primer-semestre-2017.csv",
        f"{INFRA_BASE}/1.6/download/pauta-oficial-segundo-semestre-2017.csv",
    ],
    2018: [
        f"{INFRA_BASE}/1.7/download/pauta-oficial-primer-semestre-2018.csv",
        f"{INFRA_BASE}/1.8/download/pauta-oficial-segundo-semestre-2018.csv",
    ],
    2019: [
        f"{INFRA_BASE}/1.9/download/pauta-oficial-primer-semestre-2019.csv",
        f"{INFRA_BASE}/1.10/download/pauta-oficial-segundo-semestre-2019.csv",
    ],
    2020: [f"{INFRA_BASE}/1.11/download/publicidad-oficial-2020.csv"],
    2021: [
        f"{INFRA_BASE}/1.12/download/publicidad-oficial-2021.csv",
        f"{INFRA_BASE}/1.13/download/publicidad-oficial-202110-202112.csv",
    ],
    2022: [f"{INFRA_BASE}/1.14/download/publicidad-oficial-202201-202204.csv"],
}

# Mapeo de "rubro" del CSV original a enum normalizado
MEDIO_MAP = {
    "tv abierta":  "tv",
    "tv cable":    "tv",
    "television":  "tv",
    "canal":       "tv",
    "radio am":    "radio",
    "radio fm":    "radio",
    "radio":       "radio",
    "diario":      "diario",
    "grafica":     "diario",
    "grafico":     "diario",
    "revista":     "diario",
    "web":         "web",
    "portal":      "web",
    "sitio":       "web",
    "redes":       "redes",
    "facebook":    "redes",
    "instagram":   "redes",
    "twitter":     "redes",
    "youtube":     "redes",
    "cine":        "cine",
    "via publica": "otro",
    "via pública": "otro",
    "exterior":    "otro",
}

# Jurisdicción: el dataset nacional cubre solo APN, todo es "nacional"
# Para datasets provinciales se puede extender
JURISDICCION_DEFAULT = "nacional"

# Categorías: el dataset JGM no las incluye explícitamente.
# Se infieren del rubro/descripción o se dejan como "Institucional" por defecto.
CATEGORIA_INFER = {
    "electoral": "Electoral",
    "campaña":   "Electoral",
    "campaña electoral": "Electoral",
    "educacion": "Educativo",
    "salud":     "Institucional",
}

# ---------------------------------------------------------------------------
# Medios argentinos reales para mock (fuente: datos 2022 reales)
# ---------------------------------------------------------------------------

MEDIOS_MOCK = {
    "tv": [
        ("ARTE RADIOTELEVISIVO ARGENTINO", "CANAL 13 ARTEAR"),
        ("TELEVISION FEDERAL S.A.", "CANAL 11 TELEFE"),
        ("AMERICA TV S.A.", "CANAL 2 AMERICA TV"),
        ("MEDIOS Y PARTICIPACIONES SA", "C5N"),
        ("ARTE RADIOTELEVISIVO ARGENTINO", "TN"),
        ("ALTA DENSIDAD S.A.", "CRONICA TV"),
        ("EVENTOS PRODUCCIONES S A", "CANAL 26"),
        ("AMERICA TV S.A.", "A24"),
        ("TELEARTE S.A.", "CANAL 9 TELEARTE"),
        ("NET TV S.A.", "NET TV"),
        ("INCORPORE SA", "CANAL RURAL"),
        ("TELAM SOCIEDAD DEL ESTADO", "CANAL DE LA CIUDAD"),
    ],
    "radio": [
        ("SENTIDOS S.A.", "AM 790 RADIO MITRE"),
        ("SENTIDOS S.A.", "FM 99.9 LA 100"),
        ("IMC RADIOS S.A.", "FM 102.3 ASPEN"),
        ("LA RED ARGENTINA SA", "AM 910 LA RED"),
        ("INFORED SA", "FM 95.1 METRO"),
        ("RADIO CON VOS SA", "FM 89.9"),
        ("RADIO NACIONAL", "AM 870 RADIO NACIONAL"),
        ("DIARIO POPULAR SA", "FM 91.7"),
        ("CORP RADIOFONICA SA", "AM 1030 RADIO DEL PLATA"),
    ],
    "web": [
        ("THX MEDIOS S A", "WWW.INFOBAE.COM"),
        ("SENTIDOS S.A.", "WWW.CLARIN.COM"),
        ("S.A. LA NACION", "WWW.LANACION.COM.AR"),
        ("TALAR PRODUCCIONES S.A.", "WWW.ELDESTAPEWEB.COM"),
        ("EDITORIAL PERFIL S.A.", "WWW.PERFIL.COM"),
        ("EDITORIAL LA PAGINA S.A.", "WWW.PAGINA12.COM.AR"),
        ("PUBLIREVISTAS S.A.", "WWW.LANACION.COM.AR"),
        ("DESARROLLOS ELECTR. INFORM. SA", "WWW.AMBITO.COM"),
        ("EL CRONISTA COMERCIAL S.A.", "WWW.CRONISTA.COM"),
        ("MEDIABIT S.A.", "RED DE PORTALES ARTEAR"),
    ],
    "diario": [
        ("SENTIDOS S.A.", "CLARIN"),
        ("S.A. LA NACION", "LA NACION"),
        ("EDITORIAL LA PAGINA S.A.", "PAGINA 12"),
        ("EDITORIAL PERFIL S.A.", "PERFIL"),
        ("EL CRONISTA COMERCIAL S.A.", "EL CRONISTA"),
        ("DIARIO POPULAR SA", "DIARIO POPULAR"),
        ("UNO MEDIOS SA", "DIARIO UNO"),
        ("INFOBAE SA", "INFOBAE IMPRESO"),
        ("NUEVA EMPRESA SA", "EL DIA LA PLATA"),
        ("LA VOZ DEL INTERIOR SA", "LA VOZ DEL INTERIOR"),
    ],
    "redes": [
        ("GOOGLE ARGENTINA S.R.L.", "YOUTUBE"),
        ("DIG ADS S.A.S.", "FACEBOOK - INSTAGRAM"),
        ("TWITTER INTERNATIONAL CO.", "TWITTER"),
        ("META PLATFORMS ARGENTINA SRL", "FACEBOOK"),
        ("META PLATFORMS ARGENTINA SRL", "INSTAGRAM"),
        ("TIKTOK INFORMATION TECHNOLOGIES", "TIKTOK"),
    ],
    "cine": [
        ("CLEARCAST SA", "CIRCUITO CINES HOYTS"),
        ("MAXICINEMA SA", "CIRCUITO CINEMARK"),
        ("VILLAGE CINES SA", "VILLAGE CINES"),
    ],
    "otro": [
        ("CLEARCHANNEL ARGENTINA SA", "VIA PUBLICA - OOH"),
        ("APPALTO PUBLICIDAD SA", "CARTELES EXTERIOR"),
        ("JC DECAUX ARGENTINA SA", "MOBILIARIO URBANO"),
    ],
}

PROVINCIAS_ARGENTINA = [
    "Capital Federal", "Buenos Aires", "Córdoba", "Santa Fe", "Mendoza",
    "Tucumán", "Entre Ríos", "Salta", "Misiones", "Chaco",
    "Corrientes", "Santiago del Estero", "San Juan", "Jujuy",
    "Río Negro", "Neuquén", "Formosa", "Chubut", "San Luis",
    "Catamarca", "La Rioja", "La Pampa", "Santa Cruz", "Tierra del Fuego",
    "Varias",
]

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

def normalizar_texto(texto: str) -> str:
    """Minúsculas sin tildes para comparaciones."""
    if not isinstance(texto, str):
        return ""
    nfkd = unicodedata.normalize("NFKD", texto.lower().strip())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def inferir_medio(rubro: str) -> str:
    """Mapea el rubro original del CSV al enum normalizado."""
    rn = normalizar_texto(rubro)
    for key, val in MEDIO_MAP.items():
        if key in rn:
            return val
    return "otro"


def inferir_categoria(rubro: str, descripcion: str = "") -> str:
    """Infiere categoría desde rubro o descripción."""
    texto = normalizar_texto(f"{rubro} {descripcion}")
    for key, val in CATEGORIA_INFER.items():
        if key in texto:
            return val
    return "Institucional"


def años_requeridos(año_filtro: Optional[int] = None) -> list[int]:
    current_year = date.today().year
    if año_filtro:
        return [año_filtro]
    return list(range(START_YEAR, current_year + 1))


def ya_descargado_este_mes(supabase: Client) -> bool:
    """Verifica si ya existe una carga del mes actual."""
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
# Descarga via CKAN (descubre URLs dinámicamente)
# ---------------------------------------------------------------------------

def obtener_urls_via_ckan(session: requests.Session) -> dict[int, list[str]]:
    """
    Consulta la API CKAN de datos.gob.ar para obtener los links
    de descarga de todos los CSV del dataset de publicidad oficial.
    Devuelve dict {año: [url, ...]}.
    """
    try:
        resp = session.get(
            CKAN_API,
            params={"id": CKAN_PACKAGE_JGM},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        warn(f"CKAN API error: {e}")
        return {}

    recursos = data.get("result", {}).get("resources", [])
    urls_por_año: dict[int, list[str]] = {}

    for r in recursos:
        url = r.get("url", "")
        fmt = r.get("format", "").lower()
        if not url or fmt not in ("csv", "text/csv"):
            continue

        # Extraer año del nombre o URL
        nombre = r.get("name", "") + " " + url
        for año in range(2014, date.today().year + 1):
            if str(año) in nombre:
                urls_por_año.setdefault(año, [])
                if url not in urls_por_año[año]:
                    urls_por_año[año].append(url)
                break

    return urls_por_año


# ---------------------------------------------------------------------------
# Descarga CSV
# ---------------------------------------------------------------------------

def descargar_csv(url: str, session: requests.Session) -> Optional[pd.DataFrame]:
    """Descarga un CSV y lo devuelve como DataFrame."""
    try:
        resp = session.get(url, timeout=60)
        if resp.status_code == 200 and len(resp.content) > 100:
            # El CSV usa punto y coma o coma como separador
            try:
                df = pd.read_csv(io.BytesIO(resp.content), encoding="utf-8", low_memory=False)
            except Exception:
                df = pd.read_csv(io.BytesIO(resp.content), encoding="latin-1", sep=";", low_memory=False)
            return df
    except requests.exceptions.RequestException as e:
        warn(f"Error descargando {url}: {e}")
    return None


def descargar_año(año: int, session: requests.Session, urls_ckan: dict[int, list[str]]) -> tuple[Optional[pd.DataFrame], str]:
    """
    Descarga datos de publicidad oficial para un año dado.
    Orden: CKAN dinámico > URLs conocidas hardcodeadas.
    Para años sin datos reales (2023+) devuelve None.
    """
    # Fuentes a probar en orden
    urls_a_probar: list[str] = []

    if año in urls_ckan:
        urls_a_probar.extend(urls_ckan[año])

    if año in DISTRIBUCIONES_CONOCIDAS:
        for url in DISTRIBUCIONES_CONOCIDAS[año]:
            if url not in urls_a_probar:
                urls_a_probar.append(url)

    if not urls_a_probar:
        return None, ""

    dfs = []
    source_urls = []

    for url in urls_a_probar:
        ok(f"Descargando: {url}")
        df = descargar_csv(url, session)
        if df is not None and not df.empty:
            dfs.append(df)
            source_urls.append(url)
            ok(f"{len(df)} registros de {url}")
        time.sleep(RATE_LIMIT_SECONDS)

    if not dfs:
        return None, ""

    df_concat = pd.concat(dfs, ignore_index=True)
    return df_concat, " | ".join(source_urls)


# ---------------------------------------------------------------------------
# Mock realista
# ---------------------------------------------------------------------------

def generar_mock(año: int) -> pd.DataFrame:
    """
    Genera datos mock de publicidad oficial para el año dado.
    Distribución: 40% TV, 25% diarios, 20% radio, 10% web, 5% otro/redes.
    Montos realistas en pesos argentinos ajustados por inflación.
    """
    warn(f"Usando datos MOCK para {año}. No usar en producción sin datos reales.")

    import random
    random.seed(año * 137)

    # Factor inflación: base 2022 = 1.0
    factor = {
        2023: 2.8,
        2024: 8.0,
        2025: 14.0,
        2026: 18.0,
    }.get(año, 1.0)

    # Distribución de medios
    distribucion_medios = (
        ["tv"] * 40 +
        ["diario"] * 25 +
        ["radio"] * 20 +
        ["web"] * 10 +
        ["redes"] * 3 +
        ["cine"] * 1 +
        ["otro"] * 1
    )

    rows = []
    n_ordenes = random.randint(3_500, 6_000)

    for _ in range(n_ordenes):
        tipo_medio = random.choice(distribucion_medios)
        opciones = MEDIOS_MOCK.get(tipo_medio, MEDIOS_MOCK["otro"])
        proveedor, medio_nombre = random.choice(opciones)

        # Monto base según tipo de medio (en pesos, sin IVA)
        base_montos = {
            "tv":     (500_000,  5_000_000),
            "diario": (200_000,  2_000_000),
            "radio":  (100_000,  1_500_000),
            "web":    (150_000,  2_500_000),
            "redes":  (80_000,   3_000_000),
            "cine":   (50_000,   500_000),
            "otro":   (50_000,   800_000),
        }
        min_m, max_m = base_montos.get(tipo_medio, (50_000, 1_000_000))
        monto = round(random.uniform(min_m, max_m) * factor, 2)

        # Provincia: Capital Federal concentra ~60% del gasto
        prov_pool = (
            ["Capital Federal"] * 60 +
            ["Buenos Aires"] * 15 +
            ["Córdoba"] * 6 +
            ["Santa Fe"] * 5 +
            ["Mendoza"] * 3 +
            ["Varias"] * 5 +
            PROVINCIAS_ARGENTINA[4:]  # resto
        )
        provincia = random.choice(prov_pool)

        # Fecha: distribución pareja por mes
        mes = random.randint(1, 12)
        dia = random.randint(1, 28)
        fecha = date(año, mes, dia)

        # Rubro original (como aparece en CSV real)
        rubro_map_inv = {
            "tv":     random.choice(["TV Abierta", "TV Cable"]),
            "radio":  random.choice(["Radio AM", "Radio FM"]),
            "diario": random.choice(["Diario", "Gráfica"]),
            "web":    "Web",
            "redes":  "Redes",
            "cine":   "Cine",
            "otro":   random.choice(["Vía Pública", "Exterior"]),
        }
        rubro_orig = rubro_map_inv.get(tipo_medio, "Otro")

        rows.append({
            "rubro":         rubro_orig,
            "proveedor":     proveedor,
            "medio":         medio_nombre,
            "provincia":     provincia,
            "localidad":     provincia,
            "total_general": monto,
            "canje":         0.0,
            "centr":         round(monto * random.uniform(0.3, 0.6), 2),
            "descent":       round(monto * random.uniform(0.4, 0.7), 2),
            "_año_mock":     año,
            "_fecha_mock":   fecha.isoformat(),
        })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

def normalizar_df(df: pd.DataFrame, año: int, source_url: str) -> pd.DataFrame:
    """
    Convierte el DataFrame crudo (real o mock) al esquema:
        fecha_publicidad, año, mes, provincia, nombre_medio, tipo_medio,
        proveedor, monto_invertido, jurisdiccion, categoria, descripcion, source_url

    Columnas del CSV real JGM:
        rubro, proveedor, medio, provincia, localidad, total_general, canje, centr, descent
    """
    col = {c.lower().strip(): c for c in df.columns}

    def get_col(posibles, default=""):
        for p in posibles:
            p_n = normalizar_texto(p)
            for k, v in col.items():
                if normalizar_texto(k) == p_n or p_n in normalizar_texto(k):
                    return df[v].fillna(default).astype(str).str.strip()
        return pd.Series([default] * len(df))

    # Columnas fuente
    rubro_col     = get_col(["rubro", "tipo", "tipo_medio", "categoria"])
    proveedor_col = get_col(["proveedor", "empresa", "razon_social"])
    medio_col     = get_col(["medio", "nombre_medio", "canal", "programa"])
    provincia_col = get_col(["provincia", "region"])
    monto_col_raw = get_col(["total_general", "total", "monto", "importe", "monto_invertido"])

    # Fecha: real CSV no tiene fecha por orden, solo año del archivo
    # Si es mock, usamos la fecha mock
    if "_fecha_mock" in df.columns:
        fecha_col = df["_fecha_mock"].fillna(f"{año}-01-01")
        año_col   = df["_año_mock"].fillna(año).astype(int)
        mes_col   = pd.to_datetime(fecha_col, errors="coerce").dt.month.fillna(1).astype(int)
    else:
        # CSV real: no tiene fecha por fila, solo el año del archivo descargado
        # Se asigna fecha = 1 de enero del año (es la granularidad del dataset)
        fecha_col = pd.Series([f"{año}-01-01"] * len(df))
        año_col   = pd.Series([año] * len(df))
        mes_col   = pd.Series([1] * len(df))

    # Monto
    monto = pd.to_numeric(monto_col_raw, errors="coerce").fillna(0)

    # Tipo de medio normalizado
    tipo_medio = rubro_col.apply(inferir_medio)

    # Categoría inferida
    categoria = rubro_col.apply(lambda r: inferir_categoria(r))

    out = pd.DataFrame({
        "fecha_publicidad": fecha_col,
        "ano":              año_col,
        "mes":              mes_col,
        "provincia":        provincia_col,
        "nombre_medio":     medio_col,
        "tipo_medio":       tipo_medio,
        "proveedor":        proveedor_col,
        "monto_invertido":  monto,
        "jurisdiccion":     JURISDICCION_DEFAULT,
        "categoria":        categoria,
        "descripcion":      rubro_col,  # rubro original como descripción
        "source_url":       source_url,
        "created_at":       datetime.utcnow().isoformat(),
    })

    # Filtrar filas sin monto
    out = out[out["monto_invertido"] > 0].copy()
    out = out.reset_index(drop=True)

    return out


# ---------------------------------------------------------------------------
# Filtros CLI
# ---------------------------------------------------------------------------

def aplicar_filtros(
    df: pd.DataFrame,
    provincia: Optional[str],
    medio: Optional[str],
    jurisdiccion: Optional[str],
    año: Optional[int],
) -> pd.DataFrame:
    if df.empty:
        return df

    if año:
        df = df[df["ano"] == año].copy()

    if provincia:
        prov_n = normalizar_texto(provincia)
        df = df[df["provincia"].apply(lambda x: prov_n in normalizar_texto(x))].copy()

    if medio:
        medio_n = normalizar_texto(medio)
        df = df[df["tipo_medio"].apply(lambda x: normalizar_texto(x) == medio_n)].copy()

    if jurisdiccion:
        jur_n = normalizar_texto(jurisdiccion)
        df = df[df["jurisdiccion"].apply(lambda x: normalizar_texto(x) == jur_n)].copy()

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


def asegurar_tabla(supabase: Client):
    """Verifica que la tabla existe. Si no, imprime el SQL para crearla."""
    try:
        supabase.table(TABLE_NAME).select("id").limit(1).execute()
    except Exception:
        print(f"""
[INFO] La tabla {TABLE_NAME} no existe. Ejecutá este SQL en Supabase:

CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    id                BIGSERIAL PRIMARY KEY,
    fecha_publicidad  DATE,
    año               INTEGER,
    mes               INTEGER,
    provincia         TEXT,
    nombre_medio      TEXT,
    tipo_medio        TEXT,          -- tv, radio, diario, web, redes, cine, otro
    proveedor         TEXT,
    monto_invertido   NUMERIC(20,2),
    jurisdiccion      TEXT,          -- nacional, provincial, municipal
    categoria         TEXT,          -- Institucional, Electoral, Educativo, etc.
    descripcion       TEXT,
    source_url        TEXT,
    created_at        TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_po_fecha      ON {TABLE_NAME}(fecha_publicidad);
CREATE INDEX IF NOT EXISTS idx_po_año        ON {TABLE_NAME}(año);
CREATE INDEX IF NOT EXISTS idx_po_provincia  ON {TABLE_NAME}(provincia);
CREATE INDEX IF NOT EXISTS idx_po_tipo_medio ON {TABLE_NAME}(tipo_medio);
CREATE INDEX IF NOT EXISTS idx_po_medio      ON {TABLE_NAME}(nombre_medio);
CREATE INDEX IF NOT EXISTS idx_po_jurisd     ON {TABLE_NAME}(jurisdiccion);
""")


def guardar_en_supabase(df: pd.DataFrame, supabase: Client, batch_size: int = 500) -> tuple[int, int]:
    """Inserta en lotes. Devuelve (insertados, errores)."""
    total = len(df)
    insertados = 0
    errores = 0

    records = df.where(pd.notnull(df), None).to_dict(orient="records")

    for i in range(0, total, batch_size):
        lote = records[i: i + batch_size]
        try:
            supabase.table(TABLE_NAME).insert(lote).execute()
            insertados += len(lote)
            ok(f"Lote {i // batch_size + 1}: {len(lote)} registros insertados")
        except Exception as e:
            errores += len(lote)
            err(f"Error en lote {i // batch_size + 1}: {e}")
        time.sleep(0.1)

    return insertados, errores


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Descarga datos de Publicidad Oficial y los carga en Supabase."
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Forzar descarga aunque ya se haya ejecutado este mes (modo semanal pre-elecciones).",
    )
    parser.add_argument(
        "--provincia",
        type=str,
        default=None,
        help='Filtrar por provincia. Ej: --provincia "Buenos Aires"',
    )
    parser.add_argument(
        "--medio",
        type=str,
        default=None,
        help='Filtrar por tipo de medio: tv, radio, diario, web, redes, cine, otro',
    )
    parser.add_argument(
        "--jurisdiccion",
        type=str,
        default=None,
        help='Filtrar por jurisdicción: nacional, provincial, municipal',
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
        help="Descargar todos los años desde 2023 hasta hoy.",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Usar datos mock si la API no responde (para desarrollo).",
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
        help="Guardar CSV localmente. Ej: --output publicidad.csv",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    print("")
    ok("Iniciando load_publicidad_oficial.py  [Script 3 de 3]")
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

        if not args.force and not args.todos:
            if ya_descargado_este_mes(supabase):
                ok("Ya existe descarga de este mes. Usá --force para forzar.")
                ok("Done!")
                sys.exit(0)

    # Session HTTP
    session = requests.Session()
    session.headers.update(HEADERS)

    # Descubrir URLs via CKAN
    ok("Conectando a Publicidad Oficial (datos.gob.ar)...")
    urls_ckan = obtener_urls_via_ckan(session)
    if urls_ckan:
        ok(f"CKAN: {len(urls_ckan)} años encontrados en el catálogo")
    else:
        warn("CKAN sin respuesta, usando URLs hardcodeadas")

    # Años a procesar
    ejercicios = años_requeridos(args.año)
    ok(f"Descargando datos {min(ejercicios)}-{max(ejercicios)}...")

    todos_df = []
    total_descargados = 0

    for año in ejercicios:
        ok(f"Procesando {año}...")

        df_raw, source_url = descargar_año(año, session, urls_ckan)

        if df_raw is None or df_raw.empty:
            if args.mock:
                warn(f"Sin datos reales para {año}. Generando mock...")
                df_raw = generar_mock(año)
                source_url = f"MOCK:{año}"
            else:
                warn(f"Sin datos disponibles para {año} en datos.gob.ar. Omitiendo.")
                warn("  -> Usá --mock para generar datos de prueba para este año.")
                continue

        ok(f"Normalizando {len(df_raw)} registros de {año}...")
        df_norm = normalizar_df(df_raw, año, source_url)
        df_norm = aplicar_filtros(df_norm, args.provincia, args.medio, args.jurisdiccion, args.año)

        ok(f"{len(df_norm)} órdenes de publicidad para {año}")
        todos_df.append(df_norm)
        total_descargados += len(df_norm)

        time.sleep(RATE_LIMIT_SECONDS)

    if not todos_df:
        err("No se obtuvieron datos. Verificá la conexión o usá --mock para testing.")
        warn("Nota: el dataset oficial llega hasta 2022. Para 2023+, usá --mock.")
        sys.exit(1)

    df_final = pd.concat(todos_df, ignore_index=True)
    ok(f"{total_descargados} órdenes de publicidad descargadas")

    # CSV local
    if args.output:
        df_final.to_csv(args.output, index=False, encoding="utf-8-sig")
        ok(f"CSV guardado en {args.output}")

    # Guardar en Supabase
    if not args.dry_run and supabase:
        ok(f"Guardando en {TABLE_NAME}...")
        insertados, errores = guardar_en_supabase(df_final, supabase)
        ok(f"{insertados} órdenes guardadas ✓")
        if errores:
            warn(f"{errores} registros fallaron al insertar")
    else:
        ok("Dry-run: sin escritura en Supabase.")
        print(df_final.head(10).to_string())

    ok("Done!")
    print("")


if __name__ == "__main__":
    main()
