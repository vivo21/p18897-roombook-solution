"""Independent 8-writer probe for the RoomBook message #6274 evidence.

This is not the grader.  It observes the same public HTTP endpoint the grader
uses, records the eight response statuses and exceptions, then counts rows
persisted for the probe prefix directly with psycopg before cleaning up.

Run from a checkout already prepared with migrate + seed:

    ROOMBOOK_DB_NAME=<fresh-db> python evidence/msg6274/tools/concurrency_probe.py \
        <checkout-root> <fresh-db>
"""
import json
import os
import sys
import threading

root = os.path.abspath(sys.argv[1])
db_name = sys.argv[2]
sys.path.insert(0, root)
os.environ["ROOMBOOK_DB_NAME"] = db_name
os.environ["ROOMBOOK_VERIFY_DB"] = db_name
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "roombook.settings")

import django  # noqa: E402

django.setup()

import psycopg  # noqa: E402
from django.db import connections  # noqa: E402
from django.test import Client  # noqa: E402

PREFIX = "MSG6274_PROBE_"
SLOT_START = "2028-08-01T10:00"
SLOT_END = "2028-08-01T11:00"
dsn = dict(
    dbname=db_name,
    host=os.environ.get("ROOMBOOK_DB_HOST", "127.0.0.1"),
    port=os.environ.get("ROOMBOOK_DB_PORT", "5433"),
    user=os.environ.get("ROOMBOOK_DB_USER", "postgres"),
    password=os.environ.get("ROOMBOOK_DB_PASSWORD", "clawhunt123"),
)


def cleanup():
    with psycopg.connect(**dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM booking_booking WHERE title LIKE %s",
                (PREFIX + "%",),
            )


cleanup()
barrier = threading.Barrier(8)
statuses = []
errors = []
lock = threading.Lock()


def worker(index):
    try:
        barrier.wait(timeout=15)
        response = Client().post(
            "/bookings/create",
            {
                "title": PREFIX + "%d" % index,
                "room": "1",
                "employee": str(index),
                "start_at": SLOT_START,
                "end_at": SLOT_END,
            },
        )
        with lock:
            statuses.append(response.status_code)
    except Exception as exc:  # noqa: BLE001
        with lock:
            errors.append("%s: %s" % (type(exc).__name__, exc))
    finally:
        connections.close_all()


threads = [threading.Thread(target=worker, args=(i,)) for i in range(1, 9)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join(30)

with psycopg.connect(**dsn) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT title FROM booking_booking WHERE title LIKE %s ORDER BY id",
            (PREFIX + "%",),
        )
        rows = [row[0] for row in cur.fetchall()]

result = {
    "db": db_name,
    "statuses": sorted(statuses),
    "errors": errors,
    "success_302": statuses.count(302),
    "conflict_409": statuses.count(409),
    "persisted_rows": len(rows),
    "persisted_titles": rows,
    "threads_alive_after_join": sum(1 for thread in threads if thread.is_alive()),
}
print(json.dumps(result, ensure_ascii=False))
cleanup()
ok = (
    result["statuses"] == [302] + [409] * 7
    and not errors
    and result["success_302"] == 1
    and result["conflict_409"] == 7
    and result["persisted_rows"] == 1
    and result["threads_alive_after_join"] == 0
)
raise SystemExit(0 if ok else 1)
