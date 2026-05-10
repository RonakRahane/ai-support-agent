#!/usr/bin/env python
"""Checks that alembic upgrade head builds this schema from an empty database and matches a reference.

It replays the migrations into a throwaway database, compares catalog facts, and drops it unless --keep.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import ssl
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import asyncpg

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))


def asyncpg_dsn(url: str) -> str:
    p = urlparse(url)
    scheme = p.scheme.split("+", 1)[0]
    return urlunparse((scheme, p.netloc, p.path, "", "", ""))


def with_database(url: str, name: str) -> str:
    p = urlparse(url)
    return urlunparse((p.scheme, p.netloc, "/" + name, p.params, p.query, p.fragment))


def direct_endpoint(url: str) -> str:
    """Non-pooled host: CREATE DATABASE cannot run through a pooler (on Neon, the hostname minus -pooler)."""
    p = urlparse(url)
    return urlunparse((p.scheme, p.netloc.replace("-pooler", ""), p.path, p.params, p.query, p.fragment))


_QUERIES: dict[str, str] = {
    "extensions": "SELECT extname FROM pg_extension ORDER BY 1",
    "tables": """
        SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY 1
    """,
    "sequences": """
        SELECT c.relname AS name, s.seqtypid::regtype::text AS type,
               s.seqstart, s.seqincrement,
               (SELECT dc.relname FROM pg_depend d JOIN pg_class dc ON dc.oid = d.refobjid
                 WHERE d.objid = c.oid AND d.deptype = 'a' LIMIT 1) AS owner_table,
               (SELECT a.attname FROM pg_depend d
                  JOIN pg_attribute a ON a.attrelid = d.refobjid AND a.attnum = d.refobjsubid
                 WHERE d.objid = c.oid AND d.deptype = 'a' LIMIT 1) AS owner_column
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_sequence s ON s.seqrelid = c.oid
         WHERE n.nspname = 'public' ORDER BY c.relname
    """,
    # Column order counts: INSERT ... VALUES without a column list depends on it.
    "columns": """
        SELECT c.relname AS table_name,
               row_number() OVER (PARTITION BY c.relname ORDER BY a.attnum) AS ord,
               a.attname,
               format_type(a.atttypid, a.atttypmod) AS type,
               a.attnotnull,
               pg_get_expr(d.adbin, d.adrelid) AS default_expr,
               a.attidentity::text AS attidentity,
               a.attgenerated::text AS attgenerated
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
          LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
         WHERE n.nspname = 'public' AND c.relkind = 'r'
         ORDER BY c.relname, a.attnum
    """,
    "constraints": """
        SELECT rel.relname AS table_name, con.conname, con.contype::text AS contype,
               pg_get_constraintdef(con.oid) AS def
          FROM pg_constraint con
          JOIN pg_class rel ON rel.oid = con.conrelid
          JOIN pg_namespace n ON n.oid = rel.relnamespace
         WHERE n.nspname = 'public'
         ORDER BY rel.relname, con.conname
    """,
    "indexes": """
        SELECT tablename, indexname, indexdef FROM pg_indexes
         WHERE schemaname = 'public' ORDER BY tablename, indexname
    """,
    # pgvector's own functions belong to the extension, so they are left out of the diff.
    "functions": """
        SELECT p.proname, pg_get_functiondef(p.oid) AS def
          FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
         WHERE n.nspname = 'public' AND p.prokind = 'f'
           AND NOT EXISTS (
               SELECT 1 FROM pg_depend d
                WHERE d.objid = p.oid AND d.classid = 'pg_proc'::regclass
                  AND d.deptype = 'e')
         ORDER BY p.proname
    """,
    "triggers": """
        SELECT c.relname AS table_name, t.tgname, pg_get_triggerdef(t.oid) AS def
          FROM pg_trigger t
          JOIN pg_class c ON c.oid = t.tgrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE n.nspname = 'public' AND NOT t.tgisinternal
         ORDER BY c.relname, t.tgname
    """,
    "comments": """
        SELECT c.relname AS table_name, a.attname,
               col_description(c.oid, a.attnum) AS comment
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
         WHERE n.nspname = 'public' AND c.relkind = 'r'
           AND col_description(c.oid, a.attnum) IS NOT NULL
         ORDER BY c.relname, a.attname
    """,
}

IGNORED_TABLES = {"alembic_version"}


async def read_schema(dsn: str) -> set[str]:
    conn = await asyncpg.connect(dsn, ssl=ssl.create_default_context())
    try:
        rows = {name: await conn.fetch(sql) for name, sql in _QUERIES.items()}
    finally:
        await conn.close()

    facts: set[str] = set()
    for e in rows["extensions"]:
        facts.add(f"EXTENSION {e['extname']}")
    for t in rows["tables"]:
        if t["relname"] not in IGNORED_TABLES:
            facts.add(f"TABLE {t['relname']}")
    for q in rows["sequences"]:
        facts.add(
            "SEQUENCE {name} {type} start={seqstart} inc={seqincrement} "
            "owned_by={owner_table}.{owner_column}".format(**q)
        )
    for c in rows["columns"]:
        if c["table_name"] in IGNORED_TABLES:
            continue
        facts.add(
            "COLUMN {table_name}.{attname} #{ord} {type} notnull={attnotnull} "
            "default={default_expr} identity={identity} generated={generated}".format(
                identity=c["attidentity"] if c["attidentity"] in ("a", "d") else "-",
                generated=c["attgenerated"] if c["attgenerated"] == "s" else "-",
                **c,
            )
        )
    for c in rows["constraints"]:
        if c["table_name"] not in IGNORED_TABLES:
            facts.add("CONSTRAINT {table_name}.{conname} [{contype}] {def}".format(**c))
    for i in rows["indexes"]:
        if i["tablename"] not in IGNORED_TABLES:
            facts.add("INDEX {tablename}.{indexname} {indexdef}".format(**i))
    for f in rows["functions"]:
        facts.add("FUNCTION {proname}\n{def}".format(**f))
    for t in rows["triggers"]:
        facts.add("TRIGGER {table_name}.{tgname} {def}".format(**t))
    for c in rows["comments"]:
        facts.add("COMMENT {table_name}.{attname} = {comment}".format(**c))
    return facts


async def recreate_database(admin_dsn: str, scratch_dsn: str, name: str) -> None:
    conn = await asyncpg.connect(admin_dsn, ssl=ssl.create_default_context())
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{name}"')
    finally:
        await conn.close()

    conn = await asyncpg.connect(scratch_dsn, ssl=ssl.create_default_context())
    try:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        count = await conn.fetchval(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
        )
    finally:
        await conn.close()
    if count:
        raise SystemExit(f"refusing to replay: {name} is not empty ({count} tables)")


async def drop_database(admin_dsn: str, name: str) -> None:
    conn = await asyncpg.connect(admin_dsn, ssl=ssl.create_default_context())
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    finally:
        await conn.close()


def run_alembic(database_url: str) -> int:
    env = dict(os.environ, DATABASE_URL=database_url)
    print("  $ alembic upgrade head")
    started = time.monotonic()
    proc = subprocess.run(
        ["uv", "run", "alembic", "upgrade", "head"],
        cwd=API_ROOT, env=env, capture_output=True, text=True,
    )
    applied = [
        line.split("Running upgrade ", 1)[1]
        for line in proc.stderr.splitlines() if "Running upgrade " in line
    ]
    print(f"  {len(applied)} revisions applied in {time.monotonic() - started:.0f}s")
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr)
    return proc.returncode


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--name", default="migration_replay_check",
        help="name of the throwaway database (created and dropped on the DATABASE_URL server)",
    )
    parser.add_argument(
        "--compare-to", default=None,
        help="reference database URL; defaults to DATABASE_URL. Read with SELECTs only.",
    )
    parser.add_argument(
        "--no-compare", action="store_true",
        help="only prove the chain reaches head; skip the schema comparison. "
             "Use where there is no live reference database, such as CI.",
    )
    parser.add_argument("--keep", action="store_true", help="do not drop the throwaway database")
    args = parser.parse_args()

    from app.config import get_settings

    reference_url = args.compare_to or get_settings().DATABASE_URL
    if args.name in (urlparse(reference_url).path.lstrip("/"),):
        raise SystemExit("refusing to run: --name is the reference database itself")

    scratch_url = direct_endpoint(with_database(reference_url, args.name))
    scratch_dsn = asyncpg_dsn(scratch_url)
    admin_dsn = asyncpg_dsn(direct_endpoint(reference_url))

    print(f"scratch database : {args.name} on {urlparse(scratch_dsn).hostname}")
    print(f"reference        : {urlparse(asyncpg_dsn(reference_url)).path.lstrip('/')}"
          f"{' (comparison skipped)' if args.no_compare else ''}")

    await recreate_database(admin_dsn, scratch_dsn, args.name)
    try:
        if run_alembic(scratch_url) != 0:
            print("\nFAIL: the migration chain does not reach head on an empty database.")
            return 1
        print("  reached head")

        if args.no_compare:
            print("\nOK: a fresh database can be provisioned from migrations alone.")
            return 0

        fresh = await read_schema(scratch_dsn)
        reference = await read_schema(asyncpg_dsn(reference_url))
        missing = sorted(reference - fresh)
        extra = sorted(fresh - reference)
        if missing or extra:
            print(f"\nFAIL: the chain reaches head but builds a different schema "
                  f"({len(missing)} missing, {len(extra)} unexpected).")
            for line in missing:
                print(f"  only in reference: {line}")
            for line in extra:
                print(f"  only in replay   : {line}")
            return 1
        print(f"\nOK: a fresh database can be provisioned from migrations alone, and the "
              f"schema it builds matches the reference exactly ({len(fresh)} schema facts).")
        return 0
    finally:
        if args.keep:
            print(f"(kept {args.name})")
        else:
            await drop_database(admin_dsn, args.name)
            print(f"(dropped {args.name})")


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
