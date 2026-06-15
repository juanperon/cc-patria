#!/usr/bin/env python3
"""
load_schema.py — Carga el schema SQL en Supabase.

Uso:
    python load_schema.py --sql-file SETUP_SUPABASE_SCHEMA.sql

Credenciales (orden de prioridad):
    1. Variables de entorno / archivo .env
    2. Argumentos CLI
"""

import argparse
import os
import sys
import time

# ── ANSI colors ──────────────────────────────────────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[32m"
YELLOW = "\033[33m"
RED    = "\033[31m"
CYAN   = "\033[36m"

def ok(msg):    print(f"{GREEN}[OK]{RESET}  {msg}")
def info(msg):  print(f"{CYAN}[..]{RESET}  {msg}")
def warn(msg):  print(f"{YELLOW}[!!]{RESET}  {msg}")
def fail(msg):  print(f"{RED}[ERR]{RESET} {msg}", file=sys.stderr)
def head(msg):  print(f"\n{BOLD}{msg}{RESET}")

# ── Cargar .env si existe ─────────────────────────────────────────────────────
def load_dotenv(path=".env"):
    if not os.path.isfile(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

# ── Ejecutar SQL vía supabase-py (Management API / rpc) ──────────────────────
def run_via_supabase_py(url: str, key: str, sql: str) -> bool:
    """
    Intenta ejecutar el SQL usando la función RPC exec_sql si existe,
    o directamente a través del cliente Supabase.
    Para DDL en masa, lo más confiable es la Management API (REST).
    Devuelve True si tuvo éxito.
    """
    try:
        from supabase import create_client, Client
    except ImportError:
        warn("supabase-py no instalado. Ejecutá: pip install supabase")
        return False

    info("Conectando con supabase-py...")
    try:
        client: Client = create_client(url, key)
    except Exception as e:
        warn(f"No se pudo crear el cliente Supabase: {e}")
        return False

    # Supabase REST no expone un endpoint genérico para DDL arbitrario
    # con la anon key. Intentamos igual por si el proyecto tiene exec_sql.
    try:
        result = client.rpc("exec_sql", {"query": sql}).execute()
        ok("SQL ejecutado vía RPC exec_sql.")
        return True
    except Exception as e:
        warn(f"RPC exec_sql no disponible: {e}")
        return False

# ── Ejecutar SQL vía psycopg2 (conexión directa a Postgres) ──────────────────
def run_via_psycopg2(project_id: str, password: str, sql: str) -> bool:
    try:
        import psycopg2
    except ImportError:
        warn("psycopg2 no instalado. Ejecutá: pip install psycopg2-binary")
        return False

    # Supabase expone Postgres en puerto 5432 (o 6543 para pooler)
    host     = f"db.{project_id}.supabase.co"
    port     = 5432
    dbname   = "postgres"
    user     = "postgres"

    info(f"Conectando a Postgres directo: {host}:{port} ...")
    try:
        conn = psycopg2.connect(
            host=host, port=port, dbname=dbname,
            user=user, password=password,
            connect_timeout=15,
            sslmode="require",
        )
    except Exception as e:
        fail(f"No se pudo conectar a Postgres: {e}")
        return False

    conn.autocommit = False
    cur = conn.cursor()

    try:
        info("Ejecutando SQL (puede tardar unos segundos)...")
        cur.execute(sql)
        conn.commit()
        ok("SQL ejecutado y commiteado.")
    except Exception as e:
        conn.rollback()
        fail(f"Error ejecutando SQL: {e}")
        cur.close()
        conn.close()
        return False

    # Contar tablas creadas
    try:
        cur.execute(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE';"
        )
        (table_count,) = cur.fetchone()
        ok(f"Tablas en schema public: {table_count}")
    except Exception as e:
        warn(f"No se pudo contar tablas: {e}")

    cur.close()
    conn.close()
    return True

# ── Validación post-carga (vía supabase-py, lectura de metadatos) ─────────────
def validate_via_rest(url: str, key: str):
    """
    Consulta information_schema.tables usando PostgREST.
    Solo funciona si la tabla/vista está expuesta; sirve como smoke-test.
    """
    try:
        import requests
    except ImportError:
        return

    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
    }
    endpoint = f"{url}/rest/v1/rpc/exec_sql"
    # Si exec_sql no existe, intentamos con un endpoint conocido del schema
    # (actores_politicos es la primera tabla real del DDL).
    check_url = f"{url}/rest/v1/actores_politicos?select=count"
    try:
        r = requests.head(check_url, headers=headers, timeout=10)
        if r.status_code in (200, 206):
            ok("Tabla actores_politicos accesible vía REST.")
        elif r.status_code == 404:
            warn("actores_politicos no encontrada vía REST (¿la extensión PostgREST aún no refrescó?)")
        else:
            warn(f"REST respondió {r.status_code} al verificar actores_politicos.")
    except Exception as e:
        warn(f"Validación REST skipped: {e}")

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Carga un schema SQL en Supabase."
    )
    parser.add_argument(
        "--sql-file", required=True,
        help="Ruta al archivo .sql a ejecutar."
    )
    parser.add_argument(
        "--url",
        default=os.environ.get("SUPABASE_URL", "https://zlgudbhcbssldftunsug.supabase.co"),
        help="URL del proyecto Supabase (default: variable SUPABASE_URL o valor hardcodeado)."
    )
    parser.add_argument(
        "--key",
        default=os.environ.get("SUPABASE_ANON_KEY", ""),
        help="Anon/service key de Supabase (default: variable SUPABASE_ANON_KEY)."
    )
    parser.add_argument(
        "--db-password",
        default=os.environ.get("SUPABASE_DB_PASSWORD", ""),
        help="Password de Postgres (para fallback psycopg2). Variable SUPABASE_DB_PASSWORD."
    )
    parser.add_argument(
        "--project-id",
        default=os.environ.get("SUPABASE_PROJECT_ID", "zlgudbhcbssldftunsug"),
        help="Project ID (para armar el host de psycopg2)."
    )
    args = parser.parse_args()

    head("=== SUPABASE SCHEMA LOADER ===")

    # 1. Leer SQL
    sql_path = args.sql_file
    if not os.path.isfile(sql_path):
        fail(f"Archivo no encontrado: {sql_path}")
        sys.exit(1)

    info(f"Leyendo {sql_path} ...")
    with open(sql_path, "r", encoding="utf-8") as f:
        sql = f.read()
    ok(f"SQL cargado: {len(sql):,} caracteres.")

    # 2. Validar credenciales mínimas
    if not args.url:
        fail("Falta --url o variable SUPABASE_URL.")
        sys.exit(1)
    if not args.key:
        warn("No se encontró SUPABASE_ANON_KEY. El modo supabase-py puede fallar.")

    # 3. Intentar con supabase-py (RPC)
    head("Intento 1: supabase-py (RPC)")
    success = run_via_supabase_py(args.url, args.key, sql)

    # 4. Fallback psycopg2
    if not success:
        head("Intento 2: psycopg2 (conexión directa a Postgres)")
        if not args.db_password:
            fail(
                "Se necesita la password de Postgres para el fallback.\n"
                "  Pasala con --db-password <password>\n"
                "  o definí la variable SUPABASE_DB_PASSWORD en .env\n"
                "  (La encontrás en Supabase Dashboard > Settings > Database > Connection string)"
            )
            sys.exit(1)
        success = run_via_psycopg2(args.project_id, args.db_password, sql)

    if not success:
        fail("No se pudo cargar el schema por ningún método.")
        sys.exit(1)

    # 5. Validación REST
    head("Validación REST")
    validate_via_rest(args.url, args.key)

    head("RESULTADO FINAL")
    ok("Schema cargado exitosamente en Supabase.")
    print(f"\n  Proyecto: {args.project_id}")
    print(f"  URL:      {args.url}")
    print(f"  Archivo:  {sql_path}")
    print()


if __name__ == "__main__":
    main()
