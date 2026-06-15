"""
load_schema_rpc.py
Carga un archivo SQL en Supabase ejecutando cada statement via RPC exec_sql().

Uso:
    python load_schema_rpc.py --sql-file SETUP_SUPABASE_SCHEMA.sql
    python load_schema_rpc.py --sql-file SETUP_SUPABASE_SCHEMA.sql --url https://... --key sb_...
"""

import argparse
import os
import re
import sys

from supabase import create_client, Client


# ---------------------------------------------------------------------------
# Credenciales: CLI > .env > variables de entorno del shell
# ---------------------------------------------------------------------------
def load_env_file(path: str = ".env") -> None:
    """Carga variables de un .env simple (KEY=VALUE, sin dependencias)."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


# ---------------------------------------------------------------------------
# Parser SQL inteligente
# ---------------------------------------------------------------------------
def split_sql(sql: str) -> list[str]:
    """
    Divide el SQL en statements individuales separando por ';'.
    Ignora el ';' dentro de literales de string (comillas simples)
    y dentro de bloques de comentario de bloque (/* ... */).
    Descarta statements vacíos o que solo tienen comentarios.
    """
    statements: list[str] = []
    current: list[str] = []
    i = 0
    n = len(sql)

    while i < n:
        ch = sql[i]

        # Comentario de línea: -- ... \n
        if ch == "-" and sql[i : i + 2] == "--":
            end = sql.find("\n", i)
            end = end + 1 if end != -1 else n
            current.append(sql[i:end])
            i = end
            continue

        # Comentario de bloque: /* ... */
        if ch == "/" and sql[i : i + 2] == "/*":
            end = sql.find("*/", i + 2)
            end = end + 2 if end != -1 else n
            current.append(sql[i:end])
            i = end
            continue

        # Literal de string con escape de comilla ('')
        if ch == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'" and j + 1 < n and sql[j + 1] == "'":
                    j += 2  # comilla escapada dentro del string
                elif sql[j] == "'":
                    j += 1
                    break
                else:
                    j += 1
            current.append(sql[i:j])
            i = j
            continue

        # Separador de statement
        if ch == ";":
            stmt = "".join(current).strip()
            # Descartar si solo contiene espacios y/o comentarios
            stripped = re.sub(r"--[^\n]*", "", stmt)          # quita line comments
            stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.DOTALL)  # bloque
            stripped = stripped.strip()
            if stripped:
                statements.append(stmt)
            current = []
            i += 1
            continue

        current.append(ch)
        i += 1

    # Resto sin ';' final
    if current:
        stmt = "".join(current).strip()
        stripped = re.sub(r"--[^\n]*", "", stmt)
        stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.DOTALL)
        stripped = stripped.strip()
        if stripped:
            statements.append(stmt)

    return statements


# ---------------------------------------------------------------------------
# Ejecución via RPC
# ---------------------------------------------------------------------------
def run_statement(client: Client, sql: str, index: int, total: int) -> bool:
    """Ejecuta un statement via exec_sql(). Retorna True si tuvo éxito."""
    preview = sql[:80].replace("\n", " ").strip()
    print(f"[{index:>3}/{total}] Ejecutando: {preview}{'...' if len(sql) > 80 else ''}")
    try:
        result = client.rpc("exec_sql", {"sql": sql}).execute()
        print(f"        OK")
        return True
    except Exception as e:
        print(f"        FALLO: {e}")
        print(f"        Statement completo:\n{sql}\n")
        return False


# ---------------------------------------------------------------------------
# Validación final
# ---------------------------------------------------------------------------
def validate_tables(client: Client) -> int:
    """Cuenta las tablas en schema 'public'. Retorna el conteo."""
    sql = "SELECT COUNT(*)::int AS n FROM pg_tables WHERE schemaname = 'public'"
    result = client.rpc("exec_sql", {"sql": sql}).execute()
    data = result.data
    # exec_sql puede devolver el resultado como lista de dicts o como string
    if isinstance(data, list) and data:
        row = data[0]
        if isinstance(row, dict):
            return int(row.get("n", row.get("count", 0)))
        # Si viene como string/int directo
        return int(list(row.values())[0])
    return -1


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Carga schema SQL en Supabase via exec_sql()")
    parser.add_argument("--sql-file", default="SETUP_SUPABASE_SCHEMA.sql",
                        help="Ruta al archivo .sql (default: SETUP_SUPABASE_SCHEMA.sql)")
    parser.add_argument("--url", default=None,
                        help="URL de Supabase (override de env SUPABASE_URL)")
    parser.add_argument("--key", default=None,
                        help="Anon/service key (override de env SUPABASE_KEY)")
    parser.add_argument("--env-file", default=".env",
                        help="Ruta al archivo .env (default: .env)")
    parser.add_argument("--stop-on-error", action="store_true",
                        help="Detiene la ejecución ante el primer error")
    args = parser.parse_args()

    # Cargar .env antes de leer os.environ
    load_env_file(args.env_file)

    supabase_url = args.url or os.environ.get("SUPABASE_URL", "https://zlgudbhcbssldftunsug.supabase.co")
    supabase_key = args.key or os.environ.get("SUPABASE_KEY", "sb_publishable_zK8oTkBP5YP6CwqsFyPlOw_0qPgGUM0")

    if not supabase_url or not supabase_key:
        print("ERROR: Falta SUPABASE_URL o SUPABASE_KEY.")
        print("       Usá --url / --key o definí las variables en .env")
        sys.exit(1)

    # Leer archivo SQL
    sql_file = args.sql_file
    if not os.path.exists(sql_file):
        print(f"ERROR: No se encontró el archivo '{sql_file}'")
        sys.exit(1)

    with open(sql_file, encoding="utf-8") as f:
        raw_sql = f.read()

    print(f"\n=== load_schema_rpc.py ===")
    print(f"Archivo : {sql_file}")
    print(f"Proyecto: {supabase_url}\n")

    # Parsear statements
    statements = split_sql(raw_sql)
    total = len(statements)
    print(f"Statements detectados: {total}\n")

    if total == 0:
        print("WARNING: No se encontraron statements SQL. Verificá el archivo.")
        sys.exit(1)

    # Conectar
    try:
        client: Client = create_client(supabase_url, supabase_key)
    except Exception as e:
        print(f"ERROR al conectar con Supabase: {e}")
        sys.exit(1)

    # Ejecutar
    errors: list[tuple[int, str]] = []
    for idx, stmt in enumerate(statements, start=1):
        success = run_statement(client, stmt, idx, total)
        if not success:
            errors.append((idx, stmt))
            if args.stop_on_error:
                print(f"\nDetenido por --stop-on-error en statement {idx}.")
                break

    # Resumen de errores
    print(f"\n{'='*50}")
    if errors:
        print(f"ERRORES: {len(errors)} de {total} statements fallaron:")
        for num, stmt in errors:
            preview = stmt[:120].replace("\n", " ").strip()
            print(f"  - Statement {num}: {preview}{'...' if len(stmt) > 120 else ''}")
    else:
        print(f"Todos los {total} statements ejecutados sin errores.")

    # Validación: conteo de tablas
    print()
    try:
        table_count = validate_tables(client)
        if table_count >= 0:
            print(f"OK: {table_count} tablas en schema 'public'")
        else:
            print("WARNING: No se pudo determinar el conteo de tablas.")
    except Exception as e:
        print(f"WARNING: Error al validar tablas: {e}")

    print()
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
