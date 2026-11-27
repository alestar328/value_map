"""Runner de migraciones SQL.

Uso (desde WSL):
    python scripts/migrate.py            # estado: aplicadas y pendientes
    python scripts/migrate.py --dry-run  # ejecuta las pendientes y deshace
    python scripts/migrate.py --apply    # aplica las pendientes

Cada fichero db/migrations/NNNN_nombre.sql se ejecuta en su propia
transacción junto con su registro en public.schema_migrations. Si un fichero
ya aplicado cambia (otro sha256), el runner se niega a seguir.
"""

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "db" / "migrations"
NAME_RE = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")

CREATE_TABLE = """
create table if not exists public.schema_migrations (
    filename   text primary key,
    sha256     char(64) not null,
    applied_at timestamptz not null default now()
)
"""


@dataclass(frozen=True)
class Migration:
    filename: str
    sql: str

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """Lee las migraciones en orden y valida nombres y numeración."""
    migrations = []
    seen = set()
    for path in sorted(directory.glob("*.sql")):
        m = NAME_RE.match(path.name)
        if not m:
            raise ValueError(f"Nombre de migración no válido: {path.name}")
        if m.group(1) in seen:
            raise ValueError(f"Número de migración repetido: {m.group(1)}")
        seen.add(m.group(1))
        migrations.append(Migration(path.name, path.read_text(encoding="utf-8")))
    return migrations


def pending(migrations: list[Migration], applied: dict[str, str]) -> list[Migration]:
    """Devuelve las no aplicadas; falla si una aplicada cambió o desapareció."""
    known = {m.filename for m in migrations}
    missing = sorted(set(applied) - known)
    if missing:
        raise RuntimeError(f"Aplicadas en BD pero sin fichero: {missing}")
    for m in migrations:
        if m.filename in applied and applied[m.filename] != m.sha256:
            raise RuntimeError(
                f"{m.filename} ya está aplicada y el fichero ha cambiado. "
                "Crea una migración nueva en lugar de editarla."
            )
    return [m for m in migrations if m.filename not in applied]


def fetch_applied(con) -> dict[str, str]:
    exists = con.run("select to_regclass('public.schema_migrations') is not null")[0][0]
    if not exists:
        return {}
    rows = con.run("select filename, sha256 from public.schema_migrations")
    return {f: s.strip() for f, s in rows}


def run_one(con, m: Migration, commit: bool) -> None:
    con.run("begin")
    try:
        con.run(CREATE_TABLE)
        con.execute_simple(m.sql)
        con.run(
            "insert into public.schema_migrations (filename, sha256) values (:f, :s)",
            f=m.filename,
            s=m.sha256,
        )
    except Exception:
        con.run("rollback")
        raise
    con.run("commit" if commit else "rollback")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="aplica las pendientes")
    mode.add_argument("--dry-run", action="store_true", help="ejecuta y deshace")
    args = parser.parse_args(argv)

    from db import connect

    migrations = discover()
    con = connect()
    try:
        todo = pending(migrations, fetch_applied(con))
        for m in migrations:
            print(f"  {'pendiente' if m in todo else 'aplicada '}  {m.filename}")
        if not todo:
            print("Nada pendiente.")
            return 0
        if not (args.apply or args.dry_run):
            print("Usa --dry-run para probar o --apply para aplicar.")
            return 0
        for m in todo:
            run_one(con, m, commit=args.apply)
            print(f"{'Aplicada' if args.apply else 'OK (deshecha)'}: {m.filename}")
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
