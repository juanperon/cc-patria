#!/usr/bin/env python3
"""
load_dine_data.py
Descarga datos electorales DINE/SPRE de Córdoba (2011-2026),
los normaliza y los carga en Supabase (raw_dine + signal_territorial).

Uso:
    python load_dine_data.py --provincia "Córdoba" --desde 2011 --hasta 2026

Requiere en .env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...
"""

import argparse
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
# Config
# ---------------------------------------------------------------------------
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# SPRE API base (Sistema de Publicación de Resultados Electorales - DINE)
SPRE_BASE = "https://resultados.mininterior.gob.ar/api"

# datos.gob.ar CKAN fallback
DATOS_GOB_BASE = "https://datos.gob.ar/api/3/action/datastore_search"

# Elecciones nacionales 2011-2026 donde participa Córdoba
ELECCIONES_NACIONALES = [
    (2011, "generales",    "Elecciones Generales 2011"),
    (2013, "legislativas", "Elecciones Legislativas 2013"),
    (2015, "primarias",    "PASO 2015"),
    (2015, "generales",    "Elecciones Generales 2015"),
    (2017, "legislativas", "Elecciones Legislativas 2017"),
    (2019, "primarias",    "PASO 2019"),
    (2019, "generales",    "Elecciones Generales 2019"),
    (2021, "legislativas", "Elecciones Legislativas 2021"),
    (2023, "primarias",    "PASO 2023"),
    (2023, "generales",    "Elecciones Generales 2023"),
    (2025, "legislativas", "Elecciones Legislativas 2025"),
]

# Mapeo departamentos DINE → nombres canónicos del schema geo_territorios
DEPARTAMENTO_MAP = {
    "capital":                       "Córdoba (Capital)",
    "cordoba":                       "Córdoba (Capital)",
    "cordoba capital":               "Córdoba (Capital)",
    "colon":                         "Colón",
    "punilla":                       "Punilla",
    "santa maria":                   "Santa María",
    "tulumba":                       "Tulumba",
    "rio cuarto":                    "Río Cuarto",
    "juarez celman":                 "Juárez Celman",
    "tercero arriba":                "Tercero Arriba",
    "general roca":                  "General Roca",
    "gral roca":                     "General Roca",
    "san justo":                     "San Justo",
    "marcos juarez":                 "Marcos Juárez",
    "ischilin":                      "Ischilín",
    "calamuchita":                   "Calamuchita",
    "presidente roque saenz pena":   "Presidente Roque Sáenz Peña",
    "saenz pena":                    "Presidente Roque Sáenz Peña",
    "pres roque saenz pena":         "Presidente Roque Sáenz Peña",
    "exaltacion de la cruz":         "Exaltación de la Cruz",
    "cruz del eje":                  "Cruz del Eje",
    "rio segundo":                   "Río Segundo",
    "san alberto":                   "San Alberto",
    "gimenez":                       "Giménez",
    "minas":                         "Giménez",
    "pocho":                         "Pocho",
    "achiras":                       "Achiras",
    "ayacucho":                      "Ayacucho",
    "general san martin":            "Gral. San Martín",
    "gral san martin":               "Gral. San Martín",
    "norte":                         "Norte",
    "sobremonte":                    "Sobremonte",
    "cosquin":                       "Punilla",
    "rio primero":                   "Río Segundo",
}

PROVINCIA_INDEC = "14"
MAX_RETRIES     = 3
RETRY_WAIT      = 2

# Resource IDs CKAN conocidos (datos.gob.ar)
# Pueden necesitar actualización si CKAN cambia los IDs
CKAN_RESOURCES = {
    2011: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
    2013: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
    2015: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
    2017: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
    2019: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
    2021: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
    2023: "3571e5a4-e9e2-4869-b678-a5d9e80d1bc1",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def normalizar(texto: str) -> str:
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto.lower().strip())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalizar_departamento(raw: str) -> Optional[str]:
    key = normalizar(raw)
    # Intento exacto
    if key in DEPARTAMENTO_MAP:
        return DEPARTAMENTO_MAP[key]
    # Intento parcial (primeras 6 chars)
    for k, v in DEPARTAMENTO_MAP.items():
        if key.startswith(k[:6]) or k.startswith(key[:6]):
            return v
    return None


def get_supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        log.error("Faltan SUPABASE_URL o SUPABASE_ANON_KEY en el .env")
        sys.exit(1)
    return create_client(url, key)


def safe_request(url: str, params: dict, retries: int = MAX_RETRIES) -> dict:
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            log.warning(f"  Intento {attempt}/{retries} fallido ({url}): {exc}")
            if attempt < retries:
                time.sleep(RETRY_WAIT * attempt)
    raise RuntimeError(f"No se pudo conectar a {url} después de {retries} intentos")


# ---------------------------------------------------------------------------
# Descarga SPRE
# ---------------------------------------------------------------------------

def listar_elecciones_spre(anio_desde: int, anio_hasta: int) -> list:
    try:
        data = safe_request(f"{SPRE_BASE}/procesos", {})
        procesos = data if isinstance(data, list) else data.get("procesos", [])
        return [
            p for p in procesos
            if anio_desde <= int(str(p.get("anio", p.get("año", 0)))[:4]) <= anio_hasta
        ]
    except Exception as exc:
        log.warning(f"SPRE /procesos no disponible: {exc}")
        return []


def descargar_resultado_spre(proceso_id: int) -> list:
    filas = []
    endpoints = [
        f"{SPRE_BASE}/resultados/{proceso_id}/agrupaciones/votos",
        f"{SPRE_BASE}/resultados/{proceso_id}/totales",
        f"{SPRE_BASE}/resultados/{proceso_id}",
    ]
    params = {"distritoId": PROVINCIA_INDEC}

    for ep in endpoints:
        try:
            data = safe_request(ep, params)
            items = (
                data if isinstance(data, list)
                else data.get("resultados", data.get("agrupaciones", data.get("data", [])))
            )
            if items:
                filas.extend(items)
                break
        except Exception as exc:
            log.debug(f"  Endpoint {ep} falló: {exc}")

    return filas


# ---------------------------------------------------------------------------
# Descarga CKAN (fallback)
# ---------------------------------------------------------------------------

def descargar_ckan(resource_id: str, anio: int, provincia: str, chunk: int = 500) -> list:
    filas  = []
    offset = 0

    while True:
        params = {
            "resource_id": resource_id,
            "limit":       chunk,
            "offset":      offset,
            "filters":     '{"NOMBRE_PROVINCIA":"' + provincia + '","ANIO":"' + str(anio) + '"}',
        }
        try:
            data = safe_request(DATOS_GOB_BASE, params)
        except RuntimeError as exc:
            log.warning(f"  CKAN falló en offset {offset}: {exc}")
            break

        if not data.get("success"):
            break

        records = data["result"]["records"]
        if not records:
            break

        filas.extend(records)
        offset += chunk
        total = data["result"].get("total", 0)
        log.info(f"    CKAN: {len(filas)}/{total}...")

        if len(filas) >= total:
            break

    return filas


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

COL_MAP = {
    "anio": "anio", "año": "anio", "ANIO": "anio",
    "seccion": "departamento", "seccionNombre": "departamento",
    "NOMBRE_SECCION": "departamento", "NOMBRE_DEPARTAMENTO": "departamento",
    "agrupacion": "candidato", "agrupacionNombre": "candidato",
    "NOMBRE_AGRUPACION": "candidato", "AGRUPACION": "candidato",
    "votos": "votos", "VOTOS": "votos", "votosTotales": "votos",
    "VOTOS_CANDIDATURA": "votos",
    "participacion": "participacion", "PARTICIPACION": "participacion",
    "porcentaje_participacion": "participacion",
    "ELECTORES": "electores",
    "provincia": "provincia", "NOMBRE_PROVINCIA": "provincia",
    "distritoNombre": "provincia",
    "categoria": "categoria", "NOMBRE_CATEGORIA": "categoria",
}


def normalizar_dataframe(registros: list, anio: int, tipo: str, provincia_arg: str) -> pd.DataFrame:
    if not registros:
        return pd.DataFrame()

    df = pd.DataFrame(registros)

    # Renombrar columnas
    rename = {k: v for k, v in COL_MAP.items() if k in df.columns}
    df = df.rename(columns=rename)

    # Asegurar columnas mínimas
    for col in ["provincia", "departamento", "candidato", "votos", "participacion"]:
        if col not in df.columns:
            df[col] = None

    # Provincia
    df["provincia"] = df["provincia"].fillna(provincia_arg)

    # Filtrar por provincia
    prov_key = normalizar(provincia_arg)[:6]
    mask = df["provincia"].apply(lambda x: normalizar(str(x))[:6] == prov_key)
    df = df[mask].copy()

    if df.empty:
        return df

    # Fecha
    if "anio" not in df.columns:
        df["anio"] = anio
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce").fillna(anio).astype(int)

    # Mes aproximado según tipo
    mes = "10" if tipo in ("generales", "legislativas") else "08"
    df["fecha"] = pd.to_datetime(
        df["anio"].astype(str) + f"-{mes}-01", errors="coerce"
    ).dt.date

    # Votos
    df["votos"] = pd.to_numeric(df["votos"], errors="coerce").fillna(0).astype(int)

    # Participación
    df["participacion"] = pd.to_numeric(df["participacion"], errors="coerce")
    if "electores" in df.columns and df["participacion"].isna().all():
        # Calcular participación si hay electores
        electores = pd.to_numeric(df["electores"], errors="coerce")
        df["participacion"] = (df["votos"] / electores).where(electores > 0)

    # Normalizar rango 0-1 si viene en porcentaje (0-100)
    mask_pct = df["participacion"] > 1
    df.loc[mask_pct, "participacion"] = df.loc[mask_pct, "participacion"] / 100
    df["participacion"] = df["participacion"].round(4)

    # Normalizar departamento
    df["departamento"] = df["departamento"].fillna("").apply(
        lambda x: normalizar_departamento(str(x)) or str(x).strip() or "Sin departamento"
    )

    # Candidato
    df["candidato"] = df["candidato"].fillna("Sin candidato").str.strip()

    # tipo_eleccion
    df["tipo_eleccion"] = tipo

    # raw_payload
    df["raw_payload"] = registros[:len(df)] if len(registros) >= len(df) else registros

    return df[[
        "fecha", "provincia", "departamento", "candidato",
        "votos", "participacion", "tipo_eleccion", "raw_payload"
    ]]


# ---------------------------------------------------------------------------
# Carga Supabase
# ---------------------------------------------------------------------------

def cargar_raw_dine(sb: Client, df: pd.DataFrame, anio: int, tipo: str) -> int:
    if df.empty:
        return 0

    fuente_url = f"https://resultados.mininterior.gob.ar/ ({anio} {tipo})"
    filas = []

    for _, row in df.iterrows():
        filas.append({
            "fecha":         str(row["fecha"]) if row["fecha"] else None,
            "provincia":     str(row["provincia"]),
            "departamento":  str(row["departamento"]),
            "municipio":     None,
            "candidato":     str(row["candidato"]),
            "votos":         int(row["votos"]),
            "participacion": float(row["participacion"]) if pd.notna(row["participacion"]) else None,
            "fuente_url":    fuente_url,
            "scraped_at":    datetime.utcnow().isoformat(),
        })

    inserted = 0
    for i in range(0, len(filas), 500):
        batch = filas[i : i + 500]
        try:
            sb.table("raw_dine").insert(batch).execute()
            inserted += len(batch)
        except Exception as exc:
            log.error(f"  Error batch raw_dine [{i}:{i+500}]: {exc}")

    return inserted


def obtener_territorios(sb: Client) -> dict:
    try:
        resp = sb.table("geo_territorios").select("id, nombre").execute()
        return {row["nombre"]: row["id"] for row in resp.data}
    except Exception as exc:
        log.warning(f"No se pudo cargar geo_territorios: {exc}")
        return {}


def cargar_signal_territorial(sb: Client, df: pd.DataFrame, territorios: dict) -> int:
    if df.empty:
        return 0

    agg = (
        df.groupby(["fecha", "provincia", "departamento", "candidato"], as_index=False)
        .agg(
            votos_total=("votos", "sum"),
            participacion_prom=("participacion", "mean"),
        )
    )

    señales = []
    for _, row in agg.iterrows():
        depto = row["departamento"]
        tid   = territorios.get(depto) or territorios.get(normalizar_departamento(depto) or "")

        participacion = float(row["participacion_prom"]) if pd.notna(row["participacion_prom"]) else None
        votos         = int(row["votos_total"])

        señales.append({
            "fecha":                str(row["fecha"]),
            "provincia":            str(row["provincia"]),
            "departamento":         depto,
            "municipio":            None,
            "fuente":               "dine",
            "tema_id":              None,
            "actor_id":             None,
            "menciones_count":      0,
            "sentimiento_score":    None,
            "tendencia_7d":         None,
            "votos_historicos_pct": None,
            "participacion_hist":   participacion,
            "indicador_social":     None,
            "indicador_economico":  None,
            "pauta_detectada":      False,
            "riesgo":               "bajo",
            "oportunidad":          None,
            "metadata": {
                "candidato":     row["candidato"],
                "votos":         votos,
                "territorio_id": tid,
            },
            "calculated_at": datetime.utcnow().isoformat(),
            "created_at":    datetime.utcnow().isoformat(),
            "updated_at":    datetime.utcnow().isoformat(),
        })

    inserted = 0
    for i in range(0, len(señales), 500):
        batch = señales[i : i + 500]
        try:
            sb.table("signal_territorial").insert(batch).execute()
            inserted += len(batch)
        except Exception as exc:
            log.error(f"  Error batch signal_territorial [{i}:{i+500}]: {exc}")

    return inserted


def log_cron(sb: Client, status: str, message: str, row_count: int, error_detail: str = None):
    try:
        sb.table("cron_logs").insert({
            "cron_name":    "load_dine_data",
            "status":       status,
            "message":      message,
            "error_detail": error_detail,
            "row_count":    row_count,
            "executed_at":  datetime.utcnow().isoformat(),
        }).execute()
    except Exception as exc:
        log.warning(f"No se pudo escribir en cron_logs: {exc}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Carga datos electorales DINE en Supabase")
    parser.add_argument("--provincia", default="Córdoba")
    parser.add_argument("--desde",    type=int, default=2011)
    parser.add_argument("--hasta",    type=int, default=2026)
    parser.add_argument("--dry-run",  action="store_true",
                        help="No escribe en Supabase, solo muestra qué haría")
    parser.add_argument("--debug",    action="store_true")
    args = parser.parse_args()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    print(f"\n[✓] Descargando datos DINE {args.provincia} {args.desde}-{args.hasta}...")

    sb          = None if args.dry_run else get_supabase()
    territorios = obtener_territorios(sb) if sb else {}
    log.info(f"  {len(territorios)} territorios cargados desde geo_territorios")

    elecciones = [e for e in ELECCIONES_NACIONALES if args.desde <= e[0] <= args.hasta]

    if not elecciones:
        print("[!] Sin elecciones en el rango.")
        sys.exit(0)

    total_raw    = 0
    total_signal = 0
    errores      = []

    # Intentar SPRE primero
    log.info("Consultando SPRE...")
    procesos_spre = listar_elecciones_spre(args.desde, args.hasta)
    log.info(f"  SPRE: {len(procesos_spre)} procesos encontrados")

    for anio, tipo, descripcion in elecciones:
        log.info(f"--- {descripcion} ---")
        registros_crudos = []

        # Buscar en SPRE
        proceso = next(
            (p for p in procesos_spre
             if str(p.get("anio", p.get("año", "")))[:4] == str(anio)
             and tipo.lower() in str(p.get("tipo", p.get("descripcion", ""))).lower()),
            None,
        )
        if proceso:
            pid = proceso.get("id") or proceso.get("procesoId")
            log.info(f"  SPRE proceso_id={pid}")
            registros_crudos = descargar_resultado_spre(pid)

        # Fallback CKAN
        if not registros_crudos:
            rid = CKAN_RESOURCES.get(anio)
            if rid:
                log.info(f"  Fallback CKAN resource_id={rid}")
                registros_crudos = descargar_ckan(rid, anio, args.provincia)

        if not registros_crudos:
            msg = f"Sin datos: {descripcion}"
            log.warning(f"  {msg}")
            errores.append(msg)
            continue

        log.info(f"  {len(registros_crudos)} registros crudos")

        df = normalizar_dataframe(registros_crudos, anio, tipo, args.provincia)

        if df.empty:
            msg = f"Sin datos Córdoba tras filtro: {descripcion}"
            log.warning(f"  {msg}")
            errores.append(msg)
            continue

        log.info(f"  {len(df)} filas normalizadas")

        if args.dry_run:
            print(f"  [DRY-RUN] {descripcion}: {len(df)} filas")
            print(df[["fecha", "departamento", "candidato", "votos"]].head(5).to_string(index=False))
            total_raw    += len(df)
            total_signal += len(df.groupby(["fecha", "departamento", "candidato"]))
            continue

        n_raw  = cargar_raw_dine(sb, df, anio, tipo)
        n_sig  = cargar_signal_territorial(sb, df, territorios)
        total_raw    += n_raw
        total_signal += n_sig
        log.info(f"  raw_dine={n_raw}, signal_territorial={n_sig}")

    # Resumen final
    print(f"[✓] {total_raw} registros descargados")
    print(f"[✓] Cargando en raw_dine: {total_raw} filas ✓")
    print(f"[✓] Agregando en signal_territorial: {total_signal} señales ✓")

    if errores:
        print(f"[!] Advertencias ({len(errores)}):")
        for e in errores:
            print(f"    - {e}")

    if sb:
        status = "success" if not errores else "failure"
        msg    = f"raw={total_raw}, signals={total_signal}, prov={args.provincia}, {args.desde}-{args.hasta}"
        log_cron(sb, status, msg, total_raw, "; ".join(errores) or None)

    print("[✓] Done!")


if __name__ == "__main__":
    main()
