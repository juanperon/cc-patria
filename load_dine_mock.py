#!/usr/bin/env python3
"""
load_dine_mock.py
Carga datos electorales MOCK en Supabase para validar el pipeline.

No depende de APIs externas. Genera datos realistas basados en
elecciones reales de Córdoba (2015, 2019, 2023).

Uso:
    python load_dine_mock.py

Requiere en .env (mismo directorio):
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_ANON_KEY=eyJ...
"""

import os
import sys
import random
import json
from datetime import datetime, date

from dotenv import load_dotenv
from supabase import create_client, Client

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
load_dotenv()

DEPARTAMENTOS = [
    "Córdoba (Capital)",
    "Colón",
    "Punilla",
    "Río Cuarto",
    "San Justo",
    "Marcos Juárez",
    "Calamuchita",
    "Cruz del Eje",
    "Río Segundo",
    "Gral. San Martín",
]

CANDIDATOS = [
    "Llaryora / Schiaretti",  # Hacemos Córdoba / PJ Córdoba
    "Milei / La Libertad Avanza",
    "Loredo / Encuentro Vecinal",
    "Schiaretti / Córdoba Federal",
]

# Distribución base de votos por candidato (suman ~100%)
# Refleja la realidad cordobesa donde el PJ local domina
DISTRIBUCION_BASE = {
    "Llaryora / Schiaretti":        (35, 42),   # 35-42%
    "Milei / La Libertad Avanza":   (22, 30),   # 22-30%
    "Loredo / Encuentro Vecinal":   (18, 25),   # 18-25%
    "Schiaretti / Córdoba Federal": (8, 15),    # 8-15%
}

# Electores por departamento (estimados realistas)
ELECTORES_BASE = {
    "Córdoba (Capital)":   900_000,
    "Colón":               230_000,
    "Punilla":             150_000,
    "Río Cuarto":          180_000,
    "San Justo":            95_000,
    "Marcos Juárez":        80_000,
    "Calamuchita":          65_000,
    "Cruz del Eje":         55_000,
    "Río Segundo":          75_000,
    "Gral. San Martín":    120_000,
}

ELECCIONES = [
    (2015, "generales",    "2015-10-25"),
    (2019, "generales",    "2019-10-27"),
    (2023, "generales",    "2023-10-22"),
]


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


def obtener_territorios(sb: Client) -> dict:
    """Devuelve {nombre: id} de geo_territorios."""
    try:
        resp = sb.table("geo_territorios").select("id, nombre").execute()
        territorios = {row["nombre"]: row["id"] for row in resp.data}
        return territorios
    except Exception as exc:
        print(f"[ERROR] No se pudo leer geo_territorios: {exc}")
        return {}


# ---------------------------------------------------------------------------
# Generación de datos mock
# ---------------------------------------------------------------------------

def generar_votos_departamento(electores: int, anio: int, depto: str) -> dict:
    """
    Genera votos realistas por candidato para un departamento/año.
    La suma de porcentajes puede no llegar al 100% (votos en blanco/nulos).
    """
    # Participación entre 65-75%
    participacion = round(random.uniform(0.65, 0.75), 4)
    total_votantes = int(electores * participacion)

    # Generar porcentajes con algo de variación por año y departamento
    seed_offset = hash(f"{depto}{anio}") % 100

    pcts = {}
    total_pct = 0.0
    for candidato, (pct_min, pct_max) in DISTRIBUCION_BASE.items():
        # Variación leve por departamento/año
        variacion = (seed_offset % 5) - 2  # entre -2 y +2 puntos
        pct = random.uniform(pct_min + variacion, pct_max + variacion)
        pct = max(5.0, min(pct, 50.0))  # clampear entre 5% y 50%
        pcts[candidato] = pct
        total_pct += pct

    # Normalizar para que sumen entre 90-95% (el resto son votos en blanco/nulos)
    factor = random.uniform(0.90, 0.95) / (total_pct / 100)
    votos = {}
    for candidato, pct in pcts.items():
        votos[candidato] = int(total_votantes * (pct / 100) * factor)

    return {
        "electores": electores,
        "participacion": participacion,
        "votos": votos,
    }


def generar_raw_dine() -> list:
    """
    Genera filas para raw_dine.
    1 fila por candidato x departamento x elección = 4 x 10 x 3 = 120 filas base.
    Más variantes por mesa/circuito para llegar a 500+.
    """
    filas = []
    scraped_at = datetime.utcnow().isoformat()

    for anio, tipo, fecha_str in ELECCIONES:
        for depto in DEPARTAMENTOS:
            electores_base = ELECTORES_BASE[depto]

            # Dividimos el departamento en 4-6 "circuitos" para tener más filas
            n_circuitos = random.randint(4, 6)
            electores_por_circuito = electores_base // n_circuitos

            for circuito in range(1, n_circuitos + 1):
                electores_c = electores_por_circuito + random.randint(-500, 500)
                datos = generar_votos_departamento(electores_c, anio, f"{depto}_{circuito}")

                for candidato, votos in datos["votos"].items():
                    filas.append({
                        "fecha":         fecha_str,
                        "provincia":     "Córdoba",
                        "departamento":  depto,
                        "municipio":     f"Circuito {circuito:02d}",
                        "candidato":     candidato,
                        "votos":         votos,
                        "participacion": datos["participacion"],
                        "fuente_url":    f"MOCK_DATA/{anio}/{tipo}",
                        "scraped_at":    scraped_at,
                    })

    return filas


def generar_signal_territorial(filas_raw: list, territorios: dict) -> list:
    """
    Agrega raw_dine por (fecha, departamento, candidato) y genera señales.
    """
    # Agrupar
    agg = {}
    for fila in filas_raw:
        key = (fila["fecha"], fila["departamento"], fila["candidato"])
        if key not in agg:
            agg[key] = {
                "fecha":        fila["fecha"],
                "provincia":    fila["provincia"],
                "departamento": fila["departamento"],
                "candidato":    fila["candidato"],
                "votos_total":  0,
                "participacion_list": [],
            }
        agg[key]["votos_total"] += fila["votos"]
        agg[key]["participacion_list"].append(fila["participacion"])

    señales = []
    calculated_at = datetime.utcnow().isoformat()

    for (fecha, depto, candidato), datos in agg.items():
        participacion_prom = round(
            sum(datos["participacion_list"]) / len(datos["participacion_list"]), 4
        )
        votos = datos["votos_total"]
        territorio_id = territorios.get(depto)

        # Calcular % de votos sobre el total del departamento/fecha
        # (aproximado, suma de todos los candidatos)
        votos_historicos_pct = None  # se calcula post-aggregation si se necesita

        # Riesgo según candidato y votos
        if "Milei" in candidato and votos > 50_000:
            riesgo = "alto"
        elif "Milei" in candidato:
            riesgo = "medio"
        else:
            riesgo = "bajo"

        señales.append({
            "fecha":                fecha,
            "provincia":            datos["provincia"],
            "departamento":         depto,
            "municipio":            None,
            "fuente":               "dine_mock",
            "tema_id":              None,
            "actor_id":             None,
            "menciones_count":      0,
            "sentimiento_score":    None,
            "tendencia_7d":         None,
            "votos_historicos_pct": votos_historicos_pct,
            "participacion_hist":   participacion_prom,
            "indicador_social":     None,
            "indicador_economico":  None,
            "pauta_detectada":      False,
            "riesgo":               riesgo,
            "oportunidad":          None,
            "metadata": json.dumps({
                "candidato":     candidato,
                "votos":         votos,
                "territorio_id": territorio_id,
                "es_mock":       True,
            }),
            "calculated_at": calculated_at,
            "created_at":    calculated_at,
            "updated_at":    calculated_at,
        })

    return señales


# ---------------------------------------------------------------------------
# Insert en Supabase
# ---------------------------------------------------------------------------

def insertar_batch(sb: Client, tabla: str, filas: list, batch_size: int = 500) -> int:
    insertados = 0
    for i in range(0, len(filas), batch_size):
        batch = filas[i : i + batch_size]
        try:
            sb.table(tabla).insert(batch).execute()
            insertados += len(batch)
        except Exception as exc:
            print(f"[ERROR] Batch {tabla} [{i}:{i+batch_size}]: {exc}")
    return insertados


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print()
    print("[..] Conectando a Supabase...")
    sb = get_supabase()
    print("[OK] Conexión establecida.")

    # Verificar geo_territorios
    print("[..] Verificando geo_territorios...")
    territorios = obtener_territorios(sb)
    if not territorios:
        print("[WARN] geo_territorios está vacío. Las señales no tendrán territorio_id.")
        print("       Ejecutá SETUP_SUPABASE_SCHEMA.sql para cargar los fixtures.")
    else:
        print(f"[OK] geo_territorios: {len(territorios)} territorios cargados.")

    # Generar datos mock
    print("[..] Generando datos mock...")
    filas_raw = generar_raw_dine()
    print(f"[OK] {len(filas_raw)} registros raw_dine generados.")

    señales = generar_signal_territorial(filas_raw, territorios)
    print(f"[OK] {len(señales)} señales signal_territorial generadas.")

    # Insertar raw_dine
    print(f"[..] Cargando {len(filas_raw)} registros en raw_dine...")
    n_raw = insertar_batch(sb, "raw_dine", filas_raw)
    print(f"[OK] raw_dine: {n_raw} filas cargadas.")

    # Insertar signal_territorial
    print(f"[..] Cargando {len(señales)} señales en signal_territorial...")
    n_sig = insertar_batch(sb, "signal_territorial", señales)
    print(f"[OK] signal_territorial: {n_sig} señales cargadas.")

    # Log en cron_logs
    try:
        sb.table("cron_logs").insert({
            "cron_name":    "load_dine_mock",
            "status":       "success",
            "message":      f"Mock data: raw={n_raw}, signals={n_sig}, elecciones=2015/2019/2023",
            "error_detail": None,
            "row_count":    n_raw,
            "executed_at":  datetime.utcnow().isoformat(),
        }).execute()
    except Exception as exc:
        print(f"[WARN] No se pudo escribir en cron_logs: {exc}")

    print()
    print(f"[OK] Cargando {n_raw} registros mock de DINE...")
    print(f"[OK] raw_dine: {n_raw} filas cargadas.")
    print(f"[OK] signal_territorial: {n_sig} señales cargadas.")
    print("[OK] Done!")
    print()


if __name__ == "__main__":
    main()
