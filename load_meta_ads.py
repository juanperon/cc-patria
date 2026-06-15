#!/usr/bin/env python3
"""
load_meta_ads.py
Genera anuncios mock para 4 candidatos de Córdoba y los carga
en raw_meta_ads de Supabase.

Columnas del schema: id, fecha, page_id, ad_id, impresiones, alcance,
gasto, territorio, raw_payload

Uso:
    python load_meta_ads.py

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
FECHA_INICIO_VENTANA = HOY - timedelta(days=90)

TERRITORIOS = [
    "Córdoba Capital", "Río Cuarto", "Villa Carlos Paz", "San Francisco",
    "Alta Gracia", "Bell Ville", "Villa María", "Cosquín",
]

# CPM en ARS: $1.000 - $5.000
CPM_MIN = 1_000
CPM_MAX = 5_000

# Ratio alcance/impresiones: 60-85%
REACH_RATIO_MIN = 0.60
REACH_RATIO_MAX = 0.85

CANDIDATOS = {
    "Martín Llaryora": {
        "partido": "Hacemos por Córdoba",
        "page_id_base": 100064123456789,
        "share_gasto": (0.40, 0.50),
        "ad_count_range": (8, 12),
        "temas": [
            "Obra pública en Córdoba",
            "Gestión provincial: resultados concretos",
            "Córdoba primero: inversión en salud",
            "Empleo genuino para los cordobeses",
            "Seguridad: más presencia policial",
        ],
    },
    "Javier Milei": {
        "partido": "La Libertad Avanza",
        "page_id_base": 100073987654321,
        "share_gasto": (0.30, 0.35),
        "ad_count_range": (6, 10),
        "temas": [
            "La casta tiene miedo",
            "Motosierra al gasto público",
            "Viva la libertad carajo",
            "Dolarización: el camino correcto",
            "Argentina potencia con la Libertad Avanza",
        ],
    },
    "Rodrigo de Loredo": {
        "partido": "Encuentro Vecinal Córdoba",
        "page_id_base": 100058741236985,
        "share_gasto": (0.20, 0.25),
        "ad_count_range": (5, 8),
        "temas": [
            "Córdoba necesita renovación",
            "Tecnología y modernización del Estado",
            "Educación de calidad para todos",
            "Transparencia y gestión sin privilegios",
            "Vecinalismo: la política desde abajo",
        ],
    },
    "Juan Schiaretti": {
        "partido": "Córdoba Federal",
        "page_id_base": 100041852963741,
        "share_gasto": (0.05, 0.10),
        "ad_count_range": (3, 6),
        "temas": [
            "Córdoba Federal: autonomía provincial",
            "El modelo cordobés al Congreso",
            "Federalismo real, no de discurso",
            "Córdoba y su lugar en Argentina",
            "Experiencia de gestión que funciona",
        ],
    },
}

PRESUPUESTO_TOTAL_PERIODO = 5_000_000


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
# Generador mock
# ---------------------------------------------------------------------------

def generar_fecha_aleatoria(inicio: date, fin: date) -> date:
    delta = (fin - inicio).days
    return inicio + timedelta(days=random.randint(0, delta))


def generar_anuncios_mock() -> list:
    """
    Genera 26-35 anuncios mock para 4 candidatos.
    Columnas: fecha, page_id, ad_id, impresiones, alcance, gasto,
              territorio, raw_payload
    """
    filas = []

    # Distribuir presupuesto entre candidatos
    shares = {}
    for candidato, config in CANDIDATOS.items():
        lo, hi = config["share_gasto"]
        shares[candidato] = random.uniform(lo, hi)

    total_shares = sum(shares.values())
    for c in shares:
        shares[c] = shares[c] / total_shares

    presupuestos = {c: PRESUPUESTO_TOTAL_PERIODO * s for c, s in shares.items()}

    for candidato, config in CANDIDATOS.items():
        presupuesto_total_candidato = presupuestos[candidato]
        n_ads = random.randint(*config["ad_count_range"])

        pesos = [random.uniform(0.5, 2.0) for _ in range(n_ads)]
        total_pesos = sum(pesos)
        presupuestos_ad = [
            (p / total_pesos) * presupuesto_total_candidato for p in pesos
        ]

        for i, gasto_ad in enumerate(presupuestos_ad):
            fecha = generar_fecha_aleatoria(FECHA_INICIO_VENTANA, HOY - timedelta(days=1))

            cpm = random.uniform(CPM_MIN, CPM_MAX)
            impresiones = int((gasto_ad / cpm) * 1000)
            impresiones = max(impresiones, 100)

            reach_ratio = random.uniform(REACH_RATIO_MIN, REACH_RATIO_MAX)
            alcance = int(impresiones * reach_ratio)

            territorio = random.choice(TERRITORIOS)

            tema = random.choice(config["temas"])
            formatos = [
                f"{tema} | {config['partido']}",
                f"{candidato}: {tema.lower()}",
                f"Votá {candidato.split()[0]} - {tema}",
                f"{tema} #Córdoba2026",
            ]
            texto_ad = random.choice(formatos)

            ad_id = f"MOCK_{candidato.replace(' ', '_').upper()}_{i+1:03d}_{fecha.strftime('%Y%m%d')}"

            # page_id: número de 15 dígitos fake basado en el candidato
            page_id = str(config["page_id_base"] + random.randint(0, 999))

            raw_payload = json.dumps({
                "candidato": candidato,
                "partido": config["partido"],
                "texto_ad": texto_ad,
                "cpm_estimado": round(cpm, 2),
                "fuente": "mock",
                "generado_en": datetime.utcnow().isoformat(),
            }, ensure_ascii=False)

            filas.append({
                "fecha": fecha.isoformat(),
                "page_id": page_id,
                "ad_id": ad_id,
                "impresiones": impresiones,
                "alcance": alcance,
                "gasto": round(gasto_ad, 2),
                "territorio": territorio,
                "raw_payload": raw_payload,
            })

    return filas


# ---------------------------------------------------------------------------
# Insert en Supabase
# ---------------------------------------------------------------------------

def insertar_batch(sb: Client, tabla: str, filas: list, batch_size: int = 200) -> int:
    insertados = 0
    for i in range(0, len(filas), batch_size):
        batch = filas[i : i + batch_size]
        try:
            sb.table(tabla).upsert(batch, on_conflict="ad_id").execute()
            insertados += len(batch)
        except Exception as exc:
            print(f"[ERROR] Batch {tabla} [{i}:{i+batch_size}]: {exc}")
    return insertados


def log_cron(sb: Client, status: str, message: str, row_count: int):
    try:
        sb.table("cron_logs").insert({
            "cron_name": "load_meta_ads",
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

    sb = get_supabase()

    filas = generar_anuncios_mock()
    print(f"[OK] {len(filas)} anuncios mock generados")

    n = insertar_batch(sb, "raw_meta_ads", filas)

    log_cron(
        sb,
        "success",
        f"Meta ads mock: {n} anuncios cargados. Candidatos: {list(CANDIDATOS.keys())}",
        n,
    )

    print(f"[OK] raw_meta_ads: {n} anuncios cargados")
    print("[OK] Done!")
    print()


if __name__ == "__main__":
    main()
