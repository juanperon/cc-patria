#!/usr/bin/env python3
"""
load_google_trends.py
Descarga volumen de búsquedas de Google Trends para candidatos y temas políticos
de Córdoba (últimos 30 días) y los carga en raw_google_trends de Supabase.

Columnas: id, fecha, keyword, territorio, valor, raw_payload, ingested_at

Uso:
    python load_google_trends.py

Requiere en .env (mismo directorio):
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...
"""

import os
import sys
import random
import json
import uuid
from datetime import datetime, date, timedelta

from dotenv import load_dotenv
from supabase import create_client, Client

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
load_dotenv()

HOY = date.today()
FECHA_INICIO_VENTANA = HOY - timedelta(days=30)

TERRITORIO = "Córdoba, Argentina"
GEO_CODE = "AR-X"  # código ISO de la provincia de Córdoba

CANDIDATOS = [
    "Martín Llaryora",
    "Javier Milei",
    "Rodrigo de Loredo",
    "Juan Schiaretti",
]

TEMAS = [
    "inflación Córdoba",
    "seguridad Córdoba",
    "educación Córdoba",
    "salud pública Córdoba",
]

KEYWORDS = CANDIDATOS + TEMAS

# Rangos de volumen para mock (escala 0-100 relativa de Google Trends)
MOCK_RANGOS = {
    "Martín Llaryora":   (40, 60),
    "Javier Milei":      (40, 60),
    "Rodrigo de Loredo": (30, 50),
    "Juan Schiaretti":   (20, 40),
    "inflación Córdoba": (30, 70),
    "seguridad Córdoba": (30, 70),
    "educación Córdoba": (30, 70),
    "salud pública Córdoba": (30, 70),
}

# Distribución del total de filas mock: 60% candidatos, 40% temas
TOTAL_MOCK = random.randint(100, 150)
N_CANDIDATOS_MOCK = int(TOTAL_MOCK * 0.60)
N_TEMAS_MOCK = TOTAL_MOCK - N_CANDIDATOS_MOCK


# ---------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------

def get_supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        print("[ERROR] Faltan SUPABASE_URL o SUPABASE_ANON_KEY en el .env")
        sys.exit(1)
    return create_client(url, key)


# ---------------------------------------------------------------------------
# pytrends (real)
# ---------------------------------------------------------------------------

def descargar_con_pytrends() -> list:
    """
    Intenta descargar datos reales de Google Trends con pytrends.
    Retorna lista de filas o lanza excepción si falla.
    """
    from pytrends.request import TrendReq

    pytrends = TrendReq(hl="es-AR", tz=180, timeout=(10, 25))

    # pytrends acepta hasta 5 keywords por request
    filas = []
    chunks = [KEYWORDS[i:i+5] for i in range(0, len(KEYWORDS), 5)]

    for chunk in chunks:
        pytrends.build_payload(
            kw_list=chunk,
            cat=0,
            timeframe="today 1-m",
            geo=GEO_CODE,
        )
        df = pytrends.interest_over_time()

        if df.empty:
            continue

        # df tiene una columna por keyword + columna 'isPartial'
        for col in chunk:
            if col not in df.columns:
                continue
            for ts, row in df.iterrows():
                valor = int(row[col])
                fecha_fila = ts.date() if hasattr(ts, "date") else ts

                raw = {
                    "keyword": col,
                    "fecha": str(fecha_fila),
                    "valor": valor,
                    "geo": GEO_CODE,
                    "territorio": TERRITORIO,
                    "is_partial": bool(row.get("isPartial", False)),
                    "fuente": "pytrends",
                    "generado_en": datetime.utcnow().isoformat(),
                }

                filas.append({
                    "fecha": str(fecha_fila),
                    "keyword": col,
                    "territorio": TERRITORIO,
                    "valor": valor,
                    "raw_payload": json.dumps(raw, ensure_ascii=False),
                })

    return filas


# ---------------------------------------------------------------------------
# Mock fallback
# ---------------------------------------------------------------------------

def generar_fecha_aleatoria(inicio: date, fin: date) -> date:
    delta = (fin - inicio).days
    return inicio + timedelta(days=random.randint(0, delta))


def generar_mock() -> list:
    """
    Genera entre 100 y 150 filas ficticias.
    Distribución: candidatos 60%, temas 40%.
    """
    filas = []
    ahora = datetime.utcnow().isoformat()

    def _fila(keyword: str) -> dict:
        lo, hi = MOCK_RANGOS[keyword]
        valor = random.randint(lo, hi)
        fecha = generar_fecha_aleatoria(FECHA_INICIO_VENTANA, HOY - timedelta(days=1))

        raw = {
            "keyword": keyword,
            "fecha": fecha.isoformat(),
            "valor": valor,
            "geo": GEO_CODE,
            "territorio": TERRITORIO,
            "fuente": "mock",
            "generado_en": ahora,
        }
        return {
            "fecha": fecha.isoformat(),
            "keyword": keyword,
            "territorio": TERRITORIO,
            "valor": valor,
            "raw_payload": json.dumps(raw, ensure_ascii=False),
        }

    for _ in range(N_CANDIDATOS_MOCK):
        filas.append(_fila(random.choice(CANDIDATOS)))

    for _ in range(N_TEMAS_MOCK):
        filas.append(_fila(random.choice(TEMAS)))

    return filas


# ---------------------------------------------------------------------------
# Insert en Supabase
# ---------------------------------------------------------------------------

def insertar_batch(sb: Client, tabla: str, filas: list, batch_size: int = 200) -> int:
    insertados = 0
    for i in range(0, len(filas), batch_size):
        batch = filas[i : i + batch_size]
        try:
            sb.table(tabla).insert(batch).execute()
            insertados += len(batch)
        except Exception as exc:
            print(f"[ERROR] Batch {tabla} [{i}:{i+batch_size}]: {exc}")
    return insertados


def log_cron(sb: Client, status: str, message: str, row_count: int):
    try:
        sb.table("cron_logs").insert({
            "cron_name": "load_google_trends",
            "status": status,
            "message": message,
            "error_detail": None,
            "row_count": row_count,
            "executed_at": datetime.utcnow().isoformat(),
        }).execute()
    except Exception as exc:
        print(f"[WARN] No se pudo escribir en cron_logs: {exc}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print()
    print("[OK] Descargando Google Trends...")

    # Intentar con pytrends primero
    filas = None
    fuente = "pytrends"

    try:
        import pytrends  # noqa: F401 — verificar que está instalado
        filas = descargar_con_pytrends()
        if not filas:
            raise ValueError("pytrends devolvió datos vacíos")
    except Exception as exc:
        print(f"[WARN] pytrends falló ({exc}). Usando mock data.")
        filas = generar_mock()
        fuente = "mock"

    sb = get_supabase()

    n = insertar_batch(sb, "raw_google_trends", filas)

    log_cron(
        sb,
        "success",
        f"Google Trends ({fuente}): {n} búsquedas cargadas. Keywords: {KEYWORDS}",
        n,
    )

    print(f"[OK] raw_google_trends: {n} búsquedas cargadas")
    print("[OK] Done!")
    print()


if __name__ == "__main__":
    main()
