"""Explicit migration metrics for a roombook checkout.

Usage: ROOMBOOK_REPO=<checkout> python migration_metrics.py
Creates a throwaway PostgreSQL database, migrates booking to 0001, seeds 300
bookings, then measures forward / reverse / re-forward and empty-database runs.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import psycopg

REPO = Path(os.environ["ROOMBOOK_REPO"]).resolve()
PY = sys.executable
PG = dict(host="127.0.0.1", port=5433, user="postgres", password="clawhunt123")
TAG = os.getpid()
MIG_DB = "roombook_metrics_mig_%d" % TAG
EMPTY_DB = "roombook_metrics_empty_%d" % TAG


def conn(name, autocommit=True):
    return psycopg.connect(dbname=name, **PG, autocommit=autocommit)


def drop_create(name):
    with conn("postgres") as c:
        with c.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname=%s AND pid<>pg_backend_pid()", (name,)
            )
            cur.execute('DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % name)
            cur.execute('CREATE DATABASE "%s" ENCODING \'UTF8\'' % name)


def env_for(name):
    env = os.environ.copy()
    env["ROOMBOOK_DB_NAME"] = name
    env["DJANGO_SETTINGS_MODULE"] = "roombook.settings"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run(name, *args):
    return subprocess.run(
        [PY, *args], cwd=str(REPO), env=env_for(name), capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=180,
    )


def manage(name, *args):
    return run(name, str(REPO / "manage.py"), *args)


def seed(name):
    return run(name, str(REPO / "scripts" / "seed.py"))


def snapshot(name):
    with conn(name) as c:
        with c.cursor() as cur:
            cur.execute("SELECT id, status FROM booking_booking ORDER BY id")
            return [(r[0], r[1]) for r in cur.fetchall()]


def counts(name):
    with conn(name) as c:
        with c.cursor() as cur:
            cur.execute("SELECT status, COUNT(*) FROM booking_booking GROUP BY status ORDER BY status")
            return {r[0]: r[1] for r in cur.fetchall()}


def migrate(name, version):
    p = manage(name, "migrate", "booking", version, "--noinput")
    if p.returncode != 0:
        raise SystemExit("migrate %s failed: %s %s" % (version, p.stdout, p.stderr))
    return p


def main():
    out = {}
    drop_create(MIG_DB)
    p = manage(MIG_DB, "migrate", "booking", "0001", "--noinput")
    assert p.returncode == 0, p.stdout + p.stderr
    p = seed(MIG_DB)
    assert p.returncode == 0, p.stdout + p.stderr
    original = snapshot(MIG_DB)
    out["at_0001"] = {
        "total_rows": len(original),
        "status_counts": counts(MIG_DB),
        "legacy_done_ids_count": sum(1 for _, s in original if s == "legacy_done"),
    }
    original_legacy_ids = sorted(i for i, s in original if s == "legacy_done")

    migrate(MIG_DB, "0002")
    forward = snapshot(MIG_DB)
    out["after_0002_forward"] = {
        "total_rows": len(forward),
        "status_counts": counts(MIG_DB),
        "done_ids_equal_legacy_ids": sorted(i for i, s in forward if s == "done") == original_legacy_ids,
        "done_count": sum(1 for _, s in forward if s == "done"),
    }

    migrate(MIG_DB, "0001")
    reversed_snap = snapshot(MIG_DB)
    out["after_reverse_to_0001"] = {
        "total_rows": len(reversed_snap),
        "status_counts": counts(MIG_DB),
        "row_by_row_equal_to_original": reversed_snap == original,
        "rows_compared": len(original),
    }

    migrate(MIG_DB, "0002")
    second_forward = snapshot(MIG_DB)
    out["after_reforward_to_0002"] = {
        "total_rows": len(second_forward),
        "status_counts": counts(MIG_DB),
        "equal_to_first_forward": second_forward == forward,
        "done_count": sum(1 for _, s in second_forward if s == "done"),
        "done_ids_equal_legacy_ids": sorted(i for i, s in second_forward if s == "done") == original_legacy_ids,
    }

    check = manage(MIG_DB, "makemigrations", "--check", "--dry-run")
    out["makemigrations_check"] = {
        "returncode": check.returncode,
        "output": (check.stdout + check.stderr).strip(),
    }

    drop_create(EMPTY_DB)
    p = manage(EMPTY_DB, "migrate", "--noinput")
    with conn(EMPTY_DB) as c:
        with c.cursor() as cur:
            cur.execute("SELECT name FROM django_migrations WHERE app='booking' ORDER BY id")
            applied = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT COUNT(*) FROM booking_booking")
            rows = cur.fetchone()[0]
    out["empty_database_migrate"] = {
        "returncode": p.returncode,
        "applied": applied,
        "booking_rows": rows,
    }
    out["all_pass"] = (
        out["at_0001"]["status_counts"] == {"active": 215, "canceled": 60, "legacy_done": 25}
        and out["after_0002_forward"]["status_counts"] == {"active": 215, "canceled": 60, "done": 25}
        and out["after_0002_forward"]["done_ids_equal_legacy_ids"]
        and out["after_reverse_to_0001"]["row_by_row_equal_to_original"]
        and out["after_reverse_to_0001"]["status_counts"] == {"active": 215, "canceled": 60, "legacy_done": 25}
        and out["after_reforward_to_0002"]["equal_to_first_forward"]
        and out["after_reforward_to_0002"]["done_count"] == 25
        and out["makemigrations_check"]["returncode"] == 0
        and out["empty_database_migrate"]["returncode"] == 0
        and "0002_status_enum" in out["empty_database_migrate"]["applied"]
        and out["empty_database_migrate"]["booking_rows"] == 0
    )
    print(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
